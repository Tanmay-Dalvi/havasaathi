import json
import logging
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.environmental.cpcb import compute_indicative_cpcb_aqi, cpcb_category_from_aqi, us_aqi_category
from app.models.entities import EnvironmentalCache
from app.schemas.air_quality import (
    AirQualityForecastResponse,
    AirQualitySummaryResponse,
    CleanAirWindow,
    HourlyAirPoint,
    PollutantReading,
    ProvenanceMetadata,
    WeatherSnapshot,
)
from app.schemas.features import LocationCandidate, LocationSearchResponse

logger = logging.getLogger("hawasaathi.environmental")

WHO_24H_GUIDELINES: dict[str, float] = {
    "pm2_5": 15.0,
    "pm10": 45.0,
    "no2": 25.0,
    "o3": 100.0,  # 8-hr daily max
    "so2": 40.0,
    "co": 4000.0,  # 4 mg/m3 = 4000 ug/m3
}

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"


def _round_coord(val: float) -> float:
    """Round coordinates to 2 decimals (~1.1 km) for privacy and cache efficiency."""
    return round(val, 2)


def _mean_non_null(values: list[float | None]) -> float | None:
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return round(sum(clean) / len(clean), 2)


def _dispersion_note(wind_kmh: float | None, humidity_pct: float | None, temp_c: float | None) -> str:
    if wind_kmh is None:
        return "Meteorological dispersion data unavailable."
    if wind_kmh < 6.0 and (temp_c is not None and temp_c <= 18.0):
        return (
            f"Low wind ({wind_kmh:.1f} km/h) and cool air ({temp_c:.1f}°C) increase winter "
            "surface inversion risk, trapping pollutants near ground level."
        )
    if wind_kmh < 8.0:
        return f"Light winds ({wind_kmh:.1f} km/h) provide limited pollution dispersion."
    if humidity_pct is not None and humidity_pct >= 80.0:
        return (
            f"High relative humidity ({humidity_pct:.0f}%) with {wind_kmh:.1f} km/h wind can "
            "worsen winter haze and aerosol accumulation."
        )
    return f"Moderate-to-brisk wind ({wind_kmh:.1f} km/h) assists pollutant dispersion."


def _build_recommendations(severity: str, pm2_5: float | None, wind_kmh: float | None) -> tuple[list[str], str]:
    if severity in ("severe", "very_poor") or (pm2_5 is not None and pm2_5 >= 120):
        return (
            [
                "Avoid outdoor jogging, brisk walks, and prolonged outdoor exertion.",
                "Keep exterior doors and windows closed during peak smog hours; run HEPA filtration if available.",
                "If outdoor travel is unavoidable, wear a properly fitted N95/FFP2 respirator.",
                "Switch outdoor school or family workouts to low-dust indoor spaces.",
            ],
            "High health risk: children, older adults, pregnant individuals, and people with asthma or heart/lung disease should stay indoors as much as possible.",
        )
    if severity == "poor" or (pm2_5 is not None and pm2_5 >= 60):
        return (
            [
                "Reduce prolonged or vigorous outdoor exertion, especially near traffic corridors.",
                "Prefer public transit or carpooling over walking/cycling along busy roads.",
                "Keep kitchen exhaust running while cooking and delay window opening until cleaner afternoon hours.",
            ],
            "Elevated pollution: sensitive groups may experience respiratory irritation; monitor symptoms and limit outdoor intensity.",
        )
    if severity == "moderate" or (pm2_5 is not None and pm2_5 >= 30):
        return (
            [
                "Prefer low-traffic routes and schedule outdoor errands during lower-PM2.5 windows.",
                "Briefly cross-ventilate indoors only when outdoor PM2.5 dips below indoor smoke sources.",
                "Sensitive family members should carry prescribed inhalers and watch for throat/eye irritation.",
            ],
            "Moderate pollution: generally tolerable for brief errands, though sensitive groups should pace vigorous outdoor exercise.",
        )
    if severity == "unavailable":
        return (
            [
                "Live air-quality telemetry is currently unreachable; avoid assuming outdoor air is clean during winter mornings/evenings.",
                "Use indoor kitchen exhaust while cooking and check local advisories before strenuous outdoor activity.",
            ],
            "Data unavailable: apply precautionary exposure limits if visible haze or smoke odor is present.",
        )
    wind_tip = (
        "Good window for brief natural cross-ventilation."
        if wind_kmh is None or wind_kmh >= 6.0
        else "Ventilate briefly, as calm winds can still allow local traffic buildup."
    )
    return (
        [
            "Conditions are comparatively favorable for routine outdoor walks and errands.",
            wind_tip,
            "Continue low-emission transit choices to keep neighborhood exposure down.",
        ],
        "Lower relative pollution today; individuals with severe respiratory sensitivity should still listen to symptoms.",
    )


