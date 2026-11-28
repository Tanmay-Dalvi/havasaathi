import asyncio
import io
import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from google.genai.errors import APIError

from app.core.config import Settings
from app.core.logging import StructuredJsonFormatter, redact_secrets
from app.intelligence.orchestrator import AIOrchestrator
from app.providers.base import ProviderError
from app.providers.cloudflare import CloudflareProvider
from app.providers.gemini import GeminiProvider
from app.schemas.features import UserPreferencePayload
from tests.test_calculations_and_safety import _mock_aq


def _valid_routine_json() -> dict:
    return {
        "title": "AI Clean-Air Routine",
        "summary": "Balanced winter smog routine.",
        "activities": [
            {
                "time_slot": "07:00",
                "period": "morning",
                "title": "Morning Mobility",
                "recommendation": "Stay indoors for stretching.",
                "rationale": "PM2.5 is high.",
                "indoor_alternative": "Indoor mat flow.",
                "safety_priority": "high_alert",
            },
            {
                "time_slot": "13:00",
                "period": "afternoon",
                "title": "Midday Check",
                "recommendation": "Check local haze before opening windows.",
                "rationale": "Moderate afternoon mixing.",
                "indoor_alternative": "Damp mop floors.",
                "safety_priority": "caution",
            },
        ],
    }


@pytest.mark.asyncio
async def test_gemini_success_and_failure_simulations():
    settings = Settings(gemini_api_key="AIzaDummyKeyForUnitTest1234567890", gemini_model="gemini-3.5-flash")
    mock_client = MagicMock()
    mock_resp = MagicMock()
    mock_resp.text = json.dumps({"reply": "Stay indoors today.", "action_items": ["Use exhaust fan"]})
    mock_client.models.generate_content.return_value = mock_resp

    gem = GeminiProvider(settings=settings, client=mock_client)
    out = await gem.generate_json("sys", "user")
    assert out["reply"] == "Stay indoors today."
    assert gem.breaker.state == "closed"

    # Malformed output
    mock_resp.text = "not json at all"
    with pytest.raises(ProviderError) as exc_mal:
        await gem.generate_json("sys", "user")
    assert exc_mal.value.retryable is False

    # 429 & 500 retryable failures
    gem.breaker.reset()
    mock_client.models.generate_content.side_effect = APIError(429, {"error": {"message": "rate limit"}}, None)
    with pytest.raises(ProviderError) as exc_429:
        await gem.generate_json("sys", "user")
    assert exc_429.value.retryable is True

    mock_client.models.generate_content.side_effect = APIError(500, {"error": {"message": "server err"}}, None)
    with pytest.raises(ProviderError) as exc_500:
        await gem.generate_json("sys", "user")
    assert exc_500.value.retryable is True

    # Timeout simulation
    gem.breaker.reset()

    def _timeout_close_coro(coro, *_args, **_kwargs):
        coro.close()
        raise TimeoutError()

    with patch("app.providers.gemini.asyncio.wait_for", side_effect=_timeout_close_coro):
        with pytest.raises(ProviderError) as exc_to:
            await gem.generate_json("sys", "user")
        assert exc_to.value.retryable is True

    # Invalid credentials (401) -> opens circuit immediately, no infinite retries
    gem.breaker.reset()
    mock_client.models.generate_content.side_effect = APIError(401, {"error": {"message": "bad key"}}, None)
    with pytest.raises(ProviderError):
        await gem.generate_json("sys", "user")
    assert gem.breaker.state == "open"


@pytest.mark.asyncio
async def test_cloudflare_success_timeout_429_and_unavailable():
    settings = Settings(
        cloudflare_account_id="acct123",
        cloudflare_api_token="cf-token-secret-123456",
        cloudflare_model="@cf/meta/llama-3.1-8b-instruct-fast",
    )
    cf = CloudflareProvider(settings=settings)

    # Success
    ok_resp = httpx.Response(
        200,
        json={"choices": [{"message": {"content": json.dumps(_valid_routine_json())}}]},
        request=httpx.Request("POST", cf._endpoint()),
    )
    with patch("app.providers.cloudflare.httpx.AsyncClient.post", new_callable=AsyncMock, return_value=ok_resp):
        res = await cf.generate_json("sys", "user")
        assert res["title"] == "AI Clean-Air Routine"

    # 429
    r429 = httpx.Response(429, json={"errors": []}, request=httpx.Request("POST", cf._endpoint()))
    with patch("app.providers.cloudflare.httpx.AsyncClient.post", new_callable=AsyncMock, return_value=r429):
        with pytest.raises(ProviderError) as exc:
            await cf.generate_json("sys", "user")
        assert exc.value.status_code == 429

    # 503 unavailable
    cf.breaker.reset()
    r503 = httpx.Response(503, json={}, request=httpx.Request("POST", cf._endpoint()))
    with patch("app.providers.cloudflare.httpx.AsyncClient.post", new_callable=AsyncMock, return_value=r503):
        with pytest.raises(ProviderError) as exc503:
            await cf.generate_json("sys", "user")
        assert exc503.value.status_code == 503

    # Timeout
    cf.breaker.reset()
    with patch("app.providers.cloudflare.httpx.AsyncClient.post", side_effect=httpx.TimeoutException("timeout")):
        with pytest.raises(ProviderError) as exc_to:
            await cf.generate_json("sys", "user")
        assert exc_to.value.retryable is True


