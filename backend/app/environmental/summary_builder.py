from typing import Any, cast

from app.environmental.cpcb import cpcb_category_from_aqi, us_aqi_category
from app.schemas.air_quality import (
    PollutantReading,
    ProvenanceMetadata,
    SeverityLevel,
    WeatherProviderId,
    WeatherSnapshot,
)

# Maps Open-Meteo current-variable keys to canonical CPCB/WHO keys and display labels.
_POLLUTANT_SPECS: tuple[tuple[str, str, str], ...] = (
    ("pm2_5", "pm2_5", "PM2.5"),
    ("pm10", "pm10", "PM10"),
    ("nitrogen_dioxide", "no2", "NO2"),
    ("ozone", "o3", "O3"),
    ("carbon_monoxide", "co", "CO"),
    ("sulphur_dioxide", "so2", "SO2"),
)


def resolve_primary_aqi(
    country_code: str | None,
    us_aqi: int | None,
    cpcb_aqi: int | None,
) -> tuple[int | None, SeverityLevel, str, str]:
    """Choose the primary AQI metric, normalized severity slug, human label, and scale."""
    is_india = (country_code or "").upper() == "IN"
    if is_india and cpcb_aqi is not None:
        severity_raw, label = cpcb_category_from_aqi(cpcb_aqi)
        return cpcb_aqi, cast(SeverityLevel, severity_raw), f"{label} (Indicative CPCB-scale)", "indicative_modelled_cpcb"
    if us_aqi is not None:
        severity_raw, primary_label = us_aqi_category(us_aqi)
        return us_aqi, cast(SeverityLevel, severity_raw), primary_label, "us_aqi"

    severity_raw, primary_label = cpcb_category_from_aqi(cpcb_aqi)
    return cpcb_aqi, cast(SeverityLevel, severity_raw), primary_label, "indicative_modelled_cpcb"


def build_pollutant_readings(
    current: dict[str, Any],
    sub_indices: dict[str, int],
    who_guidelines: dict[str, float],
) -> list[PollutantReading]:
    """Build normalized pollutant readings with WHO threshold comparisons and CPCB sub-indices."""
    readings: list[PollutantReading] = []
    for om_key, cpcb_key, label in _POLLUTANT_SPECS:
        raw_val = current.get(om_key)
        numeric_val = float(raw_val) if raw_val is not None else None
        guideline = who_guidelines.get(cpcb_key)
        exceeds = (numeric_val > guideline) if (numeric_val is not None and guideline is not None) else None
        readings.append(
            PollutantReading(
                key=cpcb_key,
                label=label,
                value=round(numeric_val, 1) if numeric_val is not None else None,
                unit="ug/m3",
                who_24h_guideline=guideline,
                exceeds_who=exceeds,
                sub_index_cpcb_indicative=sub_indices.get(cpcb_key),
            )
        )
    return readings


def _to_finite_float(raw: Any) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    val = float(raw)
    return val if val == val and abs(val) != float("inf") else None


def build_weather_snapshot(weather_raw: dict[str, Any] | None, dispersion_fn) -> WeatherSnapshot:
    """Extract weather fields relevant to winter thermal inversions and pollutant dispersion."""
    if not isinstance(weather_raw, dict):
        return WeatherSnapshot(
            dispersion_note=dispersion_fn(None, None, None),
            provider="unavailable",
            provider_name="Weather provider unavailable",
        )

    w_curr = weather_raw.get("current") or {}
    if not isinstance(w_curr, dict):
        w_curr = {}

    temp_c = _to_finite_float(w_curr.get("temperature_2m"))
    hum_pct = _to_finite_float(w_curr.get("relative_humidity_2m"))
    wind_kmh = _to_finite_float(w_curr.get("wind_speed_10m"))

    if temp_c is None and hum_pct is None and wind_kmh is None:
        return WeatherSnapshot(
            dispersion_note=dispersion_fn(None, None, None),
            provider="unavailable",
            provider_name="Weather provider unavailable",
        )

    raw_provider = weather_raw.get("provider")
    if raw_provider == "met_norway":
        provider: WeatherProviderId = "met_norway"
        provider_name = str(weather_raw.get("provider_name") or "MET Norway Locationforecast 2.0")
        attribution = str(weather_raw.get("attribution") or "Weather forecast data from MET Norway (CC BY 4.0)")
        license_url = str(weather_raw.get("license_url") or "https://creativecommons.org/licenses/by/4.0/")
        obs_ts = weather_raw.get("observation_timestamp")
    else:
        provider = "open_meteo"
        provider_name = "Open-Meteo Forecast API"
        attribution = "Weather data by Open-Meteo.com (CC BY 4.0)"
        license_url = "https://creativecommons.org/licenses/by/4.0/"
        obs_ts = w_curr.get("time")

    return WeatherSnapshot(
        temperature_c=temp_c,
        relative_humidity_pct=hum_pct,
        wind_speed_kmh=wind_kmh,
        dispersion_note=dispersion_fn(wind_kmh, hum_pct, temp_c),
        provider=provider,
        provider_name=provider_name,
        attribution=attribution,
        license_url=license_url,
        observation_timestamp=str(obs_ts) if isinstance(obs_ts, str) and obs_ts else None,
    )


def build_summary_provenance(
    *,
    primary_scale: str,
    obs_time: str | None,
    fetched_iso: str,
    is_stale: bool,
    weather_provider: WeatherProviderId | None = None,
) -> ProvenanceMetadata:
    """Create transparent source and methodology metadata for an air-quality summary."""
    freshness = (
        "Stale cached modelled snapshot (live API unreachable)" if is_stale else "Cached/live within 15m TTL"
    )
    methodology = (
        "Gridded CAMS atmospheric model values (~40 km global / ~10 km regional). "
        "CPCB indicative index computed via official linear sub-index breakpoints over trailing modelled hours."
    )
    if weather_provider == "met_norway":
        methodology += " Weather fallback served by MET Norway Locationforecast 2.0 (CC BY 4.0)."
    return ProvenanceMetadata(
        source_name="Open-Meteo Air Quality API (CAMS Model)",
        source_type="modelled_grid",
        scale=primary_scale,
        observation_timestamp=obs_time,
        fetched_at=fetched_iso,
        is_stale=is_stale,
        freshness_label=freshness,
        methodology=methodology,
        limitations=(
            "Modelled grid output — not a physical local CPCB/EPA monitoring station reading. "
            "Micro-local traffic or burning spikes may exceed gridded estimates."
        ),
    )
