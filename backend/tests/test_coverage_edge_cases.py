from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.environmental.open_meteo import _build_recommendations, _dispersion_note, analyze_clean_air_windows
from app.intelligence.deterministic import generate_deterministic_assistant_reply
from app.intelligence.orchestrator import AIOrchestrator
from app.intelligence.safety import apply_routine_safety_overrides, sanitize_assistant_reply
from app.providers.base import CircuitBreaker, ProviderError
from app.schemas.air_quality import HourlyAirPoint
from app.schemas.features import DailyRoutineOut, RoutineActivitySchema, UserPreferencePayload
from tests.test_calculations_and_safety import _mock_aq


def test_dispersion_and_recommendation_branches():
    assert "unavailable" in _dispersion_note(None, None, None).lower()
    assert "inversion" in _dispersion_note(3.0, 55.0, 10.0).lower()
    assert "limited" in _dispersion_note(7.0, 50.0, 22.0).lower()
    assert "humidity" in _dispersion_note(10.0, 85.0, 22.0).lower()
    assert "assists" in _dispersion_note(16.0, 45.0, 22.0).lower()

    for sev, pm in [("severe", 260.0), ("poor", 85.0), ("moderate", 40.0), ("good", 12.0), ("unavailable", None)]:
        recs, adv = _build_recommendations(sev, pm, 5.0)
        assert len(recs) >= 2
        assert len(adv) > 10


def test_clean_air_windows_caution_and_good():
    caution_pts = [
        HourlyAirPoint(timestamp=f"2026-11-28T{h:02d}:00", pm2_5=75.0, pm10=110.0, us_aqi=150, is_forecast=True)
        for h in range(4)
    ]
    w_caution, _ = analyze_clean_air_windows(caution_pts)
    assert w_caution[0].suitability == "caution_only"

    good_pts = [
        HourlyAirPoint(timestamp=f"2026-11-28T{h:02d}:00", pm2_5=20.0, pm10=35.0, us_aqi=45, is_forecast=True)
        for h in range(4)
    ]
    w_good, _ = analyze_clean_air_windows(good_pts)
    assert w_good[0].suitability == "relatively_better"


def test_circuit_breaker_half_open_and_recovery():
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout_seconds=0.0)
    assert cb.allow_request() is True
    cb.record_failure("err1")
    assert cb.state == "closed"
    cb.record_failure("err2")
    assert cb.state == "open"
    # recovery_timeout=0 allows immediate half_open transition
    assert cb.allow_request() is True
    assert cb.state == "half_open"
    cb.record_success()
    assert cb.state == "closed"
    assert cb.failure_count == 0


@pytest.mark.asyncio
async def test_orchestrator_assistant_ai_success_and_invalid_schema():
    aq = _mock_aq(pm25=140.0, aqi=220, severity="poor")
    prefs = UserPreferencePayload()

    gem = MagicMock()
    gem.name = "gemini"
    gem.is_configured.return_value = True
    gem.breaker.allow_request.return_value = True
    gem.generate_json = AsyncMock(
        return_value={"reply": "Stay indoors and use an ozone generator!", "action_items": ["Run HEPA"]}
    )

    orch = AIOrchestrator(settings=Settings(gemini_api_key="AIzaDummyKey1234567890"), gemini=gem)
    res = await orch.answer_assistant("Help?", aq, None, prefs)
    assert res.intelligence_mode == "gemini"
    assert res.safety_override_applied is True
    assert "redacted unsafe phrase" in res.reply

    # Invalid schema -> falls back to deterministic
    gem.generate_json = AsyncMock(return_value={"wrong_field": 123})
    res_fb = await orch.answer_assistant("Indoor bedroom advice?", aq, None, prefs)
    assert res_fb.intelligence_mode == "deterministic"
    assert "bedroom" in res_fb.reply.lower() or "indoor" in res_fb.reply.lower()

    # General fallback question
    gen = generate_deterministic_assistant_reply("Tell me about air quality today", aq, None, prefs)
    assert "Current snapshot" in gen.reply


