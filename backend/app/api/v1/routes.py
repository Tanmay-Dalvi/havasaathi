from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from app.calculations.impact import calculate_avoided_emissions_g, compare_mobility_options
from app.core.config import get_settings
from app.core.security import make_rate_limit_dependency
from app.database.session import get_db
from app.environmental.open_meteo import EnvironmentalService
from app.intelligence.deterministic import generate_indoor_recommendations
from app.intelligence.orchestrator import AIOrchestrator
from app.models.entities import (
    CommunityChallenge,
    CommunityParticipation,
    DailyRoutine,
    ImpactRecord,
    RoutineActivity,
    SavedLocation,
    UserPreference,
)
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
    ImpactTrendPoint,
    IndoorAdvisorResponse,
    LocationSearchResponse,
    MobilityCompareRequest,
    MobilityCompareResponse,
    RoutineActivitySchema,
    RoutineGenerateRequest,
    SavedLocationCreate,
    SavedLocationOut,
    UserPreferencePayload,
)

router = APIRouter(prefix="/api/v1")

env_service = EnvironmentalService()
ai_orchestrator = AIOrchestrator()

limit_external = make_rate_limit_dependency("external_aq", max_requests=60, window_seconds=60)
limit_ai = make_rate_limit_dependency("ai_endpoints", max_requests=20, window_seconds=60)


def _load_preferences(db: Session) -> UserPreferencePayload:
    import json

    pref = db.execute(select(UserPreference)).scalars().first()
    if not pref:
        return UserPreferencePayload()
    try:
        equip = json.loads(pref.household_equipment_json or "[]")
    except json.JSONDecodeError:
        equip = []
    return UserPreferencePayload(
        preferred_city=pref.preferred_city,
        latitude=pref.latitude,
        longitude=pref.longitude,
        country_code=pref.country_code,
        occupation_lifestyle=pref.occupation_lifestyle,
        work_schedule=pref.work_schedule,
        school_schedule=pref.school_schedule,
        commute_mode=pref.commute_mode,
        daily_distance_km=pref.daily_distance_km,
        exercise_habit=pref.exercise_habit,
        home_ventilation=pref.home_ventilation,
        household_equipment=equip if isinstance(equip, list) else [],
        budget_preference=pref.budget_preference,  # type: ignore[arg-type]
        vulnerability_note=pref.vulnerability_note,
    )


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
    prefs = _load_preferences(db)
    lat = latitude if latitude is not None else prefs.latitude
    lon = longitude if longitude is not None else prefs.longitude
    city = location_name or prefs.preferred_city
    cc = country_code or (prefs.country_code if location_name is None else None)
    return await env_service.get_air_quality_summary(db, city, lat, lon, country_code=cc)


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
    prefs = _load_preferences(db)
    lat = latitude if latitude is not None else prefs.latitude
    lon = longitude if longitude is not None else prefs.longitude
    city = location_name or prefs.preferred_city
    return await env_service.get_air_quality_forecast(db, city, lat, lon)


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
    rows = (
        db.execute(select(SavedLocation).order_by(desc(SavedLocation.is_preferred), SavedLocation.name))
        .scalars()
        .all()
    )
    return [
        SavedLocationOut(
            id=r.id,
            name=r.name,
            admin1=r.admin1,
            country=r.country,
            country_code=r.country_code,
            latitude=r.latitude,
            longitude=r.longitude,
            timezone=r.timezone_name,
            is_preferred=r.is_preferred,
        )
        for r in rows
    ]


@router.post(
    "/locations/saved", response_model=SavedLocationOut, status_code=status.HTTP_201_CREATED, tags=["Locations"]
)
def save_location(payload: SavedLocationCreate, db: Session = Depends(get_db)) -> SavedLocationOut:
    if payload.is_preferred:
        for existing in db.execute(select(SavedLocation)).scalars().all():
            existing.is_preferred = False
        pref = db.execute(select(UserPreference)).scalars().first()
        if pref:
            pref.preferred_city = payload.name
            pref.latitude = payload.latitude
            pref.longitude = payload.longitude
            pref.country_code = payload.country_code or "IN"

    existing_match = (
        db.execute(
            select(SavedLocation).where(
                SavedLocation.name == payload.name,
                SavedLocation.country == payload.country,
            )
        )
        .scalars()
        .first()
    )

    if existing_match:
        existing_match.latitude = payload.latitude
        existing_match.longitude = payload.longitude
        existing_match.country_code = payload.country_code
        existing_match.is_preferred = payload.is_preferred
        row = existing_match
    else:
        row = SavedLocation(
            name=payload.name,
            admin1=payload.admin1,
            country=payload.country,
            country_code=payload.country_code,
            latitude=payload.latitude,
            longitude=payload.longitude,
            timezone_name=payload.timezone,
            is_preferred=payload.is_preferred,
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    return SavedLocationOut(
        id=row.id,
        name=row.name,
        admin1=row.admin1,
        country=row.country,
        country_code=row.country_code,
        latitude=row.latitude,
        longitude=row.longitude,
        timezone=row.timezone_name,
        is_preferred=row.is_preferred,
    )


@router.delete("/locations/saved/{location_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Locations"])
def delete_saved_location(location_id: int, db: Session = Depends(get_db)) -> None:
    row = db.get(SavedLocation, location_id)
    if not row:
        raise HTTPException(status_code=404, detail="Saved location not found.")
    db.delete(row)
    db.commit()


