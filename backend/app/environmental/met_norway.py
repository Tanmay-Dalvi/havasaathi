import json
import logging
import math
import re
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.environmental.cache import upsert_environmental_cache
from app.models.entities import EnvironmentalCache

logger = logging.getLogger("hawasaathi.environmental.met_norway")

MET_NO_COMPACT_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
MET_NO_PROVIDER_NAME = "MET Norway Locationforecast 2.0"
MET_NO_LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
MET_NO_ATTRIBUTION = "Weather forecast data from MET Norway (CC BY 4.0)"

MET_NO_MIN_INTERVAL_NORDIC_SECONDS = 1800  # 30 min (MET Norway Locationforecast docs)
MET_NO_MIN_INTERVAL_GLOBAL_SECONDS = 10800  # 3 hours for rest of world (e.g. Pune)
MET_NO_ERROR_COOLDOWN_SECONDS = 900  # 15 min backoff if MET Norway itself fails
MET_NO_MAX_ENTRY_DELTA_SECONDS = 6 * 3600
MET_NO_MAX_MODEL_AGE_SECONDS = 12 * 3600

_MAX_AGE_RE = re.compile(r"(?:^|,)\s*max-age\s*=\s*(\d+)", re.IGNORECASE)


def format_met_no_coord(value: float) -> float:
    """Truncate coordinates to 2 decimals (strictly <= 4 decimals per MET Norway ToS)."""
    return round(value, 2)


def min_repeat_interval_seconds(latitude: float, longitude: float) -> int:
    """Enforce MET Norway Locationforecast update rules (30m Nordic, 3h rest of world)."""
    if 54.5 <= latitude <= 72.0 and -25.0 <= longitude <= 32.0:
        return MET_NO_MIN_INTERVAL_NORDIC_SECONDS
    return MET_NO_MIN_INTERVAL_GLOBAL_SECONDS


def parse_http_datetime(raw: str | None) -> datetime | None:
    """Parse an RFC 7231 / ISO-8601 timestamp into a timezone-aware UTC datetime."""
    if not raw or not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        dt = parsedate_to_datetime(cleaned)
    except (TypeError, ValueError, IndexError):
        try:
            dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def parse_retry_after_seconds(headers: httpx.Headers, now: datetime) -> int | None:
    """Parse HTTP Retry-After header (seconds or HTTP-date) capped cleanly to 24h."""
    raw = headers.get("Retry-After")
    if not raw or not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        secs = int(float(cleaned))
        return min(max(secs, 0), 86400)
    except ValueError:
        retry_dt = parse_http_datetime(cleaned)
        if retry_dt is None:
            return None
        delta = int((retry_dt - now).total_seconds())
        return min(max(delta, 0), 86400)


def compute_next_fetch_after(headers: httpx.Headers, now: datetime, min_interval_seconds: int) -> datetime:
    """Compute earliest allowed next MET Norway fetch respecting both server headers and minimum intervals."""
    candidates: list[datetime] = [now + timedelta(seconds=min_interval_seconds)]

    expires_dt = parse_http_datetime(headers.get("Expires"))
    if expires_dt is not None:
        candidates.append(expires_dt)

    cache_control = headers.get("Cache-Control", "")
    match = _MAX_AGE_RE.search(cache_control)
    if match:
        candidates.append(now + timedelta(seconds=int(match.group(1))))

    return max(candidates)


def _validate_numeric(raw: Any, minimum: float, maximum: float) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    val = float(raw)
    if not math.isfinite(val) or val < minimum or val > maximum:
        return None
    return val


