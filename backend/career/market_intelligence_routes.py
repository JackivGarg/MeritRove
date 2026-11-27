"""Admin-only source-panel review, quality preview, and claim publication."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.career.market_claim_service import pay_claim_preview, publish_claim, skill_claim_preview
from backend.career.market_intelligence_models import (
    CareerMarketClaim, CareerMarketExtractionAudit, CareerMarketPayObservation,
    CareerMarketPosting, CareerMarketSkillMention,
)
from backend.career.market_models import CareerMarketSource
from backend.career.market_observatory_service import (
    EXTRACTION_VERSION, SKILL_ALIASES, TOKEN_PATTERN, observatory_tables_ready, source_health,
)
from backend.career.market_service import market_tables_ready


router = APIRouter(prefix="/career/market/admin/observatory", tags=["Career Market Observatory"])


class CollectorConfig(BaseModel):
    adapter: Literal["none", "greenhouse", "lever", "ashby"]
    board_token: str | None = Field(default=None, max_length=80)

    @model_validator(mode="after")
    def validate_token(self) -> "CollectorConfig":
        if self.adapter == "none" and self.board_token:
            raise ValueError("A disabled adapter cannot have a board token")
        if self.adapter != "none" and (not self.board_token or not TOKEN_PATTERN.fullmatch(self.board_token)):
            raise ValueError("A supported board token is required")
        return self


class RightsReview(BaseModel):
    status: Literal["approved", "rejected"]
    reference_url: HttpUrl
    note: str = Field(min_length=40, max_length=2000)


class ObservationReview(BaseModel):
    status: Literal["approved", "rejected"]
    note: str = Field(min_length=30, max_length=2000)
    pay_basis: Literal["base", "gross", "ctc", "stipend"] | None = None


class AuditInput(BaseModel):
    role_key: Literal["backend_developer", "data_analyst", "applied_ml_engineer"]
    skill_key: str = Field(max_length=100)
    true_positive: int = Field(ge=0)
    false_positive: int = Field(ge=0)
    false_negative: int = Field(ge=0)
    note: str = Field(min_length=60, max_length=3000)


class ClaimInput(BaseModel):
    claim_type: Literal["skill_share", "pay_range"]
    role_key: Literal["backend_developer", "data_analyst", "applied_ml_engineer"]
    country_code: Literal["IN"] = "IN"
    experience_band: Literal["entry", "intern"] = "entry"
    employment_type: Literal["full_time", "internship"] = "full_time"
    skill_key: str | None = None
    pay_period: Literal["annual", "monthly"] | None = None
    pay_basis: Literal["base", "gross", "ctc", "stipend"] | None = None

    @model_validator(mode="after")
    def validate_claim(self) -> "ClaimInput":
        if self.claim_type == "skill_share" and (self.skill_key not in SKILL_ALIASES or self.pay_period or self.pay_basis):
            raise ValueError("Skill claim requires one known skill and no pay dimensions")
        if self.claim_type == "pay_range" and (self.skill_key or not self.pay_period or not self.pay_basis):
            raise ValueError("Pay claim requires explicit period and basis")
        return self


class RevokeInput(BaseModel):
    note: str = Field(min_length=30, max_length=2000)


def _admin(current_user) -> int:
    user, role = current_user
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user.id


def _ready(db: Session) -> None:
    if not market_tables_ready(db) or not observatory_tables_ready(db):
        raise HTTPException(status_code=503, detail="Market observatory migration is not installed")


def _preview(db: Session, request: ClaimInput) -> dict:
    kwargs = dict(role_key=request.role_key, country_code=request.country_code,
                  experience_band=request.experience_band, employment_type=request.employment_type)
    if request.claim_type == "skill_share":
        return skill_claim_preview(db, skill_key=request.skill_key, **kwargs)
    return pay_claim_preview(db, period=request.pay_period, basis=request.pay_basis, **kwargs)


@router.get("")
def observatory_dashboard(
    db: Session = Depends(get_db), current_user=Depends(get_current_user),
    role_key: Literal["backend_developer", "data_analyst", "applied_ml_engineer"] = "backend_developer",
    country_code: Literal["IN"] = "IN", experience_band: Literal["entry", "intern"] = "entry",
    employment_type: Literal["full_time", "internship"] = "full_time",
):
    _admin(current_user)
    if not market_tables_ready(db) or not observatory_tables_ready(db):
        return {"ready": False, "message": "Apply the market observatory migration to enable source-panel metrics."}
    approved_source_ids = [row.id for row in db.query(CareerMarketSource).filter(
        CareerMarketSource.access_status == "approved",
        CareerMarketSource.collection_rights_status == "approved",
    ).all()]
    scope_filters = (
        CareerMarketPosting.source_id.in_(approved_source_ids),
        CareerMarketPosting.role_key == role_key, CareerMarketPosting.country_code == country_code,
        CareerMarketPosting.experience_band == experience_band, CareerMarketPosting.employment_type == employment_type,
        CareerMarketPosting.closed_at.is_(None),
    )
    posting_count = db.query(func.count(CareerMarketPosting.id)).filter(*scope_filters).scalar() or 0
    descriptions = db.query(func.count(CareerMarketPosting.id)).filter(*scope_filters, CareerMarketPosting.description_present.is_(True)).scalar() or 0
    employer_count = db.query(func.count(func.distinct(func.lower(CareerMarketPosting.employer)))).filter(*scope_filters).scalar() or 0
    skill_counts = db.query(CareerMarketSkillMention.skill_key, func.count(CareerMarketSkillMention.id)).join(
        CareerMarketPosting, CareerMarketPosting.id == CareerMarketSkillMention.posting_id,
    ).filter(
        *scope_filters, CareerMarketSkillMention.review_status == "approved",
    ).group_by(CareerMarketSkillMention.skill_key).all()
    pay_disclosed = db.query(func.count(CareerMarketPayObservation.id)).join(
        CareerMarketPosting, CareerMarketPosting.id == CareerMarketPayObservation.posting_id,
    ).filter(
        *scope_filters, CareerMarketPayObservation.review_status == "approved",
    ).scalar() or 0
    pending_skills = db.query(CareerMarketSkillMention, CareerMarketPosting).join(
        CareerMarketPosting, CareerMarketPosting.id == CareerMarketSkillMention.posting_id,
    ).filter(CareerMarketSkillMention.review_status == "pending").order_by(CareerMarketSkillMention.id.asc()).limit(40).all()
    pending_pay = db.query(CareerMarketPayObservation, CareerMarketPosting).join(
        CareerMarketPosting, CareerMarketPosting.id == CareerMarketPayObservation.posting_id,
    ).filter(CareerMarketPayObservation.review_status == "pending").order_by(CareerMarketPayObservation.id.asc()).limit(40).all()
    claims = db.query(CareerMarketClaim).order_by(CareerMarketClaim.published_at.desc()).limit(30).all()
    return {
        "ready": True, "health": source_health(db),
        "scope": f"Active, mapped {role_key}, {country_code}, {experience_band}, {employment_type} postings in the approved tracked panel",
        "posting_count": posting_count, "description_count": descriptions,
        "description_coverage": round(descriptions / posting_count, 4) if posting_count else None,
        "employer_count": employer_count,
        "skill_counts": [{"skill_key": key, "reviewed_postings": count, "denominator": descriptions} for key, count in skill_counts],
        "approved_pay_observations": pay_disclosed,
        "pay_disclosure_rate": round(pay_disclosed / posting_count, 4) if posting_count else None,
        "pending_skills": [{"id": mention.id, "skill_key": mention.skill_key, "matched_alias": mention.matched_alias,
                            "posting_title": posting.title, "posting_url": posting.official_url} for mention, posting in pending_skills],
        "pending_pay": [{"id": pay.id, "minimum": float(pay.minimum), "maximum": float(pay.maximum),
                         "currency": pay.currency, "period": pay.period, "basis": pay.basis,
                         "posting_title": posting.title, "posting_url": posting.official_url} for pay, posting in pending_pay],
        "claims": [{"id": row.id, "type": row.claim_type, "status": row.status,
                    "role_key": row.role_key, "skill_key": row.skill_key, "posting_count": row.posting_count,
                    "employer_count": row.employer_count, "valid_until": row.valid_until.isoformat()} for row in claims],
        "limitations": "Internal panel observations only. Pending extraction is excluded from reviewed skill/pay counts; no student claim is published from this dashboard automatically.",
    }


@router.post("/sources/{source_id}/configure")
def configure_collector(source_id: int, request: CollectorConfig, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _admin(current_user); _ready(db)
    source = db.query(CareerMarketSource).filter_by(id=source_id).with_for_update().first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    source.collection_adapter = request.adapter
    source.collection_token = request.board_token
    source.collection_rights_status = "pending"
    source.collection_rights_note = "Adapter changed; re-review collection rights."
    source.collection_rights_reference_url = None
    source.collection_rights_reviewed_at = None
    db.commit()
    return {"status": "configured_pending_rights"}


@router.post("/sources/{source_id}/rights")
def review_collection_rights(source_id: int, request: RightsReview, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _admin(current_user); _ready(db)
    source = db.query(CareerMarketSource).filter_by(id=source_id).with_for_update().first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    if request.status == "approved" and (source.access_status != "approved" or source.collection_adapter == "none" or not source.collection_token):
        raise HTTPException(status_code=422, detail="Approve source access and configure a board before collection rights")
    source.collection_rights_status = request.status
    source.collection_rights_note = request.note.strip()
    source.collection_rights_reference_url = str(request.reference_url)
    source.collection_rights_reviewed_at = datetime.now(UTC)
    db.commit()
    return {"status": source.collection_rights_status}


@router.post("/skills/{mention_id}/review")
def review_skill(mention_id: int, request: ObservationReview, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    reviewer_id = _admin(current_user); _ready(db)
    mention = db.query(CareerMarketSkillMention).filter_by(id=mention_id).with_for_update().first()
    if not mention:
        raise HTTPException(status_code=404, detail="Skill observation not found")
    posting = db.query(CareerMarketPosting).filter_by(id=mention.posting_id).one()
    source = db.query(CareerMarketSource).filter_by(id=posting.source_id).one()
    if request.status == "approved" and (posting.closed_at or not posting.description_present or source.access_status != "approved" or source.collection_rights_status != "approved"):
        raise HTTPException(status_code=422, detail="Cannot approve an inactive, unscoped or unlicensed observation")
    mention.review_status = request.status
    mention.review_note = request.note.strip()
    mention.reviewer_id = reviewer_id
    mention.reviewed_at = datetime.now(UTC)
    db.commit()
    return {"status": mention.review_status}


@router.post("/pay/{observation_id}/review")
def review_pay(observation_id: int, request: ObservationReview, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    reviewer_id = _admin(current_user); _ready(db)
    pay = db.query(CareerMarketPayObservation).filter_by(id=observation_id).with_for_update().first()
    if not pay:
        raise HTTPException(status_code=404, detail="Pay observation not found")
    posting = db.query(CareerMarketPosting).filter_by(id=pay.posting_id).one()
    source = db.query(CareerMarketSource).filter_by(id=posting.source_id).one()
    if request.status == "approved" and (posting.closed_at or source.access_status != "approved" or source.collection_rights_status != "approved"):
        raise HTTPException(status_code=422, detail="Cannot approve inactive or unlicensed pay")
    if request.status == "approved" and not (request.pay_basis or pay.basis != "unspecified"):
        raise HTTPException(status_code=422, detail="Confirm the pay basis from the employer source")
    if request.pay_basis:
        pay.basis = request.pay_basis
    pay.review_status = request.status
    pay.review_note = request.note.strip()
    pay.reviewer_id = reviewer_id
    pay.reviewed_at = datetime.now(UTC)
    db.commit()
    return {"status": pay.review_status}


@router.post("/audits", status_code=201)
def record_extraction_audit(request: AuditInput, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    reviewer_id = _admin(current_user); _ready(db)
    if request.skill_key not in SKILL_ALIASES:
        raise HTTPException(status_code=422, detail="Unknown skill key")
    row = CareerMarketExtractionAudit(
        role_key=request.role_key, skill_key=request.skill_key, extraction_version=EXTRACTION_VERSION,
        true_positive=request.true_positive, false_positive=request.false_positive,
        false_negative=request.false_negative, reviewer_id=reviewer_id, note=request.note.strip(),
    )
    db.add(row); db.commit(); db.refresh(row)
    return {"id": row.id}


@router.post("/claims/preview")
def preview_claim(request: ClaimInput, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _admin(current_user); _ready(db)
    try:
        return _preview(db, request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/claims/publish", status_code=201)
def publish_reviewed_claim(request: ClaimInput, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    reviewer_id = _admin(current_user); _ready(db)
    preview = _preview(db, request)
    try:
        row = publish_claim(db, reviewer_id, preview)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"id": row.id, "status": row.status, "valid_until": row.valid_until.isoformat()}


@router.post("/claims/{claim_id}/revoke")
def revoke_claim(claim_id: int, request: RevokeInput, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _admin(current_user); _ready(db)
    row = db.query(CareerMarketClaim).filter_by(id=claim_id).with_for_update().first()
    if not row:
        raise HTTPException(status_code=404, detail="Claim not found")
    row.status = "revoked"
    row.revoke_note = request.note.strip()
    row.revoked_at = datetime.now(UTC)
    db.commit()
    return {"status": row.status}
