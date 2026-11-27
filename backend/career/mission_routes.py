"""Authenticated Career Mission and Proof Card endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.career.mission_schemas import (
    CareerProofSettingsUpdate,
    MissionClaimRequest,
    MissionPeerReviewRequest,
    MissionSubmissionRequest,
)
from backend.career.mission_service import (
    add_peer_review,
    career_proof_card,
    claim_mission,
    mission_dashboard,
    mission_gallery,
    submit_mission,
    update_career_proof_settings,
)


router = APIRouter(prefix="/career/missions", tags=["Career Missions"])


def _candidate(current_user):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Career Missions are available to students")
    return user


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return mission_dashboard(db, _candidate(current_user))


@router.post("/claim", status_code=201)
def claim(request: MissionClaimRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    try:
        return {"mission": claim_mission(db, _candidate(current_user), request.mission_key)}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/assignments/{assignment_id}/submission")
def submit(
    assignment_id: int,
    request: MissionSubmissionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    try:
        return {"mission": submit_mission(db, _candidate(current_user), assignment_id, request)}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/gallery/{mission_key}")
def gallery(mission_key: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    try:
        return mission_gallery(db, _candidate(current_user), mission_key)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/submissions/{submission_id}/reviews", status_code=201)
def review(
    submission_id: int,
    request: MissionPeerReviewRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    try:
        return {"review": add_peer_review(db, _candidate(current_user), submission_id, request)}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/proof-card")
def proof_card(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return career_proof_card(db, _candidate(current_user))


@router.patch("/proof-card")
def update_proof_card(
    request: CareerProofSettingsUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return update_career_proof_settings(db, _candidate(current_user), request)
