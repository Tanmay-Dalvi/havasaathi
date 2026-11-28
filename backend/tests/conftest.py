import sys
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.v1 import routes as v1_routes  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.core.security import rate_limiter  # noqa: E402
from app.database.session import Base, get_db  # noqa: E402
from app.intelligence.orchestrator import AIOrchestrator  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import seed_initial_data  # noqa: E402


@pytest.fixture()
def db_session() -> Generator[Session]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    seed_initial_data(session)
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient]:
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    rate_limiter.reset()
    original_orchestrator = v1_routes.ai_orchestrator
    v1_routes.ai_orchestrator = AIOrchestrator(
        settings=Settings(
            _env_file=None,  # type: ignore[call-arg]
            gemini_api_key="",
            cloudflare_account_id="",
            cloudflare_api_token="",
        )
    )
    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as tc:
            yield tc
    finally:
        app.dependency_overrides.clear()
        v1_routes.ai_orchestrator = original_orchestrator
        rate_limiter.reset()


def sample_open_meteo_aq(pm25: float = 165.0, us_aqi: int = 230) -> dict:
    times = [f"2026-11-28T{h:02d}:00" for h in range(24)] + [f"2026-11-29T{h:02d}:00" for h in range(24)]
    pm25_series = [max(40.0, pm25 - (h % 8) * 10.0) for h in range(48)]
    pm10_series = [v + 25.0 for v in pm25_series]
    no2_series = [45.0 for _ in range(48)]
    o3_series = [35.0 for _ in range(48)]
    co_series = [1200.0 for _ in range(48)]
    so2_series = [18.0 for _ in range(48)]
    us_series = [max(80, us_aqi - (h % 8) * 12) for h in range(48)]
    eu_series = [95 for _ in range(48)]
    return {
        "current": {
            "time": "2026-11-28T20:00",
            "pm2_5": pm25,
            "pm10": pm25 + 30.0,
            "nitrogen_dioxide": 52.0,
            "ozone": 28.0,
            "carbon_monoxide": 1400.0,
            "sulphur_dioxide": 20.0,
            "us_aqi": us_aqi,
            "european_aqi": 110,
        },
        "hourly": {
            "time": times,
            "pm2_5": pm25_series,
            "pm10": pm10_series,
            "nitrogen_dioxide": no2_series,
            "ozone": o3_series,
            "carbon_monoxide": co_series,
            "sulphur_dioxide": so2_series,
            "us_aqi": us_series,
            "european_aqi": eu_series,
        },
    }


def sample_open_meteo_weather() -> dict:
    return {
        "current": {
            "temperature_2m": 12.5,
            "relative_humidity_2m": 76.0,
            "wind_speed_10m": 4.2,
        }
    }
