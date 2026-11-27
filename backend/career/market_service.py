"""Publication and student-scope rules for reviewed hiring programmes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from backend.career.market_models import CareerHiringProgramme, CareerMarketSource


PROGRAMME_FRESHNESS = timedelta(days=7)


def market_tables_ready(db: Session) -> bool:
    inspector = inspect(db.bind)
    if not {"career_market_sources", "career_hiring_programmes"} <= set(inspector.get_table_names()):
        return False
    return {"collection_adapter", "collection_token", "collection_rights_status"} <= {
        column["name"] for column in inspector.get_columns("career_market_sources")
    }


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def programme_payload(row: CareerHiringProgramme, *, student: bool = False) -> dict[str, Any]:
    source = row.source
    payload = {
        "id": row.id,
        "employer": row.employer,
        "name": row.name,
        "edition": row.edition,
        "channel": row.channel,
        "employer_segment": row.employer_segment,
        "role_key": row.role_key,
        "campus_name": row.campus_name,
        "graduation_year": row.graduation_year,
        "eligibility_text": row.eligibility_text,
        "assessment_text": row.assessment_text,
        "location": row.location,
        "application_url": row.application_url,
        "opens_at": _aware(row.opens_at).isoformat() if row.opens_at else None,
        "closes_at": _aware(row.closes_at).isoformat() if row.closes_at else None,
        "test_at": _aware(row.test_at).isoformat() if row.test_at else None,
        "pay_min": float(row.pay_min) if row.pay_min is not None else None,
        "pay_max": float(row.pay_max) if row.pay_max is not None else None,
        "pay_currency": row.pay_currency,
        "pay_basis": row.pay_basis,
        "publication_status": row.publication_status,
        "verified_at": _aware(row.verified_at).isoformat() if row.verified_at else None,
        "source_name": source.name,
        "source_url": source.url,
    }
    if student:
        payload["eligibility_status"] = "needs_confirmation"
    else:
        payload["source_id"] = row.source_id
        payload["review_note"] = row.review_note
    return payload


def applicable_programmes(
    db: Session, *, role_key: str, graduation_year: int | None, employment_type: str,
    hiring_channel: str, now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Return only fresh non-campus cards; campus identity is not verified yet."""
    if not market_tables_ready(db):
        return []
    if hiring_channel in {"campus", "off_campus"}:
        return []
    now = now or datetime.now(UTC)
    rows = db.query(CareerHiringProgramme).join(CareerMarketSource).filter(
        CareerHiringProgramme.publication_status == "published",
        CareerMarketSource.access_status == "approved",
    ).order_by(CareerHiringProgramme.closes_at.asc(), CareerHiringProgramme.id.desc()).limit(100).all()
    output = []
    for row in rows:
        if row.channel == "campus":
            continue
        verified = _aware(row.verified_at)
        if not verified or verified > now or now - verified > PROGRAMME_FRESHNESS:
            continue
        if row.opens_at and _aware(row.opens_at) > now:
            continue
        if row.closes_at and _aware(row.closes_at) <= now:
            continue
        if row.role_key and row.role_key != role_key:
            continue
        if row.graduation_year and graduation_year and row.graduation_year != graduation_year:
            continue
        if employment_type == "internship" and row.channel != "internship_programme":
            continue
        if employment_type == "full_time" and row.channel == "internship_programme":
            continue
        if hiring_channel == "national_programme" and row.channel != "national_programme":
            continue
        if hiring_channel == "off_campus":
            continue
        output.append(programme_payload(row, student=True))
        if len(output) == 5:
            break
    return output
