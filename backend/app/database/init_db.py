"""Idempotent database schema initialization and starter-data seeding CLI."""

from app.database.session import SessionLocal, init_db
from app.services.seed import seed_initial_data


def bootstrap_database() -> None:
    init_db()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()


if __name__ == "__main__":
    bootstrap_database()
    print("HawaSaathi database schema verified and seeded.")
