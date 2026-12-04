"""Application logging helper persisting structured events to SQLite and stdout."""

from __future__ import annotations

import logging
from typing import Optional
from sqlalchemy.orm import Session

from backend.models import AdminActivity, ApplicationLog

py_logger = logging.getLogger("braillex")
if not py_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s %(name)s: %(message)s"))
    py_logger.addHandler(handler)
    py_logger.setLevel(logging.INFO)


def log_event(
    db: Optional[Session],
    level: str,
    module: str,
    message: str,
    user_id: Optional[int] = None,
    details: str = "",
) -> None:
    """Write log entry to Python logger and optionally to application_logs table."""
    lvl = level.upper()
    log_fn = getattr(py_logger, lvl.lower(), py_logger.info)
    log_fn("[%s] %s", module, message)

    if db is not None:
        try:
            entry = ApplicationLog(
                level=lvl,
                module=module,
                message=message[:2000],
                user_id=user_id,
                details=details[:4000],
            )
            db.add(entry)
            db.commit()
        except Exception:
            db.rollback()


def log_admin_action(
    db: Session,
    admin_user_id: int,
    action: str,
    target_type: str,
    target_id: Optional[str] = None,
    details: str = "",
) -> None:
    """Record an administrative action in admin_activity."""
    try:
        db.add(
            AdminActivity(
                admin_user_id=admin_user_id,
                action=action,
                target_type=target_type,
                target_id=str(target_id) if target_id is not None else None,
                details=details,
            )
        )
        db.commit()
    except Exception:
        db.rollback()
