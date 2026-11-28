from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.air_quality import IntelligenceMode


class LocationCandidate(BaseModel):
    name: str
    admin1: str | None = None
    country: str
    country_code: str | None = None
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    timezone: str = "auto"


class LocationSearchResponse(BaseModel):
    query: str
    results: list[LocationCandidate]
    source: str
    message: str | None = None


class SavedLocationCreate(LocationCandidate):
    is_preferred: bool = True


class SavedLocationOut(LocationCandidate):
    id: int
    is_preferred: bool


class UserPreferencePayload(BaseModel):
    preferred_city: str = Field(default="Delhi", min_length=1, max_length=120)
    latitude: float = Field(default=28.6139, ge=-90, le=90)
    longitude: float = Field(default=77.2090, ge=-180, le=180)
    country_code: str = Field(default="IN", max_length=10)
    occupation_lifestyle: str = Field(default="office_commuter", max_length=80)
    work_schedule: str = Field(default="09:00-18:00", max_length=80)
    school_schedule: str | None = Field(default=None, max_length=80)
    commute_mode: str = Field(default="private_car", max_length=40)
    daily_distance_km: float = Field(default=12.0, ge=0.0, le=300.0)
    exercise_habit: str = Field(default="morning_walk", max_length=40)
    home_ventilation: str = Field(default="natural_windows", max_length=40)
    household_equipment: list[str] = Field(default_factory=lambda: ["exhaust_fan"], max_length=15)
    budget_preference: Literal["zero_cost", "low", "moderate", "flexible"] = "low"
    vulnerability_note: str | None = Field(default=None, max_length=120)


class RoutineActivitySchema(BaseModel):
    id: int | None = None
    time_slot: str = Field(..., min_length=2, max_length=30)
    period: Literal["morning", "afternoon", "evening"]
    title: str = Field(..., min_length=2, max_length=160)
    recommendation: str = Field(..., min_length=4, max_length=600)
    rationale: str = Field(..., min_length=4, max_length=600)
    indoor_alternative: str = Field(..., min_length=4, max_length=400)
    safety_priority: Literal["normal", "caution", "high_alert"] = "normal"
    completed: bool = False


class RoutineGenerateRequest(BaseModel):
    city: str = Field(..., min_length=1, max_length=120)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    country_code: str | None = Field(default="IN", max_length=10)
    occupation_lifestyle: str | None = Field(default=None, max_length=80)
    work_schedule: str | None = Field(default=None, max_length=80)
    school_schedule: str | None = Field(default=None, max_length=80)
    commute_mode: str | None = Field(default=None, max_length=40)
    daily_distance_km: float | None = Field(default=None, ge=0, le=300)
    exercise_habit: str | None = Field(default=None, max_length=40)
    home_ventilation: str | None = Field(default=None, max_length=40)
    budget_preference: Literal["zero_cost", "low", "moderate", "flexible"] | None = None
    vulnerability_note: str | None = Field(default=None, max_length=120)


class DailyRoutineOut(BaseModel):
    id: int | None = None
    title: str = Field(..., min_length=2, max_length=140)
    city: str = Field(..., min_length=1, max_length=120)
    aqi_context: float | None = None
    aqi_scale: str = "us_aqi"
    intelligence_mode: IntelligenceMode
    safety_override_applied: bool = False
    summary: str
    activities: list[RoutineActivitySchema]
    created_at: str | None = None


class IndoorRecommendationItem(BaseModel):
    room: Literal["bedroom", "living_room", "kitchen", "study_room", "childrens_room"]
    title: str
    action: str
    why_it_matters: str
    mechanism: str
    cost_category: Literal["zero_cost", "low", "moderate", "investment"]
    difficulty: Literal["easy", "moderate", "technical"]
    limitations: str
    expected_benefit: str


class IndoorAdvisorResponse(BaseModel):
    city: str
    outdoor_pm2_5: float | None = None
    outdoor_aqi: int | None = None
    ventilation_verdict: str
    safety_warning: str
    recommendations: list[IndoorRecommendationItem]
    sources: list[str]


