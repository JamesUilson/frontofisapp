"""Tizim loglari va bildirishnomalar uchun yordamchi servis."""
from sqlalchemy.orm import Session

from app.models import Notification, SystemLog

#: Qizil (xavfli) deb belgilanadigan harakatlar
DANGER_ACTIONS = {
    "login_failed", "login_unknown_user", "login_locked", "login_rate_limited",
    "login_blocked_account", "access_denied", "user_deleted", "users_bulk_deleted",
    "refresh_token_reuse",
}
#: Sariq (e'tibor talab qiladigan) harakatlar
WARNING_ACTIONS = {
    "password_reset", "member_password_reset", "impersonate", "user_blocked", "member_blocked",
    "session_revoked", "sessions_revoked", "user_demoted",
}


def level_of(action: str | None) -> str:
    if not action:
        return "info"
    if action in DANGER_ACTIONS or action.endswith("_failed") or action.endswith("_denied"):
        return "danger"
    if action in WARNING_ACTIONS or action.endswith("_rejected") or action.endswith("_deleted"):
        return "warning"
    return "info"


def log_action(db: Session, user_id: str | None, action: str, details: str = "", ip: str | None = None) -> None:
    """Harakatni jurnalga yozadi.

    So'rov ichida chaqirilsa, IP, qurilma, joylashuv va API manzili
    avtomatik qo'shiladi (`request_log` middleware'i orqali).
    """
    from app.services import request_log

    meta = request_log.current() or {}
    endpoint = None
    if meta.get("method") and meta.get("path"):
        endpoint = f"{meta['method']} {meta['path']}"[:255]
    try:
        db.add(
            SystemLog(
                user_id=user_id,
                action=action,
                details=(details or "")[:2000],
                ip_address=ip or meta.get("ip"),
                level=level_of(action),
                user_agent=meta.get("user_agent"),
                device=meta.get("device"),
                country=meta.get("country"),
                city=meta.get("city"),
                endpoint=endpoint,
            )
        )
        db.commit()
    except Exception:
        db.rollback()


def notify(db: Session, user_id: str | None, title: str, body: str = "",
           type_: str = "info", link: str | None = None) -> None:
    try:
        db.add(Notification(user_id=user_id, title=title, body=body, type=type_, link=link))
        db.commit()
    except Exception:
        db.rollback()
