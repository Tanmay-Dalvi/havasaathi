import asyncio
import json
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.environmental.cache import upsert_environmental_cache
from app.environmental.met_norway import (
    MET_NO_COMPACT_URL,
    MET_NO_LICENSE_URL,
    MET_NO_PROVIDER_NAME,
    extract_current_from_cached_met_norway,
    fetch_met_norway_weather,
)
from app.environmental.open_meteo import AQ_URL, WEATHER_URL, EnvironmentalService
from app.intelligence.sources import get_source_citations
from app.models.entities import EnvironmentalCache
from tests.conftest import sample_open_meteo_aq, sample_open_meteo_weather


def _met_no_payload(
    *,
    now: datetime,
    temp_c: object = 28.4,
    humidity_pct: object = 44.0,
    wind_ms: object = 2.5,
    updated_at: datetime | None = None,
    hours: int = 12,
) -> dict:
    updated = updated_at or (now - timedelta(minutes=20))
    base_hour = now.replace(minute=0, second=0, microsecond=0)
    return {
        "properties": {
            "meta": {
                "updated_at": updated.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "units": {
                    "air_temperature": "celsius",
                    "relative_humidity": "%",
                    "wind_speed": "m/s",
                },
            },
            "timeseries": [
                {
                    "time": (base_hour + timedelta(hours=offset)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "data": {
                        "instant": {
                            "details": {
                                "air_temperature": temp_c,
                                "relative_humidity": humidity_pct,
                                "wind_speed": wind_ms,
                            }
                        }
                    },
                }
                for offset in range(hours)
            ],
        }
    }


def _met_no_response(
    status_code: int,
    *,
    payload: dict | str | None = None,
    expires: datetime | None = None,
    last_modified: datetime | None = None,
    extra_headers: dict[str, str] | None = None,
) -> httpx.Response:
    headers: dict[str, str] = {}
    if expires is not None:
        headers["Expires"] = format_datetime(expires.astimezone(UTC), usegmt=True)
    if last_modified is not None:
        headers["Last-Modified"] = format_datetime(last_modified.astimezone(UTC), usegmt=True)
    if extra_headers:
        headers.update(extra_headers)
    req = httpx.Request("GET", MET_NO_COMPACT_URL)
    if isinstance(payload, dict):
        return httpx.Response(status_code, json=payload, headers=headers, request=req)
    if isinstance(payload, str):
        return httpx.Response(status_code, text=payload, headers=headers, request=req)
    return httpx.Response(status_code, headers=headers, request=req)


@pytest.mark.asyncio
async def test_open_meteo_success_never_triggers_met_norway_fallback(db_session: Session):
    service = EnvironmentalService()
    aq_payload = sample_open_meteo_aq(pm25=50.0, us_aqi=110)
    weather_payload = sample_open_meteo_weather()

    with (
        patch.object(service, "_fetch_open_meteo", new_callable=AsyncMock, side_effect=[aq_payload, weather_payload]),
        patch.object(service, "_fetch_met_norway_weather", new_callable=AsyncMock) as mock_met,
    ):
        res = await service.get_air_quality_summary(db_session, "Pune", 18.52, 73.86, "IN")
        assert res.primary_aqi is not None
        assert res.weather.temperature_c == 12.5
        assert res.weather.provider == "open_meteo"
        assert res.weather.provider_name == "Open-Meteo Forecast API"
        assert res.weather.license_url == MET_NO_LICENSE_URL
        assert mock_met.call_count == 0


@pytest.mark.asyncio
async def test_open_meteo_failure_triggers_met_norway_fallback_with_attribution(db_session: Session):
    now = datetime(2026, 11, 28, 14, 0, tzinfo=UTC)
    service = EnvironmentalService(
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            met_no_user_agent="HawaSaathi/1.0 (https://github.com/Tanmay-Dalvi/havasaathi; tanmaydalvi1223@gmail.com)",
        )
    )
    aq_payload = sample_open_meteo_aq(pm25=30.0, us_aqi=88)
    req_w = httpx.Request("GET", WEATHER_URL)
    r429 = httpx.Response(429, headers={"X-RateLimit-Remaining": "0"}, request=req_w)
    err_429 = httpx.HTTPStatusError("429 Too Many Requests", request=req_w, response=r429)

    met_resp = _met_no_response(
        200,
        payload=_met_no_payload(now=now, temp_c=28.4, humidity_pct=44.2, wind_ms=2.5),
        expires=now + timedelta(minutes=10),
        last_modified=now - timedelta(minutes=30),
    )

    async def _mock_om(url: str, _params: dict) -> dict:
        if url == AQ_URL:
            return aq_payload
        raise err_429

    with (
        patch.object(service, "_fetch_open_meteo", side_effect=_mock_om),
        patch("app.environmental.met_norway.datetime") as mock_dt,
        patch("app.environmental.open_meteo.datetime") as mock_om_dt,
        patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=met_resp) as mock_met_get,
    ):
        mock_dt.now.return_value = now
        mock_dt.fromisoformat.side_effect = datetime.fromisoformat
        mock_om_dt.now.return_value = now
        mock_om_dt.fromisoformat.side_effect = datetime.fromisoformat

        res = await service.get_air_quality_summary(db_session, "Pune", 18.52043, 73.85674, "IN")

    assert res.primary_aqi is not None
    assert res.weather.temperature_c == 28.4
    assert res.weather.relative_humidity_pct == 44.2
    # 2.5 m/s * 3.6 = 9.0 km/h
    assert res.weather.wind_speed_kmh == 9.0
    assert res.weather.provider == "met_norway"
    assert res.weather.provider_name == MET_NO_PROVIDER_NAME
    assert "MET Norway" in (res.weather.attribution or "")
    assert "CC BY 4.0" in (res.weather.attribution or "")
    assert res.weather.license_url == MET_NO_LICENSE_URL
    assert "MET Norway" in res.provenance.methodology
    assert "CC BY 4.0" in res.provenance.methodology
    assert any("MET Norway" in cite for cite in get_source_citations())

    # Verify User-Agent identification and <=4 decimal coordinate compliance
    call_kwargs = mock_met_get.call_args.kwargs
    ua = call_kwargs["headers"]["User-Agent"]
    assert "HawaSaathi/1.0" in ua
    assert "github.com/Tanmay-Dalvi/havasaathi" in ua
    assert "Yr" not in ua
    assert call_kwargs["params"] == {"lat": "18.52", "lon": "73.86"}


