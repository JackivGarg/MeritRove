"""Durable candidate-owned state for the evidence-led weekly roadmap pilot."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB

from backend.database import Base


def _now() -> datetime:
    return datetime.now(UTC)


JSON_DOCUMENT = JSON().with_variant(JSONB(), "postgresql")


class CareerDiagnostic(Base):
    __tablename__ = "career_diagnostics"
    __table_args__ = (
        UniqueConstraint("candidate_id", "role_key", "pack_version", name="uq_career_diagnostic_candidate_pack"),
        Index("ix_career_diagnostics_candidate_created", "candidate_id", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    role_key = Column(String(80), nullable=False)
    pack_version = Column(String(80), nullable=False)
    answers_json = Column(JSON_DOCUMENT, nullable=False, default=dict)
    score_json = Column(JSON_DOCUMENT, nullable=False, default=dict)
    microtask_response = Column(Text, nullable=False)
    project_context = Column(Text, nullable=False, default="")
    project_url = Column(Text, nullable=True)
    needs_review = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)


class CareerCompetencyState(Base):
    __tablename__ = "career_competency_states"
    __table_args__ = (
        UniqueConstraint("candidate_id", "role_key", "competency_key", name="uq_career_competency_candidate_role_key"),
        CheckConstraint("level in ('unassessed', 'introduced', 'practiced', 'applied', 'demonstrated')", name="ck_career_competency_level"),
    )

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    role_key = Column(String(80), nullable=False)
    competency_key = Column(String(100), nullable=False)
    level = Column(String(24), nullable=False, default="unassessed")
    evidence_origin = Column(String(32), nullable=False, default="none")
    evidence_ref = Column(String(160), nullable=True)
    last_evidence_at = Column(DateTime(timezone=True), nullable=True)
    review_due_at = Column(DateTime(timezone=True), nullable=True)
    version = Column(Integer, nullable=False, default=1)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)


class CareerWeeklyPlan(Base):
    __tablename__ = "career_weekly_plans"
    __table_args__ = (
        UniqueConstraint("candidate_id", "week_start", name="uq_career_weekly_plan_candidate_week"),
        CheckConstraint("status in ('active', 'submitted', 'needs_revision', 'verified', 'blocked', 'superseded')", name="ck_career_weekly_plan_status"),
        Index("ix_career_weekly_plans_candidate_updated", "candidate_id", "updated_at"),
    )

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    career_plan_id = Column(Integer, ForeignKey("career_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    week_start = Column(Date, nullable=False)
    role_key = Column(String(80), nullable=False)
    pack_version = Column(String(80), nullable=False)
    competency_key = Column(String(100), nullable=False)
    task_key = Column(String(100), nullable=False)
    task_snapshot_json = Column(JSON_DOCUMENT, nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(String(24), nullable=False, default="active")
    feedback_flag = Column(String(32), nullable=True)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)


class CareerWeeklySubmission(Base):
    __tablename__ = "career_weekly_submissions"
    __table_args__ = (
        UniqueConstraint("weekly_plan_id", "revision", name="uq_career_weekly_submission_revision"),
        UniqueConstraint("candidate_id", "idempotency_key", name="uq_career_weekly_submission_idempotency"),
        CheckConstraint("status in ('submitted', 'needs_revision', 'verified')", name="ck_career_weekly_submission_status"),
        Index("ix_career_weekly_submissions_status_created", "status", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    weekly_plan_id = Column(Integer, ForeignKey("career_weekly_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    revision = Column(Integer, nullable=False)
    idempotency_key = Column(String(80), nullable=False)
    artifact_url = Column(Text, nullable=False)
    commit_sha = Column(String(64), nullable=True)
    explanation = Column(Text, nullable=False)
    verification_answer = Column(Text, nullable=False)
    status = Column(String(24), nullable=False, default="submitted")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)


class CareerWeeklyAssessment(Base):
    __tablename__ = "career_weekly_assessments"
    __table_args__ = (
        UniqueConstraint("submission_id", name="uq_career_weekly_assessment_submission"),
        CheckConstraint("decision in ('verified', 'needs_revision')", name="ck_career_weekly_assessment_decision"),
    )

    id = Column(Integer, primary_key=True)
    submission_id = Column(Integer, ForeignKey("career_weekly_submissions.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    decision = Column(String(24), nullable=False)
    rubric_json = Column(JSON_DOCUMENT, nullable=False)
    feedback = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class CareerLearningEvent(Base):
    __tablename__ = "career_learning_events"
    __table_args__ = (Index("ix_career_learning_events_candidate_created", "candidate_id", "created_at"),)

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    weekly_plan_id = Column(Integer, ForeignKey("career_weekly_plans.id", ondelete="SET NULL"), nullable=True, index=True)
    event_type = Column(String(40), nullable=False)
    payload_json = Column(JSON_DOCUMENT, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
