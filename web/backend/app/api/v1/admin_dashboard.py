"""Administrator paneli: umumiy statistika va tizim loglari."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query
from sqlalchemy import func

from app.api.deps import AdminUser, DbSession, SuperAdminUser
from app.api.scope import is_global, scope_label, scope_users, scoped_codes, visible_user_ids
from app.models import ContactMessage, Report, ReportStatus, SystemLog, TaskSubmission, User, UserTask
from app.schemas.admin import AdminCounters, AdminDashboardOut, NamedValue
from app.utils.regions import REGIONS, region_name

router = APIRouter(prefix="/admin", tags=["admin:dashboard"])

MONTHS_UZ = ["Yan", "Fev", "Mar", "Apr", "May", "Iyn", "Iyl", "Avg", "Sen", "Okt", "Noy", "Dek"]


@router.get("/dashboard", response_model=AdminDashboardOut)
def admin_dashboard(admin: AdminUser, db: DbSession):
    users = scope_users(db.query(User), admin).all()
    staff = [u for u in users if u.role == "user"]
    allowed_ids = visible_user_ids(db, admin)

    report_query = db.query(Report)
    if allowed_ids is not None:
        report_query = report_query.filter(Report.user_id.in_(allowed_ids or [""]))
    reports = report_query.all()

    submission_query = db.query(TaskSubmission)
    if allowed_ids is not None:
        submission_query = submission_query.filter(TaskSubmission.user_id.in_(allowed_ids or [""]))

    ratings = [u.rating or 0 for u in staff]

    counters = AdminCounters(
        users_total=len(staff),
        users_active=sum(1 for u in staff if u.is_active),
        reports_total=len(reports),
        reports_pending=sum(
            1 for r in reports if r.status in (ReportStatus.PENDING, ReportStatus.REVISION)
        ),
        tasks_total=db.query(func.count(UserTask.id)).scalar() or 0,
        submissions_pending=submission_query.filter(TaskSubmission.status == "submitted").count(),
        average_rating=round(sum(ratings) / len(ratings), 2) if ratings else 0,
        messages_new=db.query(func.count(ContactMessage.id))
        .filter(ContactMessage.status == "new")
        .scalar()
        or 0,
    )

    # Oxirgi 6 oy bo'yicha hisobotlar
    today = date.today()
    keys: list[tuple[str, str]] = []
    year, month = today.year, today.month
    for _ in range(6):
        keys.append((f"{year:04d}-{month:02d}", MONTHS_UZ[month - 1]))
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    keys.reverse()

    reports_by_month = [
        NamedValue(label=label, value=sum(1 for r in reports if r.month_year == key))
        for key, label in keys
    ]

    # Hududlar kesimi (faqat bosh administrator uchun ma'noli)
    if is_global(admin):
        counts = {region["code"]: 0 for region in REGIONS}
        for user in staff:
            if user.district in counts:
                counts[user.district] += 1
        users_by_district = [
            NamedValue(label=region_name(code) or code, value=value)
            for code, value in counts.items()
            if value
        ]
    else:
        codes = scoped_codes(admin) or []
        counts = {code: 0 for code in codes}
        for user in staff:
            if user.district in counts:
                counts[user.district] += 1
        users_by_district = [
            NamedValue(label=region_name(code) or code, value=value) for code, value in counts.items()
        ] or [NamedValue(label=scope_label(admin), value=len(staff))]

    buckets = [("0–5", 0), ("5–10", 0), ("10–15", 0), ("15–20", 0)]
    distribution = dict(buckets)
    for value in ratings:
        if value < 5:
            distribution["0–5"] += 1
        elif value < 10:
            distribution["5–10"] += 1
        elif value < 15:
            distribution["10–15"] += 1
        else:
            distribution["15–20"] += 1
    rating_distribution = [NamedValue(label=key, value=value) for key, value in distribution.items()]

    top_users = [
        {
            "user_id": user.user_id,
            "full_name": user.full_name,
            "district": region_name(user.district) or user.district,
            "rating": round(user.rating or 0, 2),
        }
        for user in sorted(staff, key=lambda u: u.rating or 0, reverse=True)[:5]
    ]

    log_rows = db.query(SystemLog).order_by(SystemLog.timestamp.desc()).limit(8).all()
    recent_logs = [
        {
            "user_id": row.user_id,
            "action": row.action,
            "details": row.details,
            "timestamp": row.timestamp.isoformat() if row.timestamp else None,
        }
        for row in log_rows
    ]

    return AdminDashboardOut(
        counters=counters,
        reports_by_month=reports_by_month,
        users_by_district=users_by_district,
        rating_distribution=rating_distribution,
        top_users=top_users,
        recent_logs=recent_logs,
    )


# Tizim loglari — `admin_system.py` (bosh administrator va raqamli tizimlar mas'uli)
