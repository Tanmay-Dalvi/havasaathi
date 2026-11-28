import json
from dataclasses import dataclass
from typing import Literal, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import UserPreference
from app.schemas.features import RoutineGenerateRequest, UserPreferencePayload

BudgetLevel = Literal["zero_cost", "low", "moderate", "flexible"]
_VALID_BUDGETS: tuple[str, ...] = ("zero_cost", "low", "moderate", "flexible")
_DEFAULT_EQUIPMENT = ["exhaust_fan"]


def _narrow_budget(raw: str) -> BudgetLevel:
    return cast(BudgetLevel, raw) if raw in _VALID_BUDGETS else "low"


@dataclass(frozen=True)
class LocationContext:
    city: str
    latitude: float
    longitude: float
    country_code: str | None


def _parse_equipment(raw_json: str | None) -> list[str]:
    if not raw_json:
        return list(_DEFAULT_EQUIPMENT)
    try:
        parsed = json.loads(raw_json)
    except (TypeError, json.JSONDecodeError):
        return list(_DEFAULT_EQUIPMENT)
    if not isinstance(parsed, list):
        return list(_DEFAULT_EQUIPMENT)
    return [str(item) for item in parsed]


def serialize_preferences(row: UserPreference) -> UserPreferencePayload:
    """Convert a persisted UserPreference ORM row to its API payload."""
    return UserPreferencePayload(
        preferred_city=row.preferred_city,
        latitude=row.latitude,
        longitude=row.longitude,
        country_code=row.country_code,
        occupation_lifestyle=row.occupation_lifestyle,
        work_schedule=row.work_schedule,
        school_schedule=row.school_schedule,
        commute_mode=row.commute_mode,
        daily_distance_km=row.daily_distance_km,
        exercise_habit=row.exercise_habit,
        home_ventilation=row.home_ventilation,
        household_equipment=_parse_equipment(row.household_equipment_json),
        budget_preference=_narrow_budget(row.budget_preference),
        vulnerability_note=row.vulnerability_note,
    )


def get_or_create_preference_row(db: Session) -> UserPreference:
    """Fetch the single household preference row, seeding defaults if absent."""
    row = db.execute(select(UserPreference).limit(1)).scalar_one_or_none()
    if row is None:
        row = UserPreference()
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def load_preferences(db: Session) -> UserPreferencePayload:
    """Load persisted household preferences with defaults guaranteed."""
    return serialize_preferences(get_or_create_preference_row(db))


def update_preferences(db: Session, payload: UserPreferencePayload) -> UserPreferencePayload:
    """Persist updated household lifestyle preferences."""
    row = get_or_create_preference_row(db)
    row.preferred_city = payload.preferred_city
    row.latitude = payload.latitude
    row.longitude = payload.longitude
    row.country_code = payload.country_code
    row.occupation_lifestyle = payload.occupation_lifestyle
    row.work_schedule = payload.work_schedule
    row.school_schedule = payload.school_schedule
    row.commute_mode = payload.commute_mode
    row.daily_distance_km = payload.daily_distance_km
    row.exercise_habit = payload.exercise_habit
    row.home_ventilation = payload.home_ventilation
    row.household_equipment_json = json.dumps(payload.household_equipment)
    row.budget_preference = payload.budget_preference
    row.vulnerability_note = payload.vulnerability_note
    db.commit()
    db.refresh(row)
    return serialize_preferences(row)


def merge_routine_preferences(
    prefs: UserPreferencePayload,
    payload: RoutineGenerateRequest,
) -> UserPreferencePayload:
    """Merge optional per-request routine overrides with stored household preferences."""
    return UserPreferencePayload(
        preferred_city=payload.city,
        latitude=payload.latitude,
        longitude=payload.longitude,
        country_code=payload.country_code or prefs.country_code,
        occupation_lifestyle=payload.occupation_lifestyle or prefs.occupation_lifestyle,
        work_schedule=payload.work_schedule or prefs.work_schedule,
        school_schedule=payload.school_schedule if payload.school_schedule is not None else prefs.school_schedule,
        commute_mode=payload.commute_mode or prefs.commute_mode,
        daily_distance_km=(
            payload.daily_distance_km if payload.daily_distance_km is not None else prefs.daily_distance_km
        ),
        exercise_habit=payload.exercise_habit or prefs.exercise_habit,
        home_ventilation=payload.home_ventilation or prefs.home_ventilation,
        household_equipment=prefs.household_equipment,
        budget_preference=payload.budget_preference or prefs.budget_preference,
        vulnerability_note=(
            payload.vulnerability_note if payload.vulnerability_note is not None else prefs.vulnerability_note
        ),
    )


def resolve_location_context(
    prefs: UserPreferencePayload,
    *,
    location_name: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    country_code: str | None = None,
    preserve_country_on_implicit_city: bool = False,
) -> LocationContext:
    """Resolve optional query coordinates/city against persisted user preferences."""
    resolved_city = location_name or prefs.preferred_city
    resolved_lat = latitude if latitude is not None else prefs.latitude
    resolved_lon = longitude if longitude is not None else prefs.longitude
    if preserve_country_on_implicit_city and location_name is not None:
        resolved_cc = country_code
    else:
        resolved_cc = country_code if country_code is not None else prefs.country_code
    return LocationContext(
        city=resolved_city,
        latitude=resolved_lat,
        longitude=resolved_lon,
        country_code=resolved_cc,
    )
