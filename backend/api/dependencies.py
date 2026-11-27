"""Request dependencies that can be reused by every platform area."""

from fastapi import Depends, HTTPException, Security
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from backend.api.paths import API_V1_PREFIX
from backend.auth import decode_token
from backend.database import SessionLocal
from backend.models import Candidate

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{API_V1_PREFIX}/auth/login")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(token: str = Security(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = decode_token(token)
        subject = payload.get("sub")
        role = payload.get("role")
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid token") from exc
    if not subject or role not in {"candidate", "admin"}:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(Candidate).filter(Candidate.email == subject).first()
    if not user or user.role != role:
        raise HTTPException(status_code=401, detail="User not found")
    return user, role


class RoleChecker:
    def __init__(self, allowed_roles: list[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user=Depends(get_current_user)):
        user, role = current_user
        if role == "admin" or role in self.allowed_roles:
            return user, role
        raise HTTPException(status_code=403, detail="Not authorized")


allow_candidate = RoleChecker(["candidate"])
allow_admin = RoleChecker(["admin"])
