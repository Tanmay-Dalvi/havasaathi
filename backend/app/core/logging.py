import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

_SECRET_PATTERNS = [
    re.compile(r"(AIza[0-9A-Za-z\-_]{16,})"),
    re.compile(r"(Bearer\s+[A-Za-z0-9\-_\.=]{12,})", re.IGNORECASE),
    re.compile(r"(api[_-]?key|token|secret|password)\s*[=:]\s*['\"]?([^\s,'\"]{6,})", re.IGNORECASE),
]


def redact_secrets(text: str) -> str:
    """Scrub potential API keys or bearer tokens from log strings."""
    masked = text
    for pattern in _SECRET_PATTERNS:
        masked = pattern.sub(
            lambda m: f"{m.group(1)[:6]}***REDACTED***" if m.lastindex else "***REDACTED***", masked
        )
    return masked


class StructuredJsonFormatter(logging.Formatter):
    """JSON structured log formatter that guarantees secret redaction."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_secrets(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: str = "INFO") -> logging.Logger:
    root = logging.getLogger("hawasaathi")
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredJsonFormatter())
        root.addHandler(handler)
    root.propagate = False
    return root
