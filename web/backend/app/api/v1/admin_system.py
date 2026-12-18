"""Tizim jurnallari va texnik holat.

Ko'ra oladi: bosh administrator va raqamli tizimlar mas'uli (dasturiy
ta'minot mutaxassisi, `it`). Bu yerda faqat **o'qish** — sozlamalar va
ma'lumotlar o'zgartirilmaydi.

  • /admin/logs           — harakatlar jurnali (kirish, xato urinish, hisobot …)
  • /admin/logs/requests  — API so'rovlari: status kodi, vaqt, IP, joylashuv
  • /admin/logs/stats     — so'nggi 24 soat xulosasi
  • /admin/system         — baza va server holati, sozlamalar (sirsiz)
"""
from __future__ import annotations

import os
import platform
import sys
import time
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import and_, func, inspect, or_, text

from app.api.deps import DbSession, require_roles
from app.core.config import settings
from app.db.session import engine
from app.models import RequestLog, Role, SystemLog, User
from app.schemas.common import Page as PageSchema

router = APIRouter(prefix="/admin", tags=["admin:system"])

SystemViewer = Annotated[User, Depends(require_roles(*Role.SYSTEM_VIEWERS))]

STARTED_AT = time.time()


# ------------------------------------------------------------------ sxemalar
class LogOut(BaseModel):
    id: int
    user_id: str | None = None
    full_name: str | None = None
    role: str | None = None
    action: str | None = None
    details: str | None = None
    ip_address: str | None = None
    timestamp: datetime
    level: str = "info"
    device: str | None = None
    user_agent: str | None = None
    country: str | None = None
    city: str | None = None
    endpoint: str | None = None


class RequestOut(BaseModel):
    id: int
    timestamp: datetime
    method: str
    path: str
    query: str | None = None
    status: int
    duration_ms: int
    user_id: str | None = None
    full_name: str | None = None
    role: str | None = None
    ip_address: str | None = None
    device: str | None = None
    user_agent: str | None = None
    country: str | None = None
    city: str | None = None
    error: str | None = None


class CountItem(BaseModel):
    label: str
    value: int
    extra: str | None = None


class StatsOut(BaseModel):
    hours: int
    requests: int
    ok: int
    client_errors: int
    server_errors: int
    rate_limited: int
    unauthorized: int
    forbidden: int
    not_found: int
    failed_logins: int
    logins: int
    slow: int
    avg_ms: int
    top_errors: list[CountItem] = []
    suspicious_ips: list[CountItem] = []
    hourly: list[dict] = []


# ---------------------------------------------------------------- yordamchi
def _parse_dt(value: str | None, end: bool = False) -> datetime | None:
    """«2026-12-09» yoki «2026-12-09T14:30» (Toshkent vaqti) → UTC."""
    if not value:
        return None
    try:
        if len(value) == 10:
            moment = datetime.strptime(value, "%Y-%m-%d")
            if end:
                moment += timedelta(days=1)
        else:
            moment = datetime.fromisoformat(value[:19])
    except ValueError:
        return None
    # Bazada vaqt UTC'da; foydalanuvchi Toshkent vaqtida (UTC+5) kiritadi
    return moment - timedelta(hours=5)


def _names(db, ids: set[str]) -> dict[str, tuple[str | None, str | None]]:
    ids = {value for value in ids if value}
    if not ids:
        return {}
    return {
        row.user_id: (row.full_name, row.role)
        for row in db.query(User.user_id, User.full_name, User.role).filter(User.user_id.in_(list(ids))).all()
    }