@pytest.mark.asyncio
async def test_met_norway_partial_missing_measurements_without_fabrication(db_session: Session):
    now = datetime(2026, 11, 28, 14, 0, tzinfo=UTC)
    payload = _met_no_payload(now=now, temp_c=24.6, humidity_pct=None, wind_ms="invalid")
    resp = _met_no_response(200, payload=payload, expires=now + timedelta(minutes=10))

    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=resp):
        out = await fetch_met_norway_weather(
            db_session,
            18.52,
            73.86,
            user_agent="HawaSaathi/1.0 (https://github.com/Tanmay-Dalvi/havasaathi)",
            timeout_seconds=10.0,
            now=now,
        )
    assert out is not None
    assert out["current"]["temperature_2m"] == 24.6
    assert out["current"]["relative_humidity_2m"] is None
    assert out["current"]["wind_speed_10m"] is None

    # All measurements missing or out of bounds -> returns None cleanly
    bad_payload = _met_no_payload(now=now, temp_c=None, humidity_pct=150.0, wind_ms=-3.0)
    bad_resp = _met_no_response(200, payload=bad_payload, expires=now + timedelta(minutes=10))
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=bad_resp):
        none_out = await fetch_met_norway_weather(
            db_session,
            19.07,
            72.88,
            user_agent="HawaSaathi/1.0 (https://github.com/Tanmay-Dalvi/havasaathi)",
            timeout_seconds=10.0,
            now=now,
        )
    assert none_out is None


