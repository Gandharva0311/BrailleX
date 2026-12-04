"""Authentication, profile, and password-recovery API routes."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import User, UserProfile, UserSettings
from backend.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from backend.utils.logger import log_event
from backend.utils.security import (
    create_access_token,
    hash_password,
    hash_reset_token,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat(),
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "profile": {
            "full_name": user.profile.full_name if user.profile else "",
            "bio": user.profile.bio if user.profile else "",
            "accessibility_needs": user.profile.accessibility_needs if user.profile else "",
            "preferred_input_mode": user.profile.preferred_input_mode if user.profile else "text",
            "avatar_color": user.profile.avatar_color if user.profile else "#1d4ed8",
        },
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> dict:
    """Register a new standard BrailleX user account."""
    existing = (
        db.query(User)
        .filter(or_(User.email == payload.email, User.username == payload.username))
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email or username already exists.",
        )

    user = User(
        username=payload.username,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role="user",
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    db.add(UserProfile(user_id=user.id, full_name=payload.full_name or payload.username))
    db.add(UserSettings(user_id=user.id))
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.role)
    log_event(db, "INFO", "auth", f"User registered: {user.username}", user_id=user.id)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> dict:
    """Authenticate by email or username and return a signed JWT token."""
    ident = payload.identifier.strip()
    user = (
        db.query(User)
        .filter(or_(User.email == ident.lower(), User.username == ident))
        .first()
    )
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated by an administrator.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.role)
    log_event(db, "INFO", "auth", f"User signed in: {user.username}", user_id=user.id)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Acknowledge user sign-out (client discards JWT)."""
    log_event(db, "INFO", "auth", f"User signed out: {current_user.username}", user_id=current_user.id)
    return {"message": "Successfully signed out."}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)) -> dict:
    """Return current authenticated user and profile."""
    return {"user": _serialize_user(current_user)}


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Update authenticated user's profile fields."""
    profile = current_user.profile
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    for field in ("full_name", "bio", "accessibility_needs", "preferred_input_mode", "avatar_color"):
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val.strip())

    db.commit()
    db.refresh(current_user)
    return {"message": "Profile updated.", "user": _serialize_user(current_user)}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)) -> dict:
    """Generate a time-limited password reset token."""
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    response: dict = {
        "message": "If an account exists for that email, a password reset token has been generated."
    }
    if user:
        raw_token = secrets.token_urlsafe(12)
        user.reset_token_hash = hash_reset_token(raw_token)
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
        db.commit()
        log_event(db, "INFO", "auth", "Password reset token issued", user_id=user.id)
        # In local offline/dev deployments without SMTP, expose reset code so users can complete flow
        if settings.ENV in ("development", "test"):
            response["dev_reset_token"] = raw_token
    return response


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)) -> dict:
    """Verify reset token and update user password securely."""
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or not user.reset_token_hash or not user.reset_token_expires_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")

    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > exp:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired.")

    if hash_reset_token(payload.reset_token.strip()) != user.reset_token_hash:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset token.")

    user.hashed_password = hash_password(payload.new_password)
    user.reset_token_hash = None
    user.reset_token_expires_at = None
    db.commit()
    log_event(db, "INFO", "auth", "Password updated via reset token", user_id=user.id)
    return {"message": "Password has been reset successfully. You can now sign in."}
