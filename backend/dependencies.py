"""FastAPI dependencies for authentication, role-based authorization, and rate limiting."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Optional

from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.models import User
from backend.utils.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)

# Sliding-window rate limiter store (IP -> timestamps)
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def rate_limit_guard(request: Request) -> None:
    """Protect API endpoints from excessive request bursts."""
    if settings.ENV == "test":
        return
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    window = 60.0
    bucket = _RATE_BUCKETS[client_ip]
    while bucket and (now - bucket[0]) > window:
        bucket.popleft()
    if len(bucket) >= settings.RATE_LIMIT_PER_MINUTE:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait a moment before retrying.",
        )
    bucket.append(now)


def _extract_token(
    credentials: Optional[HTTPAuthorizationCredentials],
    token_query: Optional[str] = None,
) -> Optional[str]:
    if credentials and credentials.credentials:
        return credentials.credentials
    if token_query:
        return token_query
    return None


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    token: Optional[str] = Query(default=None, include_in_schema=False),
    db: Session = Depends(get_db),
) -> User:
    """Require a valid JWT bearer token (or download query token) and active user."""
    raw_token = _extract_token(credentials, token)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    payload = decode_access_token(raw_token)
    sub = payload.get("sub")
    if not sub:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject.")

    user = db.query(User).filter(User.id == int(sub)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not found.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated.")
    return user


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Return authenticated user if valid token provided, otherwise None."""
    if not credentials or not credentials.credentials:
        return None
    try:
        payload = decode_access_token(credentials.credentials)
        sub = payload.get("sub")
        if not sub:
            return None
        user = db.query(User).filter(User.id == int(sub), User.is_active == True).first()  # noqa: E712
        return user
    except HTTPException:
        return None


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Authorize only administrator accounts."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return current_user
