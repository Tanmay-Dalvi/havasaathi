import logging

from pydantic import BaseModel, Field, ValidationError

from app.core.config import Settings, get_settings
from app.intelligence.deterministic import generate_deterministic_assistant_reply, generate_deterministic_routine
from app.intelligence.prompts import (
    ASSISTANT_SYSTEM_PROMPT,
    ROUTINE_SYSTEM_PROMPT,
    build_minimal_assistant_prompt,
    build_minimal_routine_prompt,
)
from app.intelligence.safety import MEDICAL_DISCLAIMER, apply_routine_safety_overrides, sanitize_assistant_reply
from app.intelligence.sources import get_source_citations
from app.providers.base import BaseAIProvider, ProviderError
from app.providers.cloudflare import CloudflareProvider
from app.providers.gemini import GeminiProvider
from app.schemas.air_quality import AirQualityForecastResponse, AirQualitySummaryResponse, IntelligenceMode
from app.schemas.features import (
    AIStatusResponse,
    AssistantChatResponse,
    DailyRoutineOut,
    ProviderHealthOut,
    RoutineActivitySchema,
    UserPreferencePayload,
)

logger = logging.getLogger("hawasaathi.intelligence.orchestrator")


class _AIRoutinePayload(BaseModel):
    title: str = Field(..., min_length=2, max_length=140)
    summary: str = Field(..., min_length=4, max_length=600)
    activities: list[RoutineActivitySchema] = Field(..., min_length=2, max_length=8)


class _AIAssistantPayload(BaseModel):
    reply: str = Field(..., min_length=4, max_length=2500)
    action_items: list[str] = Field(default_factory=list, max_length=6)


class AIOrchestrator:
    """Centralized provider orchestrator: Gemini -> Cloudflare -> Deterministic."""

    def __init__(
        self,
        settings: Settings | None = None,
        gemini: BaseAIProvider | None = None,
        cloudflare: BaseAIProvider | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.gemini: BaseAIProvider = gemini or GeminiProvider(self.settings)
        self.cloudflare: BaseAIProvider = cloudflare or CloudflareProvider(self.settings)

    def _ordered_providers(self) -> list[BaseAIProvider]:
        return [self.gemini, self.cloudflare]

    async def _try_providers(self, system_prompt: str, user_prompt: str) -> tuple[dict | None, IntelligenceMode]:
        for provider in self._ordered_providers():
            if not provider.is_configured():
                continue
            if not provider.breaker.allow_request():
                continue
            try:
                data = await provider.generate_json(system_prompt, user_prompt)
                return data, provider.name
            except ProviderError:
                continue
        return None, "deterministic"

    async def generate_routine(
        self,
        prefs: UserPreferencePayload,
        aq: AirQualitySummaryResponse,
        forecast: AirQualityForecastResponse | None,
    ) -> DailyRoutineOut:
        pm25 = next((p.value for p in aq.pollutants if p.key == "pm2_5"), None)
        user_prompt = build_minimal_routine_prompt(prefs, aq, forecast)
        raw, mode = await self._try_providers(ROUTINE_SYSTEM_PROMPT, user_prompt)

        if raw is not None and mode != "deterministic":
            try:
                parsed = _AIRoutinePayload(**raw)
                routine = DailyRoutineOut(
                    title=parsed.title,
                    city=prefs.preferred_city,
                    aqi_context=float(aq.primary_aqi) if aq.primary_aqi is not None else None,
                    aqi_scale=aq.primary_aqi_scale,
                    intelligence_mode=mode,
                    safety_override_applied=False,
                    summary=parsed.summary,
                    activities=parsed.activities,
                )
                return apply_routine_safety_overrides(routine, pm25, aq.primary_aqi, prefs.vulnerability_note)
            except ValidationError as exc:
                logger.warning("AI routine schema validation failed (%s): %s", mode, exc)

        return generate_deterministic_routine(prefs, aq, forecast)

    async def answer_assistant(
        self,
        message: str,
        aq: AirQualitySummaryResponse,
        forecast: AirQualityForecastResponse | None,
        prefs: UserPreferencePayload,
    ) -> AssistantChatResponse:
        pm25 = next((p.value for p in aq.pollutants if p.key == "pm2_5"), None)
        user_prompt = build_minimal_assistant_prompt(message, aq, forecast, prefs)
        raw, mode = await self._try_providers(ASSISTANT_SYSTEM_PROMPT, user_prompt)

        if raw is not None and mode != "deterministic":
            try:
                parsed = _AIAssistantPayload(**raw)
                safe_reply, safe_actions, override = sanitize_assistant_reply(
                    parsed.reply,
                    parsed.action_items,
                    pm25,
                    aq.primary_aqi,
                )
                return AssistantChatResponse(
                    reply=safe_reply,
                    action_items=safe_actions,
                    intelligence_mode=mode,
                    safety_override_applied=override,
                    data_freshness=f"{aq.provenance.source_name} | {aq.provenance.freshness_label} (obs: {aq.provenance.observation_timestamp or 'N/A'})",
                    sources=get_source_citations(),
                    disclaimer=MEDICAL_DISCLAIMER,
                )
            except ValidationError as exc:
                logger.warning("AI assistant schema validation failed (%s): %s", mode, exc)

        return generate_deterministic_assistant_reply(message, aq, forecast, prefs)

    def get_status(self) -> AIStatusResponse:
        gem_snap = ProviderHealthOut(**self.gemini.status_snapshot())
        cf_snap = ProviderHealthOut(**self.cloudflare.status_snapshot())
        det_snap = ProviderHealthOut(
            name="deterministic",
            configured=True,
            circuit_state="closed",
            status="always_available",
            model="hawasaathi-rule-engine-v1",
            last_error=None,
        )

        if gem_snap.status in ("ready", "degraded"):
            active: IntelligenceMode = "gemini"
        elif cf_snap.status in ("ready", "degraded"):
            active = "cloudflare"
        else:
            active = "deterministic"

        return AIStatusResponse(
            active_primary_mode=active,
            providers=[gem_snap, cf_snap, det_snap],
            privacy_note=(
                "Only minimal city and schedule categories are shared when an external AI provider is active; "
                "sensitive notes and precise GPS coordinates are never transmitted externally."
            ),
        )
