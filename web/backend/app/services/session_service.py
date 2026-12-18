"""Kirish seanslari: yaratish, tekshirish, yakunlash va qurilmani aniqlash."""
from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.session import UserSession

#: Oxirgi faollik vaqti shu oraliqdan tez-tez yozilmaydi (bazaga ortiqcha yuk bo'lmasin)
TOUCH_EVERY = timedelta(seconds=60)
#: Muddati o'tgan / yakunlangan seanslar shuncha vaqtdan keyin o'chiriladi
KEEP_ENDED = timedelta(days=30)


def _lifetime() -> timedelta:
    return timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)


def _ip(request: Request | None) -> str | None:
    if request is None:
        return None
    # X-Real-IP — nginx yozgan haqiqiy IP (soxtalashtirib bo'lmaydi)
    real = request.headers.get("x-real-ip")
    if real:
        return real.strip()[:64]
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host[:64] if request.client else None


def start(db: Session, user_id: str, request: Request | None, method: str = "password") -> UserSession:
    """Yangi seans ochadi (kirish paytida)."""
    now = datetime.utcnow()
    row = UserSession(
        sid=secrets.token_urlsafe(24),
        user_id=user_id,
        created_at=now,
        last_seen_at=now,
        expires_at=now + _lifetime(),
        ip=_ip(request),
        user_agent=(request.headers.get("user-agent") or "")[:512] if request else None,
        method=method,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_active(db: Session, sid: str | None) -> UserSession | None:
    if not sid:
        return None
    row = db.query(UserSession).filter(UserSession.sid == sid).first()
    if row is None or row.revoked_at is not None or row.expires_at <= datetime.utcnow():
        return None
    return row


def touch(db: Session, row: UserSession, request: Request | None = None, *, extend: bool = False) -> None:
    """Oxirgi faollik vaqti va IP'ni yangilaydi; `extend` — refresh paytida muddatni uzaytiradi."""
    now = datetime.utcnow()
    changed = False
    if extend:
        row.expires_at = now + _lifetime()
        changed = True
    if now - (row.last_seen_at or now - TOUCH_EVERY * 2) >= TOUCH_EVERY or extend:
        row.last_seen_at = now
        ip = _ip(request)
        if ip:
            row.ip = ip
        changed = True
    if changed:
        db.commit()


def new_refresh_jti(db: Session, row: UserSession) -> str:
    """Seans uchun yangi bir martalik refresh identifikatori (eskisi kuchini yo'qotadi)."""
    row.refresh_jti = secrets.token_urlsafe(18)
    db.commit()
    return row.refresh_jti


def rotate_refresh_jti(db: Session, row: UserSession, expected: str | None) -> str | None:
    """Refresh identifikatorini atomar almashtiradi (faqat hozirgisi `expected` bo'lsa).

    Ikki so'rov bir xil token bilan bir vaqtda kelsa, faqat bittasi yutadi —
    ikkinchisi `None` oladi va rad etiladi.
    """
    new = secrets.token_urlsafe(18)
    query = db.query(UserSession).filter(UserSession.id == row.id)
    if expected:
        query = query.filter(UserSession.refresh_jti == expected)
    else:
        query = query.filter(UserSession.refresh_jti.is_(None))
    changed = query.update({UserSession.refresh_jti: new}, synchronize_session=False)
    db.commit()
    if not changed:
        return None
    db.refresh(row)
    return new


def revoke(db: Session, row: UserSession, reason: str) -> None:
    if row.revoked_at is None:
        row.revoked_at = datetime.utcnow()
        row.revoked_reason = reason
        db.commit()


def revoke_all(db: Session, user_id: str, reason: str, *, except_sid: str | None = None) -> int:
    """Foydalanuvchining barcha faol seanslarini yakunlaydi (joriydan tashqari)."""
    now = datetime.utcnow()
    query = db.query(UserSession).filter(
        UserSession.user_id == user_id,
        UserSession.revoked_at.is_(None),
        UserSession.expires_at > now,
    )
    if except_sid:
        query = query.filter(UserSession.sid != except_sid)
    count = 0
    for row in query.all():
        row.revoked_at = now
        row.revoked_reason = reason
        count += 1
    if count:
        db.commit()
    return count


def active_for(db: Session, user_id: str) -> list[UserSession]:
    now = datetime.utcnow()
    return (
        db.query(UserSession)
        .filter(
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
        .order_by(UserSession.last_seen_at.desc())
        .all()
    )


def cleanup(db: Session) -> int:
    """Uzoq vaqt oldin tugagan seanslarni o'chiradi (ishga tushganda)."""
    border = datetime.utcnow() - KEEP_ENDED
    count = (
        db.query(UserSession)
        .filter((UserSession.expires_at < border) | (UserSession.revoked_at < border))
        .delete(synchronize_session=False)
    )
    db.commit()
    return count


# --------------------------------------------------------- qurilmani aniqlash
_BROWSERS: list[tuple[str, str]] = [
    (r"Edg(?:A|iOS)?/(\d+)", "Microsoft Edge"),
    (r"OPR/(\d+)|Opera/(\d+)", "Opera"),
    (r"YaBrowser/(\d+)", "Yandex Browser"),
    (r"SamsungBrowser/(\d+)", "Samsung Internet"),
    (r"(?:Firefox|FxiOS)/(\d+)", "Firefox"),
    (r"CriOS/(\d+)", "Chrome"),
    (r"Chrome/(\d+)", "Chrome"),
    (r"Version/(\d+)[.\d]* (?:Mobile/\S+ )?Safari/", "Safari"),
]


def describe(user_agent: str | None) -> dict:
    """User-Agent'dan brauzer, operatsion tizim va qurilma turini ajratadi."""
    ua = user_agent or ""
    browser = None
    for pattern, name in _BROWSERS:
        match = re.search(pattern, ua)
        if match:
            version = next((group for group in match.groups() if group), None)
            browser = f"{name} {version}" if version else name
            break
    if browser is None and "Telegram" in ua:
        browser = "Telegram"

    os_name = None
    model = None
    if "iPhone" in ua:
        version = re.search(r"OS (\d+)[_\d]*", ua)
        os_name = f"iOS {version.group(1)}" if version else "iOS"
        model = "iPhone"
    elif "iPad" in ua:
        version = re.search(r"OS (\d+)[_\d]*", ua)
        os_name = f"iPadOS {version.group(1)}" if version else "iPadOS"
        model = "iPad"
    elif "Android" in ua:
        version = re.search(r"Android (\d+(?:\.\d+)?)", ua)
        os_name = f"Android {version.group(1)}" if version else "Android"
        device = re.search(r"Android [\d.]+; (?:[a-z]{2}-[a-z]{2}; )?([^;)]+?)(?: Build/[^;)]*)?\)", ua)
        if device and device.group(1).strip() not in ("K", "wv"):
            model = device.group(1).strip()
    elif "Windows NT" in ua:
        os_name = "Windows"
    elif "CrOS" in ua:
        os_name = "ChromeOS"
    elif "Mac OS X" in ua or "Macintosh" in ua:
        os_name = "macOS"
    elif "Linux" in ua:
        os_name = "Linux"

    if "iPad" in ua or ("Android" in ua and "Mobile" not in ua):
        kind = "tablet"
    elif "Mobi" in ua or "iPhone" in ua or "Android" in ua:
        kind = "mobile"
    elif ua:
        kind = "desktop"
    else:
        kind = "unknown"

    return {"browser": browser, "os": os_name, "model": model, "kind": kind}
