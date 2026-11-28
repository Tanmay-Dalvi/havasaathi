from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.entities import SavedLocation
from app.schemas.features import SavedLocationCreate, SavedLocationOut
from app.services.preferences_service import get_or_create_preference_row


def serialize_saved_location(row: SavedLocation) -> SavedLocationOut:
    """Map a SavedLocation ORM entity to its API response schema."""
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


def list_saved_locations(db: Session) -> list[SavedLocationOut]:
    """Return saved locations sorted with the preferred location first."""
    rows = (
        db.execute(select(SavedLocation).order_by(SavedLocation.is_preferred.desc(), SavedLocation.id.desc()))
        .scalars()
        .all()
    )
    return [serialize_saved_location(row) for row in rows]


def save_location(db: Session, payload: SavedLocationCreate) -> SavedLocationOut:
    """Save or re-activate a city/area and synchronize active household preferences."""
    if payload.is_preferred:
        db.execute(update(SavedLocation).values(is_preferred=False))
        prefs = get_or_create_preference_row(db)
        prefs.preferred_city = payload.name
        prefs.latitude = payload.latitude
        prefs.longitude = payload.longitude
        if payload.country_code:
            prefs.country_code = payload.country_code

    existing = (
        db.execute(select(SavedLocation).where(SavedLocation.name == payload.name)).scalars().all()
    )
    matched = next(
        (
            loc
            for loc in existing
            if abs(loc.latitude - payload.latitude) < 0.02 and abs(loc.longitude - payload.longitude) < 0.02
        ),
        None,
    )
    if matched is not None:
        matched.admin1 = payload.admin1
        matched.country = payload.country
        matched.country_code = payload.country_code
        matched.timezone_name = payload.timezone
        matched.is_preferred = payload.is_preferred
        row = matched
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
    return serialize_saved_location(row)


def delete_saved_location(db: Session, location_id: int) -> None:
    """Delete a saved location by primary key or raise 404."""
    row = db.get(SavedLocation, location_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved location not found.")
    db.delete(row)
    db.commit()
