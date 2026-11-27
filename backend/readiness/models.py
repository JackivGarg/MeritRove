from sqlalchemy import CheckConstraint, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint

from backend.database import Base
from backend.platform.time import utc_now


class PlacementReadinessSnapshot(Base):
    __tablename__ = "placement_readiness_snapshots"
    __table_args__ = (
        CheckConstraint("overall_score is null or (overall_score >= 0 and overall_score <= 100)", name="ck_readiness_overall_score"),
        CheckConstraint("confidence in ('not_enough_evidence', 'low', 'medium', 'high')", name="ck_readiness_confidence"),
        Index("ix_readiness_candidate_generated", "candidate_id", "generated_at"),
    )

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    overall_score = Column(Float, nullable=True)
    confidence = Column(String(30), nullable=False)
    evidence_count = Column(Integer, nullable=False, default=0)
    source_fingerprint = Column(String(64), nullable=False, index=True)
    evidence_json = Column(Text, nullable=False, default="{}")
    recommendation_json = Column(Text, nullable=False, default="{}")
    algorithm_version = Column(String(40), nullable=False, default="readiness-v1")
    evidence_cutoff_at = Column(DateTime, nullable=False, default=utc_now)
    generated_at = Column(DateTime, nullable=False, default=utc_now)


class PlacementReadinessDimension(Base):
    __tablename__ = "placement_readiness_dimensions"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "dimension_key", name="uq_readiness_snapshot_dimension"),
        CheckConstraint("score is null or (score >= 0 and score <= 100)", name="ck_readiness_dimension_score"),
    )

    id = Column(Integer, primary_key=True)
    snapshot_id = Column(Integer, ForeignKey("placement_readiness_snapshots.id", ondelete="CASCADE"), nullable=False, index=True)
    dimension_key = Column(String(40), nullable=False)
    score = Column(Float, nullable=True)
    evidence_count = Column(Integer, nullable=False, default=0)
    explanation = Column(String(500), nullable=False)
