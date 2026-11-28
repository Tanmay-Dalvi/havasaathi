import json
from datetime import datetime
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.entities import EnvironmentalCache


def _serialize_cache_payload(
    payload: dict[str, Any],
    existing_row: EnvironmentalCache | None,
    preserve_existing_weather_if_none: bool,
) -> str:
    final_payload = dict(payload)
    if preserve_existing_weather_if_none and final_payload.get("weather") is None and existing_row is not None:
        try:
            existing_data = json.loads(existing_row.payload_json)
        except json.JSONDecodeError:
            existing_data = None
        if isinstance(existing_data, dict) and existing_data.get("weather") is not None:
            final_payload["weather"] = existing_data["weather"]
            final_payload.pop("weather_retry_after", None)
    return json.dumps(final_payload)


def upsert_environmental_cache(
    db: Session,
    cache_key: str,
    payload: dict[str, Any],
    source: str,
    fetched_at: datetime,
    expires_at: datetime,
    *,
    preserve_existing_weather_if_none: bool = False,
) -> None:
    """Persist an environmental cache row safely across concurrent inserts on SQLite and PostgreSQL."""
    existing = db.get(EnvironmentalCache, cache_key)
    if existing is not None:
        existing.payload_json = _serialize_cache_payload(payload, existing, preserve_existing_weather_if_none)
        existing.source = source
        existing.fetched_at = fetched_at
        existing.expires_at = expires_at
        db.commit()
        return

    db.add(
        EnvironmentalCache(
            cache_key=cache_key,
            payload_json=_serialize_cache_payload(payload, None, False),
            source=source,
            fetched_at=fetched_at,
            expires_at=expires_at,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raced = db.get(EnvironmentalCache, cache_key)
        if raced is None:
            raise
        raced.payload_json = _serialize_cache_payload(payload, raced, preserve_existing_weather_if_none)
        raced.source = source
        raced.fetched_at = fetched_at
        raced.expires_at = expires_at
        db.commit()
