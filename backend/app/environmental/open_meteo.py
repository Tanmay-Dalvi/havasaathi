import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.environmental.advisory import (
    WHO_24H_GUIDELINES,
    _build_recommendations,
    _dispersion_note,
    _mean_non_null,
    analyze_clean_air_windows,
)
from app.environmental.cache import upsert_environmental_cache
from app.environmental.cpcb import compute_indicative_cpcb_aqi
from app.environmental.met_norway import fetch_met_norway_weather
from app.environmental.summary_builder import (
    build_pollutant_readings,
    build_summary_provenance,
    build_weather_snapshot,
    resolve_primary_aqi,
)
from app.models.entities import EnvironmentalCache
from app.schemas.air_quality import (
    AirQualityForecastResponse,
    AirQualitySummaryResponse,
    HourlyAirPoint,
    ProvenanceMetadata,
    WeatherSnapshot,
)
from app.schemas.features import LocationCandidate, LocationSearchResponse

__all__ = [
    "AQ_URL",
    "WEATHER_URL",
    "GEOCODE_URL",
    "WHO_24H_GUIDELINES",
    "_build_recommendations",
    "_dispersion_note",
    "_mean_non_null",
    "_round_coord",
    "analyze_clean_air_windows",
    "EnvironmentalService",
]

logger = logging.getLogger("hawasaathi.environmental")

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"

_HTTP_HEADERS = {
    "User-Agent": "HawaSaathi/1.0 (+https://havasaathi.pages.dev)",
    "Accept": "application/json",
}
_RETRYABLE_STATUS_CODES = {429, 502, 503, 504}
_WEATHER_RETRY_COOLDOWN_SECONDS = 60
_WEATHER_RATELIMIT_DEFAULT_COOLDOWN_SECONDS = 90
_WEATHER_RATELIMIT_MAX_COOLDOWN_SECONDS = 300


def _describe_upstream_error(exc: BaseException) -> str:
    """Return safe, secret-free diagnostic context for upstream HTTP failures."""
    if isinstance(exc, httpx.HTTPStatusError):
        status_code = exc.response.status_code
        remaining = exc.response.headers.get("X-RateLimit-Remaining", "n/a")
        return f"HTTPStatusError(status={status_code}, rate_remaining={remaining})"
    return type(exc).__name__


def _parse_rate_limit_cooldown_seconds(headers: httpx.Headers, now: datetime) -> int:
    """Compute a bounded cooldown duration (60-300s) from Open-Meteo rate-limit headers."""
    retry_after = headers.get("Retry-After")
    if retry_after:
        try:
            return min(max(int(float(retry_after)), _WEATHER_RETRY_COOLDOWN_SECONDS), _WEATHER_RATELIMIT_MAX_COOLDOWN_SECONDS)
        except ValueError:
            pass

    reset_raw = headers.get("X-RateLimit-Reset")
    if reset_raw:
        try:
            reset_val = float(reset_raw)
            delta = (reset_val - now.timestamp()) if reset_val > 1_000_000_000 else reset_val
            if delta > 0:
                return min(max(int(delta) + 2, _WEATHER_RETRY_COOLDOWN_SECONDS), _WEATHER_RATELIMIT_MAX_COOLDOWN_SECONDS)
        except ValueError:
            pass

    return _WEATHER_RATELIMIT_DEFAULT_COOLDOWN_SECONDS


def _should_retry_429_immediately(resp: httpx.Response) -> bool:
    rem_raw = resp.headers.get("X-RateLimit-Remaining")
    if rem_raw is not None:
        try:
            if float(rem_raw) <= 0:
                return False
        except ValueError:
            pass
    retry_after = resp.headers.get("Retry-After")
    if retry_after:
        try:
            return float(retry_after) <= 2.0
        except ValueError:
            return False
    return False


def _weather_retry_after_iso(now: datetime, cooldown_seconds: int = _WEATHER_RETRY_COOLDOWN_SECONDS) -> str:
    return (now + timedelta(seconds=cooldown_seconds)).isoformat()


def _should_retry_weather(cached: dict, now: datetime) -> bool:
    if cached.get("weather") is not None:
        return False
    raw_retry = cached.get("weather_retry_after")
    if not isinstance(raw_retry, str) or not raw_retry:
        return True
    try:
        retry_at = _ensure_utc(datetime.fromisoformat(raw_retry))
    except ValueError:
        return True
    return now >= retry_at


