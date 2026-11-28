from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.calculations.impact import compare_mobility_options
from app.core.config import get_settings
from app.core.security import make_rate_limit_dependency
from app.database.session import get_db
from app.environmental.open_meteo import EnvironmentalService
from app.intelligence.deterministic import generate_indoor_recommendations
from app.intelligence.orchestrator import AIOrchestrator
from app.schemas.air_quality import AirQualityForecastResponse, AirQualitySummaryResponse, HealthResponse
from app.schemas.features import (
    AIStatusResponse,
    AssistantChatRequest,
    AssistantChatResponse,
    CommunityChallengeOut,
    CommunityJoinRequest,
    CommunityListResponse,
    DailyRoutineOut,
    ImpactRecordCreate,
    ImpactRecordOut,
    ImpactSummaryResponse,
    IndoorAdvisorResponse,
    LocationSearchResponse,
    MobilityCompareRequest,
    MobilityCompareResponse,
    RoutineGenerateRequest,
    SavedLocationCreate,
    SavedLocationOut,
    UserPreferencePayload,
)
from app.services import (
    community_service,
    impact_service,
    location_service,
    preferences_service,
    routine_service,
)

router = APIRouter(prefix="/api/v1")

env_service = EnvironmentalService()
ai_orchestrator = AIOrchestrator()

limit_external = make_rate_limit_dependency("external_aq", max_requests=60, window_seconds=60)
limit_ai = make_rate_limit_dependency("ai_endpoints", max_requests=20, window_seconds=60)


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app=settings.app_name,
        version=settings.app_version,
        database_ready=db_ok,
        timestamp=datetime.now(UTC).isoformat(),
    )


@router.get(
    "/air-quality",
    response_model=AirQualitySummaryResponse,
    dependencies=[Depends(limit_external)],
    tags=["Environmental"],
)
async def get_air_quality(
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    location_name: str | None = Query(default=None, min_length=1, max_length=120),
    country_code: str | None = Query(default=None, max_length=10),
    db: Session = Depends(get_db),
) -> AirQualitySummaryResponse:
    prefs = preferences_service.load_preferences(db)
    ctx = preferences_service.resolve_location_context(
        prefs,
        location_name=location_name,
        latitude=latitude,
        longitude=longitude,
        country_code=country_code,
        preserve_country_on_implicit_city=True,
    )
    return await env_service.get_air_quality_summary(
        db, ctx.city, ctx.latitude, ctx.longitude, country_code=ctx.country_code
    )


@router.get(
    "/air-quality/forecast",
    response_model=AirQualityForecastResponse,
    dependencies=[Depends(limit_external)],
    tags=["Environmental"],
)
async def get_air_quality_forecast(
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    location_name: str | None = Query(default=None, min_length=1, max_length=120),
    db: Session = Depends(get_db),
) -> AirQualityForecastResponse:
    prefs = preferences_service.load_preferences(db)
    ctx = preferences_service.resolve_location_context(
        prefs, location_name=location_name, latitude=latitude, longitude=longitude
    )
    return await env_service.get_air_quality_forecast(db, ctx.city, ctx.latitude, ctx.longitude)


@router.get(
    "/locations/search",
    response_model=LocationSearchResponse,
    dependencies=[Depends(limit_external)],
    tags=["Locations"],
)
async def search_locations(
    q: str = Query(..., min_length=2, max_length=100),
    db: Session = Depends(get_db),
) -> LocationSearchResponse:
    return await env_service.search_locations(db, q)


@router.get("/locations/saved", response_model=list[SavedLocationOut], tags=["Locations"])
def list_saved_locations(db: Session = Depends(get_db)) -> list[SavedLocationOut]:
    return location_service.list_saved_locations(db)


@router.post(
    "/locations/saved", response_model=SavedLocationOut, status_code=status.HTTP_201_CREATED, tags=["Locations"]
)
def save_location(payload: SavedLocationCreate, db: Session = Depends(get_db)) -> SavedLocationOut:
    return location_service.save_location(db, payload)


@router.delete("/locations/saved/{location_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Locations"])
def delete_saved_location(location_id: int, db: Session = Depends(get_db)) -> None:
    location_service.delete_saved_location(db, location_id)


@router.get("/preferences", response_model=UserPreferencePayload, tags=["Preferences"])
def get_preferences(db: Session = Depends(get_db)) -> UserPreferencePayload:
    return preferences_service.load_preferences(db)


@router.put("/preferences", response_model=UserPreferencePayload, tags=["Preferences"])
def update_preferences(payload: UserPreferencePayload, db: Session = Depends(get_db)) -> UserPreferencePayload:
    return preferences_service.update_preferences(db, payload)


@router.get("/routines", response_model=list[DailyRoutineOut], tags=["Routines"])
def list_routines(db: Session = Depends(get_db)) -> list[DailyRoutineOut]:
    return routine_service.list_routines(db)


