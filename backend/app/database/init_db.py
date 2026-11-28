"""Idempotent database schema initialization and starter-data seeding helper."""

import logging

from app.core.logging import configure_logging
from app.database.session import SessionLocal, init_db
from app.services.seed import seed_initial_data

logger = logging.getLogger("hawasaathi.database")


def bootstrap_database() -> None:
    """Create missing database tables and ensure starter seed records exist."""
    init_db()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()


if __name__ == "__main__":
    configure_logging()
    bootstrap_database()
    logger.info("HawaSaathi database schema verified and seeded.")