def analyze_clean_air_windows(
    hourly_points: list[HourlyAirPoint],
    current_iso: str | None = None,
) -> tuple[list[CleanAirWindow], str]:
    """Analyze forecast hours to identify relatively cleaner 2-hour windows.

    Never invents windows when forecast data is missing, and never claims low
    relative values guarantee safety during hazardous episodes.
    """
    future_points = [p for p in hourly_points if p.is_forecast and p.pm2_5 is not None]
    if len(future_points) < 2:
        return [], "Insufficient hourly PM2.5 forecast points to determine clean-air windows."

    # Limit analysis to next 24 forecast hours so suggestions stay actionable.
    window_candidates: list[tuple[float, CleanAirWindow]] = []
    horizon = future_points[:24]
    for idx in range(len(horizon) - 1):
        p1, p2 = horizon[idx], horizon[idx + 1]
        if p1.pm2_5 is None or p2.pm2_5 is None:
            continue
        pm25_avg = round((p1.pm2_5 + p2.pm2_5) / 2.0, 1)
        pm10_vals = [v for v in (p1.pm10, p2.pm10) if v is not None]
        pm10_avg = round(sum(pm10_vals) / len(pm10_vals), 1) if pm10_vals else None
        aqi_vals = [v for v in (p1.us_aqi, p2.us_aqi) if v is not None]
        aqi_avg = int(round(sum(aqi_vals) / len(aqi_vals))) if aqi_vals else None

        if pm25_avg >= 120 or (aqi_avg is not None and aqi_avg >= 200):
            suitability = "avoid_outdoor_exertion"
            reason = (
                f"Forecast PM2.5 remains high (~{pm25_avg} ug/m3); even the lowest window is unsafe for "
                "strenuous outdoor exercise."
            )
            activities = ["Essential sheltered transit only", "Short N95-protected errands if unavoidable"]
            alternative = "Indoor stretching, yoga, or air-filtered indoor family play."
        elif pm25_avg >= 55 or (aqi_avg is not None and aqi_avg >= 125):
            suitability = "caution_only"
            reason = (
                f"Relatively lower afternoon/midday dispersion dip (~{pm25_avg} ug/m3 PM2.5), though still "
                "above WHO 24-hour guideline (15 ug/m3)."
            )
            activities = ["Brief 15-20 min essential errands", "Short cross-ventilation if indoors is smokier"]
            alternative = "Keep vigorous cardio indoors; sensitive groups stay indoors."
        else:
            suitability = "relatively_better"
            reason = f"Lowest projected PM2.5 window (~{pm25_avg} ug/m3) in the 24-hour forecast."
            activities = ["Morning/daytime walk", "School commute", "Brief home ventilation", "Outdoor errands"]
            alternative = "Prefer low-traffic parks away from arterial roads."

        disclaimer = (
            "Relative planning suggestion from CAMS hourly forecast, not a safety guarantee. "
            "Sensitive individuals should monitor local conditions."
        )
        window = CleanAirWindow(
            start_time=p1.timestamp,
            end_time=p2.timestamp,
            expected_pm2_5_avg=pm25_avg,
            expected_pm10_avg=pm10_avg,
            expected_aqi_avg=aqi_avg,
            suitability=suitability,  # type: ignore[arg-type]
            reason=reason,
            recommended_activities=activities,
            alternative_activity=alternative,
            disclaimer=disclaimer,
        )
        window_candidates.append((pm25_avg, window))

    if not window_candidates:
        return [], "Forecast values contained gaps; unable to compute clean-air windows."

    window_candidates.sort(key=lambda item: item[0])
    selected: list[CleanAirWindow] = []
    seen_starts: set[str] = set()
    for _score, win in window_candidates:
        if win.start_time in seen_starts:
            continue
        selected.append(win)
        seen_starts.add(win.start_time)
        if len(selected) >= 3:
            break

    status_msg = (
        f"Identified {len(selected)} lowest-PM2.5 forecast windows from next 24h CAMS data "
        f"(reference time: {current_iso or 'forecast start'})."
    )
    return selected, status_msg