@router.post(
    "/routines/generate",
    response_model=DailyRoutineOut,
    dependencies=[Depends(limit_ai)],
    tags=["Routines"],
)
async def generate_routine(payload: RoutineGenerateRequest, db: Session = Depends(get_db)) -> DailyRoutineOut:
    prefs = preferences_service.load_preferences(db)
    merged = preferences_service.merge_routine_preferences(prefs, payload)
    aq = await env_service.get_air_quality_summary(
        db, merged.preferred_city, merged.latitude, merged.longitude, merged.country_code
    )
    forecast = await env_service.get_air_quality_forecast(
        db, merged.preferred_city, merged.latitude, merged.longitude
    )
    return await ai_orchestrator.generate_routine(merged, aq, forecast)


@router.post(
    "/routines/save", response_model=DailyRoutineOut, status_code=status.HTTP_201_CREATED, tags=["Routines"]
)
def save_routine(payload: DailyRoutineOut, db: Session = Depends(get_db)) -> DailyRoutineOut:
    return routine_service.save_routine(db, payload)


@router.delete("/routines/{routine_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Routines"])
def delete_routine(routine_id: int, db: Session = Depends(get_db)) -> None:
    routine_service.delete_routine(db, routine_id)


@router.get("/indoor/recommendations", response_model=IndoorAdvisorResponse, tags=["Indoor Air"])
async def get_indoor_recommendations(
    budget: str = Query(default="low", pattern="^(zero_cost|low|moderate|flexible)$"),
    room: str | None = Query(default=None, pattern="^(bedroom|living_room|kitchen|study_room|childrens_room)$"),
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    location_name: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> IndoorAdvisorResponse:
    prefs = preferences_service.load_preferences(db)
    ctx = preferences_service.resolve_location_context(
        prefs, location_name=location_name, latitude=latitude, longitude=longitude
    )
    aq = await env_service.get_air_quality_summary(db, ctx.city, ctx.latitude, ctx.longitude, prefs.country_code)
    return generate_indoor_recommendations(ctx.city, aq, budget=budget, room_filter=room)


@router.post("/mobility/compare", response_model=MobilityCompareResponse, tags=["Mobility"])
async def compare_mobility(
    payload: MobilityCompareRequest,
    db: Session = Depends(get_db),
) -> MobilityCompareResponse:
    pm25 = payload.pm2_5
    aqi = payload.aqi
    if pm25 is None and aqi is None:
        prefs = preferences_service.load_preferences(db)
        aq = await env_service.get_air_quality_summary(
            db, prefs.preferred_city, prefs.latitude, prefs.longitude, prefs.country_code
        )
        pm25 = next((p.value for p in aq.pollutants if p.key == "pm2_5"), None)
        aqi = aq.primary_aqi

    return compare_mobility_options(
        distance_km=payload.distance_km,
        trips_per_week=payload.trips_per_week,
        baseline_mode=payload.baseline_mode,
        pm2_5=pm25,
        aqi=aqi,
    )


@router.get("/impact/summary", response_model=ImpactSummaryResponse, tags=["Impact"])
def get_impact_summary(
    period: Literal["daily", "weekly", "monthly"] = Query(default="weekly"),
    db: Session = Depends(get_db),
) -> ImpactSummaryResponse:
    return impact_service.summarize_impact(db, period)


@router.post(
    "/impact/record", response_model=ImpactRecordOut, status_code=status.HTTP_201_CREATED, tags=["Impact"]
)
def record_impact(payload: ImpactRecordCreate, db: Session = Depends(get_db)) -> ImpactRecordOut:
    return impact_service.record_impact(db, payload)


@router.delete("/impact/record/{record_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Impact"])
def delete_impact_record(record_id: int, db: Session = Depends(get_db)) -> None:
    impact_service.delete_impact_record(db, record_id)


@router.get("/community/challenges", response_model=CommunityListResponse, tags=["Community"])
def list_community_challenges(db: Session = Depends(get_db)) -> CommunityListResponse:
    return community_service.list_community_challenges(db)


@router.post("/community/challenges/join", response_model=CommunityChallengeOut, tags=["Community"])
def join_community_challenge(
    payload: CommunityJoinRequest, db: Session = Depends(get_db)
) -> CommunityChallengeOut:
    return community_service.join_community_challenge(db, payload)


@router.post(
    "/assistant/chat",
    response_model=AssistantChatResponse,
    dependencies=[Depends(limit_ai)],
    tags=["Assistant"],
)
async def assistant_chat(payload: AssistantChatRequest, db: Session = Depends(get_db)) -> AssistantChatResponse:
    prefs = preferences_service.load_preferences(db)
    ctx = preferences_service.resolve_location_context(
        prefs,
        location_name=payload.city,
        latitude=payload.latitude,
        longitude=payload.longitude,
        preserve_country_on_implicit_city=True,
    )
    aq = await env_service.get_air_quality_summary(db, ctx.city, ctx.latitude, ctx.longitude, ctx.country_code)
    forecast = await env_service.get_air_quality_forecast(db, ctx.city, ctx.latitude, ctx.longitude)
    return await ai_orchestrator.answer_assistant(payload.message, aq, forecast, prefs)


@router.get("/ai/status", response_model=AIStatusResponse, tags=["AI"])
def get_ai_status() -> AIStatusResponse:
    return ai_orchestrator.get_status()
