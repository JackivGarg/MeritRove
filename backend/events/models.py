from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint

from backend.database import Base
from backend.platform.time import utc_now


class PlatformEvent(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("status in ('upcoming', 'past', 'cancelled')", name="ck_platform_event_status"),
        Index("ix_events_status_starts", "status", "starts_at"),
    )

    id = Column(Integer, primary_key=True)
    slug = Column(String(100), nullable=False, unique=True, index=True)
    title = Column(String(180), nullable=False)
    description = Column(Text, nullable=False, default="")
    event_type = Column(String(60), nullable=False, index=True)
    starts_at = Column(DateTime, nullable=False)
    ends_at = Column(DateTime, nullable=True)
    location = Column(String(180), nullable=True)
    is_virtual = Column(Boolean, nullable=False, default=False)
    status = Column(String(20), nullable=False, default="upcoming", index=True)
    created_by = Column(Integer, ForeignKey("candidates.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class EventRegistration(Base):
    __tablename__ = "event_registrations"
    __table_args__ = (
        UniqueConstraint("event_id", "candidate_id", name="uq_event_registration_candidate"),
        CheckConstraint("interest_status in ('interested', 'registered', 'cancelled')", name="ck_event_registration_status"),
    )

    id = Column(Integer, primary_key=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    interest_status = Column(String(20), nullable=False, default="interested")
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)
