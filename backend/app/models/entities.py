from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class SavedLocation(Base):
    __tablename__ = "saved_locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    admin1: Mapped[str | None] = mapped_column(String(120), nullable=True)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    country_code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    timezone_name: Mapped[str] = mapped_column(String(64), default="auto")
    is_preferred: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (Index("ix_saved_locations_preferred", "is_preferred"),)


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    preferred_city: Mapped[str] = mapped_column(String(120), default="Delhi")
    latitude: Mapped[float] = mapped_column(Float, default=28.6139)
    longitude: Mapped[float] = mapped_column(Float, default=77.2090)
    country_code: Mapped[str] = mapped_column(String(10), default="IN")
    occupation_lifestyle: Mapped[str] = mapped_column(String(80), default="office_commuter")
    work_schedule: Mapped[str] = mapped_column(String(80), default="09:00-18:00")
    school_schedule: Mapped[str | None] = mapped_column(String(80), nullable=True)
    commute_mode: Mapped[str] = mapped_column(String(40), default="private_car")
    daily_distance_km: Mapped[float] = mapped_column(Float, default=12.0)
    exercise_habit: Mapped[str] = mapped_column(String(40), default="morning_walk")
    home_ventilation: Mapped[str] = mapped_column(String(40), default="natural_windows")
    household_equipment_json: Mapped[str] = mapped_column(Text, default='["exhaust_fan"]')
    budget_preference: Mapped[str] = mapped_column(String(20), default="low")
    vulnerability_note: Mapped[str | None] = mapped_column(String(120), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DailyRoutine(Base):
    __tablename__ = "daily_routines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    aqi_context: Mapped[float | None] = mapped_column(Float, nullable=True)
    aqi_scale: Mapped[str] = mapped_column(String(60), default="us_aqi")
    intelligence_mode: Mapped[str] = mapped_column(String(30), default="deterministic")
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    activities: Mapped[list["RoutineActivity"]] = relationship(
        "RoutineActivity",
        back_populates="routine",
        cascade="all, delete-orphan",
        order_by="RoutineActivity.sort_order",
    )


class RoutineActivity(Base):
    __tablename__ = "routine_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    routine_id: Mapped[int] = mapped_column(ForeignKey("daily_routines.id", ondelete="CASCADE"), nullable=False)
    time_slot: Mapped[str] = mapped_column(String(30), nullable=False)
    period: Mapped[str] = mapped_column(String(20), nullable=False)  # morning, afternoon, evening
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    indoor_alternative: Mapped[str] = mapped_column(Text, nullable=False)
    safety_priority: Mapped[str] = mapped_column(String(20), default="normal")
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    routine: Mapped["DailyRoutine"] = relationship("DailyRoutine", back_populates="activities")

    __table_args__ = (Index("ix_routine_activities_routine_id", "routine_id"),)


class ImpactRecord(Base):
    __tablename__ = "impact_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    activity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    baseline_mode: Mapped[str] = mapped_column(String(40), nullable=False)
    chosen_mode: Mapped[str] = mapped_column(String(40), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, default=0.0)
    estimated_avoided_g_co2e: Mapped[float] = mapped_column(Float, default=0.0)
    notes: Mapped[str | None] = mapped_column(String(240), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (Index("ix_impact_records_recorded_at", "recorded_at"),)


class CommunityChallenge(Base):
    __tablename__ = "community_challenges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    target_actions: Mapped[int] = mapped_column(Integer, default=100)
    current_actions: Mapped[int] = mapped_column(Integer, default=0)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CommunityParticipation(Base):
    __tablename__ = "community_participation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    challenge_id: Mapped[int] = mapped_column(
        ForeignKey("community_challenges.id", ondelete="CASCADE"), nullable=False
    )
    region_label: Mapped[str] = mapped_column(String(80), default="Neighborhood")
    action_note: Mapped[str] = mapped_column(String(200), nullable=False)
    actions_count: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (Index("ix_community_participation_challenge_id", "challenge_id"),)


class EnvironmentalCache(Base):
    __tablename__ = "environmental_cache"

    cache_key: Mapped[str] = mapped_column(String(180), primary_key=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(80), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_environmental_cache_expires_at", "expires_at"),)
