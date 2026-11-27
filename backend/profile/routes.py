import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.models import Candidate
from backend.profile.schemas import ProfileUpdate
from backend.services.cache_service import cache_service

router = APIRouter(prefix="/profile", tags=["Profile"])


def _target_roles(value: str | None) -> list[str]:
    try:
        parsed = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    return [str(role) for role in parsed if isinstance(role, str)] if isinstance(parsed, list) else []


def _profile_payload(user: Candidate) -> dict[str, Any]:
    target_roles = _target_roles(user.target_roles_json)
    fields = [
        user.name,
        user.phone,
        user.university,
        user.degree,
        user.graduation_year,
        target_roles,
        user.skills,
        user.experience,
        user.linkedin_url or user.github_url,
        user.bio,
    ]
    completed = sum(bool(value) for value in fields)
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone or "",
        "university": user.university or "",
        "degree": user.degree or "",
        "graduation_year": user.graduation_year,
        "target_roles": target_roles,
        "skills": user.skills or "",
        "experience": user.experience or "",
        "linkedin_url": user.linkedin_url or "",
        "github_url": user.github_url or "",
        "bio": user.bio or "",
        "completion_percent": round((completed / len(fields)) * 100),
        "private_by_default": True,
        "created_at": user.created_at.isoformat(),
    }


def _candidate(current_user) -> Candidate:
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Profiles are available to students")
    return user


@router.get("")
def get_profile(current_user=Depends(get_current_user)):
    return _profile_payload(_candidate(current_user))


@router.patch("")
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = _candidate(current_user)
    changes = payload.model_dump(exclude_unset=True)
    if "target_roles" in changes:
        user.target_roles_json = json.dumps(changes.pop("target_roles") or [], ensure_ascii=False)
    for field, value in changes.items():
        if field in {"linkedin_url", "github_url"}:
            value = str(value) if value is not None else None
        setattr(user, field, value)
    db.add(user)
    db.commit()
    db.refresh(user)
    cache_service.delete(cache_service.key("candidate", user.id, "profile"))
    return _profile_payload(user)
