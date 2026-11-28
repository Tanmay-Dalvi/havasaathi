from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import CommunityChallenge, CommunityParticipation
from app.schemas.features import (
    CommunityActionLogOut,
    CommunityChallengeOut,
    CommunityJoinRequest,
    CommunityListResponse,
)

_SAMPLE_CHALLENGE_NOTICE = "Seeded starter template; counters increment only when you log local actions."
_PRIVACY_NOTICE = (
    "Neighborhood challenge entries store only coarse zone labels and action counts — "
    "never precise home addresses, GPS coordinates, or personal identifiers."
)


def serialize_challenge(row: CommunityChallenge) -> CommunityChallengeOut:
    """Convert a CommunityChallenge ORM row to its API schema."""
    return CommunityChallengeOut(
        id=row.id,
        slug=row.slug,
        title=row.title,
        category=row.category,
        description=row.description,
        target_actions=row.target_actions,
        current_actions=row.current_actions,
        is_sample=row.is_sample,
        sample_notice=_SAMPLE_CHALLENGE_NOTICE if row.is_sample else None,
    )


def list_community_challenges(db: Session) -> CommunityListResponse:
    """List community challenges and the 10 most recent coarse neighborhood logs."""
    challenges = db.execute(select(CommunityChallenge).order_by(CommunityChallenge.id)).scalars().all()
    logs = (
        db.execute(
            select(CommunityParticipation).order_by(CommunityParticipation.created_at.desc()).limit(10)
        )
        .scalars()
        .all()
    )
    return CommunityListResponse(
        challenges=[serialize_challenge(row) for row in challenges],
        recent_local_actions=[
            CommunityActionLogOut(
                id=item.id,
                challenge_id=item.challenge_id,
                region_label=item.region_label,
                action_note=item.action_note,
                actions_count=item.actions_count,
                created_at=item.created_at.isoformat(),
            )
            for item in logs
        ],
        privacy_notice=_PRIVACY_NOTICE,
    )


def join_community_challenge(db: Session, payload: CommunityJoinRequest) -> CommunityChallengeOut:
    """Record a coarse-location neighborhood clean-air action toward a challenge."""
    challenge = db.get(CommunityChallenge, payload.challenge_id)
    if challenge is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Community challenge not found.")

    entry = CommunityParticipation(
        challenge_id=challenge.id,
        region_label=payload.region_label,
        action_note=payload.action_note,
        actions_count=payload.actions_count,
    )
    challenge.current_actions += payload.actions_count
    db.add(entry)
    db.commit()
    db.refresh(challenge)
    return serialize_challenge(challenge)
