"""Kabinet bosh sahifasi — statistika, grafiklar, so'nggi faoliyat."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import APIRouter
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession
from app.models import (
    Notification,
    Rating,
    RatingHistory,
    Report,
    ReportStatus,
    TaskSubmission,
    UserTask,
)
from app.schemas.dashboard import (
    ActivityItem,
    DashboardCounters,
    DashboardOut,
    DeadlineItem,
    TrendPoint,
)
from app.services import award_service, rating_service
from app.api.v1.tasks import my_tasks

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

MONTHS_UZ = ["Yan", "Fev", "Mar", "Apr", "May", "Iyn", "Iyl", "Avg", "Sen", "Okt", "Noy", "Dek"]


def _last_months(count: int = 6) -> list[tuple[str, str]]:
    """[(YYYY-MM, 'Yan'), ...] — oxirgi `count` oy."""
    today = date.today()
    result: list[tuple[str, str]] = []
    year, month = today.year, today.month
    for _ in range(count):
        result.append((f"{year:04d}-{month:02d}", MONTHS_UZ[month - 1]))
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    return list(reversed(result))


@router.get("", response_model=DashboardOut)
def dashboard(user: CurrentUser, db: DbSession):
    reports = db.query(Report).filter(Report.user_id == user.user_id).all()
    from app.models import SectorReport

    sector_reports = (
        db.query(SectorReport).filter(SectorReport.user_id == user.user_id, SectorReport.status != "rejected").all()
    )
    tasks = my_tasks(user=user, db=db, status_filter=None, priority=None, q=None, category=None)

    rank, rank_total = rating_service.user_rank(db, user.user_id)

    counters = DashboardCounters(
        rating=round(user.rating or 0, 2),
        rating_level=rating_service.level_of(user.rating or 0),
        rank=rank,
        rank_total=rank_total,
        reports_total=len(reports) + len(sector_reports),
        reports_pending=sum(1 for r in reports if r.status == ReportStatus.PENDING)
        + sum(1 for r in sector_reports if r.status in ("pending", "revision")),
        reports_approved=sum(1 for r in reports if r.status == ReportStatus.APPROVED)
        + sum(1 for r in sector_reports if r.status == "approved"),
        tasks_active=sum(1 for t in tasks if t.my_status in ("pending", "in_progress")),
        tasks_overdue=sum(1 for t in tasks if t.is_overdue),
        tasks_completed=sum(1 for t in tasks if t.my_status in ("submitted", "approved")),
        unread_notifications=db.query(func.count(Notification.id))
        .filter(Notification.user_id == user.user_id, Notification.is_read.is_(False))
        .scalar()
        or 0,
    )
    award_count, crowned = award_service.merit_map(db, [user.user_id]).get(user.user_id, (0, False))
    counters.award_count = award_count
    counters.crowned = crowned

    # --- Reyting dinamikasi (oxirgi 6 oy) ---
    months = _last_months(6)
    history = (
        db.query(RatingHistory)
        .filter(RatingHistory.user_id == user.user_id)
        .order_by(RatingHistory.created_at)
        .all()
    )
    rating_trend: list[TrendPoint] = []
    for key, label in months:
        month_records = [h for h in history if h.created_at and h.created_at.strftime("%Y-%m") <= key]
        value = month_records[-1].new_rating if month_records else 0
        rating_trend.append(TrendPoint(label=label, value=round(float(value), 2)))
    if not history:
        rating_trend[-1] = TrendPoint(label=months[-1][1], value=round(user.rating or 0, 2))

    # --- Hisobot ko'rsatkichlari (tadbirlar soni) ---
    reports_by_month = {r.month_year: r for r in reports}
    reports_trend = [
        TrendPoint(label=label, value=float(reports_by_month[key].event_count or 0) if key in reports_by_month else 0)
        for key, label in months
    ]

    # --- So'nggi faoliyat ---
    activity: list[ActivityItem] = []
    for report in sorted(reports, key=lambda r: r.submitted_date or datetime.min, reverse=True)[:5]:
        activity.append(
            ActivityItem(
                type="report",
                title=f"{report.month_year} oyi hisoboti",
                subtitle=f"{report.event_count or 0} tadbir · {report.material_count or 0} material",
                status=report.status,
                date=report.submitted_date or datetime.utcnow(),
            )
        )
    submissions = (
        db.query(TaskSubmission)
        .filter(TaskSubmission.user_id == user.user_id)
        .order_by(TaskSubmission.created_at.desc())
        .limit(5)
        .all()
    )
    titles = {
        row.task_id: row.title
        for row in db.query(UserTask.task_id, UserTask.title)
        .filter(UserTask.task_id.in_([s.task_id for s in submissions] or [""]))
        .all()
    }
    for submission in submissions:
        activity.append(
            ActivityItem(
                type="task",
                title=titles.get(submission.task_id, submission.task_id),
                subtitle=submission.comment,
                status=submission.status,
                date=submission.created_at,
            )
        )
    for record in sorted(history, key=lambda h: h.created_at, reverse=True)[:3]:
        activity.append(
            ActivityItem(
                type="rating",
                title=f"Reyting {record.old_rating} → {record.new_rating}",
                subtitle=record.reason,
                status="up" if record.new_rating >= record.old_rating else "down",
                date=record.created_at,
            )
        )
    activity.sort(key=lambda item: item.date, reverse=True)

    # --- Yaqinlashayotgan muddatlar ---
    deadlines = [
        DeadlineItem(
            task_id=task.task_id,
            title=task.title,
            deadline=task.deadline.isoformat() if task.deadline else "",
            days_left=task.days_left if task.days_left is not None else 0,
            priority=task.priority,
        )
        for task in tasks
        if task.deadline and task.my_status in ("pending", "in_progress") and (task.days_left or 0) <= 14
    ][:5]

    return DashboardOut(
        counters=counters,
        rating_trend=rating_trend,
        reports_trend=reports_trend,
        recent_activity=activity[:8],
        upcoming_deadlines=deadlines,
    )
