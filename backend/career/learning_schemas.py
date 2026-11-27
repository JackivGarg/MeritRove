"""Validated public inputs for the weekly learning loop."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


class DiagnosticSubmission(BaseModel):
    answers: dict[str, Literal["a", "b", "c"]] = Field(min_length=6, max_length=6)
    microtask_response: str = Field(min_length=80, max_length=2000)
    project_context: str = Field(default="", max_length=1000)
    project_url: HttpUrl | None = None

    @field_validator("microtask_response", "project_context", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> str:
        return str(value or "").strip()


class WeeklySubmissionInput(BaseModel):
    idempotency_key: UUID
    expected_plan_version: int = Field(ge=1)
    artifact_url: HttpUrl
    commit_sha: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{40}$")
    explanation: str = Field(min_length=80, max_length=4000)
    verification_answer: str = Field(min_length=40, max_length=2000)

    @field_validator("explanation", "verification_answer", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> str:
        return str(value or "").strip()


class WeeklyFeedbackInput(BaseModel):
    expected_plan_version: int = Field(ge=1)
    flag: Literal["too_hard", "irrelevant", "resource_unavailable", "blocked"]
    note: str = Field(default="", max_length=1000)

    @field_validator("note", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> str:
        return str(value or "").strip()


class WeeklyAssessmentInput(BaseModel):
    decision: Literal["verified", "needs_revision"]
    check_results: dict[str, bool]
    artifact_inspected: bool
    followup_understood: bool
    feedback: str = Field(min_length=30, max_length=3000)

    @field_validator("feedback", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> str:
        return str(value or "").strip()


class DiagnosticReviewInput(BaseModel):
    decision: Literal["practiced", "needs_work"]
    note: str = Field(min_length=20, max_length=2000)

    @field_validator("note", mode="before")
    @classmethod
    def strip_note(cls, value: object) -> str:
        return str(value or "").strip()
