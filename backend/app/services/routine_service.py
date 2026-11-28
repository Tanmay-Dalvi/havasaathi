from typing import Literal, cast

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import DailyRoutine, RoutineActivity
from app.schemas.air_quality import IntelligenceMode
from app.schemas.features import DailyRoutineOut, RoutineActivitySchema

RoutinePeriod = Literal["morning", "afternoon", "evening"]
SafetyPriority = Literal["normal", "caution", "high_alert"]

_VALID_MODES: tuple[str, ...] = ("gemini", "cloudflare", "deterministic")
_VALID_PERIODS: tuple[str, ...] = ("morning", "afternoon", "evening")
_VALID_PRIORITIES: tuple[str, ...] = ("normal", "caution", "high_alert")


def _narrow_mode(raw: str) -> IntelligenceMode:
    return cast(IntelligenceMode, raw) if raw in _VALID_MODES else "deterministic"


def _narrow_period(raw: str) -> RoutinePeriod:
    return cast(RoutinePeriod, raw) if raw in _VALID_PERIODS else "morning"


def _narrow_priority(raw: str) -> SafetyPriority:
    return cast(SafetyPriority, raw) if raw in _VALID_PRIORITIES else "normal"


def serialize_routine(row: DailyRoutine) -> DailyRoutineOut:
    """Convert a DailyRoutine entity and ordered activities to an API response."""
    return DailyRoutineOut(
        id=row.id,
        title=row.title,
        city=row.city,
        aqi_context=row.aqi_context,
        aqi_scale=row.aqi_scale,
        intelligence_mode=_narrow_mode(row.intelligence_mode),
        safety_override_applied=False,
        summary=row.summary,
        created_at=row.created_at.isoformat() if row.created_at else None,
        activities=[
            RoutineActivitySchema(
                id=act.id,
                time_slot=act.time_slot,
                period=_narrow_period(act.period),
                title=act.title,
                recommendation=act.recommendation,
                rationale=act.rationale,
                indoor_alternative=act.indoor_alternative,
                safety_priority=_narrow_priority(act.safety_priority),
                completed=act.completed,
            )
            for act in row.activities
        ],
    )


def list_routines(db: Session) -> list[DailyRoutineOut]:
    """Return recently saved routines with eagerly loaded activity slots."""
    rows = (
        db.execute(
            select(DailyRoutine)
            .options(selectinload(DailyRoutine.activities))
            .order_by(DailyRoutine.id.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    return [serialize_routine(row) for row in rows]


def save_routine(db: Session, payload: DailyRoutineOut) -> DailyRoutineOut:
    """Create or update a persisted daily smog-protection routine and its time slots."""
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
    else:
        routine.title = payload.title
        routine.summary = payload.summary
        routine.activities.clear()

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
    return serialize_routine(routine)


def delete_routine(db: Session, routine_id: int) -> None:
    """Delete a saved routine or raise 404."""
    row = db.get(DailyRoutine, routine_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Routine not found.")
    db.delete(row)
    db.commit()
