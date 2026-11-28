from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy.orm import Session

from app.environmental.cpcb import (
    compute_indicative_cpcb_aqi,
    compute_sub_index,
    cpcb_category_from_aqi,
    us_aqi_category,
)
from app.environmental.open_meteo import EnvironmentalService, analyze_clean_air_windows
from app.models.entities import EnvironmentalCache
from app.schemas.air_quality import HourlyAirPoint
from tests.conftest import sample_open_meteo_aq, sample_open_meteo_weather


def test_cpcb_sub_index_known_breakpoints():
    assert compute_sub_index("pm2_5", 0.0) == 0
    assert compute_sub_index("pm2_5", 30.0) == 50
    assert compute_sub_index("pm2_5", 60.0) == 100
    assert compute_sub_index("pm2_5", 90.0) == 200
    assert compute_sub_index("pm2_5", 105.0) == 250
    assert compute_sub_index("pm2_5", 600.0) == 500
    assert compute_sub_index("pm2_5", -1.0) is None
    assert compute_sub_index("unknown", 10.0) is None


def test_cpcb_categories_and_us_categories():
    assert cpcb_category_from_aqi(45) == ("good", "Good")
    assert cpcb_category_from_aqi(150) == ("moderate", "Moderately Polluted")
    assert cpcb_category_from_aqi(350) == ("very_poor", "Very Poor")
    assert cpcb_category_from_aqi(440) == ("severe", "Severe")
    assert cpcb_category_from_aqi(None) == ("unavailable", "Unavailable")
    assert us_aqi_category(120) == ("moderate", "Unhealthy for Sensitive Groups (US AQI)")
    assert us_aqi_category(320) == ("severe", "Hazardous (US AQI)")


def test_cpcb_indicative_sufficiency_checks():
    full = compute_indicative_cpcb_aqi(
        averages_24h={"pm2_5": 105.0, "pm10": 150.0, "no2": 50.0, "so2": 20.0},
        averages_8h={"o3": 40.0, "co": 1500.0},  # 1.5 mg/m3 -> satisfactory
        valid_hours_count=20,
    )
    assert full["aqi"] == 250
    assert full["dominant_pollutant"] == "pm2_5"
    assert full["sufficiency_met"] is True
    assert "Not an official CPCB" in str(full["status_note"])

    partial = compute_indicative_cpcb_aqi(
        averages_24h={"pm2_5": 45.0, "pm10": None, "no2": None, "so2": None},
        averages_8h={"o3": None, "co": None},
        valid_hours_count=8,
    )
    assert partial["sufficiency_met"] is False
    assert "Partial indicative" in str(partial["status_note"])

    no_pm = compute_indicative_cpcb_aqi(
        averages_24h={"pm2_5": None, "pm10": None, "no2": 50.0, "so2": 20.0},
        averages_8h={"o3": 40.0, "co": 1000.0},
        valid_hours_count=24,
    )
    assert no_pm["aqi"] is None


def test_clean_air_window_missing_and_severe():
    empty_windows, msg = analyze_clean_air_windows([])
    assert empty_windows == []
    assert "Insufficient" in msg

    severe_points = [
        HourlyAirPoint(
            timestamp=f"2026-11-28T{h:02d}:00", pm2_5=180.0 - h, pm10=220.0, us_aqi=240, is_forecast=True
        )
        for h in range(10)
    ]
    windows, _ = analyze_clean_air_windows(severe_points)
    assert len(windows) > 0
    assert all(w.suitability == "avoid_outdoor_exertion" for w in windows)
    assert "not a safety guarantee" in windows[0].disclaimer


@pytest.mark.asyncio
async def test_environmental_service_cache_stale_and_unavailable(db_session: Session):
    service = EnvironmentalService()
    aq_mock = sample_open_meteo_aq(pm25=140.0, us_aqi=195)
    weather_mock = sample_open_meteo_weather()

    with patch.object(service, "_fetch_open_meteo", new_callable=AsyncMock) as mock_fetch:
        mock_fetch.side_effect = [aq_mock, weather_mock]
        res = await service.get_air_quality_summary(db_session, "Delhi", 28.61, 77.21, "IN")
        assert res.provenance.source_type == "modelled_grid"
        assert res.provenance.is_stale is False
        assert res.primary_aqi_scale == "indicative_modelled_cpcb"
        assert res.weather.wind_speed_kmh == 4.2

        # Second call hits cache without extra HTTP calls
        res_cached = await service.get_air_quality_summary(db_session, "Delhi", 28.61, 77.21, "IN")
        assert res_cached.location_name == "Delhi"
        assert mock_fetch.call_count == 2

    # Force cache expiration and simulate external API failure -> returns stale cached data honestly
    entry = db_session.get(EnvironmentalCache, "env:28.61:77.21")
    assert entry is not None
    entry.expires_at = datetime.now(UTC) - timedelta(minutes=30)
    db_session.commit()

    with patch.object(service, "_fetch_open_meteo", side_effect=httpx.ConnectError("Network down")):
        stale_res = await service.get_air_quality_summary(db_session, "Delhi", 28.61, 77.21, "IN")
        assert stale_res.provenance.is_stale is True
        assert "Stale" in stale_res.provenance.freshness_label

    # Uncached coordinates with external failure -> honest unavailable state
    with patch.object(service, "_fetch_open_meteo", side_effect=httpx.ConnectError("Network down")):
        unavail = await service.get_air_quality_summary(db_session, "Jaipur", 26.91, 75.79, "IN")
        assert unavail.severity == "unavailable"
        assert unavail.primary_aqi is None
        assert unavail.provenance.source_type == "unavailable"

        unavail_fc = await service.get_air_quality_forecast(db_session, "Jaipur", 26.91, 75.79)
        assert unavail_fc.clean_air_windows == []
        assert unavail_fc.provenance.source_type == "unavailable"


@pytest.mark.asyncio
async def test_geocoding_empty_and_failure(db_session: Session):
    service = EnvironmentalService()
    with patch.object(service, "_fetch_open_meteo", new_callable=AsyncMock, return_value={"results": []}):
        empty_res = await service.search_locations(db_session, "ZzzNoSuchCity")
        assert empty_res.results == []
        assert "No matching locations" in (empty_res.message or "")

    with patch.object(service, "_fetch_open_meteo", side_effect=httpx.TimeoutException("timeout")):
        err_res = await service.search_locations(db_session, "Gurugram")
        assert err_res.results == []
        assert "temporarily unreachable" in (err_res.message or "")
