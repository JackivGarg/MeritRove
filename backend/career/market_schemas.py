"""Validated edits for the internal programme registry."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator


class MarketSourceInput(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    source_type: Literal["employer", "university", "ats", "report", "vendor"]
    url: HttpUrl
    coverage_notes: str = Field(default="", max_length=2000)
    collection_adapter: Literal["none", "greenhouse", "lever", "ashby"] = "none"
    collection_token: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{2,80}$")

    @model_validator(mode="after")
    def check_collection(self) -> "MarketSourceInput":
        if self.collection_adapter != "none" and not self.collection_token:
            raise ValueError("A board token is required for a collection adapter")
        if self.collection_adapter == "none" and self.collection_token:
            raise ValueError("Choose an adapter before setting a board token")
        return self


class ProgrammeInput(BaseModel):
    source_id: int = Field(gt=0)
    employer: str = Field(min_length=2, max_length=180)
    name: str = Field(min_length=2, max_length=180)
    edition: str = Field(min_length=2, max_length=100)
    channel: Literal["national_programme", "campus", "internship_programme"]
    employer_segment: Literal["it_services", "gcc", "product", "startup", "unknown"] = "unknown"
    role_key: Literal["backend_developer", "data_analyst", "applied_ml_engineer"] | None = None
    campus_name: str | None = Field(default=None, max_length=180)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    eligibility_text: str = Field(default="", max_length=3000)
    assessment_text: str = Field(default="", max_length=3000)
    location: str | None = Field(default=None, max_length=180)
    application_url: HttpUrl | None = None
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    test_at: datetime | None = None
    pay_min: Decimal | None = Field(default=None, ge=0)
    pay_max: Decimal | None = Field(default=None, ge=0)
    pay_basis: Literal["annual_ctc", "monthly_stipend", "annual_base"] | None = None

    @model_validator(mode="after")
    def check_record(self) -> "ProgrammeInput":
        if any(value is not None and value.tzinfo is None for value in (self.opens_at, self.closes_at, self.test_at)):
            raise ValueError("Programme dates must include a timezone")
        if self.channel == "campus" and not self.campus_name:
            raise ValueError("Campus programmes require a named campus")
        if self.pay_min is not None or self.pay_max is not None:
            if not self.pay_basis:
                raise ValueError("A pay basis is required with pay values")
        if self.pay_min is not None and self.pay_max is not None and self.pay_max < self.pay_min:
            raise ValueError("Maximum pay must not be less than minimum pay")
        if self.opens_at and self.closes_at and self.closes_at < self.opens_at:
            raise ValueError("Closing date must be after opening date")
        return self
