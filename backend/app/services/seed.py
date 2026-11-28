from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import CommunityChallenge, SavedLocation, UserPreference

SAMPLE_CHALLENGES = [
    {
        "slug": "winter-school-carpool",
        "title": "Sample: Neighborhood School Carpool Week",
        "category": "clean_commute",
        "description": "Coordinate 3-family school carpools on high-smog mornings to cut gate-side idling and solo car trips.",
        "target_actions": 50,
        "current_actions": 0,
        "is_sample": True,
    },
    {
        "slug": "smoke-free-evening-home",
        "title": "Sample: Smoke-Free Winter Evening Pledge",
        "category": "indoor_clean_air",
        "description": "Skip indoor incense, candles, and open waste burning during temperature-inversion evenings.",
        "target_actions": 100,
        "current_actions": 0,
        "is_sample": True,
    },
    {
        "slug": "metro-bus-commute-swap",
        "title": "Sample: Two Transit Swaps Per Week",
        "category": "public_transit",
        "description": "Replace two solo car or two-wheeler commutes per week with Metro or public bus transit.",
        "target_actions": 75,
        "current_actions": 0,
        "is_sample": True,
    },
]


def seed_initial_data(db: Session) -> None:
    """Populate default preferences, starter location, and sample challenges if missing."""
    pref = db.execute(select(UserPreference)).scalars().first()
    if not pref:
        db.add(UserPreference())

    loc = db.execute(select(SavedLocation)).scalars().first()
    if not loc:
        db.add(
            SavedLocation(
                name="Delhi",
                admin1="Delhi",
                country="India",
                country_code="IN",
                latitude=28.6139,
                longitude=77.2090,
                timezone_name="Asia/Kolkata",
                is_preferred=True,
            )
        )

    existing_slugs = {row[0] for row in db.execute(select(CommunityChallenge.slug)).all()}
    for item in SAMPLE_CHALLENGES:
        if item["slug"] not in existing_slugs:
            db.add(CommunityChallenge(**item))

    db.commit()
