from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

_PLACEHOLDER_PREFIXES = ("your_", "replace_", "example_", "<")
_PLACEHOLDER_EXACT = {"changeme", "placeholder", "none", "null", "unset", "todo"}


def _strip_wrapping_quotes(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def is_usable_credential(value: str) -> bool:
    """Reject blank or obvious placeholder credential strings copied from docs."""
    cleaned = _strip_wrapping_quotes(value)
    if not cleaned:
        return False
    lowered = cleaned.lower()
    if lowered in _PLACEHOLDER_EXACT:
        return False
    return not any(lowered.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def normalize_database_url(raw_url: str) -> str:
    """Normalize SQLite relative paths and PostgreSQL/Neon URLs for SQLAlchemy + psycopg v3."""
    url = raw_url.strip()
    if url.startswith("sqlite:///./"):
        rel = url.removeprefix("sqlite:///./")
        return f"sqlite:///{(PROJECT_ROOT / rel).resolve()}"

    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgres://")
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")

    if url.startswith("postgresql+psycopg://"):
        parsed = urlparse(url)
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        hostname = (parsed.hostname or "").lower()
        is_local = hostname in ("localhost", "127.0.0.1", "::1")
        if not is_local and "sslmode" not in query:
            query["sslmode"] = "require"
        url = urlunparse(parsed._replace(query=urlencode(query)))

    return url


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "HawaSaathi API"
    app_version: str = "1.0.0"
    environment: str = Field(default="development")
    log_level: str = Field(default="INFO")

    database_url: str = Field(default=f"sqlite:///{PROJECT_ROOT / 'data' / 'hawasaathi.db'}")
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")

    # AI Provider credentials (optional; deterministic fallback operates when blank)
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-3.5-flash")

    cloudflare_account_id: str = Field(default="")
    cloudflare_api_token: str = Field(default="")
    cloudflare_model: str = Field(default="@cf/meta/llama-3.1-8b-instruct-fast")

    # External API & security bounds
    external_api_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)
    ai_timeout_seconds: float = Field(default=16.0, ge=2.0, le=45.0)
    air_quality_cache_ttl_seconds: int = Field(default=900, ge=60, le=7200)
    geocoding_cache_ttl_seconds: int = Field(default=86400, ge=300, le=604800)
    max_request_body_bytes: int = Field(default=65536, ge=1024, le=1048576)
    met_no_user_agent: str = Field(
        default="HawaSaathi/1.0 (https://github.com/Tanmay-Dalvi/havasaathi; tanmaydalvi1223@gmail.com)"
    )

    @field_validator(
        "gemini_api_key",
        "gemini_model",
        "cloudflare_account_id",
        "cloudflare_api_token",
        "cloudflare_model",
        "met_no_user_agent",
        mode="before",
    )
    @classmethod
    def _clean_credential_field(cls, value: str) -> str:
        if isinstance(value, str):
            return _strip_wrapping_quotes(value)
        return value

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_db_url(cls, value: str) -> str:
        if isinstance(value, str):
            return normalize_database_url(value)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def gemini_configured(self) -> bool:
        return is_usable_credential(self.gemini_api_key)

    @property
    def cloudflare_configured(self) -> bool:
        return is_usable_credential(self.cloudflare_account_id) and is_usable_credential(
            self.cloudflare_api_token
        )

    @property
    def cloudflare_partial_config_reason(self) -> str | None:
        has_acct = is_usable_credential(self.cloudflare_account_id)
        has_tok = is_usable_credential(self.cloudflare_api_token)
        if has_acct and not has_tok:
            return "Partial Cloudflare config: CLOUDFLARE_API_TOKEN is missing."
        if has_tok and not has_acct:
            return "Partial Cloudflare config: CLOUDFLARE_ACCOUNT_ID is missing."
        if self.cloudflare_account_id.strip() or self.cloudflare_api_token.strip():
            if not (has_acct and has_tok):
                return "Placeholder Cloudflare credential ignored; configure real Render secrets."
        return None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