def extract_current_from_cached_met_norway(cached: dict[str, Any], now: datetime) -> dict[str, Any] | None:
    """Select the freshest non-stale Locationforecast entry and normalize into WeatherSnapshot input."""
    updated_at_raw = cached.get("updated_at")
    updated_dt = parse_http_datetime(updated_at_raw if isinstance(updated_at_raw, str) else None)
    if updated_dt is None or (now - updated_dt).total_seconds() > MET_NO_MAX_MODEL_AGE_SECONDS:
        return None

    timeseries = cached.get("timeseries")
    if not isinstance(timeseries, list) or not timeseries:
        return None

    best_entry: dict[str, Any] | None = None
    best_delta = float("inf")
    best_time_str: str | None = None

    for item in timeseries:
        if not isinstance(item, dict):
            continue
        ts_raw = item.get("time")
        ts_dt = parse_http_datetime(ts_raw if isinstance(ts_raw, str) else None)
        if ts_dt is None:
            continue
        delta = abs((ts_dt - now).total_seconds())
        if delta <= MET_NO_MAX_ENTRY_DELTA_SECONDS and delta < best_delta:
            best_delta = delta
            best_entry = item
            best_time_str = ts_dt.isoformat()

    if best_entry is None:
        return None

    data_block = best_entry.get("data")
    instant = data_block.get("instant") if isinstance(data_block, dict) else None
    details = instant.get("details") if isinstance(instant, dict) else None
    if not isinstance(details, dict):
        return None

    temp_c = _validate_numeric(details.get("air_temperature"), -90.0, 65.0)
    humidity_pct = _validate_numeric(details.get("relative_humidity"), 0.0, 100.0)
    wind_ms = _validate_numeric(details.get("wind_speed"), 0.0, 150.0)

    if temp_c is None and humidity_pct is None and wind_ms is None:
        return None

    return {
        "provider": "met_norway",
        "provider_name": MET_NO_PROVIDER_NAME,
        "attribution": MET_NO_ATTRIBUTION,
        "license_url": MET_NO_LICENSE_URL,
        "observation_timestamp": best_time_str,
        "updated_at": updated_dt.isoformat() if updated_dt is not None else None,
        "current": {
            "temperature_2m": round(temp_c, 1) if temp_c is not None else None,
            "relative_humidity_2m": round(humidity_pct, 1) if humidity_pct is not None else None,
            "wind_speed_10m": round(wind_ms * 3.6, 1) if wind_ms is not None else None,
        },
    }


def _save_met_no_cache(
    db: Session,
    cache_key: str,
    payload: dict[str, Any],
    now: datetime,
    expires_at: datetime,
) -> None:
    upsert_environmental_cache(
        db,
        cache_key,
        payload,
        "met-norway-locationforecast",
        now,
        expires_at,
    )


def _record_met_no_error_cooldown(
    db: Session,
    cache_key: str,
    now: datetime,
    cooldown_seconds: int = MET_NO_ERROR_COOLDOWN_SECONDS,
) -> None:
    next_after = now + timedelta(seconds=cooldown_seconds)
    payload: dict[str, Any] = {"next_fetch_after": next_after.isoformat()}
    _save_met_no_cache(db, cache_key, payload, now, next_after)


