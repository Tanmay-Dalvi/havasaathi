from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.api.v1 import routes as v1_routes
from tests.conftest import sample_open_meteo_aq, sample_open_meteo_weather


def test_health_and_ai_status_security(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database_ready"] is True
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"

    ai_res = client.get("/api/v1/ai/status")
    assert ai_res.status_code == 200
    ai_body = ai_res.json()
    assert "active_primary_mode" in ai_body
    # Ensure no credentials or secret tokens ever leak
    assert "AIza" not in ai_res.text


def test_locations_preferences_and_air_quality_flow(client: TestClient):
    geo_payload = {
        "results": [
            {
                "name": "Lucknow",
                "admin1": "Uttar Pradesh",
                "country": "India",
                "country_code": "IN",
                "latitude": 26.85,
                "longitude": 80.95,
                "timezone": "Asia/Kolkata",
            }
        ]
    }
    aq_payload = sample_open_meteo_aq(pm25=145.0, us_aqi=215)
    w_payload = sample_open_meteo_weather()

    with patch.object(v1_routes.env_service, "_fetch_open_meteo", new_callable=AsyncMock) as mock_om:
        mock_om.side_effect = [geo_payload, aq_payload, w_payload]
        search_res = client.get("/api/v1/locations/search?q=Lucknow")
        assert search_res.status_code == 200
        cand = search_res.json()["results"][0]

        save_res = client.post("/api/v1/locations/saved", json={**cand, "is_preferred": True})
        assert save_res.status_code == 201
        saved_id = save_res.json()["id"]

        aq_res = client.get("/api/v1/air-quality")
        assert aq_res.status_code == 200
        assert aq_res.json()["location_name"] == "Lucknow"

        fc_res = client.get("/api/v1/air-quality/forecast")
        assert fc_res.status_code == 200
        assert len(fc_res.json()["clean_air_windows"]) > 0

        # Cannot delete without checking; let's delete saved location
        del_res = client.delete(f"/api/v1/locations/saved/{saved_id}")
        assert del_res.status_code == 204


def test_routine_indoor_mobility_impact_community_assistant(client: TestClient):
    aq_payload = sample_open_meteo_aq(pm25=175.0, us_aqi=255)
    w_payload = sample_open_meteo_weather()

    with patch.object(v1_routes.env_service, "_fetch_open_meteo", new_callable=AsyncMock) as mock_om:
        mock_om.side_effect = [aq_payload, w_payload]

        # Generate routine
        gen = client.post(
            "/api/v1/routines/generate",
            json={"city": "Delhi", "latitude": 28.61, "longitude": 77.21, "country_code": "IN"},
        )
        assert gen.status_code == 200
        routine = gen.json()
        assert routine["intelligence_mode"] == "deterministic"
        assert routine["safety_override_applied"] is True

        # Save routine
        saved = client.post("/api/v1/routines/save", json=routine)
        assert saved.status_code == 201
        rid = saved.json()["id"]

        listed = client.get("/api/v1/routines")
        assert listed.status_code == 200
        assert any(r["id"] == rid for r in listed.json())

        # Indoor recommendations
        indoor = client.get("/api/v1/indoor/recommendations?budget=low&room=bedroom")
        assert indoor.status_code == 200
        assert indoor.json()["recommendations"][0]["room"] == "bedroom"

        # Mobility comparison
        mob = client.post(
            "/api/v1/mobility/compare",
            json={"distance_km": 10.0, "trips_per_week": 10, "baseline_mode": "private_car"},
        )
        assert mob.status_code == 200
        assert mob.json()["smog_safety_override"] is True

        # Impact tracker record & summary
        rec = client.post(
            "/api/v1/impact/record",
            json={
                "activity_type": "public_transit",
                "baseline_mode": "private_car",
                "chosen_mode": "metro",
                "distance_km": 10.0,
                "notes": "Winter commute",
            },
        )
        assert rec.status_code == 201
        assert rec.json()["estimated_avoided_g_co2e"] == 1935.0

        summary = client.get("/api/v1/impact/summary?period=weekly")
        assert summary.status_code == 200
        assert summary.json()["total_avoided_kg_co2e"] >= 1.935

        # Community challenges & join
        ch_list = client.get("/api/v1/community/challenges")
        assert ch_list.status_code == 200
        first_id = ch_list.json()["challenges"][0]["id"]
        joined = client.post(
            "/api/v1/community/challenges/join",
            json={
                "challenge_id": first_id,
                "region_label": "Zone 4",
                "action_note": "Metro swap",
                "actions_count": 2,
            },
        )
        assert joined.status_code == 200
        assert joined.json()["current_actions"] == 2

        # Assistant chat
        chat = client.post("/api/v1/assistant/chat", json={"message": "Is it safe for a morning walk?"})
        assert chat.status_code == 200
        assert chat.json()["intelligence_mode"] == "deterministic"
        assert chat.json()["safety_override_applied"] is True


def test_security_validation_payload_limit_and_rate_limit(client: TestClient):
    # Invalid latitude rejected with 422
    bad_geo = client.get("/api/v1/air-quality?latitude=999&longitude=77")
    assert bad_geo.status_code == 422

    # SQL injection attempt safely parameterized (not executed)
    sqli = client.post(
        "/api/v1/impact/record",
        json={
            "activity_type": "household_action",
            "baseline_mode": "none",
            "chosen_mode": "indoor_action",
            "distance_km": 0,
            "notes": "'; DROP TABLE impact_records; --",
        },
    )
    assert sqli.status_code == 201
    assert client.get("/api/v1/impact/summary?period=daily").status_code == 200

    # Oversized payload returns 413
    oversized = {"message": "x" * 70000}
    big_res = client.post("/api/v1/assistant/chat", json=oversized)
    assert big_res.status_code == 413

    # Rate limit enforcement on AI endpoint (20/min)
    aq_payload = sample_open_meteo_aq()
    w_payload = sample_open_meteo_weather()
    with patch.object(v1_routes.env_service, "_fetch_open_meteo", new_callable=AsyncMock) as mock_om:
        mock_om.side_effect = [aq_payload, w_payload]
        for _ in range(20):
            r = client.post("/api/v1/assistant/chat", json={"message": "Check status"})
            assert r.status_code == 200
        r_limited = client.post("/api/v1/assistant/chat", json={"message": "One too many"})
        assert r_limited.status_code == 429
