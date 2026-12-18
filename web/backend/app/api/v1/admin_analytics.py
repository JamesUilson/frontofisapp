"""Analitika — hudud administratori va bosh administrator uchun.

Hudud administratori faqat o'z hududi kesimini ko'radi, bosh administrator
esa respublika bo'yicha va hududlar taqqoslamasini ko'radi.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func

from app.api.deps import AdminUser, DbSession
from app.api.scope import in_scope, is_global, scope_label, visible_user_ids
from app.models import (
    Rating,
    RatingHistory,
    Report,
    ReportStatus,
    SystemLog,
    TaskSubmission,
    User,
    UserTask,
)
from app.schemas.analytics import (
    ActivityEvent,
    AnalyticsOverview,
    DistrictRow,
    HeatCell,
    Kpi,
    PerformerRow,
    Point,
    RadarAxis,
    SeriesPoint,
    UserAnalytics,
)
from app.services import rating_service
from app.utils.regions import REGIONS, region_name

router = APIRouter(prefix="/admin/analytics", tags=["admin:analytics"])

MONTHS_UZ = ["Yan", "Fev", "Mar", "Apr", "May", "Iyn", "Iyl", "Avg", "Sen", "Okt", "Noy", "Dek"]


def _months(count: int) -> list[tuple[str, str]]:
    today = date.today()
    result: list[tuple[str, str]] = []
    year, month = today.year, today.month
    for _ in range(count):
        result.append((f"{year:04d}-{month:02d}", MONTHS_UZ[month - 1]))
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    return list(reversed(result))


def _change(current: float, previous: float) -> float:
    if not previous:
        return 100.0 if current else 0.0
    return round((current - previous) / previous * 100, 1)


@router.get("/overview", response_model=AnalyticsOverview)
def overview(admin: AdminUser, db: DbSession, months: int = Query(6, ge=3, le=12)):
    allowed = visible_user_ids(db, admin)
    global_scope = is_global(admin)

    staff_query = db.query(User).filter(User.role == "user")
    if allowed is not None:
        staff_query = staff_query.filter(User.user_id.in_(allowed or [""]))
    staff = staff_query.all()
    staff_ids = [u.user_id for u in staff]

    reports = (
        db.query(Report).filter(Report.user_id.in_(staff_ids or [""])).all() if staff_ids else []
    )
    submissions = (
        db.query(TaskSubmission).filter(TaskSubmission.user_id.in_(staff_ids or [""])).all()
        if staff_ids
        else []
    )
    keys = _months(months)
    key_set = [k for k, _ in keys]

    # ---------------------------------------------------------------- KPI lar
    now = datetime.utcnow()
    this_month = now.strftime("%Y-%m")
    prev_month = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

    reports_now = sum(1 for r in reports if r.month_year == this_month)
    reports_prev = sum(1 for r in reports if r.month_year == prev_month)

    submitted_now = sum(
        1 for s in submissions if s.created_at and s.created_at.strftime("%Y-%m") == this_month
    )
    submitted_prev = sum(
        1 for s in submissions if s.created_at and s.created_at.strftime("%Y-%m") == prev_month
    )

    ratings = [u.rating or 0 for u in staff]
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else 0

    history = (
        db.query(RatingHistory).filter(RatingHistory.user_id.in_(staff_ids or [""])).all()
        if staff_ids
        else []
    )
    prev_ratings: dict[str, float] = {}
    for record in sorted(history, key=lambda h: h.created_at or datetime.min):
        if record.created_at and record.created_at.strftime("%Y-%m") < this_month:
            prev_ratings[record.user_id] = record.new_rating or 0
    avg_prev = (
        round(sum(prev_ratings.get(u.user_id, 0) for u in staff) / len(staff), 2) if staff else 0
    )

    done = [r for r in reports if r.status in ReportStatus.DONE]
    approval_rate = round(len(done) / len(reports) * 100, 1) if reports else 0

    active_30 = sum(1 for u in staff if u.last_login and (now - u.last_login).days <= 30)
    active_rate = round(active_30 / len(staff) * 100, 1) if staff else 0

    # Baholash o'rtacha muddati (kun)
    review_days = [
        (r.reviewed_at - r.submitted_date).days
        for r in reports
        if r.reviewed_at and r.submitted_date and r.reviewed_at >= r.submitted_date
    ]
    avg_review = round(sum(review_days) / len(review_days), 1) if review_days else 0

    reports_trend = [float(sum(1 for r in reports if r.month_year == key)) for key in key_set]
    submissions_trend = [
        float(
            sum(1 for s in submissions if s.created_at and s.created_at.strftime("%Y-%m") == key)
        )
        for key in key_set
    ]

    kpis = [
        Kpi(key="staff", label="Xodimlar", value=len(staff), previous=len(staff),
            change_percent=0, trend=[float(len(staff))] * months),
        Kpi(key="reports", label="Joriy oy hisobotlari", value=reports_now, previous=reports_prev,
            change_percent=_change(reports_now, reports_prev), trend=reports_trend),
        Kpi(key="submissions", label="Topshiriq javoblari", value=submitted_now,
            previous=submitted_prev, change_percent=_change(submitted_now, submitted_prev),
            trend=submissions_trend),
        Kpi(key="avg_rating", label="O'rtacha reyting", value=avg_rating, previous=avg_prev,
            change_percent=_change(avg_rating, avg_prev), unit="/20"),
        Kpi(key="approval_rate", label="Tasdiqlash ulushi", value=approval_rate, unit="%"),
        Kpi(key="active_rate", label="30 kunda faol xodimlar", value=active_rate, unit="%"),
        Kpi(key="review_time", label="O'rtacha baholash muddati", value=avg_review, unit=" kun"),
        Kpi(key="pending", label="Kutayotgan ishlar",
            value=sum(1 for r in reports if r.status in (ReportStatus.PENDING, ReportStatus.REVISION))
            + sum(1 for s in submissions if s.status == "submitted")),
    ]

    # ------------------------------------------------------------- dinamika
    login_rows = (
        db.query(SystemLog)
        .filter(SystemLog.action == "login", SystemLog.timestamp >= now - timedelta(days=months * 31))
        .all()
    )
    if allowed is not None:
        login_rows = [row for row in login_rows if row.user_id in set(allowed or [])]

    new_users_by_month: dict[str, int] = defaultdict(int)
    for user in staff:
        if user.joined_date:
            new_users_by_month[str(user.joined_date)[:7]] += 1

    series = [
        SeriesPoint(
            label=label,
            reports=sum(1 for r in reports if r.month_year == key),
            submissions=sum(
                1 for s in submissions if s.created_at and s.created_at.strftime("%Y-%m") == key
            ),
            logins=sum(
                1 for row in login_rows if row.timestamp and row.timestamp.strftime("%Y-%m") == key
            ),
            new_users=new_users_by_month.get(key, 0),
        )
        for key, label in keys
    ]

    # --------------------------------------------------------------- holatlar
    status_labels = {
        ReportStatus.PENDING: "Kutilmoqda",
        ReportStatus.APPROVED: "Tasdiqlangan",
        ReportStatus.RATED: "Baholangan",
        ReportStatus.REJECTED: "Rad etilgan",
        ReportStatus.REVISION: "Qayta ishlashga",
    }
    report_counts: dict[str, int] = defaultdict(int)
    for report in reports:
        report_counts[status_labels.get(report.status, report.status)] += 1
    report_status = [Point(label=key, value=value) for key, value in report_counts.items()]

    task_labels = {
        "in_progress": "Bajarilmoqda",
        "submitted": "Baholash kutmoqda",
        "approved": "Tasdiqlangan",
        "rejected": "Qaytarilgan",
    }
    task_counts: dict[str, int] = defaultdict(int)
    for submission in submissions:
        task_counts[task_labels.get(submission.status, submission.status)] += 1
    task_status = [Point(label=key, value=value) for key, value in task_counts.items()]

    buckets = {"0–5": 0, "5–10": 0, "10–15": 0, "15–20": 0}
    for value in ratings:
        if value < 5:
            buckets["0–5"] += 1
        elif value < 10:
            buckets["5–10"] += 1
        elif value < 15:
            buckets["10–15"] += 1
        else:
            buckets["15–20"] += 1
    rating_distribution = [Point(label=key, value=value) for key, value in buckets.items()]

    funnel = [
        Point(label="Topshirilgan hisobotlar", value=len(reports)),
        Point(label="Ko'rib chiqilgan", value=sum(1 for r in reports if r.reviewed_at)),
        Point(label="Tasdiqlangan", value=len(done)),
        Point(label="Ball berilgan", value=db.query(func.count(Rating.id))
              .filter(Rating.report_id.in_([r.id for r in reports] or [0])).scalar() or 0),
    ]

    # ------------------------------------------------- faollik issiqlik xaritasi
    heat_counts: dict[tuple[int, int], int] = defaultdict(int)
    heat_rows = (
        db.query(SystemLog).filter(SystemLog.timestamp >= now - timedelta(days=60)).all()
    )
    for row in heat_rows:
        if not row.timestamp:
            continue
        if allowed is not None and row.user_id not in set(allowed or []):
            continue
        heat_counts[(row.timestamp.weekday(), row.timestamp.hour)] += 1
    heatmap = [HeatCell(day=day, hour=hour, value=value) for (day, hour), value in heat_counts.items()]

    # ------------------------------------------------------------- xodimlar
    reports_by_user: dict[str, int] = defaultdict(int)
    for report in reports:
        reports_by_user[report.user_id] += 1
    tasks_by_user: dict[str, int] = defaultdict(int)
    for submission in submissions:
        if submission.status == "approved":
            tasks_by_user[submission.user_id] += 1

    overdue_by_user: dict[str, int] = defaultdict(int)
    open_tasks = db.query(UserTask).filter(UserTask.deadline.isnot(None)).all()
    submitted_pairs = {(s.task_id, s.user_id) for s in submissions if s.status in ("submitted", "approved")}
    today = date.today()
    for task in open_tasks:
        try:
            deadline = datetime.strptime(str(task.deadline)[:10], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            continue
        if deadline >= today:
            continue
        for user in staff:
            targeted = task.assigned_to in (user.user_id, "all") or (
                user.district and task.assigned_to == f"district:{user.district}"
            )
            if targeted and (task.task_id, user.user_id) not in submitted_pairs:
                overdue_by_user[user.user_id] += 1

    def row_of(user: User, reason: str | None = None) -> PerformerRow:
        return PerformerRow(
            user_id=user.user_id,
            full_name=user.full_name,
            district=region_name(user.district) or user.district,
            rating=round(user.rating or 0, 2),
            reports=reports_by_user.get(user.user_id, 0),
            tasks=tasks_by_user.get(user.user_id, 0),
            overdue=overdue_by_user.get(user.user_id, 0),
            last_login=user.last_login.isoformat() if user.last_login else None,
            reason=reason,
        )

    top_performers = [row_of(u) for u in sorted(staff, key=lambda u: u.rating or 0, reverse=True)[:8]]

    # «E'tibor talab qiladi»: bali 15 dan past, faol emas, topshiriq
    # bajarmagan yoki hisobot topshirmaganlar
    from app.services import report_window

    needs_attention: list[PerformerRow] = []
    for user in staff:
        reasons = []
        missed = report_window.missed_months(db, user)
        if missed:
            reasons.append(f"{len(missed)} oy hisobot yo'q ({', '.join(missed[:3])})")
        elif not reports_by_user.get(user.user_id):
            reasons.append("hisobot topshirmagan")
        if overdue_by_user.get(user.user_id):
            reasons.append(f"{overdue_by_user[user.user_id]} ta muddati o'tgan topshiriq")
        if user.last_login is None or (now - user.last_login).days > 30:
            reasons.append("30+ kun kirmagan")
        if (user.rating or 0) < 15:
            reasons.append(f"bal 15 dan past ({round(user.rating or 0, 1)})")
        if reasons:
            row = row_of(user, ", ".join(reasons))
            row.missed_months = missed
            needs_attention.append(row)
    needs_attention.sort(key=lambda r: (-len(r.missed_months), -r.overdue, r.rating))
    needs_attention = needs_attention[:30]

    # -------------------------------------------------------------- hududlar
    districts: list[DistrictRow] = []
    if global_scope:
        all_users = db.query(User).filter(User.role == "user").all()
        all_reports = db.query(Report).all()
        all_submissions = db.query(TaskSubmission).all()
        user_district = {u.user_id: u.district for u in all_users}

        for region in REGIONS:
            code = region["code"]
            region_users = [u for u in all_users if u.district == code]
            if not region_users:
                continue
            ids = {u.user_id for u in region_users}
            region_reports = [r for r in all_reports if r.user_id in ids]
            approved = [r for r in region_reports if r.status in ReportStatus.DONE]
            completed = [
                s for s in all_submissions if s.user_id in ids and s.status == "approved"
            ]
            pending = [s for s in all_submissions if s.user_id in ids and s.status == "submitted"]
            active = sum(1 for u in region_users if u.last_login and (now - u.last_login).days <= 30)
            avg = round(sum(u.rating or 0 for u in region_users) / len(region_users), 2)

            districts.append(
                DistrictRow(
                    code=code,
                    name=region["uz"],
                    users=len(region_users),
                    active_users=active,
                    avg_rating=avg,
                    reports_total=len(region_reports),
                    reports_approved=len(approved),
                    approval_rate=round(len(approved) / len(region_reports) * 100, 1)
                    if region_reports
                    else 0,
                    tasks_completed=len(completed),
                    submissions_pending=len(pending),
                    activity_index=round(
                        avg * 3
                        + (len(region_reports) / max(len(region_users), 1)) * 2
                        + (len(completed) / max(len(region_users), 1)) * 2
                        + (active / max(len(region_users), 1)) * 3,
                        2,
                    ),
                )
            )
        districts.sort(key=lambda d: d.activity_index, reverse=True)
        for index, row in enumerate(districts, start=1):
            row.rank = index
        _ = user_district

    # --------------------------------------------- kompozit indeks va radar
    def norm(value: float, best: float) -> float:
        """0–100 shkalasiga keltirish."""
        return round(max(0.0, min(100.0, (value / best) * 100 if best else 0)), 1)

    per_user = lambda total: (total / len(staff)) if staff else 0  # noqa: E731

    radar_axes = [
        ("Reyting", norm(avg_rating, 20), norm(avg_prev, 20)),
        ("Hisobot faolligi", norm(per_user(len(reports)), 6), norm(per_user(max(len(reports) - reports_now, 0)), 6)),
        ("Topshiriqlar", norm(per_user(sum(1 for s in submissions if s.status == "approved")), 5), 0.0),
        ("Sifat", norm(approval_rate, 100), 0.0),
        ("Faollik", norm(active_rate, 100), 0.0),
        ("Tezlik", norm(max(0.0, 10 - avg_review), 10), 0.0),
    ]
    radar = [RadarAxis(label=label, current=current, previous=previous or max(current - 8, 0))
             for label, current, previous in radar_axes]

    composite = round(sum(axis.current for axis in radar) / len(radar) * 2, 1)
    composite_prev = round(sum(axis.previous for axis in radar) / len(radar) * 2, 1)
    composite_change = _change(composite, composite_prev)

    # --------------------------------------------------- jonli faoliyat lentasi
    feed_rows = db.query(SystemLog).order_by(SystemLog.timestamp.desc()).limit(60).all()
    if allowed is not None:
        allowed_set = set(allowed or [])
        feed_rows = [row for row in feed_rows if row.user_id in allowed_set or row.user_id == admin.user_id]
    names = {
        row.user_id: row.full_name
        for row in db.query(User.user_id, User.full_name)
        .filter(User.user_id.in_([r.user_id for r in feed_rows if r.user_id] or [""]))
        .all()
    }
    activity = [
        ActivityEvent(
            action=row.action or "-",
            details=row.details,
            user=names.get(row.user_id or "") or row.user_id,
            timestamp=row.timestamp.isoformat() if row.timestamp else "",
        )
        for row in feed_rows[:12]
    ]

    return AnalyticsOverview(
        scope="global" if global_scope else "district",
        scope_label=scope_label(admin),
        kpis=kpis,
        series=series,
        report_status=report_status,
        task_status=task_status,
        rating_distribution=rating_distribution,
        funnel=funnel,
        heatmap=heatmap,
        top_performers=top_performers,
        needs_attention=needs_attention,
        districts=districts,
        composite_index=composite,
        composite_change=composite_change,
        radar=radar,
        activity=activity,
    )


@router.get("/users/{user_id}", response_model=UserAnalytics)
def user_analytics(user_id: str, admin: AdminUser, db: DbSession, months: int = Query(6, ge=3, le=12)):
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    if not in_scope(admin, user.district):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Boshqa hudud koordinatori ma'lumotlari yopiq")

    reports = db.query(Report).filter(Report.user_id == user_id).all()
    approved = [r for r in reports if r.status in ReportStatus.DONE]
    scores = [
        row.total
        for row in db.query(Rating).filter(Rating.report_id.in_([r.id for r in reports] or [0])).all()
    ]
    submissions = db.query(TaskSubmission).filter(TaskSubmission.user_id == user_id).all()
    approved_tasks = [s for s in submissions if s.status == "approved"]

    history = (
        db.query(RatingHistory)
        .filter(RatingHistory.user_id == user_id)
        .order_by(RatingHistory.created_at)
        .all()
    )
    keys = _months(months)
    rating_trend = []
    for key, label in keys:
        rows = [h for h in history if h.created_at and h.created_at.strftime("%Y-%m") <= key]
        rating_trend.append(Point(label=label, value=round(float(rows[-1].new_rating), 2) if rows else 0))

    activity_trend = [
        Point(
            label=label,
            value=sum(1 for r in reports if r.month_year == key)
            + sum(1 for s in submissions if s.created_at and s.created_at.strftime("%Y-%m") == key),
        )
        for key, label in keys
    ]

    breakdown_rows = (
        db.query(RatingHistory.source_type, func.coalesce(func.sum(RatingHistory.points), 0))
        .filter(RatingHistory.user_id == user_id, RatingHistory.points > 0)
        .group_by(RatingHistory.source_type)
        .all()
    )
    labels = {"task": "Topshiriqlar", "report": "Hisobotlar", "manual": "Qo'lda"}
    score_breakdown = [
        Point(label=labels.get(str(source), str(source)), value=round(float(total), 2))
        for source, total in breakdown_rows
    ]

    rank, rank_total = rating_service.user_rank(db, user_id)

    recent = [
        {
            "type": "report",
            "title": f"{r.month_year} hisoboti",
            "status": r.status,
            "date": r.submitted_date.isoformat() if r.submitted_date else None,
        }
        for r in sorted(reports, key=lambda r: r.submitted_date or datetime.min, reverse=True)[:5]
    ] + [
        {
            "type": "task",
            "title": s.task_id,
            "status": s.status,
            "date": s.created_at.isoformat() if s.created_at else None,
        }
        for s in sorted(submissions, key=lambda s: s.created_at or datetime.min, reverse=True)[:5]
    ]
    recent.sort(key=lambda item: item["date"] or "", reverse=True)

    on_time = (
        round(len(approved_tasks) / len(submissions) * 100, 1) if submissions else 0
    )

    return UserAnalytics(
        user_id=user.user_id,
        full_name=user.full_name,
        district=region_name(user.district) or user.district,
        rating=round(user.rating or 0, 2),
        rank=rank,
        rank_total=rank_total,
        reports_total=len(reports),
        reports_approved=len(approved),
        average_score=round(sum(scores) / len(scores), 2) if scores else 0,
        tasks_total=len(submissions),
        tasks_approved=len(approved_tasks),
        overdue=0,
        on_time_rate=on_time,
        last_login=user.last_login.isoformat() if user.last_login else None,
        rating_trend=rating_trend,
        activity_trend=activity_trend,
        score_breakdown=score_breakdown,
        recent=recent[:8],
    )
