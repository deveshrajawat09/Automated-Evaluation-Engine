from datetime import datetime, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError

from app import database
from app.core.config import settings
from app.schemas import Role
from app.store import judge_assignments, refresh_sessions, users

bearer_scheme = HTTPBearer(auto_error=False)


def current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> dict:
    token = request.cookies.get("hackeval_access")
    if not token and credentials:
        token = credentials.credentials
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
        )
    try:
        if database.postgres_storage_enabled():
            user = database.get_user_by_id(payload.get("sub", ""))
            session = database.get_refresh_session_by_id(payload.get("sid", ""))
        else:
            user = users.get(payload.get("sub", ""))
            session = refresh_sessions.get(payload.get("sid", ""))
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail="Authentication storage is unavailable") from error
    if not user or not session or session.get("user_id") != user["id"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token")
    expires_at = session["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        if database.postgres_storage_enabled():
            database.delete_refresh_session(session["id"])
        else:
            refresh_sessions.pop(session["id"], None)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    if not user.get("is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is deactivated")
    return user


def require_roles(*roles: Role):
    def verify(user: Annotated[dict, Depends(current_user)]) -> dict:
        if user["role"] != Role.ADMIN.value and user["role"] not in {role.value for role in roles}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your role does not have access to this resource")
        return user
    return verify


def has_hackathon_access(user: dict, hackathon_id: str) -> bool:
    role = user["role"]
    if role == Role.ADMIN:
        return True
    if role == Role.ORGANIZER:
        if database.postgres_storage_enabled():
            try:
                hackathon = database.get_hackathon_by_id(hackathon_id)
            except SQLAlchemyError as error:
                raise HTTPException(status_code=503, detail="Authorization storage is unavailable") from error
            return bool(hackathon and hackathon.get("host_admin_id") == user["id"])
        from app.store import hackathons
        return hackathons.get(hackathon_id, {}).get("host_admin_id") == user["id"]
    if role == Role.JUDGE:
        if database.postgres_storage_enabled():
            try:
                return database.has_judge_assignment(user["id"], hackathon_id)
            except SQLAlchemyError as error:
                raise HTTPException(status_code=503, detail="Authorization storage is unavailable") from error
        return any(
            assignment["judge_id"] == user["id"] and assignment["hackathon_id"] == hackathon_id
            for assignment in judge_assignments.values()
        )
    return False


def require_hackathon_access(user: dict, hackathon_id: str) -> None:
    if not has_hackathon_access(user, hackathon_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not assigned to this hackathon")


def require_hackathon_manager(user: dict, hackathon_id: str) -> None:
    if user["role"] == Role.ADMIN:
        return
    if user["role"] != Role.ORGANIZER or not has_hackathon_access(user, hackathon_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not manage this hackathon")


def ensure_registration_open(hackathon: dict) -> None:
    deadline = hackathon.get("registration_deadline")
    if isinstance(deadline, str):
        deadline = datetime.fromisoformat(deadline)
    if deadline and deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    if deadline and deadline <= datetime.now(timezone.utc):
        raise HTTPException(status_code=403, detail="Hackathon registration is closed")
    if hackathon["participants"] >= hackathon["max_participants"]:
        raise HTTPException(status_code=422, detail="Hackathon has reached its participant limit")