@router.get("/preferences", response_model=UserPreferencePayload, tags=["Preferences"])
def get_preferences(db: Session = Depends(get_db)) -> UserPreferencePayload:
    return _load_preferences(db)


@router.put("/preferences", response_model=UserPreferencePayload, tags=["Preferences"])
def update_preferences(payload: UserPreferencePayload, db: Session = Depends(get_db)) -> UserPreferencePayload:
    import json

    pref = db.execute(select(UserPreference)).scalars().first()
    if not pref:
        pref = UserPreference()
        db.add(pref)
    pref.preferred_city = payload.preferred_city
    pref.latitude = payload.latitude
    pref.longitude = payload.longitude
    pref.country_code = payload.country_code
    pref.occupation_lifestyle = payload.occupation_lifestyle
    pref.work_schedule = payload.work_schedule
    pref.school_schedule = payload.school_schedule
    pref.commute_mode = payload.commute_mode
    pref.daily_distance_km = payload.daily_distance_km
    pref.exercise_habit = payload.exercise_habit
    pref.home_ventilation = payload.home_ventilation
    pref.household_equipment_json = json.dumps(payload.household_equipment)
    pref.budget_preference = payload.budget_preference
    pref.vulnerability_note = payload.vulnerability_note
    db.commit()
    return _load_preferences(db)


def _serialize_routine(r: DailyRoutine) -> DailyRoutineOut:
    return DailyRoutineOut(
        id=r.id,
        title=r.title,
        city=r.city,
        aqi_context=r.aqi_context,
        aqi_scale=r.aqi_scale,
        intelligence_mode=r.intelligence_mode,  # type: ignore[arg-type]
        safety_override_applied=any(a.safety_priority == "high_alert" for a in r.activities),
        summary=r.summary,
        activities=[
            RoutineActivitySchema(
                id=a.id,
                time_slot=a.time_slot,
                period=a.period,  # type: ignore[arg-type]
                title=a.title,
                recommendation=a.recommendation,
                rationale=a.rationale,
                indoor_alternative=a.indoor_alternative,
                safety_priority=a.safety_priority,  # type: ignore[arg-type]
                completed=a.completed,
            )
            for a in r.activities
        ],
        created_at=r.created_at.isoformat() if r.created_at else None,
    )


@router.get("/routines", response_model=list[DailyRoutineOut], tags=["Routines"])
def list_routines(db: Session = Depends(get_db)) -> list[DailyRoutineOut]:
    rows = db.execute(select(DailyRoutine).order_by(desc(DailyRoutine.updated_at)).limit(20)).scalars().all()
    return [_serialize_routine(r) for r in rows]


@router.post(
    "/routines/generate",
    response_model=DailyRoutineOut,
    dependencies=[Depends(limit_ai)],
    tags=["Routines"],
)
async def generate_routine(payload: RoutineGenerateRequest, db: Session = Depends(get_db)) -> DailyRoutineOut:
    prefs = _load_preferences(db)
    merged = prefs.model_copy(
        update={
            "preferred_city": payload.city,
            "latitude": payload.latitude,
            "longitude": payload.longitude,
            "country_code": payload.country_code or prefs.country_code,
            **{
                k: v
                for k, v in payload.model_dump(exclude={"city", "latitude", "longitude", "country_code"}).items()
                if v is not None
            },
        }
    )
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
    routine = db.get(DailyRoutine, payload.id) if payload.id else None
    if routine is None:
        routine = DailyRoutine(
            title=payload.title,
            city=payload.city,
            aqi_context=payload.aqi_context,
            aqi_scale=payload.aqi_scale,
            intelligence_mode=payload.intelligence_mode,
            summary=payload.summary,
        )
        db.add(routine)
        db.flush()
    else:
        routine.title = payload.title
        routine.city = payload.city
        routine.aqi_context = payload.aqi_context
        routine.aqi_scale = payload.aqi_scale
        routine.intelligence_mode = payload.intelligence_mode
        routine.summary = payload.summary
        routine.activities.clear()
        db.flush()

    for idx, act in enumerate(payload.activities):
        routine.activities.append(
            RoutineActivity(
                time_slot=act.time_slot,
                period=act.period,
                title=act.title,
                recommendation=act.recommendation,
                rationale=act.rationale,
                indoor_alternative=act.indoor_alternative,
                safety_priority=act.safety_priority,
                completed=act.completed,
                sort_order=idx,
            )
        )
    db.commit()
    db.refresh(routine)
    return _serialize_routine(routine)


