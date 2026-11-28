from typing import Literal

from pydantic import BaseModel, Field

IntelligenceMode = Literal["gemini", "cloudflare", "deterministic"]
SeverityLevel = Literal["good", "satisfactory", "moderate", "poor", "very_poor", "severe", "unavailable"]
WeatherProviderId = Literal["open_meteo", "met_norway", "unavailable"]


class ProvenanceMetadata(BaseModel):
    source_name: str
    source_type: Literal[
        "modelled_grid", "official_station", "indicative_estimate", "sample_fallback", "unavailable"
    ]
    scale: str
    observation_timestamp: str | None = None
    fetched_at: str
    is_stale: bool = False
    freshness_label: str
    methodology: str
    limitations: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    version: str
    database_ready: bool
    timestamp: str


class PollutantReading(BaseModel):
    key: str
    label: str
    value: float | None = None
    unit: str
    who_24h_guideline: float | None = None
    exceeds_who: bool | None = None
    sub_index_cpcb_indicative: int | None = None


class WeatherSnapshot(BaseModel):
    temperature_c: float | None = None
    relative_humidity_pct: float | None = None
    wind_speed_kmh: float | None = None
    dispersion_note: str
    provider: WeatherProviderId | None = None
    provider_name: str | None = None
    attribution: str | None = None
    license_url: str | None = None
    observation_timestamp: str | None = None


class AirQualitySummaryResponse(BaseModel):
    location_name: str
    country_code: str | None = None
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    primary_aqi: int | None = None
    primary_aqi_label: str
    primary_aqi_scale: str
    us_aqi: int | None = None
    european_aqi: int | None = None
    cpcb_indicative_aqi: int | None = None
    cpcb_status_note: str
    severity: SeverityLevel
    dominant_pollutant: str | None = None
    pollutants: list[PollutantReading]
    weather: WeatherSnapshot
    recommendations: list[str]
    safety_advisory: str
    provenance: ProvenanceMetadata


class HourlyAirPoint(BaseModel):
    timestamp: str
    pm2_5: float | None = None
    pm10: float | None = None
    no2: float | None = None
    o3: float | None = None
    us_aqi: int | None = None
    european_aqi: int | None = None
    is_forecast: bool = True


class CleanAirWindow(BaseModel):
    start_time: str
    end_time: str
    expected_pm2_5_avg: float | None = None
    expected_pm10_avg: float | None = None
    expected_aqi_avg: int | None = None
    suitability: Literal["relatively_better", "caution_only", "avoid_outdoor_exertion"]
    reason: str
    recommended_activities: list[str]
    alternative_activity: str
    disclaimer: str


class AirQualityForecastResponse(BaseModel):
    location_name: str
    hourly: list[HourlyAirPoint]
    clean_air_windows: list[CleanAirWindow]
    window_status_message: str
    provenance: ProvenanceMetadata
