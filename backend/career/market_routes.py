"""Admin review workflow for hiring sources and programme editions."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.career.market_models import CareerHiringProgramme, CareerMarketSource
from backend.career.market_schemas import MarketSourceInput, ProgrammeInput
from backend.career.market_service import market_tables_ready, programme_payload


router = APIRouter(prefix="/career/market", tags=["Career Market Operations"])


class SourceReview(BaseModel):
    status: Literal["approved", "rejected"]
    note: str = Field(min_length=20, max_length=2000)


class ProgrammeReview(BaseModel):
    note: str = Field(min_length=20, max_length=2000)


def _admin(current_user):
    user, role = current_user
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def _ready(db: Session):
    if not market_tables_ready(db):
        raise HTTPException(status_code=503, detail="Career market migration is not installed")


def _source_payload(row: CareerMarketSource) -> dict:
    return {
        "id": row.id, "name": row.name, "source_type": row.source_type, "url": row.url,
        "access_status": row.access_status, "access_review_note": row.access_review_note,
        "collection_adapter": row.collection_adapter, "collection_token": row.collection_token,
        "collection_rights_status": row.collection_rights_status,
        "collection_rights_note": row.collection_rights_note,
        "collection_rights_reference_url": row.collection_rights_reference_url,
        "collection_rights_reviewed_at": row.collection_rights_reviewed_at.isoformat() if row.collection_rights_reviewed_at else None,
        "coverage_notes": row.coverage_notes,
        "last_checked_at": row.last_checked_at.isoformat() if row.last_checked_at else None,
    }


@router.get("/admin/dashboard")
def market_operations_dashboard(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _admin(current_user)
    if not market_tables_ready(db):
        return {"ready": False, "sources": [], "programmes": [], "message": "Apply the career market migration first."}
    sources = db.query(CareerMarketSource).order_by(CareerMarketSource.id.desc()).limit(100).all()
    programmes = db.query(CareerHiringProgramme).order_by(CareerHiringProgramme.id.desc()).limit(100).all()
    return {
        "ready": True,
        "sources": [_source_payload(row) for row in sources],
        "programmes": [programme_payload(row) for row in programmes],
        "message": "Only approved sources and recently verified, published programme editions can reach students.",
    }


@router.post("/admin/sources", status_code=201)
def create_market_source(
    request: MarketSourceInput, db: Session = Depends(get_db), current_user=Depends(get_current_user),
):
    _admin(current_user)
    _ready(db)
    row = CareerMarketSource(
        name=request.name.strip(), source_type=request.source_type, url=str(request.url),
        coverage_notes=request.coverage_notes.strip(),
        collection_adapter=request.collection_adapter, collection_token=request.collection_token,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This source URL already exists") from exc
    db.refresh(row)
    return {"source": _source_payload(row)}


@router.post("/admin/sources/{source_id}/review")
def review_market_source(
    source_id: int, request: SourceReview, db: Session = Depends(get_db), current_user=Depends(get_current_user),
):
    _admin(current_user)
    _ready(db)
    row = db.query(CareerMarketSource).filter(CareerMarketSource.id == source_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Source not found")
    row.access_status = request.status
    row.access_review_note = request.note.strip()
    row.last_checked_at = datetime.now(UTC)
    db.commit()
    db.refresh(row)
    return {"source": _source_payload(row)}


@router.post("/admin/programmes", status_code=201)
def create_programme(
    request: ProgrammeInput, db: Session = Depends(get_db), current_user=Depends(get_current_user),
):
    _admin(current_user)
    _ready(db)
    source = db.query(CareerMarketSource).filter(CareerMarketSource.id == request.source_id).first()
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")
    fields = request.model_dump()
    fields["application_url"] = str(request.application_url) if request.application_url else None
    row = CareerHiringProgramme(**fields)
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This programme edition already exists or violates a data rule") from exc
    db.refresh(row)
    return {"programme": programme_payload(row)}


def _approve_programme(row: CareerHiringProgramme, source: CareerMarketSource, reviewer_id: int, note: str):
    if source.access_status != "approved":
        raise HTTPException(status_code=422, detail="Source access must be approved before publication")
    if not row.application_url or not row.eligibility_text.strip() or not row.assessment_text.strip():
        raise HTTPException(status_code=422, detail="Application URL, eligibility and assessment stages are required")
    if row.closes_at and row.closes_at.replace(tzinfo=row.closes_at.tzinfo or UTC) <= datetime.now(UTC):
        raise HTTPException(status_code=422, detail="A closed programme cannot be published as current")
    row.publication_status = "published"
    row.verified_at = datetime.now(UTC)
    row.reviewed_by = reviewer_id
    row.review_note = note.strip()


@router.post("/admin/programmes/{programme_id}/publish")
def publish_programme(
    programme_id: int, request: ProgrammeReview, db: Session = Depends(get_db), current_user=Depends(get_current_user),
):
    admin = _admin(current_user)
    _ready(db)
    row = db.query(CareerHiringProgramme).filter(CareerHiringProgramme.id == programme_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Programme not found")
    if row.publication_status == "expired":
        raise HTTPException(status_code=422, detail="Create a new edition for a changed or expired programme")
    _approve_programme(row, row.source, admin.id, request.note)
    db.commit()
    db.refresh(row)
    return {"programme": programme_payload(row)}


@router.post("/admin/programmes/{programme_id}/expire")
def expire_programme(
    programme_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user),
):
    _admin(current_user)
    _ready(db)
    row = db.query(CareerHiringProgramme).filter(CareerHiringProgramme.id == programme_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Programme not found")
    row.publication_status = "expired"
    db.commit()
    db.refresh(row)
    return {"programme": programme_payload(row)}
