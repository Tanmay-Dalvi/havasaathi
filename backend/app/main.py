import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.routes import router as v1_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import SecurityAndSizeLimitMiddleware
from app.database.session import SessionLocal, init_db
from app.services.seed import seed_initial_data


def create_app() -> FastAPI:
    settings = get_settings()
    logger = configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if settings.environment == "production" and settings.is_sqlite:
            logger.warning(
                "Production environment is using SQLite; configure a managed PostgreSQL DATABASE_URL for persistent cloud hosting."
            )

        # Bounded retry accommodates Neon free-tier compute wakeup on cold start.
        for attempt in range(1, 4):
            try:
                init_db()
                db = SessionLocal()
                try:
                    seed_initial_data(db)
                finally:
                    db.close()
                break
            except SQLAlchemyError as exc:
                logger.warning("Database initialization attempt %s failed (%s)", attempt, type(exc).__name__)
                if attempt == 3:
                    logger.error("Database unavailable at startup; continuing in degraded readiness state.")
                else:
                    await asyncio.sleep(attempt)

        logger.info("HawaSaathi backend initialized (env=%s, db_backend=%s)", settings.environment, "postgres" if settings.is_postgres else "sqlite")
        yield

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/api/docs" if settings.environment != "production" else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )
    app.add_middleware(SecurityAndSizeLimitMiddleware, max_body_bytes=settings.max_request_body_bytes)

    @app.exception_handler(SQLAlchemyError)
    async def _safe_db_exception(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("Database error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content={"detail": "Database is temporarily unavailable. Please retry shortly."},
        )

    @app.exception_handler(Exception)
    async def _safe_unhandled_exception(_request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred. Please retry."},
        )

    app.include_router(v1_router)
    return app


app = create_app()
