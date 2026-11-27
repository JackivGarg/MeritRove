"""Validated request shapes for Community Circles."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


CircleVisibility = Literal["public", "private"]


class TrimmedModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


def _clean_list(value: object, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in value:
        item = str(raw or "").strip()
        key = item.casefold()
        if item and key not in seen:
            seen.add(key)
            cleaned.append(item)
        if len(cleaned) >= limit:
            break
    return cleaned


class CircleRequirementsInput(BaseModel):
    target_roles: list[str] = Field(default_factory=list, max_length=6)
    skills: list[str] = Field(default_factory=list, max_length=10)
    degrees: list[str] = Field(default_factory=list, max_length=6)
    min_graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    max_graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    min_readiness_score: float | None = Field(default=None, ge=0, le=100)
    min_leetcode_score: float | None = Field(default=None, ge=0, le=100)
    min_leetcode_solved: int | None = Field(default=None, ge=0, le=100000)
    min_github_score: float | None = Field(default=None, ge=0, le=100)
    min_github_repositories: int | None = Field(default=None, ge=0, le=100000)

    @field_validator("target_roles", mode="before")
    @classmethod
    def clean_roles(cls, value: object) -> list[str]:
        return _clean_list(value, 6)

    @field_validator("skills", mode="before")
    @classmethod
    def clean_skills(cls, value: object) -> list[str]:
        return _clean_list(value, 10)

    @field_validator("degrees", mode="before")
    @classmethod
    def clean_degrees(cls, value: object) -> list[str]:
        return _clean_list(value, 6)

    @model_validator(mode="after")
    def validate_graduation_range(self) -> "CircleRequirementsInput":
        if (
            self.min_graduation_year is not None
            and self.max_graduation_year is not None
            and self.min_graduation_year > self.max_graduation_year
        ):
            raise ValueError("Minimum graduation year cannot be after maximum graduation year")
        return self


class CircleCreate(TrimmedModel):
    name: str = Field(min_length=3, max_length=120)
    motto: str = Field(min_length=3, max_length=260)
    description: str = Field(default="", max_length=2000)
    visibility: CircleVisibility = "public"
    requirements: CircleRequirementsInput = Field(default_factory=CircleRequirementsInput)


class CircleInvite(TrimmedModel):
    email: str = Field(min_length=5, max_length=320)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.casefold()


class CircleMemberAdd(CircleInvite):
    pass


class CircleMessageCreate(TrimmedModel):
    body: str = Field(min_length=2, max_length=3000)