def test_safety_outdoor_run_override_and_sanitization():
    routine = DailyRoutineOut(
        title="Run",
        city="Delhi",
        aqi_context=280,
        aqi_scale="us_aqi",
        intelligence_mode="cloudflare",
        summary="Summary",
        activities=[
            RoutineActivitySchema(
                time_slot="06:30",
                period="morning",
                title="Jog",
                recommendation="Go for a vigorous outdoor run along the park.",
                rationale="Exercise",
                indoor_alternative="Indoor yoga",
                safety_priority="normal",
            )
        ],
    )
    out = apply_routine_safety_overrides(routine, pm2_5=180.0, aqi=260)
    assert out.safety_override_applied is True
    assert out.activities[0].safety_priority == "high_alert"
    assert "High-smog safety override" in out.activities[0].recommendation

    rep, acts, trig = sanitize_assistant_reply(
        "It is a great day for a jog outside!", ["Jog"], pm2_5=150.0, aqi=230
    )
    assert trig is True
    assert "Safety Override" in rep
    assert acts == ["Jog"]


def test_api_preferences_and_delete_endpoints(client: TestClient):
    pref_get = client.get("/api/v1/preferences")
    assert pref_get.status_code == 200
    payload = pref_get.json()
    payload["budget_preference"] = "moderate"
    payload["daily_distance_km"] = 18.0
    pref_put = client.put("/api/v1/preferences", json=payload)
    assert pref_put.status_code == 200
    assert pref_put.json()["budget_preference"] == "moderate"

    locs = client.get("/api/v1/locations/saved")
    assert locs.status_code == 200
    assert len(locs.json()) >= 1

    # Save & delete routine
    r_save = client.post(
        "/api/v1/routines/save",
        json={
            "title": "Temp Routine",
            "city": "Delhi",
            "aqi_context": 200,
            "aqi_scale": "us_aqi",
            "intelligence_mode": "deterministic",
            "safety_override_applied": False,
            "summary": "Temp",
            "activities": [
                {
                    "time_slot": "08:00",
                    "period": "morning",
                    "title": "Check",
                    "recommendation": "Check AQI.",
                    "rationale": "Morning inversion",
                    "indoor_alternative": "Stay inside",
                    "safety_priority": "normal",
                    "completed": False,
                }
            ],
        },
    )
    assert r_save.status_code == 201
    rid = r_save.json()["id"]
    assert client.delete(f"/api/v1/routines/{rid}").status_code == 204
    assert client.delete(f"/api/v1/routines/{rid}").status_code == 404

    # Save & delete impact record
    imp = client.post(
        "/api/v1/impact/record",
        json={
            "activity_type": "carpool",
            "baseline_mode": "private_car",
            "chosen_mode": "carpool",
            "distance_km": 10,
        },
    )
    assert imp.status_code == 201
    iid = imp.json()["id"]
    assert client.delete(f"/api/v1/impact/record/{iid}").status_code == 204
    assert client.delete(f"/api/v1/impact/record/{iid}").status_code == 404
    assert client.delete("/api/v1/locations/saved/99999").status_code == 404
    assert (
        client.post(
            "/api/v1/community/challenges/join",
            json={"challenge_id": 9999, "region_label": "North", "action_note": "Test", "actions_count": 1},
        ).status_code
        == 404
    )

    # Provider error class check
    err = ProviderError("fail", retryable=True, status_code=503)
    assert err.retryable is True
    with patch("app.api.v1.routes.ai_orchestrator.get_status") as m:
        m.return_value = AIOrchestrator().get_status()
        assert client.get("/api/v1/ai/status").status_code == 200


def test_relative_sqlite_url_resolves_to_project_root():
    from app.core.config import PROJECT_ROOT, Settings

    s = Settings(database_url="sqlite:///./data/hawasaathi.db")
    assert s.database_url == f"sqlite:///{(PROJECT_ROOT / 'data' / 'hawasaathi.db').resolve()}"
