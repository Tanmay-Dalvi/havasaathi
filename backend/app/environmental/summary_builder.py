from typing import Any, cast

from app.environmental.cpcb import cpcb_category_from_aqi, us_aqi_category
from app.schemas.air_quality import PollutantReading, ProvenanceMetadata, SeverityLevel, WeatherSnapshot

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


def build_weather_snapshot(weather_raw: dict[str, Any] | None, dispersion_fn) -> WeatherSnapshot:
    """Extract weather fields relevant to winter thermal inversions and pollutant dispersion."""
    w_curr = (weather_raw or {}).get("current") or {}
    temp_raw = w_curr.get("temperature_2m")
    hum_raw = w_curr.get("relative_humidity_2m")
    wind_raw = w_curr.get("wind_speed_10m")

    temp_c = float(temp_raw) if temp_raw is not None else None
    hum_pct = float(hum_raw) if hum_raw is not None else None
    wind_kmh = float(wind_raw) if wind_raw is not None else None

    return WeatherSnapshot(
        temperature_c=temp_c,
        relative_humidity_pct=hum_pct,
        wind_speed_kmh=wind_kmh,
        dispersion_note=dispersion_fn(wind_kmh, hum_pct, temp_c),
    )


def build_summary_provenance(
    *,
    primary_scale: str,
    obs_time: str | None,
    fetched_iso: str,
    is_stale: bool,
) -> ProvenanceMetadata:
    """Create transparent source and methodology metadata for an air-quality summary."""
    freshness = (
        "Stale cached modelled snapshot (live API unreachable)" if is_stale else "Cached/live within 15m TTL"
    )
    return ProvenanceMetadata(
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
    )