class MobilityCompareRequest(BaseModel):
    distance_km: float = Field(..., gt=0, le=300)
    trips_per_week: int = Field(default=10, ge=1, le=50)
    baseline_mode: Literal["private_car", "two_wheeler", "bus", "metro", "carpool", "ev_car"] = "private_car"
    pm2_5: float | None = Field(default=None, ge=0, le=2000)
    aqi: int | None = Field(default=None, ge=0, le=1000)


class MobilityOptionOut(BaseModel):
    mode: str
    label: str
    tailpipe_g_co2e_per_pkm: float
    wtw_g_co2e_per_pkm: float | None = None
    trip_emissions_g_co2e: float
    weekly_avoided_vs_baseline_g_co2e: float | None = None
    estimated_travel_minutes: int
    health_safety_status: Literal["recommended", "caution", "avoid_due_to_smog"]
    safety_note: str
    factor_source: str
    assumptions: str
    uncertainty: str


class MobilityCompareResponse(BaseModel):
    distance_km: float
    trips_per_week: int
    baseline_mode: str
    smog_safety_override: bool
    safety_banner: str
    formula_explanation: str
    options: list[MobilityOptionOut]


class ImpactRecordCreate(BaseModel):
    activity_type: Literal["sustainable_trip", "carpool", "public_transit", "avoided_drive", "household_action"]
    baseline_mode: Literal["private_car", "two_wheeler", "none"] = "private_car"
    chosen_mode: Literal["walking", "cycling", "metro", "bus", "carpool", "ev_car", "indoor_action"]
    distance_km: float = Field(default=0.0, ge=0.0, le=300.0)
    notes: str | None = Field(default=None, max_length=240)


class ImpactRecordOut(BaseModel):
    id: int
    activity_type: str
    baseline_mode: str
    chosen_mode: str
    distance_km: float
    estimated_avoided_g_co2e: float
    notes: str | None = None
    recorded_at: str


class ImpactTrendPoint(BaseModel):
    date: str
    avoided_kg_co2e: float
    trips_count: int


class ImpactSummaryResponse(BaseModel):
    period: Literal["daily", "weekly", "monthly"]
    total_avoided_kg_co2e: float
    sustainable_trips_count: int
    carpool_trips_count: int
    public_transit_trips_count: int
    avoided_private_vehicle_trips: int
    household_actions_count: int
    methodology: str
    uncertainty_note: str
    disclaimer: str
    trend: list[ImpactTrendPoint]
    recent_records: list[ImpactRecordOut]


class CommunityChallengeOut(BaseModel):
    id: int
    slug: str
    title: str
    category: str
    description: str
    target_actions: int
    current_actions: int
    is_sample: bool
    sample_notice: str | None = None


class CommunityJoinRequest(BaseModel):
    challenge_id: int = Field(..., ge=1)
    region_label: str = Field(default="Neighborhood", min_length=2, max_length=80)
    action_note: str = Field(..., min_length=3, max_length=200)
    actions_count: int = Field(default=1, ge=1, le=20)


class CommunityActionLogOut(BaseModel):
    id: int
    challenge_id: int
    region_label: str
    action_note: str
    actions_count: int
    created_at: str


class CommunityListResponse(BaseModel):
    challenges: list[CommunityChallengeOut]
    recent_local_actions: list[CommunityActionLogOut]
    privacy_notice: str


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=1000)
    city: str | None = Field(default=None, max_length=120)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class AssistantChatResponse(BaseModel):
    reply: str
    action_items: list[str]
    intelligence_mode: IntelligenceMode
    safety_override_applied: bool
    data_freshness: str
    sources: list[str]
    disclaimer: str


class ProviderHealthOut(BaseModel):
    name: Literal["gemini", "cloudflare", "deterministic"]
    configured: bool
    circuit_state: str
    status: Literal["ready", "unconfigured", "degraded", "open_circuit", "always_available"]
    model: str | None = None
    last_error: str | None = None


class AIStatusResponse(BaseModel):
    active_primary_mode: IntelligenceMode
    providers: list[ProviderHealthOut]
    privacy_note: str