@pytest.mark.asyncio
async def test_orchestrator_fallback_chain_and_unconfigured():
    aq = _mock_aq()
    prefs = UserPreferencePayload()

    # 1. Missing credentials -> deterministic immediately
    orch_none = AIOrchestrator(
        settings=Settings(gemini_api_key="", cloudflare_account_id="", cloudflare_api_token="")
    )
    status = orch_none.get_status()
    assert status.active_primary_mode == "deterministic"
    routine = await orch_none.generate_routine(prefs, aq, None)
    assert routine.intelligence_mode == "deterministic"

    # 2. Gemini fails -> Cloudflare succeeds
    gem = MagicMock()
    gem.name = "gemini"
    gem.is_configured.return_value = True
    gem.breaker.allow_request.return_value = True
    gem.generate_json = AsyncMock(side_effect=ProviderError("429", retryable=True, status_code=429))

    cf = MagicMock()
    cf.name = "cloudflare"
    cf.is_configured.return_value = True
    cf.breaker.allow_request.return_value = True
    cf.generate_json = AsyncMock(return_value=_valid_routine_json())

    orch_cf = AIOrchestrator(gemini=gem, cloudflare=cf)
    res_cf = await orch_cf.generate_routine(prefs, aq, None)
    assert res_cf.intelligence_mode == "cloudflare"

    # 3. Both fail -> Deterministic fallback
    cf.generate_json = AsyncMock(side_effect=ProviderError("503", retryable=True, status_code=503))
    res_det = await orch_cf.answer_assistant("Should I walk?", aq, None, prefs)
    assert res_det.intelligence_mode == "deterministic"


def test_secret_redaction_in_logs():
    raw = "Failed with AIzaSyDummySecretValue1234567890 and Bearer sk_test_abcdef1234567890"
    cleaned = redact_secrets(raw)
    assert "AIzaSyDummySecretValue1234567890" not in cleaned
    assert "sk_test_abcdef1234567890" not in cleaned
    assert "***REDACTED***" in cleaned


def test_credential_sanitization_placeholder_rejection_and_partial_cf():
    quoted = Settings(
        _env_file=None,  # type: ignore[call-arg]
        gemini_api_key='  "AIzaQuotedDummyKey1234567890"  ',
        cloudflare_account_id="'acct-id-123'",
        cloudflare_api_token="cf-token-abc123",
    )
    assert quoted.gemini_api_key == "AIzaQuotedDummyKey1234567890"
    assert quoted.gemini_configured is True
    assert quoted.cloudflare_configured is True

    placeholder = Settings(
        _env_file=None,  # type: ignore[call-arg]
        gemini_api_key="your_gemini_api_key_here",
        cloudflare_account_id="acct-id-123",
        cloudflare_api_token="",
    )
    assert placeholder.gemini_configured is False
    assert placeholder.cloudflare_configured is False
    orch = AIOrchestrator(settings=placeholder)
    snap = orch.get_status()
    assert snap.active_primary_mode == "deterministic"
    gem_out = next(p for p in snap.providers if p.name == "gemini")
    cf_out = next(p for p in snap.providers if p.name == "cloudflare")
    assert gem_out.status == "unconfigured"
    assert "Placeholder" in (gem_out.last_error or "")
    assert cf_out.status == "unconfigured"
    assert "CLOUDFLARE_API_TOKEN" in (cf_out.last_error or "")


