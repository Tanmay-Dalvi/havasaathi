from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calculations.impact import calculate_avoided_emissions_g
from app.models.entities import ImpactRecord
from app.schemas.features import (
    ImpactRecordCreate,
    ImpactRecordOut,
    ImpactSummaryResponse,
    ImpactTrendPoint,
)

ImpactPeriod = Literal["daily", "weekly", "monthly"]

_PERIOD_DAYS: dict[ImpactPeriod, int] = {
    "daily": 1,
    "weekly": 7,
    "monthly": 30,
}

_METHODOLOGY_NOTE = (
    "Avoided CO2e = max(0, Baseline_Factor - Chosen_Factor) * Distance_km using DEFRA/DESNZ & "
    "CEA Well-to-Wheel factors; EVs and Metro use grid/WTW values rather than zero tailpipe claims."
)
_UNCERTAINTY_NOTE = (
    "Real-world emissions vary +-25-40% by occupancy, congestion, vehicle age, and seasonal grid mix."
)
_DISCLAIMER_NOTE = (
    "Estimated household emissions avoidance reflects only actions logged by the user, not city-wide AQI shifts."
)


def serialize_impact_record(row: ImpactRecord) -> ImpactRecordOut:
    """Convert an ImpactRecord ORM entity to its API response representation."""
    return ImpactRecordOut(
        id=row.id,
        activity_type=row.activity_type,
        baseline_mode=row.baseline_mode,
        chosen_mode=row.chosen_mode,
        distance_km=row.distance_km,
        estimated_avoided_g_co2e=row.estimated_avoided_g_co2e,
        notes=row.notes,
        recorded_at=row.recorded_at.isoformat(),
    )


def record_impact(db: Session, payload: ImpactRecordCreate) -> ImpactRecordOut:
    """Calculate avoided CO2e for an action and store the record in the database."""
    avoided_g = calculate_avoided_emissions_g(
        baseline_mode=payload.baseline_mode,
        chosen_mode=payload.chosen_mode,
        distance_km=payload.distance_km,
    )
    row = ImpactRecord(
        activity_type=payload.activity_type,
        baseline_mode=payload.baseline_mode,
        chosen_mode=payload.chosen_mode,
        distance_km=payload.distance_km,
        estimated_avoided_g_co2e=avoided_g,
        notes=payload.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_impact_record(row)


def summarize_impact(db: Session, period: ImpactPeriod) -> ImpactSummaryResponse:
    """Aggregate logged clean-air and mobility impact metrics for the chosen window."""
    cutoff = datetime.now(UTC) - timedelta(days=_PERIOD_DAYS[period])
    rows = (
        db.execute(
            select(ImpactRecord)
            .where(ImpactRecord.recorded_at >= cutoff)
            .order_by(ImpactRecord.recorded_at.desc())
        )
        .scalars()
        .all()
    )

    total_g = 0.0
    counts = defaultdict(int)
    avoided_private_trips = 0
    buckets: dict[str, dict[str, float | int]] = defaultdict(lambda: {"avoided_g": 0.0, "trips": 0})

    for row in rows:
        total_g += row.estimated_avoided_g_co2e
        counts[row.activity_type] += 1
        if row.baseline_mode in ("private_car", "two_wheeler") and row.chosen_mode != "indoor_action":
            avoided_private_trips += 1
        day_key = row.recorded_at.date().isoformat()
        buckets[day_key]["avoided_g"] = float(buckets[day_key]["avoided_g"]) + row.estimated_avoided_g_co2e
        buckets[day_key]["trips"] = int(buckets[day_key]["trips"]) + 1

    trend = [
        ImpactTrendPoint(
            date=day,
            avoided_kg_co2e=round(float(vals["avoided_g"]) / 1000.0, 3),
            trips_count=int(vals["trips"]),
        )
        for day, vals in sorted(buckets.items())
    ]

    return ImpactSummaryResponse(
        period=period,
        total_avoided_kg_co2e=round(total_g / 1000.0, 3),
        sustainable_trips_count=counts["sustainable_trip"],
        carpool_trips_count=counts["carpool"],
        public_transit_trips_count=counts["public_transit"],
        avoided_private_vehicle_trips=avoided_private_trips,
        household_actions_count=counts["household_action"],
        methodology=_METHODOLOGY_NOTE,
        uncertainty_note=_UNCERTAINTY_NOTE,
        disclaimer=_DISCLAIMER_NOTE,
        trend=trend,
        recent_records=[serialize_impact_record(row) for row in rows[:20]],
    )


def delete_impact_record(db: Session, record_id: int) -> None:
    """Delete a logged impact record or raise 404."""
    row = db.get(ImpactRecord, record_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Impact record not found.")
    db.delete(row)
    db.commit()