@router.delete("/routines/{routine_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Routines"])
def delete_routine(routine_id: int, db: Session = Depends(get_db)) -> None:
    row = db.get(DailyRoutine, routine_id)
    if not row:
        raise HTTPException(status_code=404, detail="Routine not found.")
    db.delete(row)
    db.commit()


@router.get("/indoor/recommendations", response_model=IndoorAdvisorResponse, tags=["Indoor Air"])
async def get_indoor_recommendations(
    budget: str = Query(default="low", pattern="^(zero_cost|low|moderate|flexible)$"),
    room: str | None = Query(default=None, pattern="^(bedroom|living_room|kitchen|study_room|childrens_room)$"),
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    location_name: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> IndoorAdvisorResponse:
    prefs = _load_preferences(db)
    lat = latitude if latitude is not None else prefs.latitude
    lon = longitude if longitude is not None else prefs.longitude
    city = location_name or prefs.preferred_city
    aq = await env_service.get_air_quality_summary(db, city, lat, lon, prefs.country_code)
    return generate_indoor_recommendations(city, aq, budget=budget, room_filter=room)


@router.post("/mobility/compare", response_model=MobilityCompareResponse, tags=["Mobility"])
async def compare_mobility(
    payload: MobilityCompareRequest,
    db: Session = Depends(get_db),
) -> MobilityCompareResponse:
    pm25 = payload.pm2_5
    aqi = payload.aqi
    if pm25 is None and aqi is None:
        prefs = _load_preferences(db)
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
    period: str = Query(default="weekly", pattern="^(daily|weekly|monthly)$"),
    db: Session = Depends(get_db),
) -> ImpactSummaryResponse:
    days = {"daily": 1, "weekly": 7, "monthly": 30}[period]
    cutoff = datetime.now(UTC) - timedelta(days=days)
    records = (
        db.execute(
            select(ImpactRecord).where(ImpactRecord.recorded_at >= cutoff).order_by(desc(ImpactRecord.recorded_at))
        )
        .scalars()
        .all()
    )

    total_g = sum(r.estimated_avoided_g_co2e for r in records)
    daily_buckets: dict[str, dict[str, float]] = {}
    for r in reversed(records):
        day_key = r.recorded_at.date().isoformat() if r.recorded_at else datetime.now(UTC).date().isoformat()
        bucket = daily_buckets.setdefault(day_key, {"avoided_g": 0.0, "count": 0.0})
        bucket["avoided_g"] += r.estimated_avoided_g_co2e
        bucket["count"] += 1

    trend = [
        ImpactTrendPoint(
            date=day,
            avoided_kg_co2e=round(vals["avoided_g"] / 1000.0, 3),
            trips_count=int(vals["count"]),
        )
        for day, vals in sorted(daily_buckets.items())
    ]

    return ImpactSummaryResponse(
        period=period,  # type: ignore[arg-type]
        total_avoided_kg_co2e=round(total_g / 1000.0, 3),
        sustainable_trips_count=sum(1 for r in records if r.activity_type == "sustainable_trip"),
        carpool_trips_count=sum(1 for r in records if r.activity_type == "carpool"),
        public_transit_trips_count=sum(1 for r in records if r.activity_type == "public_transit"),
        avoided_private_vehicle_trips=sum(
            1
            for r in records
            if r.baseline_mode in ("private_car", "two_wheeler") and r.chosen_mode != r.baseline_mode
        ),
        household_actions_count=sum(1 for r in records if r.activity_type == "household_action"),
        methodology=(
            "Estimated avoided CO2e = max(0, Baseline WTW Factor - Chosen Mode WTW Factor) x Distance (km), "
            "using UK DESNZ/DEFRA passenger-km benchmarks."
        ),
        uncertainty_note="Indicative personal estimate (+-25% to +-45% by fleet occupancy and electricity grid mix).",
        disclaimer=(
            "Personal avoided transport emissions do not directly equate to exposure reduction or measurable citywide AQI change."
        ),
        trend=trend,
        recent_records=[
            ImpactRecordOut(
                id=r.id,
                activity_type=r.activity_type,
                baseline_mode=r.baseline_mode,
                chosen_mode=r.chosen_mode,
                distance_km=r.distance_km,
                estimated_avoided_g_co2e=r.estimated_avoided_g_co2e,
                notes=r.notes,
                recorded_at=r.recorded_at.isoformat(),
            )
            for r in records[:25]
        ],
    )


