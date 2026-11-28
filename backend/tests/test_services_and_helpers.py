import asyncio
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import SlidingWindowRateLimiter
from app.environmental.open_meteo import AQ_URL, EnvironmentalService
from app.environmental.summary_builder import resolve_primary_aqi
from app.providers.base import extract_json_object
from app.schemas.features import (
    DailyRoutineOut,
    RoutineActivitySchema,
    RoutineGenerateRequest,
    SavedLocationCreate,
    UserPreferencePayload,
)
from app.services import location_service, preferences_service, routine_service
from tests.conftest import sample_open_meteo_aq


def test_preferences_parse_malformed_equipment_and_location_context(db_session: Session):
    row = preferences_service.get_or_create_preference_row(db_session)
    row.household_equipment_json = "{not valid json"
    db_session.commit()
    loaded = preferences_service.load_preferences(db_session)
    assert loaded.household_equipment == ["exhaust_fan"]

    row.household_equipment_json = '{"not": "a list"}'
    db_session.commit()
    assert preferences_service.load_preferences(db_session).household_equipment == ["exhaust_fan"]

    ctx_explicit = preferences_service.resolve_location_context(
        loaded,
        location_name="London",
        latitude=51.5,
        longitude=-0.12,
        preserve_country_on_implicit_city=True,
    )
    assert ctx_explicit.city == "London"
    assert ctx_explicit.country_code is None

    merged = preferences_service.merge_routine_preferences(
        loaded,
        RoutineGenerateRequest(city="Noida", latitude=28.53, longitude=77.39, commute_mode="metro"),
    )
    assert merged.preferred_city == "Noida"
    assert merged.commute_mode == "metro"
    assert merged.budget_preference == loaded.budget_preference


def test_location_upsert_and_routine_update_without_duplicates(db_session: Session):
    before_count = len(location_service.list_saved_locations(db_session))
    payload = SavedLocationCreate(
        name="Gurugram",
        admin1="Haryana",
        country="India",
        country_code="IN",
        latitude=28.46,
        longitude=77.03,
        is_preferred=True,
    )
    first = location_service.save_location(db_session, payload)
    second = location_service.save_location(db_session, payload)
    assert first.id == second.id
    assert len(location_service.list_saved_locations(db_session)) == before_count + 1

    created = routine_service.save_routine(
        db_session,
        DailyRoutineOut(
            title="Initial Routine",
            city="Delhi",
            aqi_context=210,
            aqi_scale="us_aqi",
            intelligence_mode="deterministic",
            summary="Initial summary",
            activities=[
                RoutineActivitySchema(
                    time_slot="07:00",
                    period="morning",
                    title="Morning Check",
                    recommendation="Stay inside.",
                    rationale="High PM2.5.",
                    indoor_alternative="Yoga",
                )
            ],
        ),
    )
    assert created.id is not None

    updated = routine_service.save_routine(
        db_session,
        DailyRoutineOut(
            id=created.id,
            title="Updated Routine",
            city="Delhi",
            aqi_context=210,
            aqi_scale="us_aqi",
            intelligence_mode="deterministic",
            summary="Updated summary",
            activities=[
                RoutineActivitySchema(
                    time_slot="13:00",
                    period="afternoon",
                    title="Midday Ventilation",
                    recommendation="Open briefly if clear.",
                    rationale="Better dispersion.",
                    indoor_alternative="HEPA filter",
                    completed=True,
                )
            ],
        ),
    )
    assert updated.id == created.id
    assert updated.title == "Updated Routine"
    assert len(updated.activities) == 1
    assert updated.activities[0].completed is True


def test_summary_builder_us_aqi_and_unavailable_paths():
    aqi, sev, label, scale = resolve_primary_aqi("GB", us_aqi=85, cpcb_aqi=120)
    assert aqi == 85
    assert sev == "satisfactory"
    assert scale == "us_aqi"
    assert "US AQI" in label

    none_aqi, none_sev, none_label, _ = resolve_primary_aqi("US", us_aqi=None, cpcb_aqi=None)
    assert none_aqi is None
    assert none_sev == "unavailable"
    assert none_label == "Unavailable"


def test_extract_json_fenced_and_invalid_type():
    fenced = '```json\n{"reply": "Stay indoors", "action_items": []}\n```'
    assert extract_json_object(fenced)["reply"] == "Stay indoors"

    with pytest.raises(ValueError, match="object"):
        extract_json_object('["not", "an", "object"]', provider_label="TestAI")


def test_rate_limiter_evicts_keys_and_rejects_bad_content_length(client: TestClient):
    limiter = SlidingWindowRateLimiter(max_tracked_keys=2)
    limiter.check("ip1", max_requests=5, window_seconds=60)
    limiter.check("ip2", max_requests=5, window_seconds=60)
    limiter.check("ip3", max_requests=5, window_seconds=60)
    assert len(limiter._hits) == 2

    bad_len = client.post(
        "/api/v1/assistant/chat",
        content=b'{"message":"hello"}',
        headers={"Content-Type": "application/json", "Content-Length": "invalid"},
    )
    assert bad_len.status_code == 400


def test_routes_keep_preferences_defaults_typed(client: TestClient):
    res = client.get("/api/v1/preferences")
    assert res.status_code == 200
    payload = UserPreferencePayload(**res.json())
    assert payload.preferred_city == "Delhi"


def test_corrupted_db_literals_safely_narrow_without_type_ignore(db_session: Session):
    pref_row = preferences_service.get_or_create_preference_row(db_session)
    pref_row.budget_preference = "unexpected_legacy_value"
    db_session.commit()
    loaded = preferences_service.load_preferences(db_session)
    assert loaded.budget_preference == "low"

    saved = routine_service.save_routine(
        db_session,
        DailyRoutineOut(
            title="Literal Narrow Check",
            city="Delhi",
            aqi_context=180,
            aqi_scale="us_aqi",
            intelligence_mode="deterministic",
            summary="Check",
            activities=[
                RoutineActivitySchema(
                    time_slot="08:00",
                    period="morning",
                    title="Slot",
                    recommendation="Stay safe indoors.",
                    rationale="High PM",
                    indoor_alternative="Yoga",
                )
            ],
        ),
    )
    listed = routine_service.list_routines(db_session)
    assert any(r.id == saved.id for r in listed)
    assert routine_service._narrow_mode("unknown") == "deterministic"
    assert routine_service._narrow_period("night") == "morning"
    assert routine_service._narrow_priority("critical") == "normal"


@pytest.mark.asyncio
async def test_concurrent_env_fetch_survives_partial_weather_failure(db_session: Session):
    service = EnvironmentalService()
    aq_payload = sample_open_meteo_aq(pm25=120.0, us_aqi=185)
    started_urls: list[str] = []
    weather_started = asyncio.Event()

    async def _concurrent_fetch(url: str, _params: dict) -> dict:
        started_urls.append(url)
        if url == AQ_URL:
            # Yield until the weather request has also been scheduled concurrently.
            await asyncio.wait_for(weather_started.wait(), timeout=1.0)
            return aq_payload
        weather_started.set()
        raise httpx.TimeoutException("weather down")

    with patch.object(service, "_fetch_open_meteo", side_effect=_concurrent_fetch):
        res = await service.get_air_quality_summary(db_session, "Delhi", 28.61, 77.21, "IN")
        assert len(started_urls) == 2
        assert res.primary_aqi is not None
        assert res.weather.dispersion_note == "Meteorological dispersion data unavailable."