async def fetch_met_norway_weather(
    db: Session,
    latitude: float,
    longitude: float,
    *,
    user_agent: str,
    timeout_seconds: float,
    now: datetime | None = None,
) -> dict[str, Any] | None:
    """Fetch weather from MET Norway Locationforecast 2.0 compact with strict header caching and attribution."""
    rlat = format_met_no_coord(latitude)
    rlon = format_met_no_coord(longitude)
    cache_key = f"metno:weather:{rlat}:{rlon}"
    current_now = now or datetime.now(UTC)
    min_interval = min_repeat_interval_seconds(rlat, rlon)

    cached_payload: dict[str, Any] | None = None
    entry = db.get(EnvironmentalCache, cache_key)
    if entry is not None:
        try:
            parsed = json.loads(entry.payload_json)
            if isinstance(parsed, dict):
                cached_payload = parsed
        except json.JSONDecodeError:
            cached_payload = None

    if cached_payload is not None:
        next_dt = parse_http_datetime(cached_payload.get("next_fetch_after"))
        if next_dt is not None and current_now < next_dt:
            return extract_current_from_cached_met_norway(cached_payload, current_now)

    headers = {
        "User-Agent": user_agent.strip(),
        "Accept": "application/json",
    }
    if cached_payload and isinstance(cached_payload.get("last_modified"), str):
        headers["If-Modified-Since"] = cached_payload["last_modified"]

    params = {"lat": f"{rlat:.2f}", "lon": f"{rlon:.2f}"}

    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.get(MET_NO_COMPACT_URL, params=params, headers=headers)
    except httpx.HTTPError as exc:
        logger.warning("MET Norway weather request failed: %s", type(exc).__name__)
        _record_met_no_error_cooldown(db, cache_key, current_now)
        return None

    if resp.status_code == 203:
        logger.warning("MET Norway Locationforecast returned HTTP 203 deprecation warning.")

    if resp.status_code == 304:
        if cached_payload and isinstance(cached_payload.get("timeseries"), list):
            next_after = compute_next_fetch_after(resp.headers, current_now, min_interval)
            updated = dict(cached_payload)
            updated["next_fetch_after"] = next_after.isoformat()
            if resp.headers.get("Expires"):
                updated["expires_header"] = resp.headers["Expires"]
            if resp.headers.get("Last-Modified"):
                updated["last_modified"] = resp.headers["Last-Modified"]
            snapshot = extract_current_from_cached_met_norway(updated, current_now)
            if snapshot is None:
                logger.warning("MET Norway 304 cached forecast is stale or invalid; returning unavailable.")
                stale_cooldown = max(int((next_after - current_now).total_seconds()), MET_NO_ERROR_COOLDOWN_SECONDS)
                _record_met_no_error_cooldown(db, cache_key, current_now, cooldown_seconds=stale_cooldown)
                return None
            _save_met_no_cache(db, cache_key, updated, current_now, next_after)
            return snapshot
        logger.warning("MET Norway returned 304 without cached timeseries payload.")
        _record_met_no_error_cooldown(db, cache_key, current_now)
        return None

    if resp.status_code not in (200, 203):
        logger.warning("MET Norway weather upstream failed with status=%s", resp.status_code)
        cooldown = MET_NO_ERROR_COOLDOWN_SECONDS
        if resp.status_code in (403, 429):
            cooldown = max(min_interval, MET_NO_ERROR_COOLDOWN_SECONDS)
        if resp.status_code in (429, 503):
            retry_after_secs = parse_retry_after_seconds(resp.headers, current_now)
            if retry_after_secs is not None and retry_after_secs > 0:
                cooldown = max(cooldown, retry_after_secs)
        _record_met_no_error_cooldown(db, cache_key, current_now, cooldown_seconds=cooldown)
        return None

    try:
        body = resp.json()
    except (json.JSONDecodeError, ValueError):
        logger.warning("MET Norway returned invalid JSON payload.")
        _record_met_no_error_cooldown(db, cache_key, current_now)
        return None

    props = body.get("properties") if isinstance(body, dict) else None
    meta = props.get("meta") if isinstance(props, dict) else None
    timeseries = props.get("timeseries") if isinstance(props, dict) else None
    if not isinstance(timeseries, list) or not timeseries:
        logger.warning("MET Norway response missing timeseries data.")
        _record_met_no_error_cooldown(db, cache_key, current_now)
        return None

    next_after = compute_next_fetch_after(resp.headers, current_now, min_interval)
    new_cached: dict[str, Any] = {
        "updated_at": meta.get("updated_at") if isinstance(meta, dict) else None,
        "expires_header": resp.headers.get("Expires"),
        "last_modified": resp.headers.get("Last-Modified"),
        "next_fetch_after": next_after.isoformat(),
        "timeseries": timeseries[:24],
    }

    snapshot = extract_current_from_cached_met_norway(new_cached, current_now)
    if snapshot is None:
        logger.warning("MET Norway timeseries contained no fresh valid weather measurements.")
        _record_met_no_error_cooldown(db, cache_key, current_now)
        return None

    _save_met_no_cache(db, cache_key, new_cached, current_now, next_after)
    return snapshot