@pytest.mark.asyncio
async def test_gemini_400_and_cloudflare_400_open_circuit_immediately():
    gem_settings = Settings(_env_file=None, gemini_api_key="AIzaDummyKeyForUnitTest1234567890")  # type: ignore[call-arg]
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = APIError(400, {"error": {"message": "API_KEY_INVALID"}}, None)
    gem = GeminiProvider(settings=gem_settings, client=mock_client)
    with pytest.raises(ProviderError) as exc_gem:
        await gem.generate_json("sys", "user")
    assert exc_gem.value.retryable is False
    assert gem.breaker.state == "open"

    cf_settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        cloudflare_account_id="acct123",
        cloudflare_api_token="cf-token-secret-123456",
    )
    cf = CloudflareProvider(settings=cf_settings)
    r400 = httpx.Response(400, json={"errors": []}, request=httpx.Request("POST", cf._endpoint()))
    with patch("app.providers.cloudflare.httpx.AsyncClient.post", new_callable=AsyncMock, return_value=r400):
        with pytest.raises(ProviderError) as exc_cf:
            await cf.generate_json("sys", "user")
        assert exc_cf.value.retryable is False
        assert cf.breaker.state == "open"


@pytest.mark.asyncio
async def test_gemini_504_bounded_retry_failover_and_thinking_config_selection():
    # Flash passes thinking_budget=0; flash-lite omits thinking_config to avoid 400 INVALID_ARGUMENT.
    flash_client = MagicMock()
    flash_resp = MagicMock()
    flash_resp.text = json.dumps({"reply": "Indoors today.", "action_items": ["Run HEPA"]})
    flash_client.models.generate_content.return_value = flash_resp
    gem_flash = GeminiProvider(
        settings=Settings(_env_file=None, gemini_api_key="AIzaDummyKeyForUnitTest1234567890", gemini_model="gemini-3.5-flash"),  # type: ignore[call-arg]
        client=flash_client,
    )
    await gem_flash.generate_json("sys", "user")
    cfg_flash = flash_client.models.generate_content.call_args.kwargs["config"]
    assert cfg_flash.thinking_config is not None
    assert cfg_flash.thinking_config.thinking_budget == 0

    lite_client = MagicMock()
    lite_client.models.generate_content.return_value = flash_resp
    gem_lite = GeminiProvider(
        settings=Settings(_env_file=None, gemini_api_key="AIzaDummyKeyForUnitTest1234567890", gemini_model="gemini-3.5-flash-lite"),  # type: ignore[call-arg]
        client=lite_client,
    )
    await gem_lite.generate_json("sys", "user")
    cfg_lite = lite_client.models.generate_content.call_args.kwargs["config"]
    assert cfg_lite.thinking_config is None

    # 504 DEADLINE_EXCEEDED retries twice cleanly then fails over to Cloudflare
    client_504 = MagicMock()
    client_504.models.generate_content.side_effect = APIError(
        504, {"error": {"message": "Deadline expired before operation could complete.", "status": "DEADLINE_EXCEEDED"}}, None
    )
    gem_504 = GeminiProvider(
        settings=Settings(_env_file=None, gemini_api_key="AIzaDummyKeyForUnitTest1234567890"),  # type: ignore[call-arg]
        client=client_504,
    )
    cf = MagicMock()
    cf.name = "cloudflare"
    cf.is_configured.return_value = True
    cf.breaker.allow_request.return_value = True
    cf.generate_json = AsyncMock(return_value={"reply": "Cloudflare handled fallback.", "action_items": ["Stay indoors"]})

    orch = AIOrchestrator(gemini=gem_504, cloudflare=cf)
    out = await orch.answer_assistant("Should I walk?", _mock_aq(), None, UserPreferencePayload())
    assert client_504.models.generate_content.call_count == 2
    assert out.intelligence_mode == "cloudflare"
    assert "Cloudflare handled fallback." in out.reply

    # 404 model not found does not retry
    client_404 = MagicMock()
    client_404.models.generate_content.side_effect = APIError(404, {"error": {"message": "NOT_FOUND"}}, None)
    gem_404 = GeminiProvider(
        settings=Settings(_env_file=None, gemini_api_key="AIzaDummyKeyForUnitTest1234567890"),  # type: ignore[call-arg]
        client=client_404,
    )
    with pytest.raises(ProviderError) as exc404:
        await gem_404.generate_json("sys", "user")
    assert exc404.value.retryable is False
    assert client_404.models.generate_content.call_count == 1