@pytest.mark.asyncio
async def test_met_norway_invalid_json_stale_upstream_errors_and_203_warning(db_session: Session, caplog):
    now = datetime(2026, 11, 28, 14, 0, tzinfo=UTC)
    ua = "HawaSaathi/1.0 (https://github.com/Tanmay-Dalvi/havasaathi)"

    # Invalid JSON -> None
    bad_json_resp = _met_no_response(200, payload="{not-json")
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=bad_json_resp):
        assert await fetch_met_norway_weather(db_session, 18.52, 73.86, user_agent=ua, timeout_seconds=5.0, now=now) is None

    # Stale updated_at (>12h) on another coordinate -> None
    stale_payload = _met_no_payload(now=now, updated_at=now - timedelta(hours=14))
    stale_resp = _met_no_response(200, payload=stale_payload)
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=stale_resp):
        assert await fetch_met_norway_weather(db_session, 28.61, 77.21, user_agent=ua, timeout_seconds=5.0, now=now) is None

    # 403 / 503 upstream errors -> None
    err_resp = _met_no_response(503)
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=err_resp):
        assert await fetch_met_norway_weather(db_session, 12.97, 77.59, user_agent=ua, timeout_seconds=5.0, now=now) is None

    # Timeout -> None
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", side_effect=httpx.TimeoutException("timed out")):
        assert await fetch_met_norway_weather(db_session, 13.08, 80.27, user_agent=ua, timeout_seconds=5.0, now=now) is None

    # HTTP 203 deprecation status logs warning yet still parses valid weather
    dep_resp = _met_no_response(203, payload=_met_no_payload(now=now, temp_c=22.0, humidity_pct=55.0, wind_ms=2.0))
    with (
        caplog.at_level("WARNING", logger="hawasaathi.environmental.met_norway"),
        patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=dep_resp),
    ):
        dep_out = await fetch_met_norway_weather(db_session, 22.57, 88.36, user_agent=ua, timeout_seconds=5.0, now=now)
    assert dep_out is not None
    assert dep_out["current"]["temperature_2m"] == 22.0
    assert any("203" in rec.message for rec in caplog.records)


