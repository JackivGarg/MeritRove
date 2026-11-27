"""Candidate-owned, public GitHub portfolio evidence for the Career area."""

from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text

from backend.database import Base
from backend.platform.time import utc_now


class CandidateGitHubProfile(Base):
    """One public GitHub account selected by each candidate.

    ``github_user_id`` is GitHub's stable numeric account identifier. Usernames
    can change, so the service verifies this identifier on every refresh.
    """

    __tablename__ = "candidate_github_profiles"
    __table_args__ = (
        UniqueConstraint("candidate_id", name="uq_candidate_github_profile_candidate"),
        Index(
            "uq_candidate_github_profiles_verified_user",
            "github_user_id",
            unique=True,
            postgresql_where=text("is_verified"),
            sqlite_where=text("is_verified"),
        ),
    )

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False)
    github_user_id = Column(String(40), nullable=False, index=True)
    username = Column(String(39), nullable=False, index=True)
    is_verified = Column(Boolean, nullable=False, default=False, index=True)
    verification_code_hash = Column(String(64), nullable=True)
    verification_expires_at = Column(DateTime, nullable=True)
    last_synced_at = Column(DateTime, nullable=True, index=True)
    last_source_error = Column(String(500), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class GitHubProfileSnapshot(Base):
    """An immutable, explainable snapshot of public GitHub metadata."""

    __tablename__ = "github_profile_snapshots"
    __table_args__ = (
        UniqueConstraint("profile_id", "source_fingerprint", name="uq_github_snapshot_fingerprint"),
        CheckConstraint("profile_score >= 0 and profile_score <= 100", name="ck_github_profile_score"),
        Index("ix_github_snapshot_profile_generated", "profile_id", "generated_at"),
        Index("ix_github_snapshot_candidate_generated", "candidate_id", "generated_at"),
    )

    id = Column(Integer, primary_key=True)
    profile_id = Column(Integer, ForeignKey("candidate_github_profiles.id", ondelete="CASCADE"), nullable=False)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False)
    source_fingerprint = Column(String(64), nullable=False)
    profile_score = Column(Float, nullable=False)
    score_confidence = Column(String(20), nullable=False, default="low")
    public_repo_count = Column(Integer, nullable=False, default=0)
    original_repo_count = Column(Integer, nullable=False, default=0)
    active_repo_count = Column(Integer, nullable=False, default=0)
    total_stars = Column(Integer, nullable=False, default=0)
    total_forks = Column(Integer, nullable=False, default=0)
    profile_json = Column(Text, nullable=False, default="{}")
    analytics_json = Column(Text, nullable=False, default="{}")
    generated_at = Column(DateTime, nullable=False, default=utc_now)


class GitHubRecommendation(Base):
    __tablename__ = "github_recommendations"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "position", name="uq_github_recommendation_position"),
    )

    id = Column(Integer, primary_key=True)
    snapshot_id = Column(Integer, ForeignKey("github_profile_snapshots.id", ondelete="CASCADE"), nullable=False, index=True)
    position = Column(Integer, nullable=False)
    component_key = Column(String(80), nullable=False)
    title = Column(String(240), nullable=False)
    reason = Column(String(600), nullable=False)
    action = Column(String(300), nullable=False)