@pytest.mark.asyncio
async def test_circuit_breaker_cooldown_blocking_half_open_and_orchestrator_recovery():
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        gemini_api_key="AIzaDummyKeyForUnitTest1234567890",
        gemini_model="gemini-3.5-flash",
        cloudflare_account_id="acct123",
        cloudflare_api_token="cf-token-secret-123456",
        cloudflare_model="@cf/meta/llama-3.1-8b-instruct-fast",
    )
    aq = _mock_aq(pm25=180.0, aqi=250, severity="severe")
    prefs = UserPreferencePayload()

    gem_client = MagicMock()
    gem_client.models.generate_content.side_effect = APIError(
        503, {"error": {"message": "service unavailable"}}, None
    )
    gem = GeminiProvider(settings=settings, client=gem_client)
    gem.breaker.failure_threshold = 3
    gem.breaker.recovery_timeout_seconds = 0.5

    cf = CloudflareProvider(settings=settings)
    cf_ok_resp = httpx.Response(
        200,
        json={"choices": [{"message": {"content": json.dumps({"reply": "Cloudflare fallback ok.", "action_items": ["Stay indoors"]})}}]},
        request=httpx.Request("POST", cf._endpoint()),
    )
    orch = AIOrchestrator(settings=settings, gemini=gem, cloudflare=cf)
    assert orch.get_status().active_primary_mode == "gemini"

    with patch("app.providers.cloudflare.httpx.AsyncClient.post", new_callable=AsyncMock, return_value=cf_ok_resp):
        # 3 consecutive transient failures open the circuit
        for _ in range(3):
            out = await orch.answer_assistant("Can I walk?", aq, None, prefs)
            assert out.intelligence_mode == "cloudflare"

        assert gem.breaker.state == "open"
        assert gem.breaker.failure_count == 3
        assert orch.get_status().active_primary_mode == "cloudflare"
        calls_when_opened = gem_client.models.generate_content.call_count
        assert calls_when_opened == 6

        # Before cooldown expires, requests are blocked immediately
        assert gem.breaker.allow_request() is False
        blocked = await orch.answer_assistant("Blocked during cooldown", aq, None, prefs)
        assert blocked.intelligence_mode == "cloudflare"
        assert gem.breaker.state == "open"
        assert gem_client.models.generate_content.call_count == calls_when_opened

        # After cooldown expires, breaker transitions open -> half_open; failed probe reopens it
        await asyncio.sleep(0.55)
        assert gem.breaker.allow_request() is True
        assert gem.breaker.state == "half_open"

        probe_failed = await orch.answer_assistant("Half-open probe failure", aq, None, prefs)
        assert probe_failed.intelligence_mode == "cloudflare"
        assert gem_client.models.generate_content.call_count == calls_when_opened + 2
        assert gem.breaker.state == "open"
        assert orch.get_status().active_primary_mode == "cloudflare"

        # Blocked again until second cooldown expires
        assert gem.breaker.allow_request() is False
        blocked_again = await orch.answer_assistant("Blocked after failed probe", aq, None, prefs)
        assert blocked_again.intelligence_mode == "cloudflare"
        assert gem_client.models.generate_content.call_count == calls_when_opened + 2

        # After second cooldown expires, successful half_open probe closes circuit & restores Gemini
        gem_client.models.generate_content.side_effect = None
        ok_resp = MagicMock()
        ok_resp.text = json.dumps({"reply": "Gemini recovered cleanly.", "action_items": ["Stay indoors"]})
        gem_client.models.generate_content.return_value = ok_resp

        await asyncio.sleep(0.55)
        assert gem.breaker.allow_request() is True
        assert gem.breaker.state == "half_open"

        recovered = await orch.answer_assistant("Half-open probe recovery", aq, None, prefs)
        assert recovered.intelligence_mode == "gemini"
        assert gem.breaker.state == "closed"
        assert gem.breaker.failure_count == 0
        assert orch.get_status().active_primary_mode == "gemini"
        gem_health = next(p for p in orch.get_status().providers if p.name == "gemini")
        assert gem_health.status == "ready"
        assert gem_health.last_error is None