@pytest.mark.asyncio
async def test_met_norway_respects_3h_pune_minimum_longer_expires_and_if_modified_since_304(db_session: Session):
    t0 = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    ua = "HawaSaathi/1.0 (https://github.com/Tanmay-Dalvi/havasaathi)"
    last_mod = t0 - timedelta(minutes=25)
    short_expires = t0 + timedelta(minutes=5)  # Server Expires is 5m, but Pune minimum repeat is 3h

    first_resp = _met_no_response(
        200,
        payload=_met_no_payload(now=t0, temp_c=29.0, humidity_pct=40.0, wind_ms=3.0, updated_at=t0 - timedelta(minutes=15)),
        expires=short_expires,
        last_modified=last_mod,
    )
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=first_resp) as mock_get:
        out0 = await fetch_met_norway_weather(db_session, 18.52, 73.86, user_agent=ua, timeout_seconds=5.0, now=t0)
        assert out0 is not None
        assert mock_get.call_count == 1

        # 2 hours later (< 3h): must reuse cached entry without repeating HTTP request
        t_2h = t0 + timedelta(hours=2)
        out_2h = await fetch_met_norway_weather(db_session, 18.52, 73.86, user_agent=ua, timeout_seconds=5.0, now=t_2h)
        assert out_2h is not None
        assert mock_get.call_count == 1

    # After 3h 5m: sends If-Modified-Since and handles 304 Not Modified cleanly, honoring longer 5h Expires
    t_3h = t0 + timedelta(hours=3, minutes=5)
    longer_expires = t_3h + timedelta(hours=5)
    resp_304 = _met_no_response(304, expires=longer_expires)
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=resp_304) as mock_304:
        out_304 = await fetch_met_norway_weather(db_session, 18.52, 73.86, user_agent=ua, timeout_seconds=5.0, now=t_3h)
        assert out_304 is not None
        assert mock_304.call_count == 1
        assert mock_304.call_args.kwargs["headers"]["If-Modified-Since"] == format_datetime(last_mod, usegmt=True)

        # At +4h (past 3h min, but BEFORE longer 5h Expires): still cached, no HTTP request
        t_plus_4h = t_3h + timedelta(hours=4)
        out_4h = await fetch_met_norway_weather(db_session, 18.52, 73.86, user_agent=ua, timeout_seconds=5.0, now=t_plus_4h)
        assert out_4h is not None
        assert mock_304.call_count == 1

    # Verify stored cache entry sits inside EnvironmentalCache under dedicated metno key
    cache_row = db_session.get(EnvironmentalCache, "metno:weather:18.52:73.86")
    assert cache_row is not None
    assert cache_row.source == "met-norway-locationforecast"
    assert json.loads(cache_row.payload_json)["last_modified"] == format_datetime(last_mod, usegmt=True)

    # Verify Nordic region (Oslo) allows 30m minimum and Cache-Control max-age=7200 overrides to 2h
    oslo_resp = _met_no_response(
        200,
        payload=_met_no_payload(now=t0, temp_c=4.0, humidity_pct=82.0, wind_ms=4.0),
        extra_headers={"Cache-Control": "public, max-age=7200"},
    )
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=oslo_resp) as mock_oslo:
        oslo_out = await fetch_met_norway_weather(db_session, 59.91, 10.75, user_agent=ua, timeout_seconds=5.0, now=t0)
        assert oslo_out is not None
        assert oslo_out["current"]["wind_speed_10m"] == 14.4
        # At +90m (< max-age=7200s): still cached even though Nordic 30m passed
        oslo_cached = await fetch_met_norway_weather(
            db_session, 59.91, 10.75, user_agent=ua, timeout_seconds=5.0, now=t0 + timedelta(minutes=90)
        )
        assert oslo_cached is not None
        assert mock_oslo.call_count == 1


@pytest.mark.asyncio
async def test_both_weather_providers_failing_preserves_aq_and_returns_null_weather(db_session: Session):
    service = EnvironmentalService()
    aq_payload = sample_open_meteo_aq(pm25=95.0, us_aqi=172)

    async def _om_aq_only(url: str, _params: dict) -> dict:
        if url == AQ_URL:
            return aq_payload
        raise httpx.TimeoutException("Open-Meteo weather timed out")

    with (
        patch.object(service, "_fetch_open_meteo", side_effect=_om_aq_only),
        patch.object(service, "_fetch_met_norway_weather", new_callable=AsyncMock, return_value=None),
    ):
        res = await service.get_air_quality_summary(db_session, "Pune", 18.52, 73.86, "IN")

    assert res.primary_aqi is not None
    assert res.weather.temperature_c is None
    assert res.weather.relative_humidity_pct is None
    assert res.weather.wind_speed_kmh is None
    assert res.weather.provider == "unavailable"
    assert res.weather.dispersion_note == "Meteorological dispersion data unavailable."


def test_concurrent_cache_insertion_and_existing_update_safety(db_session: Session):
    t0 = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    key = "metno:weather:18.52:73.86"
    SessionFactory = sessionmaker(bind=db_session.get_bind(), autoflush=False, autocommit=False)
    other_session = SessionFactory()
    try:
        # Simulate another concurrent PostgreSQL worker committing the same PK after our initial db.get() returned None.
        orig_commit = db_session.commit
        race_fired = False

        def _commit_with_race() -> None:
            nonlocal race_fired
            if not race_fired:
                race_fired = True
                upsert_environmental_cache(
                    other_session,
                    key,
                    {"updated_at": "old", "next_fetch_after": t0.isoformat()},
                    "met-norway-locationforecast",
                    t0,
                    t0 + timedelta(hours=3),
                )
                raise IntegrityError("INSERT", {}, Exception("duplicate key value violates unique constraint"))
            orig_commit()

        with patch.object(db_session, "commit", side_effect=_commit_with_race):
            upsert_environmental_cache(
                db_session,
                key,
                {"updated_at": "new-winner", "next_fetch_after": (t0 + timedelta(hours=4)).isoformat()},
                "met-norway-locationforecast",
                t0 + timedelta(minutes=1),
                t0 + timedelta(hours=4),
            )

        row = db_session.get(EnvironmentalCache, key)
        assert row is not None
        assert json.loads(row.payload_json)["updated_at"] == "new-winner"

        # Existing row updates cleanly in place without creating duplicates
        upsert_environmental_cache(
            db_session,
            key,
            {"updated_at": "updated-again", "next_fetch_after": (t0 + timedelta(hours=5)).isoformat()},
            "met-norway-locationforecast",
            t0 + timedelta(minutes=2),
            t0 + timedelta(hours=5),
        )
        db_session.expire_all()
        refreshed = db_session.get(EnvironmentalCache, key)
        assert refreshed is not None
        assert json.loads(refreshed.payload_json)["updated_at"] == "updated-again"
    finally:
        other_session.close()


