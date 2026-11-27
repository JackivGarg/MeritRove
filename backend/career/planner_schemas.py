"""Validated request shapes for Career Direction Planner endpoints."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator


GoalMode = Literal["role_first", "income_first", "explore"]
EvidenceType = Literal["project", "course", "certificate", "experience", "assessment", "other"]
SalaryFrequency = Literal["monthly", "annual"]
SalaryBasis = Literal["ctc", "gross", "take_home", "stipend"]
WorkPreference = Literal["any", "remote", "hybrid", "on_site"]
EmploymentType = Literal["internship", "full_time", "either"]
HiringChannel = Literal["campus", "national_programme", "off_campus", "unsure"]


class CareerEvidenceInput(BaseModel):
    evidence_type: EvidenceType
    title: str = Field(min_length=2, max_length=180)
    details: str = Field(default="", max_length=1800)
    link_url: HttpUrl | None = None

    @field_validator("title", "details", mode="before")
    @classmethod
    def trim_text(cls, value: object) -> str:
        return str(value or "").strip()


class CareerPlanRequest(BaseModel):
    goal_mode: GoalMode
    target_role: str = Field(default="", max_length=180)
    target_date: date
    location: str = Field(default="", max_length=140)
    work_preference: WorkPreference = "any"
    employment_type: EmploymentType = "either"
    hiring_channel: HiringChannel = "unsure"
    weekly_hours: int = Field(ge=1, le=60)
    desired_salary_amount: float | None = Field(default=None, gt=0, le=10_000_000)
    salary_frequency: SalaryFrequency | None = None
    salary_basis: SalaryBasis | None = None
    interests: list[str] = Field(default_factory=list, max_length=8)
    constraints: str = Field(default="", max_length=1200)
    evidence: list[CareerEvidenceInput] = Field(default_factory=list, max_length=20)

    @field_validator("target_role", "location", "constraints", mode="before")
    @classmethod
    def trim_value(cls, value: object) -> str:
        return str(value or "").strip()

    @field_validator("interests", mode="before")
    @classmethod
    def normalize_interests(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item).strip() for item in value if str(item).strip()][:8]

    @model_validator(mode="after")
    def validate_goal_fields(self) -> "CareerPlanRequest":
        if self.goal_mode == "role_first" and not self.target_role:
            raise ValueError("Choose a target role for a role-first plan")
        has_salary = self.desired_salary_amount is not None
        if has_salary and (self.salary_frequency is None or self.salary_basis is None):
            raise ValueError("Choose whether the salary goal is monthly or annual and its pay basis")
        if not has_salary and self.goal_mode == "income_first":
            raise ValueError("Enter the income goal you want the planner to assess")
        return self


class MilestoneProgressUpdate(BaseModel):
    status: Literal["not_started", "in_progress", "completed"]
    note: str = Field(default="", max_length=1000)

    @field_validator("note", mode="before")
    @classmethod
    def trim_note(cls, value: object) -> str:
        return str(value or "").strip()
