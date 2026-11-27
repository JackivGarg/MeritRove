"""Candidate-owned proof-of-work records for Career Missions.

Mission templates remain curated Python data for the local prototype.  Once a
candidate claims one, the instructions and delivery contract are snapshotted so
later catalog edits cannot rewrite historical proof.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import relationship

from backend.database import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class CareerMissionAssignment(Base):
    __tablename__ = "career_mission_assignments"
    __table_args__ = (
        Index(
            "uq_career_mission_assignments_candidate_active",
            "candidate_id",
            unique=True,
            postgresql_where=text("status in ('assigned', 'in_progress')"),
            sqlite_where=text("status in ('assigned', 'in_progress')"),
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("career_plans.id", ondelete="SET NULL"), nullable=True, index=True)
    mission_key = Column(String(100), nullable=False, index=True)
    track = Column(String(80), nullable=False, index=True)
    title = Column(String(220), nullable=False)
    competency = Column(String(180), nullable=False)
    duration_days = Column(Integer, nullable=False)
    status = Column(String(24), nullable=False, default="assigned", index=True)
    instructions_json = Column(Text, nullable=False, default="[]")
    contract_json = Column(Text, nullable=False, default="{}")
    started_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, index=True)
    due_at = Column(DateTime(timezone=True), nullable=False, index=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)

    submission = relationship("CareerMissionSubmission", back_populates="assignment", uselist=False, cascade="all, delete-orphan")


class CareerMissionSubmission(Base):
    __tablename__ = "career_mission_submissions"
    __table_args__ = (UniqueConstraint("assignment_id", name="uq_career_mission_submission_assignment"),)

    id = Column(Integer, primary_key=True, index=True)
    assignment_id = Column(Integer, ForeignKey("career_mission_assignments.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    repository_url = Column(String(700), nullable=False)
    commit_sha = Column(String(64), nullable=False)
    deployment_url = Column(String(700), nullable=True)
    demo_url = Column(String(700), nullable=True)
    reflection = Column(Text, nullable=False, default="")
    declared_files_json = Column(Text, nullable=False, default="[]")
    verification_state = Column(String(32), nullable=False, default="needs_attention", index=True)
    verification_json = Column(Text, nullable=False, default="{}")
    is_public = Column(Boolean, nullable=False, default=True, index=True)
    submitted_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)

    assignment = relationship("CareerMissionAssignment", back_populates="submission")
    reviews = relationship("CareerMissionPeerReview", back_populates="submission", cascade="all, delete-orphan")


class CareerMissionPeerReview(Base):
    __tablename__ = "career_mission_peer_reviews"
    __table_args__ = (UniqueConstraint("submission_id", "reviewer_id", name="uq_career_mission_peer_review"),)

    id = Column(Integer, primary_key=True, index=True)
    submission_id = Column(Integer, ForeignKey("career_mission_submissions.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    signal = Column(String(32), nullable=False, default="working")
    comment = Column(String(1000), nullable=False)
    is_qualified = Column(Boolean, nullable=False, default=False, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)

    submission = relationship("CareerMissionSubmission", back_populates="reviews")


class CareerProofProfile(Base):
    __tablename__ = "career_proof_profiles"
    __table_args__ = (UniqueConstraint("candidate_id", name="uq_career_proof_profile_candidate"),)

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    headline = Column(String(240), nullable=False, default="")
    is_public = Column(Boolean, nullable=False, default=False, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)
