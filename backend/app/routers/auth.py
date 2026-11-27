from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hashlib
import hmac
import secrets
import smtplib
from uuid import uuid4

import jwt
from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy.exc import SQLAlchemyError

from app import database
from app.core.config import settings
from app.core.rate_limit import auth_limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.routers.dependencies import current_user
from app.schemas import (
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    PortalAccessVerifyRequest,
    RegisterRequest,
    Role,
    TokenResponse,
    UserOut,
)
from app.store import audit, password_reset_tokens, platform_settings, refresh_sessions, save_store, users

router = APIRouter(prefix="/auth", tags=["Authentication"])
ACCESS_COOKIE = "hackeval_access"
REFRESH_COOKIE = "hackeval_refresh"
PRIVILEGED_ROLES = {Role.ORGANIZER.value, Role.JUDGE.value, Role.ADMIN.value}


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str, refresh_seconds: int, persistent: bool) -> None:
    secure = settings.environment in {"production", "staging"}
    cookie_lifetime = refresh_seconds if persistent else None
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=min(settings.access_token_minutes * 60, refresh_seconds),
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=cookie_lifetime,
        httponly=True,
        secure=secure,
        samesite="strict",
        path="/api/auth",
    )


def _rate_limit(request: Request, action: str) -> None:
    try:
        allowed = auth_limiter.allow(f"{action}:{request.client.host if request.client else 'unknown'}")
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail="Authentication rate limiter is unavailable") from error
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many authentication attempts. Try again later.",
            headers={"Retry-After": "60"},
        )


def _portal_access_password_matches(supplied: str | None) -> bool:
    expected = settings.portal_access_password
    return bool(
        expected
        and supplied
        and hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))
    )