@pytest.mark.asyncio
async def test_forecast_and_overview_avoid_duplicate_weather_or_blocking_cooldown(db_session: Session):
    service = EnvironmentalService()
    aq_payload = sample_open_meteo_aq(pm25=40.0, us_aqi=95)
    weather_payload = sample_open_meteo_weather()
    weather_payload["current"]["temperature_2m"] = 27.5
    fetched_urls: list[str] = []

    async def _track_fetch(url: str, _params: dict) -> dict:
        fetched_urls.append(url)
        return aq_payload if url == AQ_URL else weather_payload

    # Forecast runs first: fetches ONLY AQ_URL, never calls weather or sets weather_retry_after cooldown
    with (
        patch.object(service, "_fetch_open_meteo", side_effect=_track_fetch),
        patch.object(service, "_fetch_met_norway_weather", new_callable=AsyncMock) as mock_met,
    ):
        fc = await service.get_air_quality_forecast(db_session, "Pune", 18.52, 73.86)
        assert len(fc.hourly) > 0
        assert fetched_urls == [AQ_URL]
        assert mock_met.call_count == 0

        # Immediate Overview call reuses cached AQ and is NOT blocked from fetching weather
        ov = await service.get_air_quality_summary(db_session, "Pune", 18.52, 73.86, "IN")
        assert ov.weather.temperature_c == 27.5
        assert ov.weather.provider == "open_meteo"
        assert fetched_urls == [AQ_URL, WEATHER_URL]
        assert mock_met.call_count == 0

    # Concurrent Overview + Forecast must trigger ONLY one weather fetch and Forecast must not clobber weather
    service2 = EnvironmentalService()
    SessionFactory = sessionmaker(bind=db_session.get_bind(), autoflush=False, autocommit=False)
    s_ov = SessionFactory()
    s_fc = SessionFactory()
    try:
        weather_calls = 0

        async def _concurrent_om(url: str, _params: dict) -> dict:
            nonlocal weather_calls
            if url == AQ_URL:
                await asyncio.sleep(0.01)
                return aq_payload
            weather_calls += 1
            return weather_payload

        with patch.object(service2, "_fetch_open_meteo", side_effect=_concurrent_om):
            ov2, fc2 = await asyncio.gather(
                service2.get_air_quality_summary(s_ov, "Mumbai", 19.07, 72.88, "IN"),
                service2.get_air_quality_forecast(s_fc, "Mumbai", 19.07, 72.88),
            )
        assert weather_calls == 1
        assert ov2.weather.temperature_c == 27.5
        assert len(fc2.hourly) > 0
        row = db_session.get(EnvironmentalCache, "env:19.07:72.88")
        assert row is not None
        assert json.loads(row.payload_json)["weather"] is not None
    finally:
        s_ov.close()
        s_fc.close()