@router.post(
    "/impact/record", response_model=ImpactRecordOut, status_code=status.HTTP_201_CREATED, tags=["Impact"]
)
def record_impact(payload: ImpactRecordCreate, db: Session = Depends(get_db)) -> ImpactRecordOut:
    avoided_g = calculate_avoided_emissions_g(payload.baseline_mode, payload.chosen_mode, payload.distance_km)
    rec = ImpactRecord(
        activity_type=payload.activity_type,
        baseline_mode=payload.baseline_mode,
        chosen_mode=payload.chosen_mode,
        distance_km=payload.distance_km,
        estimated_avoided_g_co2e=avoided_g,
        notes=payload.notes,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return ImpactRecordOut(
        id=rec.id,
        activity_type=rec.activity_type,
        baseline_mode=rec.baseline_mode,
        chosen_mode=rec.chosen_mode,
        distance_km=rec.distance_km,
        estimated_avoided_g_co2e=rec.estimated_avoided_g_co2e,
        notes=rec.notes,
        recorded_at=rec.recorded_at.isoformat(),
    )


@router.delete("/impact/record/{record_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Impact"])
def delete_impact_record(record_id: int, db: Session = Depends(get_db)) -> None:
    row = db.get(ImpactRecord, record_id)
    if not row:
        raise HTTPException(status_code=404, detail="Impact record not found.")
    db.delete(row)
    db.commit()


@router.get("/community/challenges", response_model=CommunityListResponse, tags=["Community"])
def list_community_challenges(db: Session = Depends(get_db)) -> CommunityListResponse:
    challenges = db.execute(select(CommunityChallenge).order_by(CommunityChallenge.id)).scalars().all()
    participations = (
        db.execute(select(CommunityParticipation).order_by(desc(CommunityParticipation.created_at)).limit(15))
        .scalars()
        .all()
    )

    return CommunityListResponse(
        challenges=[
            CommunityChallengeOut(
                id=c.id,
                slug=c.slug,
                title=c.title,
                category=c.category,
                description=c.description,
                target_actions=c.target_actions,
                current_actions=c.current_actions,
                is_sample=c.is_sample,
                sample_notice=(
                    "Sample challenge template (count reflects only recorded local/user participation)."
                    if c.is_sample and c.current_actions == 0
                    else ("Sample challenge template with user-recorded local actions." if c.is_sample else None)
                ),
            )
            for c in challenges
        ],
        recent_local_actions=[
            {
                "id": p.id,
                "challenge_id": p.challenge_id,
                "region_label": p.region_label,
                "action_note": p.action_note,
                "actions_count": p.actions_count,
                "created_at": p.created_at.isoformat(),
            }
            for p in participations
        ],
        privacy_notice="Only coarse neighborhood/region labels are stored; precise household coordinates are never exposed.",
    )


@router.post("/community/challenges/join", response_model=CommunityChallengeOut, tags=["Community"])
def join_community_challenge(
    payload: CommunityJoinRequest, db: Session = Depends(get_db)
) -> CommunityChallengeOut:
    challenge = db.get(CommunityChallenge, payload.challenge_id)
    if not challenge:
        raise HTTPException(status_code=404, detail="Community challenge not found.")

    challenge.current_actions += payload.actions_count
    db.add(
        CommunityParticipation(
            challenge_id=challenge.id,
            region_label=payload.region_label,
            action_note=payload.action_note,
            actions_count=payload.actions_count,
        )
    )
    db.commit()
    db.refresh(challenge)
    return CommunityChallengeOut(
        id=challenge.id,
        slug=challenge.slug,
        title=challenge.title,
        category=challenge.category,
        description=challenge.description,
        target_actions=challenge.target_actions,
        current_actions=challenge.current_actions,
        is_sample=challenge.is_sample,
        sample_notice="User-recorded local participation logged." if challenge.is_sample else None,
    )


@router.post(
    "/assistant/chat",
    response_model=AssistantChatResponse,
    dependencies=[Depends(limit_ai)],
    tags=["Assistant"],
)
async def assistant_chat(payload: AssistantChatRequest, db: Session = Depends(get_db)) -> AssistantChatResponse:
    prefs = _load_preferences(db)
    city = payload.city or prefs.preferred_city
    lat = payload.latitude if payload.latitude is not None else prefs.latitude
    lon = payload.longitude if payload.longitude is not None else prefs.longitude

    aq = await env_service.get_air_quality_summary(
        db, city, lat, lon, prefs.country_code if payload.city is None else None
    )
    forecast = await env_service.get_air_quality_forecast(db, city, lat, lon)
    return await ai_orchestrator.answer_assistant(payload.message, aq, forecast, prefs)


@router.get("/ai/status", response_model=AIStatusResponse, tags=["AI"])
def get_ai_status() -> AIStatusResponse:
    return ai_orchestrator.get_status()
