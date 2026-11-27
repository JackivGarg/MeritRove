from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.readiness.service import get_or_create_readiness, get_readiness_history
from backend.services.cache_service import cache_service

router = APIRouter(prefix="/readiness", tags=["Placement Readiness"])


def readiness_cache_key(candidate_id: int) -> str:
    return cache_service.key("candidate", candidate_id, "readiness")


def invalidate_readiness_cache(candidate_id: int) -> None:
    cache_service.delete(readiness_cache_key(candidate_id))


@router.get("")
def placement_readiness(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Placement readiness is available to students")
    cache_key = readiness_cache_key(user.id)
    cached = cache_service.get_json(cache_key)
    if isinstance(cached, dict):
        return cached
    payload = get_or_create_readiness(db, user.id)
    # This is derived evidence, never source resume content. Client-side
    # invalidation handles meaningful actions; this also avoids repeated
    # Supabase work while users move through nearby tabs.
    cache_service.set_json(cache_key, payload, 3 * 60)
    return payload


@router.post("/refresh")
def refresh_placement_readiness(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Placement readiness is available to students")
    invalidate_readiness_cache(user.id)
    payload = get_or_create_readiness(db, user.id)
    cache_service.set_json(readiness_cache_key(user.id), payload, 3 * 60)
    return {**payload, "refreshed": True}


@router.get("/history")
def placement_readiness_history(
    limit: int = 12,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Placement readiness is available to students")
    return get_readiness_history(db, user.id, limit=limit)