@router.post("/portal-access/verify")
def verify_portal_access(payload: PortalAccessVerifyRequest, request: Request) -> dict[str, bool]:
    _rate_limit(request, "portal-access")
    if not settings.portal_access_password:
        raise HTTPException(status_code=503, detail="Privileged portal access is not configured")
    if not _portal_access_password_matches(payload.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect portal access password")
    return {"verified": True}


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request) -> dict:
    _rate_limit(request, "register")
    if not platform_settings.get("student_registration_enabled", True):
        raise HTTPException(status_code=403, detail="Student registration is currently closed")
    if any(user["email"].lower() == payload.email.lower() for user in users.values()):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")
    if payload.role != Role.PARTICIPANT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Privileged roles must be provisioned by a platform administrator",
        )
    now = datetime.now(timezone.utc).isoformat()
    user = {
        "id": str(uuid4()),
        "name": payload.name,
        "email": str(payload.email),
        "role": Role.PARTICIPANT.value,
        "password_hash": hash_password(payload.password),
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    users[user["id"]] = user
    audit(user["id"], "REGISTER", "user", user["id"], "Created participant account")
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, response: Response) -> dict:
    _rate_limit(request, "login")
    try:
        user = (
            database.get_user_by_email(payload.email)
            if database.postgres_storage_enabled()
            else next((item for item in users.values() if item["email"].lower() == payload.email.lower()), None)
        )
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail="Authentication storage is unavailable") from error
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    if not user.get("is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is deactivated")
    if payload.portal and payload.portal.value != user["role"] and user["role"] != Role.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account cannot access that portal")
    if user["role"] in PRIVILEGED_ROLES or (payload.portal and payload.portal.value in PRIVILEGED_ROLES):
        if not settings.portal_access_password:
            raise HTTPException(status_code=503, detail="Privileged portal access is not configured")
        if not _portal_access_password_matches(payload.portal_access_password):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Portal access password is required")

    now = datetime.now(timezone.utc)
    persistent = payload.remember_me
    lifetime = (
        timedelta(days=settings.remembered_refresh_token_days)
        if persistent
        else timedelta(hours=settings.refresh_token_hours)
    )
    session_id = str(uuid4())
    refresh_token = secrets.token_urlsafe(48)
    refresh_sessions[session_id] = {
        "id": session_id,
        "user_id": user["id"],
        "refresh_token_hash": _token_hash(refresh_token),
        "expires_at": now + lifetime,
        "created_at": now,
        "remember_me": persistent,
    }
    access_token = create_access_token(user["id"], user["role"], session_id)
    _set_auth_cookies(response, access_token, refresh_token, int(lifetime.total_seconds()), persistent)
    audit(user["id"], "LOGIN", "user", user["id"], "Authenticated successfully")
    return {"id": user["id"], "role": user["role"], "name": user["name"]}


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, request: Request) -> dict[str, str]:
    _rate_limit(request, "password-reset")
    if not settings.smtp_host or not settings.smtp_from:
        raise HTTPException(status_code=503, detail="Password recovery email is not configured")
    user = next((item for item in users.values() if item["email"].lower() == payload.email.lower()), None)
    if user:
        now = datetime.now(timezone.utc)
        reset_token = secrets.token_urlsafe(36)
        token_id = str(uuid4())
        password_reset_tokens[token_id] = {
            "id": token_id,
            "user_id": user["id"],
            "token_hash": _token_hash(reset_token),
            "expires_at": now + timedelta(minutes=15),
            "created_at": now,
        }
        reset_link = f"{settings.frontend_url}/reset-password?token={reset_token}"
        message = EmailMessage()
        message["Subject"] = "Reset your HackEval password"
        message["From"] = settings.smtp_from
        message["To"] = user["email"]
        message.set_content(
            f"Use this one-time link to reset your HackEval password. It expires in 15 minutes:\n\n{reset_link}\n"
        )
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
                smtp.starttls()
                if settings.smtp_username:
                    smtp.login(settings.smtp_username, settings.smtp_password)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException) as error:
            password_reset_tokens.pop(token_id, None)
            raise HTTPException(status_code=503, detail="Password recovery email could not be sent") from error
        audit(user["id"], "PASSWORD_RESET_REQUEST", "user", user["id"], "Requested password reset")
    return {"message": "If that account exists, password reset instructions have been sent."}


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirm, request: Request) -> dict[str, str]:
    _rate_limit(request, "password-reset-confirm")
    expected_hash = _token_hash(payload.token)
    token_id = next(
        (
            key for key, item in password_reset_tokens.items()
            if hmac.compare_digest(item["token_hash"], expected_hash)
        ),
        None,
    )
    if not token_id:
        raise HTTPException(status_code=400, detail="Password reset token is invalid or expired")
    reset = password_reset_tokens[token_id]
    expires_at = reset["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    target = users.get(reset["user_id"])
    if expires_at <= datetime.now(timezone.utc) or not target:
        password_reset_tokens.pop(token_id, None)
        save_store()
        raise HTTPException(status_code=400, detail="Password reset token is invalid or expired")
    target["password_hash"] = hash_password(payload.password)
    target["updated_at"] = datetime.now(timezone.utc).isoformat()
    password_reset_tokens.pop(token_id, None)
    for session_id in [
        key for key, session in refresh_sessions.items()
        if session["user_id"] == target["id"]
    ]:
        refresh_sessions.pop(session_id, None)
    audit(target["id"], "PASSWORD_RESET", "user", target["id"], "Changed password and revoked active sessions")
    return {"message": "Password changed. Please sign in again."}


@router.post("/refresh", response_model=TokenResponse)
def refresh(request: Request, response: Response) -> dict:
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session is required")
    supplied_hash = _token_hash(refresh_token)
    try:
        session = (
            database.get_refresh_session_by_hash(supplied_hash)
            if database.postgres_storage_enabled()
            else next(
                (
                    item for item in refresh_sessions.values()
                    if hmac.compare_digest(item["refresh_token_hash"], supplied_hash)
                ),
                None,
            )
        )
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail="Authentication storage is unavailable") from error
    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh session")
    expires_at = session["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    try:
        user = (
            database.get_user_by_id(session["user_id"])
            if database.postgres_storage_enabled()
            else users.get(session["user_id"])
        )
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail="Authentication storage is unavailable") from error
    if expires_at <= datetime.now(timezone.utc) or not user or not user.get("is_active", True):
        if database.postgres_storage_enabled():
            try:
                database.delete_refresh_session(session["id"])
            except SQLAlchemyError as error:
                raise HTTPException(status_code=503, detail="Authentication storage is unavailable") from error
        else:
            refresh_sessions.pop(session["id"], None)
            save_store()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session has expired")

    replacement = secrets.token_urlsafe(48)
    replacement_hash = _token_hash(replacement)
    if database.postgres_storage_enabled():
        if not database.update_refresh_token(session["id"], supplied_hash, replacement_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh session")
    else:
        session["refresh_token_hash"] = replacement_hash
        refresh_sessions[session["id"]] = session
    persistent = bool(session.get("remember_me", False))
    seconds_remaining = max(1, int((expires_at - datetime.now(timezone.utc)).total_seconds()))
    access_token = create_access_token(user["id"], user["role"], session["id"])
    _set_auth_cookies(response, access_token, replacement, seconds_remaining, persistent)
    if not database.postgres_storage_enabled():
        save_store()
    return {"id": user["id"], "role": user["role"], "name": user["name"]}


@router.get("/me", response_model=UserOut)
def me(request: Request) -> dict:
    return current_user(request, None)


@router.post("/logout")
def logout(request: Request, response: Response) -> dict[str, str]:
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    session_id = None
    try:
        if refresh_token:
            token_hash = _token_hash(refresh_token)
            if database.postgres_storage_enabled():
                session = database.get_refresh_session_by_hash(token_hash)
                session_id = session["id"] if session else None
            else:
                session_id = next(
                    (
                        key for key, item in refresh_sessions.items()
                        if hmac.compare_digest(item["refresh_token_hash"], token_hash)
                    ),
                    None,
                )
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail="Authentication storage is unavailable") from error
    access_token = request.cookies.get(ACCESS_COOKIE)
    if access_token:
        try:
            session_id = jwt.decode(access_token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]).get("sid") or session_id
        except jwt.PyJWTError:
            pass
    try:
        session = (
            database.get_refresh_session_by_id(session_id)
            if session_id and database.postgres_storage_enabled()
            else refresh_sessions.get(session_id, {}) if session_id else {}
        )
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail="Authentication storage is unavailable") from error
    actor_id = session.get("user_id") if session else None
    if session_id:
        if database.postgres_storage_enabled():
            try:
                database.delete_refresh_session(session_id)
            except SQLAlchemyError as error:
                raise HTTPException(status_code=503, detail="Authentication storage is unavailable") from error
            refresh_sessions.pop(session_id, None)
        else:
            refresh_sessions.pop(session_id, None)
        if actor_id:
            audit(actor_id, "LOGOUT", "user", actor_id, "Signed out and revoked session")
        else:
            save_store()
    secure = settings.environment in {"production", "staging"}
    response.delete_cookie(ACCESS_COOKIE, path="/", secure=secure, httponly=True, samesite="lax")
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth", secure=secure, httponly=True, samesite="strict")
    return {"message": "Signed out"}
