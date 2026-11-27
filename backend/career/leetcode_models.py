"""Candidate-owned public LeetCode profile evidence for the Career area."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint

from backend.database import Base
from backend.platform.time import utc_now


class CandidateLeetCodeProfile(Base):
    """One connected public LeetCode account per candidate.

    The verification code is stored as a hash only. A candidate proves control
    of the public profile by temporarily placing that code in their bio.
    """

    __tablename__ = "candidate_leetcode_profiles"
    __table_args__ = (
        UniqueConstraint("candidate_id", name="uq_candidate_leetcode_profile_candidate"),
        UniqueConstraint("username", name="uq_candidate_leetcode_profile_username"),
    )

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    username = Column(String(64), nullable=False, index=True)
    is_verified = Column(Boolean, nullable=False, default=False, index=True)
    verification_code_hash = Column(String(64), nullable=True)
    verification_expires_at = Column(DateTime, nullable=True)
    last_synced_at = Column(DateTime, nullable=True, index=True)
    last_source_error = Column(String(500), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class LeetCodeProfileSnapshot(Base):
    """An immutable, explainable snapshot of public LeetCode data."""

    __tablename__ = "leetcode_profile_snapshots"
    __table_args__ = (
        UniqueConstraint("profile_id", "source_fingerprint", name="uq_leetcode_snapshot_fingerprint"),
        CheckConstraint("profile_score >= 0 and profile_score <= 100", name="ck_leetcode_profile_score"),
        Index("ix_leetcode_snapshot_profile_generated", "profile_id", "generated_at"),
        Index("ix_leetcode_snapshot_candidate_generated", "candidate_id", "generated_at"),
    )

    id = Column(Integer, primary_key=True)
    profile_id = Column(Integer, ForeignKey("candidate_leetcode_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    source_fingerprint = Column(String(64), nullable=False, index=True)
    profile_score = Column(Float, nullable=False)
    score_confidence = Column(String(20), nullable=False, default="low")
    total_solved = Column(Integer, nullable=False, default=0)
    easy_solved = Column(Integer, nullable=False, default=0)
    medium_solved = Column(Integer, nullable=False, default=0)
    hard_solved = Column(Integer, nullable=False, default=0)
    acceptance_rate = Column(Float, nullable=True)
    current_streak = Column(Integer, nullable=False, default=0)
    longest_streak = Column(Integer, nullable=False, default=0)
    active_days = Column(Integer, nullable=False, default=0)
    profile_json = Column(Text, nullable=False, default="{}")
    analytics_json = Column(Text, nullable=False, default="{}")
    generated_at = Column(DateTime, nullable=False, default=utc_now)


class LeetCodePatternSnapshot(Base):
    __tablename__ = "leetcode_pattern_snapshots"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "pattern_key", name="uq_leetcode_pattern_snapshot_key"),
        CheckConstraint("score >= 0 and score <= 100", name="ck_leetcode_pattern_score"),
    )

    id = Column(Integer, primary_key=True)
    snapshot_id = Column(Integer, ForeignKey("leetcode_profile_snapshots.id", ondelete="CASCADE"), nullable=False, index=True)
    pattern_key = Column(String(80), nullable=False)
    label = Column(String(120), nullable=False)
    status = Column(String(24), nullable=False, default="unexplored", index=True)
    score = Column(Float, nullable=False, default=0)
    evidence_count = Column(Integer, nullable=False, default=0)
    recent_failure_count = Column(Integer, nullable=False, default=0)
    explanation = Column(String(500), nullable=False)


class LeetCodeRecommendation(Base):
    __tablename__ = "leetcode_recommendations"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "position", name="uq_leetcode_recommendation_position"),
    )

    id = Column(Integer, primary_key=True)
    snapshot_id = Column(Integer, ForeignKey("leetcode_profile_snapshots.id", ondelete="CASCADE"), nullable=False, index=True)
    position = Column(Integer, nullable=False)
    kind = Column(String(40), nullable=False, default="pattern")
    title = Column(String(240), nullable=False)
    question_id = Column(String(120), nullable=True)
    difficulty = Column(String(24), nullable=True)
    reason = Column(String(600), nullable=False)
    action = Column(String(300), nullable=False)