def _round_coord(val: float) -> float:
    """Round coordinates to 2 decimals (~1.1 km) for privacy and cache efficiency."""
    return round(val, 2)


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _unavailable_summary(
    location_name: str, country_code: str | None, latitude: float, longitude: float, fetched_iso: str
) -> AirQualitySummaryResponse:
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
        cpcb_status_note="Live Open-Meteo environmental telemetry could not be reached and no cached snapshot exists.",
        severity="unavailable",
        dominant_pollutant=None,
        pollutants=[],
        weather=WeatherSnapshot(
            dispersion_note="Weather data unavailable.",
            provider="unavailable",
            provider_name="Weather provider unavailable",
        ),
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
            methodology="No modelled readings fabricated during outage.",
            limitations="External API unavailable and no local cached snapshot found for coordinates.",
        ),
    )


class EnvironmentalService:
    """External environmental data orchestrator with persistent TTL caching and honest fallbacks."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._weather_rate_limited_until: datetime | None = None

    def _get_cache(self, db: Session, cache_key: str) -> tuple[dict | None, bool, datetime | None]:
        entry = db.get(EnvironmentalCache, cache_key)
        if not entry:
            return None, False, None
        try:
            payload = json.loads(entry.payload_json)
        except json.JSONDecodeError:
            return None, False, None
        now = datetime.now(UTC)
        is_stale = now > _ensure_utc(entry.expires_at)
        return payload, is_stale, _ensure_utc(entry.fetched_at)

    def _set_cache(
        self,
        db: Session,
        cache_key: str,
        payload: dict,
        source: str,
        ttl_seconds: int,
        *,
        preserve_existing_weather_if_none: bool = False,
    ) -> None:
        now = datetime.now(UTC)
        expires = now + timedelta(seconds=ttl_seconds)
        upsert_environmental_cache(
            db,
            cache_key,
            payload,
            source,
            now,
            expires,
            preserve_existing_weather_if_none=preserve_existing_weather_if_none,
        )

    def _weather_in_global_cooldown(self, now: datetime) -> bool:
        return self._weather_rate_limited_until is not None and now < self._weather_rate_limited_until

    def _record_weather_failure(self, exc: BaseException, now: datetime) -> int:
        cooldown = _WEATHER_RETRY_COOLDOWN_SECONDS
        if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
            cooldown = _parse_rate_limit_cooldown_seconds(exc.response.headers, now)
            until = now + timedelta(seconds=cooldown)
            if self._weather_rate_limited_until is None or until > self._weather_rate_limited_until:
                self._weather_rate_limited_until = until
        logger.warning(
            "Open-Meteo weather fetch failed (cooldown=%ss): %s",
            cooldown,
            _describe_upstream_error(exc),
        )
        return cooldown

    def _update_cached_weather(
        self,
        db: Session,
        cache_key: str,
        cached: dict,
        weather_data: dict | None,
        now: datetime,
        cooldown_seconds: int = _WEATHER_RETRY_COOLDOWN_SECONDS,
    ) -> None:
        existing = db.get(EnvironmentalCache, cache_key)
        if not existing:
            return
        updated = dict(cached)
        updated["weather"] = weather_data
        if weather_data is not None:
            updated.pop("weather_retry_after", None)
        else:
            updated["weather_retry_after"] = _weather_retry_after_iso(now, cooldown_seconds)
        existing.payload_json = json.dumps(updated)
        db.commit()

    async def _fetch_open_meteo(self, url: str, params: dict) -> dict:
        async with httpx.AsyncClient(
            timeout=self.settings.external_api_timeout_seconds,
            headers=_HTTP_HEADERS,
        ) as client:
            for attempt in (1, 2):
                try:
                    resp = await client.get(url, params=params)
                    if resp.status_code in _RETRYABLE_STATUS_CODES and attempt == 1:
                        if resp.status_code == 429 and not _should_retry_429_immediately(resp):
                            resp.raise_for_status()
                        retry_after_raw = resp.headers.get("Retry-After")
                        delay = 0.4
                        if retry_after_raw and retry_after_raw.isdigit():
                            delay = min(max(float(retry_after_raw), 0.2), 1.5)
                        logger.warning(
                            "Transient Open-Meteo status=%s; retrying once cleanly.",
                            resp.status_code,
                        )
                        await asyncio.sleep(delay)
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    if not isinstance(data, dict):
                        raise ValueError("Unexpected non-object JSON from Open-Meteo.")
                    return data
                except (httpx.TimeoutException, httpx.ConnectError) as exc:
                    if attempt == 2:
                        raise
                    logger.warning(
                        "Transient Open-Meteo transport error (%s); retrying once.",
                        type(exc).__name__,
                    )
                    await asyncio.sleep(0.35)
        raise RuntimeError("Unreachable Open-Meteo retry loop state.")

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

    async def _fetch_met_norway_weather(
        self,
        db: Session,
        latitude: float,
        longitude: float,
        now: datetime,
    ) -> dict | None:
        return await fetch_met_norway_weather(
            db,
            latitude,
            longitude,
            user_agent=self.settings.met_no_user_agent,
            timeout_seconds=self.settings.external_api_timeout_seconds,
            now=now,
        )

    async def _resolve_fresh_cache(
        self,
        db: Session,
        cache_key: str,
        cached: dict,
        fetched_at: datetime | None,
        weather_params: dict,
        latitude: float,
        longitude: float,
    ) -> tuple[dict | None, dict | None, bool, str]:
        fetched_iso = fetched_at.isoformat() if fetched_at else datetime.now(UTC).isoformat()
        now = datetime.now(UTC)
        if not _should_retry_weather(cached, now):
            return cached.get("aq"), cached.get("weather"), False, fetched_iso

        weather_retry_data: dict | None = None
        cooldown = _WEATHER_RETRY_COOLDOWN_SECONDS
        if not self._weather_in_global_cooldown(now):
            try:
                weather_retry_data = await self._fetch_open_meteo(WEATHER_URL, weather_params)
            except (httpx.HTTPError, ValueError) as exc:
                cooldown = self._record_weather_failure(exc, now)

        if weather_retry_data is None:
            weather_retry_data = await self._fetch_met_norway_weather(db, latitude, longitude, now)

        self._update_cached_weather(db, cache_key, cached, weather_retry_data, now, cooldown)
        return cached.get("aq"), weather_retry_data, False, fetched_iso

    async def _fetch_upstream_bundle(
        self, aq_params: dict, weather_params: dict, skip_weather: bool
    ) -> tuple[dict | BaseException, dict | BaseException | None]:
        if skip_weather:
            try:
                aq_only = await self._fetch_open_meteo(AQ_URL, aq_params)
            except (httpx.HTTPError, ValueError) as exc:
                return exc, None
            return aq_only, None
        aq_res, weather_res = await asyncio.gather(
            self._fetch_open_meteo(AQ_URL, aq_params),
            self._fetch_open_meteo(WEATHER_URL, weather_params),
            return_exceptions=True,
        )
        return aq_res, weather_res

    async def _get_raw_env_bundle(
        self,
        db: Session,
        latitude: float,
        longitude: float,
        *,
        include_weather: bool = True,
    ) -> tuple[dict | None, dict | None, bool, str]:
        rlat, rlon = _round_coord(latitude), _round_coord(longitude)
        cache_key = f"env:{rlat}:{rlon}"
        weather_params = {
            "latitude": rlat,
            "longitude": rlon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            "timezone": "auto",
        }
        cached, is_stale, fetched_at = self._get_cache(db, cache_key)
        if cached is not None and not is_stale:
            if not include_weather:
                fetched_iso = fetched_at.isoformat() if fetched_at else datetime.now(UTC).isoformat()
                return cached.get("aq"), cached.get("weather"), False, fetched_iso
            return await self._resolve_fresh_cache(db, cache_key, cached, fetched_at, weather_params, rlat, rlon)

        aq_params = {
            "latitude": rlat,
            "longitude": rlon,
            "current": "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone,us_aqi,european_aqi",
            "hourly": "pm2_5,pm10,nitrogen_dioxide,ozone,carbon_monoxide,sulphur_dioxide,us_aqi,european_aqi",
            "past_days": 1,
            "forecast_days": 2,
            "timezone": "auto",
        }
        now_start = datetime.now(UTC)
        skip_weather = (not include_weather) or self._weather_in_global_cooldown(now_start)
        aq_res, weather_res = await self._fetch_upstream_bundle(aq_params, weather_params, skip_weather)

        if isinstance(aq_res, BaseException):
            if not isinstance(aq_res, (httpx.HTTPError, ValueError)):
                raise aq_res
            logger.warning("Open-Meteo air quality upstream fetch failed: %s", _describe_upstream_error(aq_res))
            if cached is not None:
                fetched_iso = fetched_at.isoformat() if fetched_at else datetime.now(UTC).isoformat()
                return cached.get("aq"), cached.get("weather"), True, fetched_iso
            return None, None, True, datetime.now(UTC).isoformat()

        now = datetime.now(UTC)
        weather_data: dict | None = None
        cooldown = _WEATHER_RETRY_COOLDOWN_SECONDS
        if include_weather:
            if isinstance(weather_res, BaseException):
                if not isinstance(weather_res, (httpx.HTTPError, ValueError)):
                    raise weather_res
                cooldown = self._record_weather_failure(weather_res, now)
            elif isinstance(weather_res, dict):
                weather_data = weather_res

            if weather_data is None:
                weather_data = await self._fetch_met_norway_weather(db, rlat, rlon, now)

        cache_payload: dict[str, object] = {"aq": aq_res, "weather": weather_data}
        if include_weather and weather_data is None:
            retry_target = (
                self._weather_rate_limited_until.isoformat()
                if skip_weather and self._weather_rate_limited_until is not None
                else _weather_retry_after_iso(now, cooldown)
            )
            cache_payload["weather_retry_after"] = retry_target

        fetched_iso = now.isoformat()
        self._set_cache(
            db,
            cache_key,
            cache_payload,
            "open-meteo-aq",
            self.settings.air_quality_cache_ttl_seconds,
            preserve_existing_weather_if_none=not include_weather,
        )
        return aq_res, weather_data, False, fetched_iso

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
            return _unavailable_summary(location_name, country_code, latitude, longitude, fetched_iso)

        current = aq_raw.get("current") or {}
        hourly = aq_raw.get("hourly") or {}
        times: list[str] = hourly.get("time") or []
        obs_time = current.get("time")

        curr_idx = times.index(obs_time) if obs_time in times else max(0, min(len(times) - 1, 24))
        start_24 = max(0, curr_idx - 23)
        start_8 = max(0, curr_idx - 7)

        def _slice(key: str, start: int) -> list[float | None]:
            arr = hourly.get(key) or []
            return [arr[i] if i < len(arr) else None for i in range(start, curr_idx + 1)]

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
        cpcb_aqi = cpcb_result["aqi"]

        primary_aqi, severity, primary_label, primary_scale = resolve_primary_aqi(
            country_code, us_aqi, cpcb_aqi
        )
        pollutants = build_pollutant_readings(current, cpcb_result["sub_indices"], WHO_24H_GUIDELINES)
        weather = build_weather_snapshot(weather_raw, _dispersion_note)
        pm25_val = float(current["pm2_5"]) if current.get("pm2_5") is not None else None
        recs, advisory = _build_recommendations(severity, pm25_val, weather.wind_speed_kmh)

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
            cpcb_status_note=cpcb_result["status_note"],
            severity=severity,
            dominant_pollutant=cpcb_result["dominant_pollutant"],
            pollutants=pollutants,
            weather=weather,
            recommendations=recs,
            safety_advisory=advisory,
            provenance=build_summary_provenance(
                primary_scale=primary_scale,
                obs_time=obs_time,
                fetched_iso=fetched_iso,
                is_stale=is_stale,
                weather_provider=weather.provider,
            ),
        )

    async def get_air_quality_forecast(
        self,
        db: Session,
        location_name: str,
        latitude: float,
        longitude: float,
    ) -> AirQualityForecastResponse:
        aq_raw, _weather_raw, is_stale, fetched_iso = await self._get_raw_env_bundle(
            db, latitude, longitude, include_weather=False
        )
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

        points = [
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
            for idx in range(start_idx, end_idx)
        ]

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