def _page(total: int, page: int, per_page: int) -> int:
    return max(1, -(-total // per_page))


# ------------------------------------------------------------ harakatlar
@router.get("/logs", response_model=PageSchema[LogOut])
def logs(
    _: SystemViewer,
    db: DbSession,
    q: str | None = Query(None, max_length=120),
    action: str | None = Query(None, max_length=400),
    level: str | None = Query(None, pattern="^(info|warning|danger)$"),
    user_id: str | None = Query(None, max_length=64),
    ip: str | None = Query(None, max_length=64),
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
):
    """Harakatlar jurnali: kim, qachon (soniyagacha), nima qildi, qayerdan."""
    query = db.query(SystemLog)
    if action:
        actions = [item.strip() for item in action.split(",") if item.strip()]
        if actions:
            query = query.filter(SystemLog.action.in_(actions))
    if level:
        from app.services.logging_service import DANGER_ACTIONS, WARNING_ACTIONS

        # Eski yozuvlarda daraja yo'q — harakat nomidan aniqlanadi
        legacy = {
            "danger": or_(SystemLog.action.in_(tuple(DANGER_ACTIONS)), SystemLog.action.like("%_failed")),
            "warning": SystemLog.action.in_(tuple(WARNING_ACTIONS)),
        }.get(level)
        condition = SystemLog.level == level
        if legacy is not None:
            condition = or_(condition, and_(SystemLog.level.is_(None), legacy))
        elif level == "info":
            condition = or_(condition, SystemLog.level.is_(None))
        query = query.filter(condition)
    if user_id:
        query = query.filter(SystemLog.user_id == user_id.strip())
    if ip:
        query = query.filter(SystemLog.ip_address == ip.strip())
    start, finish = _parse_dt(date_from), _parse_dt(date_to, end=True)
    if start:
        query = query.filter(SystemLog.timestamp >= start)
    if finish:
        query = query.filter(SystemLog.timestamp < finish)
    if q:
        needle = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(SystemLog.user_id).like(needle),
                func.lower(SystemLog.action).like(needle),
                func.lower(SystemLog.details).like(needle),
                func.lower(SystemLog.ip_address).like(needle),
                func.lower(SystemLog.endpoint).like(needle),
                func.lower(SystemLog.device).like(needle),
            )
        )

    total = query.count()
    rows = query.order_by(SystemLog.timestamp.desc(), SystemLog.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    names = _names(db, {row.user_id for row in rows})
    from app.services.logging_service import level_of

    return PageSchema[LogOut](
        items=[
            LogOut(
                id=row.id,
                user_id=row.user_id,
                full_name=(names.get(row.user_id or "") or (None, None))[0],
                role=(names.get(row.user_id or "") or (None, None))[1],
                action=row.action,
                details=row.details,
                ip_address=row.ip_address,
                timestamp=row.timestamp,
                level=row.level or level_of(row.action),
                device=row.device,
                user_agent=row.user_agent,
                country=row.country,
                city=row.city,
                endpoint=row.endpoint,
            )
            for row in rows
        ],
        total=total,
        page=page,
        per_page=per_page,
        pages=_page(total, page, per_page),
    )


@router.get("/logs/actions", response_model=list[CountItem])
def log_actions(_: SystemViewer, db: DbSession):
    """Filtr uchun: jurnaldagi harakat turlari (ko'pdan ozga)."""
    rows = (
        db.query(SystemLog.action, func.count(SystemLog.id))
        .group_by(SystemLog.action)
        .order_by(func.count(SystemLog.id).desc())
        .limit(200)
        .all()
    )
    return [CountItem(label=action or "—", value=int(count)) for action, count in rows]


# ------------------------------------------------------------- so'rovlar
@router.get("/logs/requests", response_model=PageSchema[RequestOut])
def requests_log(
    _: SystemViewer,
    db: DbSession,
    q: str | None = Query(None, max_length=120),
    status_class: str | None = Query(None, pattern=r"^(2xx|3xx|4xx|5xx|\d{3})$", alias="status"),
    method: str | None = Query(None, pattern="^(GET|POST|PUT|PATCH|DELETE)$"),
    user_id: str | None = Query(None, max_length=64),
    ip: str | None = Query(None, max_length=64),
    slow: bool = False,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
):
    """API so'rovlari: qaysi manzil, natija kodi (201/400/401/404/429/500 …), qancha vaqt."""
    query = db.query(RequestLog)
    if status_class:
        if status_class.endswith("xx"):
            base = int(status_class[0]) * 100
            query = query.filter(RequestLog.status >= base, RequestLog.status < base + 100)
        else:
            query = query.filter(RequestLog.status == int(status_class))
    if method:
        query = query.filter(RequestLog.method == method)
    if user_id:
        query = query.filter(RequestLog.user_id == user_id.strip())
    if ip:
        query = query.filter(RequestLog.ip_address == ip.strip())
    if slow:
        query = query.filter(RequestLog.duration_ms >= 1000)
    start, finish = _parse_dt(date_from), _parse_dt(date_to, end=True)
    if start:
        query = query.filter(RequestLog.timestamp >= start)
    if finish:
        query = query.filter(RequestLog.timestamp < finish)
    if q:
        needle = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(RequestLog.path).like(needle),
                func.lower(RequestLog.user_id).like(needle),
                func.lower(RequestLog.error).like(needle),
                func.lower(RequestLog.ip_address).like(needle),
                func.lower(RequestLog.device).like(needle),
            )
        )
    total = query.count()
    rows = query.order_by(RequestLog.timestamp.desc(), RequestLog.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    names = _names(db, {row.user_id for row in rows})
    return PageSchema[RequestOut](
        items=[
            RequestOut(
                id=row.id,
                timestamp=row.timestamp,
                method=row.method,
                path=row.path,
                query=row.query,
                status=row.status,
                duration_ms=row.duration_ms or 0,
                user_id=row.user_id,
                full_name=(names.get(row.user_id or "") or (None, None))[0],
                role=row.role,
                ip_address=row.ip_address,
                device=row.device,
                user_agent=row.user_agent,
                country=row.country,
                city=row.city,
                error=row.error,
            )
            for row in rows
        ],
        total=total,
        page=page,
        per_page=per_page,
        pages=_page(total, page, per_page),
    )


@router.get("/logs/stats", response_model=StatsOut)
def log_stats(_: SystemViewer, db: DbSession, hours: int = Query(24, ge=1, le=24 * 30)):
    """So'nggi N soat xulosasi: xatolar, rad etilgan kirishlar, shubhali IP'lar."""
    since = datetime.utcnow() - timedelta(hours=hours)
    base = db.query(RequestLog).filter(RequestLog.timestamp >= since)

    def count(*conditions) -> int:
        return base.filter(*conditions).count()

    total = base.count()
    avg = db.query(func.avg(RequestLog.duration_ms)).filter(RequestLog.timestamp >= since).scalar() or 0

    top_errors = (
        db.query(RequestLog.method, RequestLog.path, RequestLog.status, func.count(RequestLog.id))
        .filter(RequestLog.timestamp >= since, RequestLog.status >= 400)
        .group_by(RequestLog.method, RequestLog.path, RequestLog.status)
        .order_by(func.count(RequestLog.id).desc())
        .limit(8)
        .all()
    )
    fail_actions = ("login_failed", "login_unknown_user", "login_rate_limited", "login_locked")
    suspicious = (
        db.query(SystemLog.ip_address, func.count(SystemLog.id), func.max(SystemLog.country))
        .filter(SystemLog.timestamp >= since, SystemLog.action.in_(fail_actions), SystemLog.ip_address.isnot(None))
        .group_by(SystemLog.ip_address)
        .order_by(func.count(SystemLog.id).desc())
        .limit(8)
        .all()
    )

    hourly: list[dict] = []
    if hours <= 48:
        rows = (
            db.query(RequestLog.timestamp, RequestLog.status)
            .filter(RequestLog.timestamp >= since)
            .all()
        )
        buckets: dict[str, dict] = {}
        for moment, status_code in rows:
            local = moment + timedelta(hours=5)
            key = local.strftime("%d.%m %H:00")
            item = buckets.setdefault(key, {"hour": key, "ok": 0, "client": 0, "server": 0})
            if status_code >= 500:
                item["server"] += 1
            elif status_code >= 400:
                item["client"] += 1
            else:
                item["ok"] += 1
        hourly = [buckets[key] for key in sorted(buckets, key=lambda k: (k[3:5], k[:2], k[6:]))]

    logs_since = db.query(SystemLog).filter(SystemLog.timestamp >= since)
    return StatsOut(
        hours=hours,
        requests=total,
        ok=count(RequestLog.status < 400),
        client_errors=count(RequestLog.status >= 400, RequestLog.status < 500),
        server_errors=count(RequestLog.status >= 500),
        rate_limited=count(RequestLog.status == 429),
        unauthorized=count(RequestLog.status == 401),
        forbidden=count(RequestLog.status == 403),
        not_found=count(RequestLog.status == 404),
        failed_logins=logs_since.filter(SystemLog.action.in_(fail_actions)).count(),
        logins=logs_since.filter(SystemLog.action.in_(("login", "login_telegram"))).count(),
        slow=count(RequestLog.duration_ms >= 1000),
        avg_ms=int(avg),
        top_errors=[
            CountItem(label=f"{method} {path}", value=int(n), extra=str(code)) for method, path, code, n in top_errors
        ],
        suspicious_ips=[CountItem(label=ip or "—", value=int(n), extra=country) for ip, n, country in suspicious],
        hourly=hourly,
    )


# ------------------------------------------------------------- tizim holati
SAFE_SETTINGS = (
    "PROJECT_NAME", "DEBUG", "API_V1_PREFIX", "ACCESS_TOKEN_EXPIRE_MINUTES", "REFRESH_TOKEN_EXPIRE_DAYS",
    "ALGORITHM", "DOMAIN", "SMTP_HOST", "SMTP_PORT", "SMTP_FROM", "SMTP_TLS", "TELEGRAM_BOT_USERNAME",
)
SECRET_SETTINGS = ("SECRET_KEY", "INTERNAL_TOKEN", "TELEGRAM_BOT_TOKEN", "SMTP_PASSWORD", "SMTP_USER")


@router.get("/system", response_model=dict)
def system_status(_: SystemViewer, db: DbSession):
    """Baza va server holati. Maxfiy kalitlar ko'rsatilmaydi — faqat «sozlangan / yo'q»."""
    dialect = engine.dialect.name
    tables = []
    inspector = inspect(engine)
    for name in sorted(inspector.get_table_names()):
        try:
            rows = db.execute(text(f'SELECT COUNT(*) FROM "{name}"')).scalar() or 0
        except Exception:  # noqa: BLE001
            db.rollback()
            rows = None
        tables.append({"name": name, "rows": rows})
    tables.sort(key=lambda item: -(item["rows"] or 0))

    db_size = None
    db_version = None
    connections = None
    if dialect == "postgresql":
        try:
            db_size = db.execute(text("SELECT pg_size_pretty(pg_database_size(current_database()))")).scalar()
            db_version = db.execute(text("SHOW server_version")).scalar()
            connections = db.execute(
                text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")
            ).scalar()
        except Exception:  # noqa: BLE001
            db.rollback()
    else:
        try:
            db_version = db.execute(text("select sqlite_version()")).scalar()
        except Exception:  # noqa: BLE001
            db.rollback()

    from app.models import SiteSetting, UserSession

    now = datetime.utcnow()
    try:
        active_sessions = (
            db.query(UserSession)
            .filter(UserSession.revoked_at.is_(None), UserSession.expires_at > now)
            .count()
        )
    except Exception:  # noqa: BLE001
        db.rollback()
        active_sessions = None

    upload_dir = settings.UPLOAD_DIR
    disk = None
    try:
        stat = os.statvfs(upload_dir)
        disk = {
            "free_gb": round(stat.f_bavail * stat.f_frsize / 1024**3, 1),
            "total_gb": round(stat.f_blocks * stat.f_frsize / 1024**3, 1),
        }
    except Exception:  # noqa: BLE001
        pass

    config = {key: getattr(settings, key, None) for key in SAFE_SETTINGS}
    config["CORS_ORIGINS"] = settings.cors_origins
    secrets_state = {key: bool(str(getattr(settings, key, "") or "").strip()) for key in SECRET_SETTINGS}
    weak_secret = (settings.SECRET_KEY or "").startswith("dev-secret") or len(settings.SECRET_KEY or "") < 32

    site_settings = [
        {
            "key": row.key,
            "group": row.group,
            "value": (row.value or "")[:300],
            "updated_at": row.updated_at.isoformat() if getattr(row, "updated_at", None) else None,
        }
        for row in db.query(SiteSetting).order_by(SiteSetting.group, SiteSetting.key).all()
    ]

    return {
        "server": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "workers": os.environ.get("WORKERS"),
            "pid": os.getpid(),
            "uptime_seconds": int(time.time() - STARTED_AT),
            "time_utc": now.isoformat(),
            "disk": disk,
        },
        "database": {
            "dialect": dialect,
            "version": db_version,
            "size": db_size,
            "connections": connections,
            "tables": tables,
        },
        "users": {
            "total": db.query(User).count(),
            "active": db.query(User).filter(User.is_active.is_(True)).count(),
            "locked": db.query(User).filter(User.locked_until.isnot(None), User.locked_until > now).count(),
            "active_sessions": active_sessions,
            "by_role": [
                {"role": role, "count": int(n)}
                for role, n in db.query(User.role, func.count(User.id)).group_by(User.role).order_by(func.count(User.id).desc()).all()
            ],
        },
        "config": config,
        "secrets": secrets_state,
        "warnings": [
            message
            for condition, message in (
                (weak_secret, "SECRET_KEY zaif yoki standart — .env da uzun tasodifiy kalit qo'ying"),
                (settings.DEBUG, "DEBUG yoqilgan — production'da o'chiring (API hujjati ochiq qoladi)"),
                (not secrets_state["INTERNAL_TOKEN"], "INTERNAL_TOKEN berilmagan — bot ichki API'si ishlamaydi"),
            )
            if condition
        ],
        "site_settings": site_settings,
    }
