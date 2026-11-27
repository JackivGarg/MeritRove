"""Canonical, source-scoped observations. Raw job descriptions are not persisted."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB

from backend.database import Base


def _now() -> datetime:
    return datetime.now(UTC)


DOCUMENT = JSON().with_variant(JSONB(), "postgresql")


class CareerMarketCollectionRun(Base):
    __tablename__ = "career_market_collection_runs"
    __table_args__ = (
        CheckConstraint("status in ('running', 'succeeded', 'failed')", name="ck_career_market_run_status"),
        UniqueConstraint("source_id", "run_key", name="uq_career_market_run_source_key"),
        Index("ix_career_market_runs_source_started", "source_id", "started_at"),
    )

    id = Column(Integer, primary_key=True)
    source_id = Column(Integer, ForeignKey("career_market_sources.id"), nullable=False, index=True)
    run_key = Column(String(80), nullable=False)
    adapter = Column(String(24), nullable=False)
    status = Column(String(16), nullable=False, default="running")
    discovered_count = Column(Integer, nullable=False, default=0)
    created_count = Column(Integer, nullable=False, default=0)
    changed_count = Column(Integer, nullable=False, default=0)
    closed_count = Column(Integer, nullable=False, default=0)
    error = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class CareerMarketPosting(Base):
    __tablename__ = "career_market_postings"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id", name="uq_career_market_posting_source_external"),
        CheckConstraint("experience_band in ('entry', 'intern', 'other', 'unknown')", name="ck_career_market_posting_experience"),
        CheckConstraint("employment_type in ('full_time', 'internship', 'other', 'unknown')", name="ck_career_market_posting_employment"),
        Index("ix_career_market_postings_segment", "role_key", "country_code", "experience_band", "employment_type", "closed_at"),
        Index("ix_career_market_postings_source_seen", "source_id", "last_seen_at"),
    )

    id = Column(Integer, primary_key=True)
    source_id = Column(Integer, ForeignKey("career_market_sources.id"), nullable=False, index=True)
    external_id = Column(String(120), nullable=False)
    employer = Column(String(180), nullable=False)
    title = Column(String(300), nullable=False)
    role_key = Column(String(80), nullable=True)
    role_mapping_version = Column(String(60), nullable=False, default="title-v1")
    location_text = Column(String(300), nullable=False, default="")
    country_code = Column(String(2), nullable=True)
    experience_band = Column(String(16), nullable=False, default="unknown")
    employment_type = Column(String(16), nullable=False, default="unknown")
    official_url = Column(Text, nullable=False)
    fingerprint = Column(String(64), nullable=False)
    description_hash = Column(String(64), nullable=False)
    description_present = Column(Boolean, nullable=False, default=False)
    first_seen_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    last_seen_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    closed_at = Column(DateTime(timezone=True), nullable=True)


class CareerMarketPostingChange(Base):
    __tablename__ = "career_market_posting_changes"
    __table_args__ = (
        CheckConstraint("change_kind in ('created', 'changed', 'closed', 'reopened')", name="ck_career_market_change_kind"),
        Index("ix_career_market_changes_posting_observed", "posting_id", "observed_at"),
    )

    id = Column(Integer, primary_key=True)
    posting_id = Column(Integer, ForeignKey("career_market_postings.id", ondelete="CASCADE"), nullable=False, index=True)
    run_id = Column(Integer, ForeignKey("career_market_collection_runs.id"), nullable=False, index=True)
    change_kind = Column(String(16), nullable=False)
    changed_fields_json = Column(DOCUMENT, nullable=False, default=list)
    observed_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class CareerMarketSkillMention(Base):
    __tablename__ = "career_market_skill_mentions"
    __table_args__ = (
        UniqueConstraint("posting_id", "skill_key", name="uq_career_market_skill_posting_key"),
        CheckConstraint("review_status in ('pending', 'approved', 'rejected')", name="ck_career_market_skill_review"),
        Index("ix_career_market_skills_key_status", "skill_key", "review_status"),
    )

    id = Column(Integer, primary_key=True)
    posting_id = Column(Integer, ForeignKey("career_market_postings.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_key = Column(String(100), nullable=False)
    matched_alias = Column(String(100), nullable=False)
    extraction_version = Column(String(60), nullable=False)
    review_status = Column(String(16), nullable=False, default="pending")
    review_note = Column(Text, nullable=False, default="")
    reviewer_id = Column(Integer, ForeignKey("candidates.id"), nullable=True, index=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)


class CareerMarketPayObservation(Base):
    __tablename__ = "career_market_pay_observations"
    __table_args__ = (
        UniqueConstraint("posting_id", name="uq_career_market_pay_posting"),
        CheckConstraint("minimum >= 0 and maximum >= minimum", name="ck_career_market_pay_range"),
        CheckConstraint("period in ('annual', 'monthly', 'hourly')", name="ck_career_market_pay_period"),
        CheckConstraint("basis in ('base', 'gross', 'ctc', 'stipend', 'unspecified')", name="ck_career_market_pay_basis"),
        CheckConstraint("review_status in ('pending', 'approved', 'rejected')", name="ck_career_market_pay_review"),
        Index("ix_career_market_pay_scope", "currency", "period", "basis", "review_status"),
    )

    id = Column(Integer, primary_key=True)
    posting_id = Column(Integer, ForeignKey("career_market_postings.id", ondelete="CASCADE"), nullable=False, index=True)
    minimum = Column(Numeric(14, 2), nullable=False)
    maximum = Column(Numeric(14, 2), nullable=False)
    currency = Column(String(3), nullable=False)
    period = Column(String(12), nullable=False)
    basis = Column(String(16), nullable=False)
    review_status = Column(String(16), nullable=False, default="pending")
    review_note = Column(Text, nullable=False, default="")
    reviewer_id = Column(Integer, ForeignKey("candidates.id"), nullable=True, index=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)


class CareerMarketExtractionAudit(Base):
    __tablename__ = "career_market_extraction_audits"
    __table_args__ = (
        CheckConstraint("true_positive >= 0 and false_positive >= 0 and false_negative >= 0", name="ck_career_market_audit_counts"),
        Index("ix_career_market_audits_segment", "role_key", "skill_key", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    role_key = Column(String(80), nullable=False)
    skill_key = Column(String(100), nullable=False)
    extraction_version = Column(String(60), nullable=False)
    true_positive = Column(Integer, nullable=False)
    false_positive = Column(Integer, nullable=False)
    false_negative = Column(Integer, nullable=False)
    reviewer_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    note = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class CareerMarketClaim(Base):
    __tablename__ = "career_market_claims"
    __table_args__ = (
        CheckConstraint("claim_type in ('skill_share', 'pay_range')", name="ck_career_market_claim_type"),
        CheckConstraint("status in ('published', 'revoked')", name="ck_career_market_claim_status"),
        Index("ix_career_market_claims_scope", "role_key", "country_code", "experience_band", "employment_type", "claim_type", "status"),
    )

    id = Column(Integer, primary_key=True)
    claim_type = Column(String(16), nullable=False)
    role_key = Column(String(80), nullable=False)
    country_code = Column(String(2), nullable=False)
    experience_band = Column(String(16), nullable=False)
    employment_type = Column(String(16), nullable=False)
    skill_key = Column(String(100), nullable=True)
    pay_period = Column(String(12), nullable=True)
    pay_basis = Column(String(16), nullable=True)
    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)
    posting_count = Column(Integer, nullable=False)
    employer_count = Column(Integer, nullable=False)
    numerator = Column(Integer, nullable=False)
    payload_json = Column(DOCUMENT, nullable=False)
    quality_json = Column(DOCUMENT, nullable=False)
    source_panel_hash = Column(String(64), nullable=False)
    status = Column(String(16), nullable=False, default="published")
    reviewer_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    published_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    valid_until = Column(DateTime(timezone=True), nullable=False)
    revoke_note = Column(Text, nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
