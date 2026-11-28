from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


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
    ai_timeout_seconds: float = Field(default=8.0, ge=2.0, le=45.0)
    air_quality_cache_ttl_seconds: int = Field(default=900, ge=60, le=7200)
    geocoding_cache_ttl_seconds: int = Field(default=86400, ge=300, le=604800)
    max_request_body_bytes: int = Field(default=65536, ge=1024, le=1048576)

    @field_validator("database_url", mode="before")
    @classmethod
    def _resolve_relative_sqlite_url(cls, value: str) -> str:
        if isinstance(value, str) and value.startswith("sqlite:///./"):
            rel = value.removeprefix("sqlite:///./")
            return f"sqlite:///{(PROJECT_ROOT / rel).resolve()}"
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def cloudflare_configured(self) -> bool:
        return bool(self.cloudflare_account_id.strip() and self.cloudflare_api_token.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
