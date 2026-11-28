import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from google.genai.errors import APIError

from app.core.config import Settings
from app.core.logging import redact_secrets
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