@pytest.mark.asyncio
async def test_304_preserves_timestamps_rejects_expired_and_handles_missing_updated_at(db_session: Session):
    t0 = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    ua = "HawaSaathi/1.0 (https://github.com/Tanmay-Dalvi/havasaathi)"
    original_updated = t0 - timedelta(minutes=20)
    last_mod = t0 - timedelta(minutes=25)

    # Missing or invalid updated_at must be rejected cleanly
    assert extract_current_from_cached_met_norway(
        {"updated_at": None, "timeseries": _met_no_payload(now=t0)["properties"]["timeseries"]}, t0
    ) is None
    assert extract_current_from_cached_met_norway(
        {"updated_at": "not-a-timestamp", "timeseries": _met_no_payload(now=t0)["properties"]["timeseries"]}, t0
    ) is None

    # Initial 200 populates cache
    first_resp = _met_no_response(
        200,
        payload=_met_no_payload(now=t0, temp_c=28.0, humidity_pct=45.0, wind_ms=2.0, updated_at=original_updated, hours=24),
        expires=t0 + timedelta(minutes=10),
        last_modified=last_mod,
    )
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=first_resp):
        first = await fetch_met_norway_weather(db_session, 18.52, 73.86, user_agent=ua, timeout_seconds=5.0, now=t0)
        assert first is not None
        assert first["updated_at"] == original_updated.isoformat()

    # 304 after 3h10m preserves original updated_at and forecast entry time (not rewritten to t_304)
    t_304 = t0 + timedelta(hours=3, minutes=10)
    resp_304 = _met_no_response(304, expires=t_304 + timedelta(minutes=5))
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=resp_304):
        out_304 = await fetch_met_norway_weather(db_session, 18.52, 73.86, user_agent=ua, timeout_seconds=5.0, now=t_304)
        assert out_304 is not None
        assert out_304["updated_at"] == original_updated.isoformat()
        assert out_304["observation_timestamp"] == datetime(2026, 11, 28, 15, 0, tzinfo=UTC).isoformat()

    # After 13h (>12h MET_NO_MAX_MODEL_AGE_SECONDS), even a 304 must reject expired forecast data -> None
    t_expired = t0 + timedelta(hours=13)
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=_met_no_response(304)):
        expired_out = await fetch_met_norway_weather(
            db_session, 18.52, 73.86, user_agent=ua, timeout_seconds=5.0, now=t_expired
        )
        assert expired_out is None


@pytest.mark.asyncio
async def test_met_norway_retry_after_on_503_and_429_enforced(db_session: Session):
    t0 = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    ua = "HawaSaathi/1.0 (https://github.com/Tanmay-Dalvi/havasaathi)"

    # 503 with Retry-After: 1800 (30m) blocks repeat attempts for 30m (> default 15m backoff)
    r503 = _met_no_response(503, extra_headers={"Retry-After": "1800"})
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=r503) as mock_503:
        assert await fetch_met_norway_weather(db_session, 26.85, 80.95, user_agent=ua, timeout_seconds=5.0, now=t0) is None
        assert mock_503.call_count == 1
        # At +20m (<30m): still blocked, no upstream request
        assert await fetch_met_norway_weather(
            db_session, 26.85, 80.95, user_agent=ua, timeout_seconds=5.0, now=t0 + timedelta(minutes=20)
        ) is None
        assert mock_503.call_count == 1

    # 429 with HTTP-date Retry-After (+4h > 3h Pune floor) blocks repeat attempts until 4h elapses
    r429 = _met_no_response(429, extra_headers={"Retry-After": format_datetime(t0 + timedelta(hours=4), usegmt=True)})
    with patch("app.environmental.met_norway.httpx.AsyncClient.get", new_callable=AsyncMock, return_value=r429) as mock_429:
        assert await fetch_met_norway_weather(db_session, 23.02, 72.57, user_agent=ua, timeout_seconds=5.0, now=t0) is None
        assert mock_429.call_count == 1
        assert await fetch_met_norway_weather(
            db_session, 23.02, 72.57, user_agent=ua, timeout_seconds=5.0, now=t0 + timedelta(hours=3, minutes=30)
        ) is None
        assert mock_429.call_count == 1
