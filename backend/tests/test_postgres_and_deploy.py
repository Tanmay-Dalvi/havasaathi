from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.core.config import PROJECT_ROOT, Settings, normalize_database_url
from app.database.session import Base, build_engine
from app.models import entities  # noqa: F401


def test_database_url_normalization_sqlite_and_neon():
    # Local SQLite relative path resolves against repo root
    assert normalize_database_url("sqlite:///./data/hawasaathi.db") == (
        f"sqlite:///{(PROJECT_ROOT / 'data' / 'hawasaathi.db').resolve()}"
    )

    # Neon / Render postgres:// scheme upgraded to postgresql+psycopg:// + sslmode=require
    neon_raw = "postgres://neondb_owner:secret@ep-frosty-pooler.us-east-2.aws.neon.tech/neondb"
    normalized = normalize_database_url(neon_raw)
    assert normalized.startswith("postgresql+psycopg://")
    assert "sslmode=require" in normalized

    # Existing Neon query params preserved
    neon_qs = "postgresql://user:pass@ep-frosty-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    norm_qs = normalize_database_url(neon_qs)
    assert norm_qs.startswith("postgresql+psycopg://")
    assert "sslmode=require" in norm_qs
    assert "channel_binding=require" in norm_qs

    # Localhost Postgres does not force sslmode=require
    local_pg = normalize_database_url("postgresql://postgres:postgres@localhost:5432/hawasaathi")
    assert local_pg == "postgresql+psycopg://postgres:postgres@localhost:5432/hawasaathi"


def test_postgresql_engine_pooling_and_ddl_compilation():
    pg_url = normalize_database_url("postgresql://user:pass@ep-test-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require")
    pg_engine = build_engine(pg_url)
    try:
        assert pg_engine.dialect.name == "postgresql"
        assert pg_engine.pool._pre_ping is True  # type: ignore[attr-defined]
        assert pg_engine.pool._recycle == 270  # type: ignore[attr-defined]

        # Compile every ORM table DDL against PostgreSQL dialect to guarantee portable types/indexes
        dialect = postgresql.dialect()
        compiled_tables = []
        for table in Base.metadata.sorted_tables:
            ddl = str(CreateTable(table).compile(dialect=dialect))
            assert "CREATE TABLE" in ddl
            compiled_tables.append(table.name)

        expected = {
            "saved_locations",
            "user_preferences",
            "daily_routines",
            "routine_activities",
            "impact_records",
            "community_challenges",
            "community_participation",
            "environmental_cache",
        }
        assert expected.issubset(set(compiled_tables))
    finally:
        pg_engine.dispose()


def test_settings_db_backend_flags():
    s_sqlite = Settings(_env_file=None, database_url="sqlite:///./data/test.db")  # type: ignore[call-arg]
    assert s_sqlite.is_sqlite is True
    assert s_sqlite.is_postgres is False

    s_pg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgres://user:pass@ep-pooler.aws.neon.tech/neondb",
    )
    assert s_pg.is_sqlite is False
    assert s_pg.is_postgres is True