class EnvironmentalService:
    """External environmental data orchestrator with SQLite TTL caching and honest fallbacks."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _get_cache(self, db: Session, cache_key: str) -> tuple[dict | None, bool, datetime | None]:
        entry = db.get(EnvironmentalCache, cache_key)
        if not entry:
            return None, False, None
        try:
            payload = json.loads(entry.payload_json)
        except json.JSONDecodeError:
            return None, False, None
        now = datetime.now(UTC)
        expires = entry.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        fetched = entry.fetched_at
        if fetched.tzinfo is None:
            fetched = fetched.replace(tzinfo=UTC)
        is_stale = now > expires
        return payload, is_stale, fetched

    def _set_cache(self, db: Session, cache_key: str, payload: dict, source: str, ttl_seconds: int) -> None:
        now = datetime.now(UTC)
        expires = now + timedelta(seconds=ttl_seconds)
        serialized = json.dumps(payload)
        existing = db.get(EnvironmentalCache, cache_key)
        if existing:
            existing.payload_json = serialized
            existing.source = source
            existing.fetched_at = now
            existing.expires_at = expires
        else:
            db.add(
                EnvironmentalCache(
                    cache_key=cache_key,
                    payload_json=serialized,
                    source=source,
                    fetched_at=now,
                    expires_at=expires,
                )
            )
        db.commit()

    async def _fetch_open_meteo(self, url: str, params: dict) -> dict:
        async with httpx.AsyncClient(timeout=self.settings.external_api_timeout_seconds) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, dict):
                raise ValueError("Unexpected non-object JSON from Open-Meteo.")
            return data

    async def search_locations(self, db: Session, query: str) -> LocationSearchResponse:
        clean_q = " ".join(query.strip().split())
        cache_key = f"geo:{clean_q.lower()}"
        cached, is_stale, _fetched = self._get_cache(db, cache_key)
        if cached is not None and not is_stale:
            return LocationSearchResponse(**cached)

        try:
            raw = await self._fetch_open_meteo(
                GEOCODE_URL,
                {"name": clean_q, "count": 8, "language": "en", "format": "json"},
            )
            results_raw = raw.get("results") or []
            candidates = [
                LocationCandidate(
                    name=str(item.get("name", "")),
                    admin1=item.get("admin1"),
                    country=str(item.get("country", "Unknown")),
                    country_code=item.get("country_code"),
                    latitude=float(item["latitude"]),
                    longitude=float(item["longitude"]),
                    timezone=str(item.get("timezone", "auto")),
                )
                for item in results_raw
                if "latitude" in item and "longitude" in item
            ]
            msg = None if candidates else f"No matching locations found for '{clean_q}'."
            payload = LocationSearchResponse(
                query=clean_q,
                results=candidates,
                source="Open-Meteo Geocoding API",
                message=msg,
            )
            self._set_cache(
                db,
                cache_key,
                payload.model_dump(),
                "open-meteo-geocoding",
                self.settings.geocoding_cache_ttl_seconds,
            )
            return payload
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            logger.warning("Geocoding lookup failed: %s", type(exc).__name__)
            if cached is not None:
                fallback = LocationSearchResponse(**cached)
                fallback.message = "Geocoding API unreachable; showing cached search results."
                return fallback
            return LocationSearchResponse(
                query=clean_q,
                results=[],
                source="Open-Meteo Geocoding API (unavailable)",
                message="Location search is temporarily unreachable. You may retry or select a saved city.",
            )

    async def _get_raw_env_bundle(
        self,
        db: Session,
        latitude: float,
        longitude: float,
    ) -> tuple[dict | None, dict | None, bool, str]:
        rlat, rlon = _round_coord(latitude), _round_coord(longitude)
        cache_key = f"env:{rlat}:{rlon}"
        cached, is_stale, fetched_at = self._get_cache(db, cache_key)
        if cached is not None and not is_stale:
            fetched_iso = fetched_at.isoformat() if fetched_at else datetime.now(UTC).isoformat()
            return cached.get("aq"), cached.get("weather"), False, fetched_iso

        try:
            aq_data = await self._fetch_open_meteo(
                AQ_URL,
                {
                    "latitude": rlat,
                    "longitude": rlon,
                    "current": "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone,us_aqi,european_aqi",
                    "hourly": "pm2_5,pm10,nitrogen_dioxide,ozone,carbon_monoxide,sulphur_dioxide,us_aqi,european_aqi",
                    "past_days": 1,
                    "forecast_days": 2,
                    "timezone": "auto",
                },
            )
            weather_data: dict | None = None
            try:
                weather_data = await self._fetch_open_meteo(
                    WEATHER_URL,
                    {
                        "latitude": rlat,
                        "longitude": rlon,
                        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
                        "timezone": "auto",
                    },
                )
            except (httpx.HTTPError, ValueError):
                weather_data = None

            fetched_iso = datetime.now(UTC).isoformat()
            self._set_cache(
                db,
                cache_key,
                {"aq": aq_data, "weather": weather_data},
                "open-meteo-aq",
                self.settings.air_quality_cache_ttl_seconds,
            )
            return aq_data, weather_data, False, fetched_iso
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Open-Meteo AQ fetch failed: %s", type(exc).__name__)
            if cached is not None:
                fetched_iso = fetched_at.isoformat() if fetched_at else datetime.now(UTC).isoformat()
                return cached.get("aq"), cached.get("weather"), True, fetched_iso
            return None, None, True, datetime.now(UTC).isoformat()

    async def get_air_quality_summary(
        self,
        db: Session,
        location_name: str,
        latitude: float,
        longitude: float,
        country_code: str | None = None,
    ) -> AirQualitySummaryResponse:
        aq_raw, weather_raw, is_stale, fetched_iso = await self._get_raw_env_bundle(db, latitude, longitude)

        if aq_raw is None:
            recs, advisory = _build_recommendations("unavailable", None, None)
            return AirQualitySummaryResponse(
                location_name=location_name,
                country_code=country_code,
                latitude=_round_coord(latitude),
                longitude=_round_coord(longitude),
                primary_aqi=None,
                primary_aqi_label="Unavailable",
                primary_aqi_scale="unavailable",
                us_aqi=None,
                european_aqi=None,
                cpcb_indicative_aqi=None,
                cpcb_status_note="External air-quality provider unreachable and no cached snapshot exists.",
                severity="unavailable",
                dominant_pollutant=None,
                pollutants=[],
                weather=WeatherSnapshot(dispersion_note="Weather data unavailable."),
                recommendations=recs,
                safety_advisory=advisory,
                provenance=ProvenanceMetadata(
                    source_name="Open-Meteo Air Quality API (unreachable)",
                    source_type="unavailable",
                    scale="none",
                    observation_timestamp=None,
                    fetched_at=fetched_iso,
                    is_stale=True,
                    freshness_label="Unavailable — live API unreachable",
                    methodology="No live or cached environmental reading available; no values fabricated.",
                    limitations="External network request failed and no cached snapshot was found.",
                ),
            )

        current = aq_raw.get("current") or {}
        hourly = aq_raw.get("hourly") or {}
        times: list[str] = hourly.get("time") or []
        obs_time = current.get("time")

        # Determine trailing 24h and 8h slices relative to current observation time
        curr_idx = times.index(obs_time) if obs_time in times else max(0, min(len(times) - 1, 24))
        start_24 = max(0, curr_idx - 23)
        start_8 = max(0, curr_idx - 7)

        def _slice(key: str, start: int) -> list[float | None]:
            arr = hourly.get(key) or []
            return arr[start : curr_idx + 1] if arr else []

        avg_24h = {
            "pm2_5": _mean_non_null(_slice("pm2_5", start_24)),
            "pm10": _mean_non_null(_slice("pm10", start_24)),
            "no2": _mean_non_null(_slice("nitrogen_dioxide", start_24)),
            "so2": _mean_non_null(_slice("sulphur_dioxide", start_24)),
        }
        avg_8h = {
            "o3": _mean_non_null(_slice("ozone", start_8)),
            "co": _mean_non_null(_slice("carbon_monoxide", start_8)),
        }
        valid_hours = sum(1 for v in _slice("pm2_5", start_24) if v is not None)
        cpcb_result = compute_indicative_cpcb_aqi(avg_24h, avg_8h, valid_hours)

        us_aqi = int(current["us_aqi"]) if current.get("us_aqi") is not None else None
        eu_aqi = int(current["european_aqi"]) if current.get("european_aqi") is not None else None
        cpcb_aqi = cpcb_result["aqi"]  # type: ignore[assignment]

        is_india = (country_code or "").upper() == "IN"
        if is_india and cpcb_aqi is not None:
            primary_aqi = cpcb_aqi
            severity, label = cpcb_category_from_aqi(cpcb_aqi)
            primary_label = f"{label} (Indicative CPCB-scale)"
            primary_scale = "indicative_modelled_cpcb"
        elif us_aqi is not None:
            primary_aqi = us_aqi
            severity, primary_label = us_aqi_category(us_aqi)
            primary_scale = "us_aqi"
        else:
            primary_aqi = cpcb_aqi
            severity, primary_label = cpcb_category_from_aqi(cpcb_aqi)
            primary_scale = "indicative_modelled_cpcb"

        sub_indices: dict[str, int] = cpcb_result["sub_indices"]  # type: ignore[assignment]

        def _pollutant(key: str, label: str, unit: str = "ug/m3") -> PollutantReading:
            val = current.get(key)
            if key == "nitrogen_dioxide":
                cpcb_k = "no2"
            elif key == "ozone":
                cpcb_k = "o3"
            elif key == "carbon_monoxide":
                cpcb_k = "co"
            elif key == "sulphur_dioxide":
                cpcb_k = "so2"
            else:
                cpcb_k = key
            guideline = WHO_24H_GUIDELINES.get(cpcb_k)
            exceeds = (float(val) > guideline) if (val is not None and guideline is not None) else None
            return PollutantReading(
                key=cpcb_k,
                label=label,
                value=round(float(val), 1) if val is not None else None,
                unit=unit,
                who_24h_guideline=guideline,
                exceeds_who=exceeds,
                sub_index_cpcb_indicative=sub_indices.get(cpcb_k),
            )

        pollutants = [
            _pollutant("pm2_5", "PM2.5"),
            _pollutant("pm10", "PM10"),
            _pollutant("nitrogen_dioxide", "NO2"),
            _pollutant("ozone", "O3"),
            _pollutant("carbon_monoxide", "CO"),
            _pollutant("sulphur_dioxide", "SO2"),
        ]

        w_curr = (weather_raw or {}).get("current") or {}
        temp_c = w_curr.get("temperature_2m")
        hum = w_curr.get("relative_humidity_2m")
        wind = w_curr.get("wind_speed_10m")
        weather = WeatherSnapshot(
            temperature_c=float(temp_c) if temp_c is not None else None,
            relative_humidity_pct=float(hum) if hum is not None else None,
            wind_speed_kmh=float(wind) if wind is not None else None,
            dispersion_note=_dispersion_note(
                float(wind) if wind is not None else None,
                float(hum) if hum is not None else None,
                float(temp_c) if temp_c is not None else None,
            ),
        )

        pm25_val = float(current["pm2_5"]) if current.get("pm2_5") is not None else None
        recs, advisory = _build_recommendations(severity, pm25_val, weather.wind_speed_kmh)

        freshness = (
            "Stale cached modelled snapshot (live API unreachable)" if is_stale else "Cached/live within 15m TTL"
        )
        return AirQualitySummaryResponse(
            location_name=location_name,
            country_code=country_code,
            latitude=_round_coord(latitude),
            longitude=_round_coord(longitude),
            primary_aqi=primary_aqi,
            primary_aqi_label=primary_label,
            primary_aqi_scale=primary_scale,
            us_aqi=us_aqi,
            european_aqi=eu_aqi,
            cpcb_indicative_aqi=cpcb_aqi,
            cpcb_status_note=str(cpcb_result["status_note"]),
            severity=severity,  # type: ignore[arg-type]
            dominant_pollutant=cpcb_result["dominant_pollutant"],  # type: ignore[arg-type]
            pollutants=pollutants,
            weather=weather,
            recommendations=recs,
            safety_advisory=advisory,
            provenance=ProvenanceMetadata(
                source_name="Open-Meteo Air Quality API (CAMS Model)",
                source_type="modelled_grid",
                scale=primary_scale,
                observation_timestamp=obs_time,
                fetched_at=fetched_iso,
                is_stale=is_stale,
                freshness_label=freshness,
                methodology=(
                    "Gridded CAMS atmospheric model values (~40 km global / ~10 km regional). "
                    "CPCB indicative index computed via official linear sub-index breakpoints over trailing modelled hours."
                ),
                limitations=(
                    "Modelled grid output — not a physical local CPCB/EPA monitoring station reading. "
                    "Micro-local traffic or burning spikes may exceed gridded estimates."
                ),
            ),
        )

    async def get_air_quality_forecast(
        self,
        db: Session,
        location_name: str,
        latitude: float,
        longitude: float,
    ) -> AirQualityForecastResponse:
        aq_raw, _weather_raw, is_stale, fetched_iso = await self._get_raw_env_bundle(db, latitude, longitude)
        if aq_raw is None:
            return AirQualityForecastResponse(
                location_name=location_name,
                hourly=[],
                clean_air_windows=[],
                window_status_message="Forecast unavailable because external data provider could not be reached.",
                provenance=ProvenanceMetadata(
                    source_name="Open-Meteo Air Quality API (unreachable)",
                    source_type="unavailable",
                    scale="none",
                    observation_timestamp=None,
                    fetched_at=fetched_iso,
                    is_stale=True,
                    freshness_label="Unavailable",
                    methodology="No forecast available; clean-air windows cannot be computed.",
                    limitations="External API unavailable and no cache entry found.",
                ),
            )

        current_time = (aq_raw.get("current") or {}).get("time")
        hourly = aq_raw.get("hourly") or {}
        times: list[str] = hourly.get("time") or []
        pm25_arr = hourly.get("pm2_5") or []
        pm10_arr = hourly.get("pm10") or []
        no2_arr = hourly.get("nitrogen_dioxide") or []
        o3_arr = hourly.get("ozone") or []
        us_arr = hourly.get("us_aqi") or []
        eu_arr = hourly.get("european_aqi") or []

        curr_idx = times.index(current_time) if current_time in times else max(0, len(times) // 3)
        start_idx = max(0, curr_idx - 12)
        end_idx = min(len(times), curr_idx + 25)

        points: list[HourlyAirPoint] = []
        for idx in range(start_idx, end_idx):
            points.append(
                HourlyAirPoint(
                    timestamp=times[idx],
                    pm2_5=pm25_arr[idx] if idx < len(pm25_arr) else None,
                    pm10=pm10_arr[idx] if idx < len(pm10_arr) else None,
                    no2=no2_arr[idx] if idx < len(no2_arr) else None,
                    o3=o3_arr[idx] if idx < len(o3_arr) else None,
                    us_aqi=int(us_arr[idx]) if idx < len(us_arr) and us_arr[idx] is not None else None,
                    european_aqi=int(eu_arr[idx]) if idx < len(eu_arr) and eu_arr[idx] is not None else None,
                    is_forecast=idx >= curr_idx,
                )
            )

        windows, window_msg = analyze_clean_air_windows(points, current_iso=current_time)
        return AirQualityForecastResponse(
            location_name=location_name,
            hourly=points,
            clean_air_windows=windows,
            window_status_message=window_msg,
            provenance=ProvenanceMetadata(
                source_name="Open-Meteo Air Quality API (CAMS Model)",
                source_type="modelled_grid",
                scale="us_aqi / ug_m3",
                observation_timestamp=current_time,
                fetched_at=fetched_iso,
                is_stale=is_stale,
                freshness_label="Stale cached forecast" if is_stale else "Modelled forecast (15m TTL)",
                methodology="Trailing 12h modelled history + 24h hourly CAMS forecast.",
                limitations="Modelled grid forecast; verify local haze visually before outdoor workouts.",
            ),
        )
