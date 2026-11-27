"""Candidate-scoped API for the Career LeetCode Review workspace."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.career.leetcode_review_service import (
    connect_profile,
    disconnect_profile,
    get_dashboard,
    refresh_profile,
    verify_profile,
)
from backend.integrations.leetcode_provider import LeetCodeProviderError

router = APIRouter(prefix="/career/leetcode", tags=["Career LeetCode Review"])


class ConnectLeetCodeProfileRequest(BaseModel):
    username_or_url: str = Field(min_length=1, max_length=500)


class VerifyLeetCodeProfileRequest(BaseModel):
    verification_code: str = Field(min_length=6, max_length=80)


def _candidate(current_user):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="LeetCode Review is available to students")
    return user


@router.get("/review")
def leetcode_review(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user = _candidate(current_user)
    return get_dashboard(db, user.id)


@router.post("/connect")
def connect_leetcode_profile(
    request: ConnectLeetCodeProfileRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = _candidate(current_user)
    try:
        return connect_profile(db, user.id, request.username_or_url)
    except LeetCodeProviderError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/verify")
def verify_leetcode_profile(
    request: VerifyLeetCodeProfileRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = _candidate(current_user)
    try:
        return verify_profile(db, user.id, request.verification_code)
    except LeetCodeProviderError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/refresh")
def refresh_leetcode_profile(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user = _candidate(current_user)
    try:
        return refresh_profile(db, user.id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/connection")
def disconnect_leetcode_profile(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user = _candidate(current_user)
    disconnect_profile(db, user.id)
    return {"disconnected": True}
