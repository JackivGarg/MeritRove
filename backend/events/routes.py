from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.events.models import EventRegistration, PlatformEvent
from backend.platform.time import utc_now

router = APIRouter(prefix="/events", tags=["Events"])


def _event_payload(event: PlatformEvent, interested: bool) -> dict:
    end_time = event.ends_at or event.starts_at
    comparison_time = end_time.astimezone(timezone.utc).replace(tzinfo=None) if end_time.tzinfo else end_time
    effective_status = "past" if comparison_time < utc_now() else event.status
    return {
        "id": event.id,
        "slug": event.slug,
        "title": event.title,
        "description": event.description,
        "event_type": event.event_type,
        "starts_at": event.starts_at.isoformat(),
        "ends_at": event.ends_at.isoformat() if event.ends_at else None,
        "location": event.location,
        "is_virtual": event.is_virtual,
        "status": effective_status,
        "interested": interested,
    }


@router.get("")
def list_events(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, _ = current_user
    rows = db.query(PlatformEvent).filter(PlatformEvent.status != "cancelled").order_by(
        PlatformEvent.status.desc(), PlatformEvent.starts_at.asc()
    ).all()
    event_ids = [row.id for row in rows]
    interested_ids = {
        row.event_id for row in db.query(EventRegistration).filter(
            EventRegistration.candidate_id == user.id,
            EventRegistration.event_id.in_(event_ids),
            EventRegistration.interest_status.in_(["interested", "registered"]),
        ).all()
    } if event_ids else set()
    return {"events": [_event_payload(row, row.id in interested_ids) for row in rows]}


@router.post("/{event_id}/interest")
def register_interest(event_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can register interest")
    event = db.query(PlatformEvent).filter(PlatformEvent.id == event_id, PlatformEvent.status == "upcoming").first()
    if not event:
        raise HTTPException(status_code=404, detail="Upcoming event not found")
    end_time = event.ends_at or event.starts_at
    comparison_time = end_time.astimezone(timezone.utc).replace(tzinfo=None) if end_time.tzinfo else end_time
    if comparison_time < utc_now():
        raise HTTPException(status_code=409, detail="This event has already ended")
    registration = db.query(EventRegistration).filter(
        EventRegistration.event_id == event_id,
        EventRegistration.candidate_id == user.id,
    ).first()
    if registration:
        registration.interest_status = "interested"
    else:
        registration = EventRegistration(event_id=event_id, candidate_id=user.id, interest_status="interested")
        db.add(registration)
    db.commit()
    return {"event_id": event_id, "interested": True}


@router.delete("/{event_id}/interest")
def cancel_interest(event_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can update event interest")
    registration = db.query(EventRegistration).filter(
        EventRegistration.event_id == event_id,
        EventRegistration.candidate_id == user.id,
    ).first()
    if registration:
        registration.interest_status = "cancelled"
        db.commit()
    return {"event_id": event_id, "interested": False}
