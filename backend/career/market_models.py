"""Reviewed, internal hiring-path records. No raw job scraping lives here."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.orm import relationship

from backend.database import Base


def _now() -> datetime:
    return datetime.now(UTC)


class CareerMarketSource(Base):
    __tablename__ = "career_market_sources"
    __table_args__ = (
        CheckConstraint("source_type in ('employer', 'university', 'ats', 'report', 'vendor')", name="ck_career_market_source_type"),
        CheckConstraint("access_status in ('pending', 'approved', 'rejected')", name="ck_career_market_source_access"),
        CheckConstraint("collection_adapter in ('none', 'greenhouse', 'lever', 'ashby')", name="ck_career_market_collection_adapter"),
        CheckConstraint("collection_rights_status in ('pending', 'approved', 'rejected')", name="ck_career_market_collection_rights"),
    )

    id = Column(Integer, primary_key=True)
    name = Column(Text, nullable=False)
    source_type = Column(String, nullable=False)
    url = Column(Text, nullable=False, unique=True)
    access_status = Column(String, nullable=False, default="pending")
    access_review_note = Column(Text, nullable=False, default="")
    collection_adapter = Column(String(24), nullable=False, default="none")
    collection_token = Column(String(120), nullable=True)
    collection_rights_status = Column(String(24), nullable=False, default="pending")
    collection_rights_note = Column(Text, nullable=False, default="")
    collection_rights_reference_url = Column(Text, nullable=True)
    collection_rights_reviewed_at = Column(DateTime(timezone=True), nullable=True)
    coverage_notes = Column(Text, nullable=False, default="")
    last_checked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    programmes = relationship("CareerHiringProgramme", back_populates="source")


class CareerHiringProgramme(Base):
    __tablename__ = "career_hiring_programmes"
    __table_args__ = (
        UniqueConstraint("source_id", "employer", "name", "edition", "channel", "campus_name", name="uq_career_programme_edition"),
        Index("uq_career_hiring_programmes_edition_scope", "source_id", "employer", "name", "edition", "channel", text("coalesce(campus_name, '')"), unique=True),
        Index("ix_career_hiring_programmes_published_close", "publication_status", "closes_at"),
        Index("ix_career_hiring_programmes_channel_role", "channel", "role_key"),
        CheckConstraint("channel in ('national_programme', 'campus', 'internship_programme')", name="ck_career_programme_channel"),
        CheckConstraint("publication_status in ('draft', 'published', 'expired')", name="ck_career_programme_publication"),
        CheckConstraint("pay_min is null or pay_min >= 0", name="ck_career_programme_pay_min"),
        CheckConstraint("pay_max is null or pay_max >= 0", name="ck_career_programme_pay_max"),
        CheckConstraint("pay_min is null or pay_max is null or pay_max >= pay_min", name="ck_career_programme_pay_order"),
    )

    id = Column(Integer, primary_key=True)
    source_id = Column(Integer, ForeignKey("career_market_sources.id"), nullable=False, index=True)
    employer = Column(Text, nullable=False)
    name = Column(Text, nullable=False)
    edition = Column(Text, nullable=False)
    channel = Column(String, nullable=False)
    employer_segment = Column(String, nullable=False, default="unknown")
    role_key = Column(String, nullable=True)
    campus_name = Column(Text, nullable=True)
    graduation_year = Column(Integer, nullable=True)
    eligibility_text = Column(Text, nullable=False, default="")
    assessment_text = Column(Text, nullable=False, default="")
    location = Column(Text, nullable=True)
    application_url = Column(Text, nullable=True)
    opens_at = Column(DateTime(timezone=True), nullable=True)
    closes_at = Column(DateTime(timezone=True), nullable=True)
    test_at = Column(DateTime(timezone=True), nullable=True)
    pay_min = Column(Numeric(14, 2), nullable=True)
    pay_max = Column(Numeric(14, 2), nullable=True)
    pay_currency = Column(String, nullable=False, default="INR")
    pay_basis = Column(String, nullable=True)
    publication_status = Column(String, nullable=False, default="draft")
    review_note = Column(Text, nullable=False, default="")
    verified_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_by = Column(Integer, ForeignKey("candidates.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    source = relationship("CareerMarketSource", back_populates="programmes")
