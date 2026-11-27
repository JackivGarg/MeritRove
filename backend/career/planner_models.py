"""Persistent, candidate-owned records for the Career Direction Planner."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.database import Base


class CareerPlan(Base):
    __tablename__ = "career_plans"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    goal_mode = Column(String(24), nullable=False, index=True)
    target_role_key = Column(String(80), nullable=False, index=True)
    target_role_label = Column(String(180), nullable=False)
    target_date = Column(Date, nullable=False, index=True)
    location = Column(String(140), nullable=True)
    work_preference = Column(String(24), nullable=False, default="any")
    weekly_hours = Column(Integer, nullable=False)
    desired_salary_amount = Column(Float, nullable=True)
    salary_frequency = Column(String(16), nullable=True)
    salary_basis = Column(String(24), nullable=True)
    input_json = Column(Text, nullable=False, default="{}")
    result_json = Column(Text, nullable=False, default="{}")
    analysis_version = Column(String(40), nullable=False, default="career-planner-v1")
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC), nullable=False)

    evidence_items = relationship("CareerEvidenceItem", back_populates="plan", cascade="all, delete-orphan")
    milestones = relationship("CareerPlanMilestone", back_populates="plan", cascade="all, delete-orphan")
    progress_events = relationship("CareerPlanProgressEvent", back_populates="plan", cascade="all, delete-orphan")


class CareerEvidenceItem(Base):
    __tablename__ = "career_evidence_items"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("career_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_type = Column(String(32), nullable=False)
    title = Column(String(180), nullable=False)
    details = Column(Text, nullable=True)
    link_url = Column(String(700), nullable=True)
    evidence_origin = Column(String(32), nullable=False, default="self_reported")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)

    plan = relationship("CareerPlan", back_populates="evidence_items")


class CareerPlanMilestone(Base):
    __tablename__ = "career_plan_milestones"
    __table_args__ = (UniqueConstraint("plan_id", "milestone_key", name="uq_career_plan_milestone_key"),)

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("career_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    milestone_key = Column(String(100), nullable=False)
    position = Column(Integer, nullable=False)
    phase = Column(String(80), nullable=False)
    title = Column(String(220), nullable=False)
    description = Column(Text, nullable=False)
    completion_condition = Column(Text, nullable=False)
    action_route = Column(String(40), nullable=True)
    effort_hours = Column(Float, nullable=False, default=0)
    planned_week = Column(Integer, nullable=False, default=1)
    status = Column(String(24), nullable=False, default="not_started", index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC), nullable=False)

    plan = relationship("CareerPlan", back_populates="milestones")


class CareerPlanProgressEvent(Base):
    __tablename__ = "career_plan_progress_events"

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("career_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    milestone_id = Column(Integer, ForeignKey("career_plan_milestones.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(24), nullable=False)
    note = Column(String(1000), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)

    plan = relationship("CareerPlan", back_populates="progress_events")