@pytest.mark.asyncio
async def test_structured_json_logs_redact_secrets_and_omit_sensitive_user_data():
    sentinel_gemini_key = "AIzaSentinelVerifyKey1234567890abcd"
    sentinel_cf_account = "cf-acct-sentinel-99887766"
    sentinel_cf_token = "cf_token_sentinel_secret_value_xyz"
    sentinel_note = "Severe pediatric asthma medication sensitivity private note"
    sentinel_lat = 28.613945
    sentinel_lon = 77.209012

    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        gemini_api_key=sentinel_gemini_key,
        gemini_model="gemini-3.5-flash",
        cloudflare_account_id=sentinel_cf_account,
        cloudflare_api_token=sentinel_cf_token,
        cloudflare_model="@cf/meta/llama-3.3-70b-instruct-fp8-fast",
    )
    aq = _mock_aq(pm25=180.0, aqi=250, severity="severe")
    prefs = UserPreferencePayload(
        preferred_city="Delhi",
        latitude=sentinel_lat,
        longitude=sentinel_lon,
        vulnerability_note=sentinel_note,
    )

    log_stream = io.StringIO()
    handler = logging.StreamHandler(log_stream)
    handler.setFormatter(StructuredJsonFormatter())
    root_logger = logging.getLogger("hawasaathi")
    orig_level = root_logger.level
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(handler)

    try:
        # 1. Gemini 401 -> Cloudflare 401 -> deterministic fallback
        gem_client = MagicMock()
        gem_client.models.generate_content.side_effect = APIError(
            401, {"error": {"message": f"Invalid key {sentinel_gemini_key}"}}, None
        )
        gem_1 = GeminiProvider(settings=settings, client=gem_client)
        cf_1 = CloudflareProvider(settings=settings)
        cf_401 = httpx.Response(
            401,
            json={"errors": [{"message": f"Unauthorized Bearer {sentinel_cf_token} for {sentinel_cf_account}"}]},
            request=httpx.Request("POST", cf_1._endpoint()),
        )
        with patch("app.providers.cloudflare.httpx.AsyncClient.post", new_callable=AsyncMock, return_value=cf_401):
            orch_1 = AIOrchestrator(settings=settings, gemini=gem_1, cloudflare=cf_1)
            res_1 = await orch_1.answer_assistant("Should I go outside?", aq, None, prefs)
            assert res_1.intelligence_mode == "deterministic"

        # 2. Cloudflare timeout -> fast-fallback info log -> HTTP ConnectError -> deterministic fallback
        cf_2 = CloudflareProvider(settings=settings)
        with patch(
            "app.providers.cloudflare.httpx.AsyncClient.post",
            new_callable=AsyncMock,
            side_effect=[
                httpx.TimeoutException(f"timeout hitting {cf_2._endpoint()}"),
                httpx.ConnectError(f"failed {cf_2._endpoint()} with Bearer {sentinel_cf_token}"),
                httpx.ConnectError(f"failed {cf_2._endpoint()} with Bearer {sentinel_cf_token}"),
            ],
        ):
            orch_2 = AIOrchestrator(
                settings=Settings(
                    _env_file=None,  # type: ignore[call-arg]
                    gemini_api_key="",
                    cloudflare_account_id=sentinel_cf_account,
                    cloudflare_api_token=sentinel_cf_token,
                    cloudflare_model="@cf/meta/llama-3.3-70b-instruct-fp8-fast",
                ),
                cloudflare=cf_2,
            )
            res_2 = await orch_2.answer_assistant("Check air quality", aq, None, prefs)
            assert res_2.intelligence_mode == "deterministic"

        # 3. Gemini returns schema-invalid payload during routine generation -> logs schema warning, omits PII from prompt
        gem_schema_client = MagicMock()
        bad_resp = MagicMock()
        bad_resp.text = json.dumps({"unexpected_field": "bad"})
        gem_schema_client.models.generate_content.return_value = bad_resp
        gem_3 = GeminiProvider(settings=settings, client=gem_schema_client)
        orch_3 = AIOrchestrator(settings=settings, gemini=gem_3)
        res_3 = await orch_3.generate_routine(prefs, aq, None)
        assert res_3.intelligence_mode == "deterministic"

        sent_prompt = gem_schema_client.models.generate_content.call_args.kwargs["contents"]
        assert sentinel_note not in sent_prompt
        assert str(sentinel_lat) not in sent_prompt
        assert str(sentinel_lon) not in sent_prompt

        # 4. Direct log emission with sentinel secret tokens is redacted by StructuredJsonFormatter
        logging.getLogger("hawasaathi.test").warning(
            "Simulated leak api_key=%s Bearer %s", sentinel_gemini_key, sentinel_cf_token
        )
    finally:
        root_logger.removeHandler(handler)
        root_logger.setLevel(orig_level)

    raw_logs = log_stream.getvalue()
    lines = [line for line in raw_logs.splitlines() if line.strip()]
    assert len(lines) >= 5

    for forbidden in (
        sentinel_gemini_key,
        sentinel_cf_account,
        sentinel_cf_token,
        sentinel_note,
        str(sentinel_lat),
        str(sentinel_lon),
    ):
        assert forbidden not in raw_logs

    messages = [json.loads(line)["message"] for line in lines]
    assert any("Gemini API error (401)" in m for m in messages)
    assert any("Cloudflare authentication failed (401)" in m for m in messages)
    assert any("Cloudflare HTTP error: ConnectError" in m for m in messages)
    assert any("AI routine schema validation failed (gemini)" in m for m in messages)
    assert any("***REDACTED***" in m for m in messages)
