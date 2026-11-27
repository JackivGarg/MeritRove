"""Deterministic claim eligibility; a reviewer must explicitly publish a claim."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
import json
import math
from statistics import median
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.career.market_intelligence_models import (
    CareerMarketClaim, CareerMarketCollectionRun, CareerMarketExtractionAudit,
    CareerMarketPayObservation, CareerMarketPosting, CareerMarketSkillMention,
)
from backend.career.market_models import CareerMarketSource
from backend.career.market_observatory_service import EXTRACTION_VERSION, SKILL_ALIASES, observatory_tables_ready


MIN_POSTINGS = 50
MIN_EMPLOYERS = 10
MIN_SOURCES = 10
MAX_EMPLOYER_SHARE = 0.25
MIN_DESCRIPTION_COVERAGE = 0.90
MIN_AUDIT_LABELS = 100
MIN_PRECISION_LOWER = 0.80
MIN_RECALL_LOWER = 0.75
MIN_PAY_OBSERVATIONS = 30
MIN_PAY_DISCLOSURE = 0.30


def wilson_lower(successes: int, total: int, z: float = 1.96) -> float:
    if total <= 0:
        return 0.0
    p = successes / total
    z2 = z * z
    return max(0.0, (p + z2 / (2 * total) - z * math.sqrt((p * (1 - p) + z2 / (4 * total)) / total)) / (1 + z2 / total))


def _approved_sources(db: Session) -> list[CareerMarketSource]:
    return db.query(CareerMarketSource).filter(
        CareerMarketSource.access_status == "approved",
        CareerMarketSource.collection_rights_status == "approved",
    ).all()


def _panel_hash(sources: list[CareerMarketSource]) -> str:
    panel = [(row.id, row.collection_adapter, row.collection_token,
              row.collection_rights_reviewed_at.isoformat() if row.collection_rights_reviewed_at else None)
             for row in sorted(sources, key=lambda item: item.id)]
    return sha256(json.dumps(panel, sort_keys=True).encode()).hexdigest()


def _panel_fresh(db: Session, sources: list[CareerMarketSource], now: datetime) -> bool:
    if not sources:
        return False
    cutoff = now - timedelta(days=7)
    for source in sources:
        run = db.query(CareerMarketCollectionRun).filter(
            CareerMarketCollectionRun.source_id == source.id,
            CareerMarketCollectionRun.status == "succeeded",
        ).order_by(CareerMarketCollectionRun.completed_at.desc()).first()
        if not run or not run.completed_at or run.completed_at.replace(tzinfo=run.completed_at.tzinfo or UTC) < cutoff:
            return False
    return True


def _segment_rows(db: Session, *, role_key: str, country_code: str, experience_band: str,
                  employment_type: str, source_ids: list[int], now: datetime) -> list[CareerMarketPosting]:
    if not source_ids:
        return []
    return db.query(CareerMarketPosting).filter(
        CareerMarketPosting.source_id.in_(source_ids),
        CareerMarketPosting.role_key == role_key,
        CareerMarketPosting.country_code == country_code,
        CareerMarketPosting.experience_band == experience_band,
        CareerMarketPosting.employment_type == employment_type,
        CareerMarketPosting.closed_at.is_(None),
        CareerMarketPosting.last_seen_at >= now - timedelta(days=30),
    ).all()


def _base_report(db: Session, *, role_key: str, country_code: str, experience_band: str,
                 employment_type: str, now: datetime) -> tuple[dict[str, Any], list[CareerMarketPosting]]:
    sources = _approved_sources(db)
    rows = _segment_rows(db, role_key=role_key, country_code=country_code,
                         experience_band=experience_band, employment_type=employment_type,
                         source_ids=[source.id for source in sources], now=now)
    counts = Counter(row.employer.casefold().strip() for row in rows)
    description_count = sum(row.description_present for row in rows)
    report = {
        "scope": {"role_key": role_key, "country_code": country_code,
                  "experience_band": experience_band, "employment_type": employment_type,
                  "period_start": (now - timedelta(days=30)).date().isoformat(), "period_end": now.date().isoformat()},
        "source_count": len(sources), "posting_count": len(rows), "employer_count": len(counts),
        "largest_employer_share": max(counts.values(), default=0) / len(rows) if rows else 0,
        "description_coverage": description_count / len(rows) if rows else 0,
        "panel_fresh": _panel_fresh(db, sources, now), "source_panel_hash": _panel_hash(sources),
    }
    return report, rows


def skill_claim_preview(db: Session, *, role_key: str, skill_key: str, country_code: str = "IN",
                        experience_band: str = "entry", employment_type: str = "full_time",
                        now: datetime | None = None) -> dict[str, Any]:
    if skill_key not in SKILL_ALIASES:
        raise ValueError("Unknown skill key")
    now = now or datetime.now(UTC)
    report, rows = _base_report(db, role_key=role_key, country_code=country_code,
                                experience_band=experience_band, employment_type=employment_type, now=now)
    eligible_ids = [row.id for row in rows if row.description_present]
    denominator = len(eligible_ids)
    numerator = db.query(func.count(CareerMarketSkillMention.id)).filter(
        CareerMarketSkillMention.posting_id.in_(eligible_ids),
        CareerMarketSkillMention.skill_key == skill_key,
        CareerMarketSkillMention.review_status == "approved",
        CareerMarketSkillMention.extraction_version == EXTRACTION_VERSION,
    ).scalar() or 0
    suggested = db.query(CareerMarketSkillMention).filter(
        CareerMarketSkillMention.posting_id.in_(eligible_ids),
        CareerMarketSkillMention.skill_key == skill_key,
        CareerMarketSkillMention.extraction_version == EXTRACTION_VERSION,
    ).all()
    reviewed_suggestions = sum(row.review_status != "pending" for row in suggested)
    audit = db.query(CareerMarketExtractionAudit).filter(
        CareerMarketExtractionAudit.role_key == role_key,
        CareerMarketExtractionAudit.skill_key == skill_key,
        CareerMarketExtractionAudit.extraction_version == EXTRACTION_VERSION,
    ).order_by(CareerMarketExtractionAudit.created_at.desc(), CareerMarketExtractionAudit.id.desc()).first()
    labels = audit.true_positive + audit.false_positive + audit.false_negative if audit else 0
    precision_lower = wilson_lower(audit.true_positive, audit.true_positive + audit.false_positive) if audit else 0
    recall_lower = wilson_lower(audit.true_positive, audit.true_positive + audit.false_negative) if audit else 0
    gates = {
        "source_panel": report["source_count"] >= MIN_SOURCES,
        "fresh_panel": report["panel_fresh"],
        "posting_volume": denominator >= MIN_POSTINGS,
        "employer_diversity": report["employer_count"] >= MIN_EMPLOYERS and report["largest_employer_share"] <= MAX_EMPLOYER_SHARE,
        "description_coverage": report["description_coverage"] >= MIN_DESCRIPTION_COVERAGE,
        "mention_review_coverage": bool(suggested) and reviewed_suggestions / len(suggested) >= 0.95,
        "labelled_sample": labels >= MIN_AUDIT_LABELS,
        "precision_lower_bound": precision_lower >= MIN_PRECISION_LOWER,
        "recall_lower_bound": recall_lower >= MIN_RECALL_LOWER,
    }
    return {**report, "claim_type": "skill_share", "skill_key": skill_key,
            "denominator": denominator, "numerator": numerator,
            "share": round(numerator / denominator, 4) if denominator else None,
            "suggested_mentions": len(suggested), "reviewed_mentions": reviewed_suggestions,
            "audit_labels": labels, "precision_lower": round(precision_lower, 4),
            "recall_lower": round(recall_lower, 4), "gates": gates,
            "publishable": all(gates.values()),
            "limitation": "Share among comparable postings in the tracked, approved online-board panel; not the share of all Indian jobs."}


def pay_claim_preview(db: Session, *, role_key: str, country_code: str = "IN", experience_band: str = "entry",
                      employment_type: str = "full_time", currency: str = "INR", period: str = "annual",
                      basis: str = "base", now: datetime | None = None) -> dict[str, Any]:
    if currency != "INR" or period not in {"annual", "monthly"} or basis not in {"base", "gross", "ctc", "stipend"}:
        raise ValueError("Pay comparison requires INR and one explicit period/basis")
    now = now or datetime.now(UTC)
    report, rows = _base_report(db, role_key=role_key, country_code=country_code,
                                experience_band=experience_band, employment_type=employment_type, now=now)
    posting_ids = [row.id for row in rows]
    comparable = db.query(CareerMarketPayObservation).filter(
        CareerMarketPayObservation.posting_id.in_(posting_ids),
        CareerMarketPayObservation.review_status == "approved",
        CareerMarketPayObservation.currency == currency,
        CareerMarketPayObservation.period == period,
        CareerMarketPayObservation.basis == basis,
    ).all()
    pay_candidates = db.query(CareerMarketPayObservation).filter(
        CareerMarketPayObservation.posting_id.in_(posting_ids),
    ).all()
    reviewed_pay = sum(row.review_status != "pending" for row in pay_candidates)
    by_id = {row.id: row for row in rows}
    employers = Counter(by_id[item.posting_id].employer.casefold().strip() for item in comparable)
    disclosure_rate = len(comparable) / len(rows) if rows else 0
    midpoints = sorted((item.minimum + item.maximum) / 2 for item in comparable)
    gates = {
        "source_panel": report["source_count"] >= MIN_SOURCES,
        "fresh_panel": report["panel_fresh"],
        "posting_volume": report["posting_count"] >= MIN_POSTINGS,
        "comparable_pay_volume": len(comparable) >= MIN_PAY_OBSERVATIONS,
        "employer_diversity": len(employers) >= MIN_EMPLOYERS and (max(employers.values(), default=0) / len(comparable) if comparable else 1) <= MAX_EMPLOYER_SHARE,
        "disclosure_coverage": disclosure_rate >= MIN_PAY_DISCLOSURE,
        "pay_review_coverage": bool(pay_candidates) and reviewed_pay / len(pay_candidates) >= 0.95,
    }
    return {**report, "claim_type": "pay_range", "currency": currency, "period": period, "basis": basis,
            "denominator": len(rows), "numerator": len(comparable), "disclosure_rate": round(disclosure_rate, 4),
            "comparable_employers": len(employers), "median_disclosed_midpoint": float(median(midpoints)) if midpoints else None,
            "pay_candidates": len(pay_candidates), "reviewed_pay_candidates": reviewed_pay,
            "gates": gates, "publishable": all(gates.values()),
            "limitation": "Median of disclosed posting-range midpoints in a tracked panel, not actual offers or a market salary median. Non-disclosing jobs may differ."}


def publish_claim(db: Session, reviewer_id: int, preview: dict[str, Any]) -> CareerMarketClaim:
    if not preview["publishable"]:
        raise ValueError("Claim failed quality gates")
    scope = preview["scope"]
    now = datetime.now(UTC)
    # Recompute before publication to avoid accepting an old dashboard preview.
    if preview["claim_type"] == "skill_share":
        current = skill_claim_preview(db, role_key=scope["role_key"], skill_key=preview["skill_key"],
                                      country_code=scope["country_code"], experience_band=scope["experience_band"],
                                      employment_type=scope["employment_type"], now=now)
    else:
        current = pay_claim_preview(db, role_key=scope["role_key"], country_code=scope["country_code"],
                                    experience_band=scope["experience_band"], employment_type=scope["employment_type"],
                                    currency=preview["currency"], period=preview["period"], basis=preview["basis"], now=now)
    if not current["publishable"]:
        raise ValueError("Claim quality gates changed before publication")
    filters = [CareerMarketClaim.claim_type == current["claim_type"], CareerMarketClaim.role_key == scope["role_key"],
               CareerMarketClaim.country_code == scope["country_code"], CareerMarketClaim.experience_band == scope["experience_band"],
               CareerMarketClaim.employment_type == scope["employment_type"], CareerMarketClaim.status == "published"]
    if current["claim_type"] == "skill_share":
        filters.append(CareerMarketClaim.skill_key == current["skill_key"])
    else:
        filters.extend([CareerMarketClaim.pay_period == current["period"], CareerMarketClaim.pay_basis == current["basis"]])
    db.query(CareerMarketClaim).filter(*filters).update({
        CareerMarketClaim.status: "revoked", CareerMarketClaim.revoke_note: "Superseded by a fresh reviewed claim",
        CareerMarketClaim.revoked_at: now,
    }, synchronize_session=False)
    row = CareerMarketClaim(
        claim_type=current["claim_type"], role_key=scope["role_key"], country_code=scope["country_code"],
        experience_band=scope["experience_band"], employment_type=scope["employment_type"],
        skill_key=current.get("skill_key"), pay_period=current.get("period"), pay_basis=current.get("basis"),
        period_start=date.fromisoformat(current["scope"]["period_start"]), period_end=now.date(),
        posting_count=current["denominator"], employer_count=current["employer_count"],
        numerator=current["numerator"], payload_json=current, quality_json=current["gates"],
        source_panel_hash=current["source_panel_hash"], reviewer_id=reviewer_id,
        valid_until=now + timedelta(days=14), status="published",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def approved_claims(db: Session, *, role_key: str, country_code: str, employment_type: str,
                    now: datetime | None = None) -> list[dict[str, Any]]:
    if not observatory_tables_ready(db):
        return []
    now = now or datetime.now(UTC)
    sources = _approved_sources(db)
    if not _panel_fresh(db, sources, now):
        return []
    panel_hash = _panel_hash(sources)
    rows = db.query(CareerMarketClaim).filter(
        CareerMarketClaim.role_key == role_key, CareerMarketClaim.country_code == country_code,
        CareerMarketClaim.experience_band == "entry", CareerMarketClaim.employment_type == employment_type,
        CareerMarketClaim.status == "published", CareerMarketClaim.valid_until > now,
        CareerMarketClaim.source_panel_hash == panel_hash,
    ).order_by(CareerMarketClaim.published_at.desc()).limit(20).all()
    valid = []
    for row in rows:
        if row.claim_type == "skill_share":
            current = skill_claim_preview(db, role_key=role_key, country_code=country_code,
                                          experience_band="entry", employment_type=employment_type,
                                          skill_key=row.skill_key, now=now)
        elif row.claim_type == "pay_range":
            payload = row.payload_json
            current = pay_claim_preview(db, role_key=role_key, country_code=country_code,
                                        experience_band="entry", employment_type=employment_type,
                                        period=payload["period"], basis=payload["basis"], now=now)
        else:
            continue
        # A reviewer-published snapshot is not enough when later collection
        # changes the panel so much that its original evidence no longer holds.
        if not current["publishable"]:
            continue
        original_n = row.payload_json.get("denominator") or 0
        if not original_n or abs(current["denominator"] - original_n) / original_n > 0.10:
            continue
        if row.claim_type == "skill_share" and abs((current.get("share") or 0) - (row.payload_json.get("share") or 0)) > 0.10:
            continue
        if row.claim_type == "pay_range":
            original_median = row.payload_json.get("median_disclosed_midpoint") or 0
            current_median = current.get("median_disclosed_midpoint") or 0
            if not original_median or abs(current_median - original_median) / original_median > 0.20:
                continue
        valid.append({"id": row.id, "type": row.claim_type, "skill_key": row.skill_key,
                      "period_start": row.period_start.isoformat(), "period_end": row.period_end.isoformat(),
                      "posting_count": row.posting_count, "employer_count": row.employer_count,
                      "payload": row.payload_json, "valid_until": row.valid_until.isoformat()})
    return valid
