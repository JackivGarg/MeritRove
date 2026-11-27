"""Controlled public-board collection and descriptive market observations.

No raw job descriptions or posting instructions are persisted or passed to an
agent. Collection is opt-in per source and disabled globally by default.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
import os
import re
from typing import Any
from urllib.parse import quote, urlparse

import httpx
from sqlalchemy import func, inspect
from sqlalchemy.orm import Session

from backend.career.market_intelligence_models import (
    CareerMarketCollectionRun, CareerMarketPayObservation, CareerMarketPosting,
    CareerMarketPostingChange, CareerMarketSkillMention,
)
from backend.career.market_models import CareerMarketSource


EXTRACTION_VERSION = "aliases-v1"
ROLE_MAPPING_VERSION = "title-v1"
MAX_RESPONSE_BYTES = 6_000_000
TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{2,80}$")
SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "python": ("python",), "fastapi": ("fastapi",), "sql": ("sql",),
    "postgresql": ("postgresql", "postgres"), "pytest": ("pytest",),
    "rest_api": ("rest api", "restful api"), "http": ("http",),
    "pandas": ("pandas",), "power_bi": ("power bi",),
}
INDIA_LOCATIONS = ("india", "bengaluru", "bangalore", "mumbai", "delhi", "hyderabad", "pune", "chennai", "kolkata", "gurugram", "noida")


class MarketCollectionError(ValueError):
    pass


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def plain_text(value: object) -> str:
    parser = _PlainText()
    parser.feed(unescape(str(value or "")[:200_000]))
    return " ".join(" ".join(parser.parts).split())[:100_000]


def _hash(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8")
    return sha256(encoded).hexdigest()


def _official_url(value: object) -> str:
    url = str(value or "")
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise MarketCollectionError("Posting must contain an official HTTPS URL")
    return url[:2000]


def _role(title: str) -> str | None:
    lower = title.casefold()
    if re.search(r"\b(senior|lead|principal|manager|director|staff)\b", lower):
        return None
    if re.search(r"\b(back[ -]?end|server[ -]?side|python developer)\b", lower):
        return "backend_developer"
    if re.search(r"\b(data analyst|business intelligence analyst)\b", lower):
        return "data_analyst"
    if re.search(r"\b(machine learning engineer|ml engineer|applied ai engineer)\b", lower):
        return "applied_ml_engineer"
    return None


def _experience(title: str) -> str:
    lower = title.casefold()
    if re.search(r"\b(intern|internship)\b", lower):
        return "intern"
    if re.search(r"\b(senior|lead|principal|manager|director|staff)\b", lower):
        return "other"
    if re.search(r"\b(junior|graduate|new grad|entry.level|fresher|trainee)\b", lower):
        return "entry"
    return "unknown"


def _country(location: str, source_country: object = None) -> str | None:
    code = str(source_country or "").upper()
    if code in {"IN", "IND"}:
        return "IN"
    if code and code not in {"IN", "IND"}:
        return code if len(code) == 2 else None
    lower = location.casefold()
    return "IN" if any(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", lower) for word in INDIA_LOCATIONS) else None


def location_country_code(location: str | None) -> str | None:
    """Only map explicit/known locations; never infer India from an empty goal."""
    return _country(location or "")


def _skills(description: str) -> tuple[tuple[str, str], ...]:
    found = []
    for key, aliases in SKILL_ALIASES.items():
        for alias in aliases:
            if re.search(r"(?<![\w])" + re.escape(alias) + r"(?![\w])", description, re.IGNORECASE):
                found.append((key, alias))
                break
    return tuple(found)


def _pay(minimum: object, maximum: object, currency: object, interval: object) -> tuple[Decimal, Decimal, str, str, str] | None:
    periods = {"per-year": "annual", "year": "annual", "annual": "annual", "1 year": "annual",
               "per-month": "monthly", "month": "monthly", "monthly": "monthly", "1 month": "monthly",
               "per-hour": "hourly", "hour": "hourly", "hourly": "hourly", "1 hour": "hourly"}
    period = periods.get(str(interval or "").casefold())
    code = str(currency or "").upper()
    if not period or not re.fullmatch(r"[A-Z]{3}", code):
        return None
    try:
        low, high = Decimal(str(minimum)), Decimal(str(maximum))
    except (InvalidOperation, TypeError):
        return None
    if not low.is_finite() or not high.is_finite() or low < 0 or high < low:
        return None
    return low, high, code, period, "unspecified"


@dataclass(frozen=True)
class NormalizedPosting:
    external_id: str
    employer: str
    title: str
    location_text: str
    country_code: str | None
    employment_type: str
    official_url: str
    description_hash: str
    description_present: bool
    role_key: str | None
    experience_band: str
    skills: tuple[tuple[str, str], ...]
    pay: tuple[Decimal, Decimal, str, str, str] | None

    @property
    def fingerprint(self) -> str:
        return _hash((self.title, self.location_text, self.country_code, self.employment_type,
                      self.official_url, self.description_hash, self.description_present, self.role_key, self.experience_band,
                      self.skills, self.pay))


def normalize_board(adaptor: str, employer: str, payload: Any) -> list[NormalizedPosting]:
    if adaptor == "greenhouse":
        jobs = payload.get("jobs") if isinstance(payload, dict) else None
    elif adaptor == "lever":
        jobs = payload if isinstance(payload, list) else None
    elif adaptor == "ashby":
        jobs = payload.get("jobs") if isinstance(payload, dict) else None
    else:
        raise MarketCollectionError("Unsupported collection adapter")
    if not isinstance(jobs, list):
        raise MarketCollectionError("Board response has no jobs list")
    result = []
    seen_ids: set[str] = set()
    for item in jobs:
        if not isinstance(item, dict):
            raise MarketCollectionError("Job item is not an object")
        if adaptor == "greenhouse":
            external_id, title = str(item.get("id") or ""), str(item.get("title") or "")
            location = str((item.get("location") or {}).get("name") or "")
            description = plain_text(item.get("content"))
            url = item.get("absolute_url")
            employment = "internship" if _experience(title) == "intern" else "full_time" if "full-time" in description.casefold() else "unknown"
            country = _country(location)
            pay = None  # The list endpoint does not provide a reliably comparable period/basis.
        elif adaptor == "lever":
            external_id, title = str(item.get("id") or ""), str(item.get("text") or "")
            categories = item.get("categories") or {}
            location = str(categories.get("location") or "")
            description = plain_text(item.get("descriptionPlain") or item.get("description") or "")
            url = item.get("hostedUrl")
            commitment = str(categories.get("commitment") or "").casefold()
            employment = "internship" if "intern" in commitment else "full_time" if "full" in commitment else "unknown"
            country = _country(location, item.get("country"))
            salary = item.get("salaryRange") or {}
            pay = _pay(salary.get("min"), salary.get("max"), salary.get("currency"), salary.get("interval")) if isinstance(salary, dict) else None
        else:
            external_id = _hash(str(item.get("jobUrl") or ""))[:40]
            title, location = str(item.get("title") or ""), str(item.get("location") or "")
            description = plain_text(item.get("descriptionPlain") or item.get("descriptionHtml") or "")
            url = item.get("jobUrl")
            employment_type = str(item.get("employmentType") or "").casefold()
            employment = "internship" if employment_type == "intern" else "full_time" if employment_type == "fulltime" else "unknown"
            address = item.get("address") or {}
            country = _country(location, (address.get("postalAddress") or {}).get("addressCountry"))
            pay = None
            tiers = (item.get("compensation") or {}).get("compensationTiers") or []
            salary_components = [part for tier in tiers for part in (tier.get("components") or []) if part.get("compensationType") == "Salary"]
            if len(salary_components) == 1:
                part = salary_components[0]
                pay = _pay(part.get("minValue"), part.get("maxValue"), part.get("currencyCode"), part.get("interval"))
        if not external_id or not title.strip() or external_id in seen_ids:
            raise MarketCollectionError("Board returned a missing or duplicate posting ID/title")
        seen_ids.add(external_id)
        result.append(NormalizedPosting(
            external_id=external_id[:120], employer=employer[:180], title=title.strip()[:300],
            location_text=location[:300], country_code=country, employment_type=employment,
            official_url=_official_url(url), description_hash=_hash(description), description_present=bool(description),
            role_key=_role(title), experience_band=_experience(title),
            skills=_skills(description), pay=pay,
        ))
    return result


def _board_url(adaptor: str, token: str, skip: int = 0) -> str:
    if not TOKEN_PATTERN.fullmatch(token):
        raise MarketCollectionError("Board token is invalid")
    encoded = quote(token, safe="")
    if adaptor == "greenhouse":
        return f"https://boards-api.greenhouse.io/v1/boards/{encoded}/jobs?content=true"
    if adaptor == "lever":
        return f"https://api.lever.co/v0/postings/{encoded}?mode=json&skip={skip}&limit=100"
    if adaptor == "ashby":
        return f"https://api.ashbyhq.com/posting-api/job-board/{encoded}?includeCompensation=true"
    raise MarketCollectionError("Unsupported collection adapter")


def _read_json(client: httpx.Client, url: str) -> Any:
    with client.stream("GET", url, headers={"Accept": "application/json"}) as response:
        if response.status_code != 200:
            raise MarketCollectionError(f"Board returned HTTP {response.status_code}")
        data = bytearray()
        for chunk in response.iter_bytes():
            data.extend(chunk)
            if len(data) > MAX_RESPONSE_BYTES:
                raise MarketCollectionError("Board response exceeded the size limit")
    try:
        return json.loads(data)
    except (ValueError, UnicodeDecodeError) as exc:
        raise MarketCollectionError("Board returned invalid JSON") from exc


def fetch_board(adaptor: str, token: str) -> Any:
    """Only fixed official API hosts are fetched; redirects are rejected."""
    with httpx.Client(timeout=12.0, follow_redirects=False, trust_env=False) as client:
        if adaptor != "lever":
            return _read_json(client, _board_url(adaptor, token))
        all_jobs = []
        for page in range(20):
            jobs = _read_json(client, _board_url(adaptor, token, skip=page * 100))
            if not isinstance(jobs, list):
                raise MarketCollectionError("Lever returned a non-list page")
            all_jobs.extend(jobs)
            if len(jobs) < 100:
                return all_jobs
        raise MarketCollectionError("Lever board exceeded the 2,000-posting safety limit")


def observatory_tables_ready(db: Session) -> bool:
    inspector = inspect(db.bind)
    if not {"career_market_sources", "career_market_collection_runs", "career_market_postings", "career_market_posting_changes",
            "career_market_skill_mentions", "career_market_pay_observations",
            "career_market_extraction_audits", "career_market_claims"} <= set(inspector.get_table_names()):
        return False
    return {"collection_adapter", "collection_token", "collection_rights_status"} <= {
        column["name"] for column in inspector.get_columns("career_market_sources")
    }


def _check_source(source: CareerMarketSource) -> None:
    if source.access_status != "approved" or source.collection_rights_status != "approved":
        raise MarketCollectionError("Source access and collection rights must both be approved")
    if source.collection_adapter not in {"greenhouse", "lever", "ashby"} or not source.collection_token:
        raise MarketCollectionError("Source needs a supported, configured board adapter")
    _board_url(source.collection_adapter, source.collection_token)


def persist_snapshot(db: Session, source_id: int, run_key: str, jobs: list[NormalizedPosting]) -> CareerMarketCollectionRun:
    """One complete board snapshot per run key; unchanged jobs update last-seen only."""
    source = db.query(CareerMarketSource).filter(CareerMarketSource.id == source_id).with_for_update().one()
    _check_source(source)
    existing_run = db.query(CareerMarketCollectionRun).filter_by(source_id=source_id, run_key=run_key).first()
    if existing_run:
        return existing_run
    if len(jobs) != len({job.external_id for job in jobs}):
        raise MarketCollectionError("Duplicate external IDs in complete snapshot")
    prior_active = db.query(func.count(CareerMarketPosting.id)).filter(
        CareerMarketPosting.source_id == source_id, CareerMarketPosting.closed_at.is_(None),
    ).scalar() or 0
    if prior_active and len(jobs) * 2 < prior_active:
        raise MarketCollectionError("Board volume dropped by more than half; review before closing postings")
    now = datetime.now(UTC)
    run = CareerMarketCollectionRun(source_id=source_id, run_key=run_key, adapter=source.collection_adapter,
                                    status="running", discovered_count=len(jobs))
    db.add(run)
    db.flush()
    seen_ids = set()
    for job in jobs:
        seen_ids.add(job.external_id)
        row = db.query(CareerMarketPosting).filter_by(source_id=source_id, external_id=job.external_id).first()
        values = dict(employer=job.employer, title=job.title, role_key=job.role_key,
                      role_mapping_version=ROLE_MAPPING_VERSION, location_text=job.location_text,
                      country_code=job.country_code, experience_band=job.experience_band,
                      employment_type=job.employment_type, official_url=job.official_url,
                      fingerprint=job.fingerprint, description_hash=job.description_hash,
                      description_present=job.description_present)
        if row is None:
            row = CareerMarketPosting(source_id=source_id, external_id=job.external_id,
                                      first_seen_at=now, last_seen_at=now, **values)
            db.add(row)
            db.flush()
            run.created_count += 1
            change_kind = "created"
        else:
            changed = row.fingerprint != job.fingerprint
            reopened = row.closed_at is not None
            change_kind = "reopened" if reopened else "changed" if changed else ""
            if changed:
                for key, value in values.items():
                    setattr(row, key, value)
                run.changed_count += 1
                previous_mentions = {mention.skill_key: mention for mention in db.query(CareerMarketSkillMention).filter_by(posting_id=row.id).all()}
                next_skills = dict(job.skills)
                for key, mention in previous_mentions.items():
                    mention.review_status = "pending" if key in next_skills else "rejected"
                    mention.review_note = "Source posting changed; prior review must be repeated." if key in next_skills else "No longer detected in source posting."
                    mention.reviewer_id = None
                    mention.reviewed_at = None
                    if key in next_skills:
                        mention.matched_alias = next_skills[key]
                        mention.extraction_version = EXTRACTION_VERSION
                previous_pay = db.query(CareerMarketPayObservation).filter_by(posting_id=row.id).first()
                if previous_pay:
                    previous_pay.review_status = "pending" if job.pay else "rejected"
                    previous_pay.review_note = "Source posting changed; prior pay review must be repeated." if job.pay else "Pay no longer detected in source posting."
                    previous_pay.reviewer_id = None
                    previous_pay.reviewed_at = None
                    if job.pay:
                        previous_pay.minimum, previous_pay.maximum, previous_pay.currency, previous_pay.period, previous_pay.basis = job.pay
            row.last_seen_at = now
            row.closed_at = None
        if change_kind:
            db.add(CareerMarketPostingChange(posting_id=row.id, run_id=run.id, change_kind=change_kind,
                                             changed_fields_json=list(values) if change_kind != "reopened" else ["closed_at"], observed_at=now))
        if change_kind in {"created", "changed", "reopened"}:
            existing_keys = {mention.skill_key for mention in db.query(CareerMarketSkillMention).filter_by(posting_id=row.id).all()}
            db.add_all(CareerMarketSkillMention(posting_id=row.id, skill_key=key, matched_alias=alias,
                                               extraction_version=EXTRACTION_VERSION, review_status="pending")
                       for key, alias in job.skills if key not in existing_keys)
            if job.pay and not db.query(CareerMarketPayObservation.id).filter_by(posting_id=row.id).first():
                low, high, currency, period, basis = job.pay
                db.add(CareerMarketPayObservation(posting_id=row.id, minimum=low, maximum=high,
                                                  currency=currency, period=period, basis=basis, review_status="pending"))
    active = db.query(CareerMarketPosting).filter(
        CareerMarketPosting.source_id == source_id, CareerMarketPosting.closed_at.is_(None),
    ).all()
    for row in active:
        if row.external_id not in seen_ids:
            row.closed_at = now
            run.closed_count += 1
            db.add(CareerMarketPostingChange(posting_id=row.id, run_id=run.id, change_kind="closed",
                                             changed_fields_json=["closed_at"], observed_at=now))
    run.status = "succeeded"
    run.completed_at = now
    source.last_checked_at = now
    db.commit()
    db.refresh(run)
    return run


def collect_source(db: Session, source_id: int, run_key: str) -> CareerMarketCollectionRun:
    if os.getenv("CAREER_MARKET_COLLECTION_ENABLED", "false").casefold() != "true":
        raise MarketCollectionError("Market collection is disabled")
    if not observatory_tables_ready(db):
        raise MarketCollectionError("Market observatory migration is not installed")
    source = db.query(CareerMarketSource).filter_by(id=source_id).first()
    if not source:
        raise MarketCollectionError("Source not found")
    _check_source(source)
    existing = db.query(CareerMarketCollectionRun).filter_by(source_id=source_id, run_key=run_key).first()
    if existing:
        return existing
    adaptor, token, employer = source.collection_adapter, source.collection_token, source.name
    # Network call is outside the source-row lock/transaction. DB writes are short
    # and re-check rights under lock before accepting the response.
    db.rollback()
    try:
        payload = fetch_board(adaptor, token)
        jobs = normalize_board(adaptor, employer, payload)
    except Exception as exc:
        run = CareerMarketCollectionRun(source_id=source_id, run_key=run_key, adapter=adaptor,
                                        status="failed", error=str(exc)[:1000], completed_at=datetime.now(UTC))
        db.add(run)
        db.commit()
        raise MarketCollectionError(f"Collection failed: {exc}") from exc
    try:
        return persist_snapshot(db, source_id, run_key, jobs)
    except MarketCollectionError as exc:
        db.rollback()
        if not db.query(CareerMarketCollectionRun.id).filter_by(source_id=source_id, run_key=run_key).first():
            db.add(CareerMarketCollectionRun(source_id=source_id, run_key=run_key, adapter=adaptor,
                                             status="failed", discovered_count=len(jobs),
                                             error=str(exc)[:1000], completed_at=datetime.now(UTC)))
            db.commit()
        raise


def source_health(db: Session) -> dict[str, Any]:
    sources = db.query(CareerMarketSource).all()
    runs = db.query(CareerMarketCollectionRun).order_by(CareerMarketCollectionRun.started_at.desc()).limit(100).all()
    approved_sources = {row.id for row in sources if row.access_status == "approved" and row.collection_rights_status == "approved"}
    return {
        "source_count": len(sources), "collection_approved_sources": len(approved_sources),
        "latest_runs": [{"source_id": row.source_id, "status": row.status, "discovered": row.discovered_count,
                         "created": row.created_count, "changed": row.changed_count, "closed": row.closed_count,
                         "started_at": row.started_at.isoformat(), "error": row.error} for row in runs[:20]],
        "active_postings": db.query(func.count(CareerMarketPosting.id)).filter(CareerMarketPosting.closed_at.is_(None)).scalar() or 0,
        "eligible_entry_backend_india": db.query(func.count(CareerMarketPosting.id)).filter(
            CareerMarketPosting.source_id.in_(approved_sources), CareerMarketPosting.closed_at.is_(None),
            CareerMarketPosting.role_key == "backend_developer", CareerMarketPosting.country_code == "IN",
            CareerMarketPosting.experience_band == "entry", CareerMarketPosting.employment_type == "full_time",
        ).scalar() or 0,
        "pending_skill_reviews": db.query(func.count(CareerMarketSkillMention.id)).filter(CareerMarketSkillMention.review_status == "pending").scalar() or 0,
        "pending_pay_reviews": db.query(func.count(CareerMarketPayObservation.id)).filter(CareerMarketPayObservation.review_status == "pending").scalar() or 0,
        "limitations": "A curated online board panel is not a census of Indian jobs. Unknown role, geography or experience is excluded from eligible claims.",
    }
