"""Nazorat organi paneli.

Narkotik moddalar va o'qotar qurollar nazorati agentligi vakili uchun —
**faqat ko'rish** uchun mo'ljallangan bo'lim:

  • respublika bo'yicha umumiy ko'rsatkichlar
  • hududlar kesimidagi taqqoslash
  • yo'nalishlar (narkotika, qurol, kiberjinoyatchilik…) bo'yicha testlar
    va sertifikatlar statistikasi
  • oylik hisobotlar: tadbirlar, materiallar, murojaatlar
  • hisobot faylini yuklab olish

Bu rol hech narsani o'zgartira olmaydi — baholash, tahrirlash va
o'chirish amallari yopiq.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession, client_ip
from app.core.config import settings
from app.models import (
    AgencyReport,
    AttendanceEvent,
    AttendanceRecord,
    ContactMessage,
    Quiz,
    QuizAttempt,
    QuizDirection,
    Report,
    ReportStatus,
    Role,
    TaskSubmission,
    User,
    UserTask,
)
from app.services import export_service
from app.services.logging_service import log_action, notify
from app.utils.regions import REGIONS, region_name

router = APIRouter(prefix="/agency", tags=["agency"])


def _viewer(user: CurrentUser) -> User:
    """Panelni agentlik vakili va bosh administrator ko'radi."""
    if user.role not in Role.GLOBAL_VIEWERS:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu bo'lim nazorat organi uchun")
    return user


AgencyUser = Annotated[User, Depends(_viewer)]


# --------------------------------------------------------------------- sxemalar
class Kpi(BaseModel):
    key: str
    label: str
    value: float
    unit: str | None = None
    hint: str | None = None


class RegionRow(BaseModel):
    code: str
    name: str
    coordinators: int
    members: int
    reports: int
    events: int
    participants: int
    messages: int
    certificates: int
    avg_rating: float


class DirectionRow(BaseModel):
    slug: str
    title: str
    color: str | None = None
    quizzes: int
    attempts: int
    passed: int
    certificates: int
    pass_rate: float


class MonthRow(BaseModel):
    month: str
    reports: int
    events: int
    participants: int
    materials: int
    messages: int


class ReportRow(BaseModel):
    id: int
    user_id: str
    full_name: str | None = None
    region: str | None = None
    month_year: str
    event_count: int
    material_count: int
    message_count: int
    safety_score: int
    status: str
    description: str | None = None
    file_path: str | None = None
    submitted_date: datetime | None = None
    rating_total: int | None = None


class Overview(BaseModel):
    generated_at: datetime
    kpis: list[Kpi]
    regions: list[RegionRow]
    directions: list[DirectionRow]
    months: list[MonthRow]


# ------------------------------------------------------------------- yordamchi
def _month_keys(count: int) -> list[str]:
    today = date.today()
    keys: list[str] = []
    year, month = today.year, today.month
    for _ in range(count):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    keys.reverse()
    return keys


# ------------------------------------------------------------------- umumiy
@router.get("/overview", response_model=Overview)
def overview(viewer: AgencyUser, db: DbSession, months: int = Query(6, ge=3, le=24)):
    """Respublika bo'yicha to'liq manzara."""
    now = datetime.utcnow()
    keys = _month_keys(months)
    since = datetime.utcnow() - timedelta(days=31 * months)

    users = db.query(User).filter(User.is_active.is_(True)).all()
    coordinators = [u for u in users if u.role in (Role.USER, Role.ADMIN)]
    members = [u for u in users if u.role == Role.MEMBER]

    reports = db.query(Report).filter(Report.month_year.in_(keys)).all()
    events = db.query(AttendanceEvent).filter(AttendanceEvent.starts_at >= since).all()
    event_ids = [e.id for e in events]
    participants = (
        db.query(func.count(AttendanceRecord.id))
        .filter(
            AttendanceRecord.event_id.in_(event_ids or [0]),
            AttendanceRecord.status != "absent",
        )
        .scalar()
        or 0
    )
    messages = db.query(func.count(ContactMessage.id)).scalar() or 0
    attempts = db.query(QuizAttempt).filter(QuizAttempt.finished_at.isnot(None)).all()
    certificates = sum(1 for a in attempts if a.cert_code)

    submissions = db.query(TaskSubmission).all()
    tasks_total = db.query(func.count(UserTask.id)).scalar() or 0

    avg_rating = (
        round(sum(u.rating or 0 for u in coordinators) / len(coordinators), 2)
        if coordinators
        else 0.0
    )
    active_30 = sum(1 for u in coordinators if u.last_login and (now - u.last_login).days <= 30)

    kpis = [
        Kpi(key="coordinators", label="Koordinatorlar", value=len(coordinators)),
        Kpi(key="members", label="A'zolar", value=len(members)),
        Kpi(
            key="active",
            label="Faol koordinatorlar",
            value=active_30,
            hint="So'nggi 30 kunda tizimga kirgan",
        ),
        Kpi(key="reports", label="Oylik hisobotlar", value=len(reports)),
        Kpi(key="events", label="Tadbirlar", value=len(events)),
        Kpi(key="participants", label="Tadbir ishtirokchilari", value=int(participants)),
        Kpi(key="messages", label="Fuqaro murojaatlari", value=int(messages)),
        Kpi(key="quiz_attempts", label="Yechilgan testlar", value=len(attempts)),
        Kpi(key="certificates", label="Berilgan sertifikatlar", value=certificates),
        Kpi(key="tasks", label="Topshiriqlar", value=int(tasks_total)),
        Kpi(
            key="submissions",
            label="Bajarilgan topshiriqlar",
            value=sum(1 for s in submissions if s.status == "approved"),
        ),
        Kpi(key="avg_rating", label="O'rtacha reyting", value=avg_rating, unit="/ 20"),
    ]

    # ------------------------------------------------------------- hududlar
    cert_by_user = {}
    for attempt in attempts:
        if attempt.cert_code:
            cert_by_user[attempt.user_id] = cert_by_user.get(attempt.user_id, 0) + 1

    regions: list[RegionRow] = []
    for region in REGIONS:
        code = region["code"]
        region_users = [u for u in users if u.district == code]
        if not region_users:
            continue
        ids = {u.user_id for u in region_users}
        region_coords = [u for u in region_users if u.role in (Role.USER, Role.ADMIN)]
        region_events = [e for e in events if e.region_code == code]
        region_event_ids = [e.id for e in region_events]
        region_participants = (
            db.query(func.count(AttendanceRecord.id))
            .filter(
                AttendanceRecord.event_id.in_(region_event_ids or [0]),
                AttendanceRecord.status != "absent",
            )
            .scalar()
            or 0
        )
        regions.append(
            RegionRow(
                code=code,
                name=region["uz"],
                coordinators=len(region_coords),
                members=sum(1 for u in region_users if u.role == Role.MEMBER),
                reports=sum(1 for r in reports if r.user_id in ids),
                events=len(region_events),
                participants=int(region_participants),
                messages=db.query(func.count(ContactMessage.id))
                .filter(ContactMessage.region_code == code)
                .scalar()
                or 0,
                certificates=sum(cert_by_user.get(uid, 0) for uid in ids),
                avg_rating=round(
                    sum(u.rating or 0 for u in region_coords) / len(region_coords), 2
                )
                if region_coords
                else 0.0,
            )
        )
    regions.sort(key=lambda row: -row.events)

    # ----------------------------------------------------------- yo'nalishlar
    directions: list[DirectionRow] = []
    quizzes = db.query(Quiz).all()
    quiz_direction = {q.id: q.direction_id for q in quizzes}
    for row in db.query(QuizDirection).order_by(QuizDirection.sort_order).all():
        own_quizzes = [q for q in quizzes if q.direction_id == row.id]
        own_attempts = [a for a in attempts if quiz_direction.get(a.quiz_id) == row.id]
        passed = sum(1 for a in own_attempts if a.passed)
        directions.append(
            DirectionRow(
                slug=row.slug,
                title=row.title,
                color=row.color,
                quizzes=len(own_quizzes),
                attempts=len(own_attempts),
                passed=passed,
                certificates=sum(1 for a in own_attempts if a.cert_code),
                pass_rate=round(passed / len(own_attempts) * 100, 1) if own_attempts else 0.0,
            )
        )

    # ---------------------------------------------------------------- oylar
    month_rows: list[MonthRow] = []
    for key in keys:
        month_reports = [r for r in reports if r.month_year == key]
        month_events = [e for e in events if e.starts_at and e.starts_at.strftime("%Y-%m") == key]
        ids = [e.id for e in month_events]
        month_rows.append(
            MonthRow(
                month=key,
                reports=len(month_reports),
                events=len(month_events),
                participants=int(
                    db.query(func.count(AttendanceRecord.id))
                    .filter(
                        AttendanceRecord.event_id.in_(ids or [0]),
                        AttendanceRecord.status != "absent",
                    )
                    .scalar()
                    or 0
                ),
                materials=sum(r.material_count or 0 for r in month_reports),
                messages=sum(r.message_count or 0 for r in month_reports),
            )
        )

    return Overview(
        generated_at=now,
        kpis=kpis,
        regions=regions,
        directions=directions,
        months=month_rows,
    )


# ------------------------------------------------------------------ hisobotlar
@router.get("/reports", response_model=list[ReportRow])
def reports_list(
    viewer: AgencyUser,
    db: DbSession,
    month: str | None = Query(default=None),
    region_code: str | None = Query(default=None),
    limit: int = Query(200, ge=1, le=1000),
):
    """Oylik hisobotlar — agentlik to'liq ro'yxatni ko'radi."""
    from app.models import Rating

    query = db.query(Report)
    if month:
        query = query.filter(Report.month_year == month)
    rows = query.order_by(Report.submitted_date.desc()).limit(limit).all()

    user_map = {u.user_id: u for u in db.query(User).all()}
    ratings = {
        row.report_id: row.total
        for row in db.query(Rating).filter(Rating.report_id.in_([r.id for r in rows] or [0])).all()
    }

    result: list[ReportRow] = []
    for row in rows:
        author = user_map.get(row.user_id)
        if region_code and (not author or author.district != region_code):
            continue
        result.append(
            ReportRow(
                id=row.id,
                user_id=row.user_id,
                full_name=author.full_name if author else None,
                region=region_name(author.district) if author else None,
                month_year=row.month_year,
                event_count=row.event_count or 0,
                material_count=row.material_count or 0,
                message_count=row.message_count or 0,
                safety_score=row.safety_score or 0,
                status=row.status,
                description=row.description,
                file_path=row.file_path,
                submitted_date=row.submitted_date,
                rating_total=ratings.get(row.id),
            )
        )
    return result


@router.get("/reports/{report_id}/file")
def report_file(report_id: int, viewer: AgencyUser, db: DbSession):
    """Hisobotga biriktirilgan faylni yuklab olish."""
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report or not report.file_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fayl topilmadi")

    name = report.file_path.split("/")[-1]
    path = settings.UPLOAD_DIR / name
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fayl serverda topilmadi")
    return FileResponse(path, filename=name)


@router.get("/months", response_model=list[str])
def months(viewer: AgencyUser, db: DbSession):
    """Hisobot topshirilgan oylar ro'yxati."""
    rows = db.query(Report.month_year).distinct().order_by(Report.month_year.desc()).all()
    return [row[0] for row in rows if row[0]]


# ------------------------------------------------------------------ holat
@router.get("/status", response_model=dict)
def reporting_status(viewer: AgencyUser, db: DbSession, month: str | None = None):
    """Qaysi hudud hisobotni topshirgan, qaysi biri yo'q."""
    key = month or date.today().strftime("%Y-%m")
    submitted = {
        row[0]
        for row in db.query(Report.user_id).filter(Report.month_year == key).all()
    }
    users = (
        db.query(User)
        .filter(User.role.in_((Role.USER, Role.ADMIN)), User.is_active.is_(True))
        .all()
    )

    by_region: dict[str, dict] = {}
    for user in users:
        code = user.district or "—"
        row = by_region.setdefault(
            code,
            {"code": code, "name": region_name(code) or code, "total": 0, "submitted": 0},
        )
        row["total"] += 1
        if user.user_id in submitted:
            row["submitted"] += 1

    rows = sorted(by_region.values(), key=lambda item: item["name"])
    for row in rows:
        row["percent"] = round(row["submitted"] / row["total"] * 100, 1) if row["total"] else 0.0

    return {
        "month": key,
        "regions": rows,
        "total": len(users),
        "submitted": len(submitted & {u.user_id for u in users}),
        "approved": db.query(func.count(Report.id))
        .filter(Report.month_year == key, Report.status == ReportStatus.APPROVED)
        .scalar()
        or 0,
    }


# ------------------------------------------------------------- koordinatorlar
class CoordinatorRow(BaseModel):
    user_id: str
    full_name: str | None = None
    region: str | None = None
    role: str
    rating: float = 0
    reports: int = 0
    tasks_done: int = 0
    certificates: int = 0
    last_login: datetime | None = None
    missed_months: int = 0


@router.get("/coordinators", response_model=list[CoordinatorRow])
def coordinators(
    viewer: AgencyUser,
    db: DbSession,
    region_code: str | None = Query(default=None),
    order: str = Query("rating", pattern="^(rating|name|reports|missed)$"),
):
    """Koordinatorlar reytingi — nazorat organi uchun to'liq ro'yxat."""
    from app.services import report_window

    query = db.query(User).filter(
        User.role.in_((Role.USER, Role.ADMIN)), User.is_active.is_(True)
    )
    if region_code:
        query = query.filter(User.district == region_code)
    rows = query.all()

    report_counts = dict(
        db.query(Report.user_id, func.count(Report.id)).group_by(Report.user_id).all()
    )
    task_counts = dict(
        db.query(UserTask.completed_by, func.count(UserTask.id))
        .filter(UserTask.status == "completed")
        .group_by(UserTask.completed_by)
        .all()
    )
    cert_counts: dict[str, int] = {}
    for attempt in db.query(QuizAttempt).filter(QuizAttempt.cert_code.isnot(None)).all():
        cert_counts[attempt.user_id] = cert_counts.get(attempt.user_id, 0) + 1

    result = [
        CoordinatorRow(
            user_id=row.user_id,
            full_name=row.full_name,
            region=region_name(row.district),
            role=row.role,
            rating=round(float(row.rating or 0), 2),
            reports=int(report_counts.get(row.user_id, 0)),
            tasks_done=int(task_counts.get(row.user_id, 0)),
            certificates=int(cert_counts.get(row.user_id, 0)),
            last_login=row.last_login,
            missed_months=len(report_window.missed_months(db, row)),
        )
        for row in rows
    ]

    keys = {
        "rating": lambda item: -item.rating,
        "name": lambda item: (item.full_name or "").lower(),
        "reports": lambda item: -item.reports,
        "missed": lambda item: -item.missed_months,
    }
    result.sort(key=keys[order])
    return result


# ----------------------------------------------------------------- murojaatlar
@router.get("/messages", response_model=dict)
def messages_summary(viewer: AgencyUser, db: DbSession):
    """Fuqaro murojaatlari: holati va hududlar kesimi."""
    rows = db.query(ContactMessage).all()
    by_status: dict[str, int] = {}
    by_region: dict[str, int] = {}
    overdue = 0
    now = datetime.utcnow()

    for row in rows:
        by_status[row.status or "new"] = by_status.get(row.status or "new", 0) + 1
        code = row.region_code or "—"
        by_region[code] = by_region.get(code, 0) + 1
        if row.due_at and not row.answered_at and row.due_at < now:
            overdue += 1

    answered = sum(1 for row in rows if row.answered_at)
    return {
        "total": len(rows),
        "answered": answered,
        "overdue": overdue,
        "answer_rate": round(answered / len(rows) * 100, 1) if rows else 0.0,
        "by_status": [{"label": key, "value": value} for key, value in by_status.items()],
        "by_region": sorted(
            (
                {"code": code, "name": region_name(code) or code, "value": value}
                for code, value in by_region.items()
            ),
            key=lambda item: -item["value"],
        ),
    }


# -------------------------------------------------------------------- tadbirlar
class EventRow(BaseModel):
    code: str
    title: str
    region: str | None = None
    event_type: str
    starts_at: datetime
    participants: int = 0
    certificates: int = 0


@router.get("/events", response_model=list[EventRow])
def events(viewer: AgencyUser, db: DbSession, months: int = Query(6, ge=1, le=24)):
    """O'tkazilgan tadbirlar va ishtirokchilar soni."""
    since = datetime.utcnow() - timedelta(days=31 * months)
    rows = (
        db.query(AttendanceEvent)
        .filter(AttendanceEvent.starts_at >= since)
        .order_by(AttendanceEvent.starts_at.desc())
        .all()
    )
    records = db.query(AttendanceRecord).all()

    counts: dict[int, int] = {}
    certs: dict[int, int] = {}
    for record in records:
        if record.status != "absent":
            counts[record.event_id] = counts.get(record.event_id, 0) + 1
        if record.cert_code:
            certs[record.event_id] = certs.get(record.event_id, 0) + 1

    return [
        EventRow(
            code=row.code,
            title=row.title,
            region=region_name(row.region_code),
            event_type=row.event_type or "event",
            starts_at=row.starts_at,
            participants=counts.get(row.id, 0),
            certificates=certs.get(row.id, 0),
        )
        for row in rows
    ]


# ------------------------------------------------------- to'liq analitika
@router.get("/analytics", response_model=dict)
def analytics(viewer: AgencyUser, db: DbSession, months: int = Query(6, ge=3, le=12)):
    """Saytning analitika bo'limi — nazorat organiga ham ochiq.

    Admin paneldagi bilan bir xil ko'rsatkichlar: KPI, dinamika, huquniya,
    hududlar, eng faol va e'tibor talab qiladigan koordinatorlar.
    """
    from app.api.v1.admin_analytics import overview as admin_overview

    data = admin_overview(admin=viewer, db=db, months=months)
    return data.model_dump() if hasattr(data, "model_dump") else data


# ------------------------------------------------- bosh administrator hisoboti
class AgencyReportOut(BaseModel):
    id: int
    month: str
    title: str
    summary: str | None = None
    file_path: str | None = None
    status: str
    agency_note: str | None = None
    sent_by: str
    sent_by_name: str | None = None
    sent_at: datetime
    reviewed_at: datetime | None = None
    snapshot: dict | None = None


class AgencyReportIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    title: str = Field(min_length=5, max_length=500)
    summary: str | None = Field(default=None, max_length=8000)
    file_path: str | None = Field(default=None, max_length=500)


class AgencyReportPatch(BaseModel):
    """Yuborilgan hisobotni tahrirlash — faqat yuborilgan maydonlar o'zgaradi.

    `file_path` yuborilsa fayl almashtiriladi, `null` yuborilsa olib tashlanadi.
    """

    title: str | None = Field(default=None, min_length=5, max_length=500)
    summary: str | None = Field(default=None, max_length=8000)
    file_path: str | None = Field(default=None, max_length=500)


class AgencyDecisionIn(BaseModel):
    accept: bool
    note: str | None = Field(default=None, max_length=2000)


def _report_out(db, row: AgencyReport) -> AgencyReportOut:
    import json

    author = db.query(User).filter(User.user_id == row.sent_by).first()
    snapshot = None
    if row.snapshot:
        try:
            snapshot = json.loads(row.snapshot)
        except ValueError:                                     # pragma: no cover
            snapshot = None
    return AgencyReportOut(
        id=row.id,
        month=row.month,
        title=row.title,
        summary=row.summary,
        file_path=row.file_path,
        status=row.status,
        agency_note=row.agency_note,
        sent_by=row.sent_by,
        sent_by_name=author.full_name if author else None,
        sent_at=row.sent_at,
        reviewed_at=row.reviewed_at,
        snapshot=snapshot,
    )


@router.get("/monthly-reports", response_model=list[AgencyReportOut])
def monthly_reports(viewer: AgencyUser, db: DbSession):
    """Bosh administratordan kelgan oylik hisobotlar."""
    rows = db.query(AgencyReport).order_by(AgencyReport.month.desc(), AgencyReport.id.desc()).all()
    return [_report_out(db, row) for row in rows]


@router.post("/monthly-reports/{report_id}/decide", response_model=AgencyReportOut)
def decide_monthly_report(
    report_id: int,
    payload: AgencyDecisionIn,
    viewer: AgencyUser,
    db: DbSession,
    request: Request,
):
    """Hisobotni qabul qilish yoki izoh bilan qaytarish."""
    row = db.query(AgencyReport).filter(AgencyReport.id == report_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")

    row.status = "accepted" if payload.accept else "returned"
    row.agency_note = payload.note
    row.reviewed_by = viewer.user_id
    row.reviewed_at = datetime.utcnow()
    db.commit()

    # Qabul qilingan hisobot saytdagi «Hisobotlar» bo'limida avtomatik e'lon qilinadi
    from app.api.v1.public_reports import sync_agency_report

    sync_agency_report(db, row)

    notify(
        db,
        row.sent_by,
        "Hisobot qabul qilindi" if payload.accept else "Hisobot qaytarildi",
        f"{row.month} — {payload.note or ('Qabul qilindi' if payload.accept else 'Izoh berilmadi')}",
        "success" if payload.accept else "warning",
        "/admin/agency-reports",
    )
    log_action(
        db, viewer.user_id, "agency_report_decided", f"#{report_id} → {row.status}", client_ip(request)
    )
    return _report_out(db, row)


# ---------------------------------------------------------------- yuklab olish
def _overview_sheets(viewer, db, months: int) -> list[tuple[str, list[str], list[list]]]:
    """Excel va PDF uchun tayyorlangan jadvallar."""
    data = overview(viewer=viewer, db=db, months=months)

    return [
        (
            "Umumiy",
            ["Ko'rsatkich", "Qiymat", "Izoh"],
            [[kpi.label, kpi.value, kpi.hint or ""] for kpi in data.kpis],
        ),
        (
            "Hududlar",
            [
                "Hudud", "Koordinatorlar", "A'zolar", "Hisobotlar",
                "Tadbirlar", "Ishtirokchilar", "Murojaatlar",
                "Sertifikatlar", "O'rtacha ball",
            ],
            [
                [
                    row.name, row.coordinators, row.members, row.reports,
                    row.events, row.participants, row.messages,
                    row.certificates, row.avg_rating,
                ]
                for row in data.regions
            ],
        ),
        (
            "Yo'nalishlar",
            ["Yo'nalish", "Testlar", "Urinishlar", "O'tganlar", "Sertifikatlar", "O'tish %"],
            [
                [row.title, row.quizzes, row.attempts, row.passed, row.certificates, row.pass_rate]
                for row in data.directions
            ],
        ),
        (
            "Oylar",
            ["Oy", "Hisobotlar", "Tadbirlar", "Ishtirokchilar", "Materiallar", "Murojaatlar"],
            [
                [row.month, row.reports, row.events, row.participants, row.materials, row.messages]
                for row in data.months
            ],
        ),
    ]


def _reports_sheet(viewer, db, month: str | None, region_code: str | None):
    rows = reports_list(viewer=viewer, db=db, month=month, region_code=region_code, limit=1000)
    return (
        "Hisobotlar",
        ["Oy", "Koordinator", "Hudud", "Tadbirlar", "Materiallar", "Murojaatlar", "Baho", "Holat"],
        [
            [
                row.month_year,
                row.full_name or row.user_id,
                row.region or "",
                row.event_count,
                row.material_count,
                row.message_count,
                f"{row.rating_total}/20" if row.rating_total is not None else "—",
                row.status,
            ]
            for row in rows
        ],
    )


def _coordinators_sheet(viewer, db, region_code: str | None):
    rows = coordinators(viewer=viewer, db=db, region_code=region_code, order="rating")
    return (
        "Koordinatorlar",
        [
            "ID", "F.I.Sh.", "Hudud", "Rol", "Ball",
            "Hisobotlar", "Topshiriqlar", "Sertifikatlar", "Topshirilmagan oylar",
        ],
        [
            [
                row.user_id, row.full_name or "", row.region or "", row.role, row.rating,
                row.reports, row.tasks_done, row.certificates, row.missed_months,
            ]
            for row in rows
        ],
    )


@router.get("/export/overview.xlsx")
def export_overview(viewer: AgencyUser, db: DbSession, months: int = Query(6, ge=3, le=24)):
    """Barcha bo'limlar bitta Excel faylida."""
    sheets = _overview_sheets(viewer, db, months)
    sheets.append(_coordinators_sheet(viewer, db, None))
    sheets.append(_reports_sheet(viewer, db, None, None))

    name = f"front-ofis-hisobot-{export_service.stamp()}.xlsx"
    return Response(
        content=export_service.workbook_bytes(sheets),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/export/reports.xlsx")
def export_reports(
    viewer: AgencyUser,
    db: DbSession,
    month: str | None = Query(default=None),
    region_code: str | None = Query(default=None),
):
    """Tanlangan oy va hudud bo'yicha hisobotlar."""
    name = f"hisobotlar-{month or 'barcha'}-{export_service.stamp()}.xlsx"
    return Response(
        content=export_service.workbook_bytes([_reports_sheet(viewer, db, month, region_code)]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/export/coordinators.xlsx")
def export_coordinators(
    viewer: AgencyUser, db: DbSession, region_code: str | None = Query(default=None)
):
    name = f"koordinatorlar-{export_service.stamp()}.xlsx"
    return Response(
        content=export_service.workbook_bytes([_coordinators_sheet(viewer, db, region_code)]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/export/summary.pdf")
def export_pdf(viewer: AgencyUser, db: DbSession, months: int = Query(6, ge=3, le=24)):
    """Umumiy hisobot — PDF ko'rinishida (chop etishga tayyor)."""
    sheets = _overview_sheets(viewer, db, months)
    status_rows = reporting_status(viewer=viewer, db=db, month=None)

    sections = [
        (title, headers, rows)
        for title, headers, rows in sheets
    ]
    sections.append(
        (
            f"Hisobot topshirish holati — {status_rows['month']}",
            ["Hudud", "Topshirgan", "Jami", "Foiz"],
            [
                [row["name"], row["submitted"], row["total"], f"{row['percent']}%"]
                for row in status_rows["regions"]
            ],
        )
    )

    content = export_service.pdf_report(
        title="Yoshlar Front-Ofisi",
        subtitle=f"Nazorat organi uchun hisobot · so'nggi {months} oy · "
        f"{datetime.utcnow().strftime('%d.%m.%Y')}",
        sections=sections,
        footer=(
            "Hujjat Yoshlar Front-Ofisi axborot tizimida avtomatik shakllantirildi. "
            "Ma'lumotlar manbasi — koordinatorlarning oylik hisobotlari va tizim jurnali."
        ),
    )
    name = f"front-ofis-hisobot-{export_service.stamp()}.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


# ================================================================
#  Bosh administrator tomoni: hisobotni nazorat organiga topshirish
# ================================================================
admin_router = APIRouter(prefix="/admin/agency-reports", tags=["agency:admin"])


def _chief(user: CurrentUser) -> User:
    if user.role != Role.SUPERADMIN:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Nazorat organiga hisobotni faqat bosh administrator topshiradi",
        )
    return user


ChiefUser = Annotated[User, Depends(_chief)]


@admin_router.get("", response_model=list[AgencyReportOut])
def chief_reports(chief: ChiefUser, db: DbSession):
    """Yuborilgan oylik hisobotlar va ularning holati."""
    rows = db.query(AgencyReport).order_by(AgencyReport.month.desc(), AgencyReport.id.desc()).all()
    return [_report_out(db, row) for row in rows]


@admin_router.get("/draft", response_model=dict)
def draft(chief: ChiefUser, db: DbSession, month: str | None = Query(default=None)):
    """Tanlangan oy uchun tayyor ko'rsatkichlar — hisobot shu asosda to'ldiriladi."""
    key = month or (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

    reports = db.query(Report).filter(Report.month_year == key).all()
    events = [
        row
        for row in db.query(AttendanceEvent).all()
        if row.starts_at and row.starts_at.strftime("%Y-%m") == key
    ]
    event_ids = [row.id for row in events]
    participants = (
        db.query(func.count(AttendanceRecord.id))
        .filter(
            AttendanceRecord.event_id.in_(event_ids or [0]),
            AttendanceRecord.status != "absent",
        )
        .scalar()
        or 0
    )
    attempts = [
        row
        for row in db.query(QuizAttempt).filter(QuizAttempt.finished_at.isnot(None)).all()
        if row.finished_at and row.finished_at.strftime("%Y-%m") == key
    ]
    messages = [
        row
        for row in db.query(ContactMessage).all()
        if row.created_at and row.created_at.strftime("%Y-%m") == key
    ]
    status_info = reporting_status(viewer=chief, db=db, month=key)

    return {
        "month": key,
        "reports": len(reports),
        "reports_expected": status_info["total"],
        "reports_percent": round(len(reports) / status_info["total"] * 100, 1)
        if status_info["total"]
        else 0.0,
        "events": len(events),
        "participants": int(participants),
        "materials": sum(row.material_count or 0 for row in reports),
        "quiz_attempts": len(attempts),
        "certificates": sum(1 for row in attempts if row.cert_code),
        "messages": len(messages),
        "answered": sum(1 for row in messages if row.answered_at),
        "regions": status_info["regions"],
    }


@admin_router.post("", response_model=AgencyReportOut, status_code=201)
def send_report(
    payload: AgencyReportIn, chief: ChiefUser, db: DbSession, request: Request
):
    """Oylik hisobotni nazorat organiga topshirish."""
    import json

    exists = (
        db.query(AgencyReport)
        .filter(AgencyReport.month == payload.month, AgencyReport.status != "returned")
        .first()
    )
    if exists:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"{payload.month} oyi hisoboti allaqachon yuborilgan"
        )

    snapshot = draft(chief=chief, db=db, month=payload.month)
    row = AgencyReport(
        month=payload.month,
        title=payload.title.strip(),
        summary=(payload.summary or "").strip() or None,
        file_path=payload.file_path,
        snapshot=json.dumps(snapshot, ensure_ascii=False, default=str),
        status="sent",
        sent_by=chief.user_id,
        sent_at=datetime.utcnow(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    for viewer in db.query(User).filter(User.role == Role.AGENCY, User.is_active.is_(True)).all():
        notify(
            db,
            viewer.user_id,
            "Yangi oylik hisobot",
            f"{row.month} oyi hisoboti bosh administrator tomonidan topshirildi",
            "info",
            "/nazorat",
        )

    log_action(db, chief.user_id, "agency_report_sent", row.month, client_ip(request))
    return _report_out(db, row)


@admin_router.patch("/{report_id}", response_model=AgencyReportOut)
def edit_report(
    report_id: int, payload: AgencyReportPatch, chief: ChiefUser, db: DbSession, request: Request
):
    """Hisobotni tahrirlash: sarlavha, xulosa, faylni almashtirish yoki olib tashlash.

    Qaytarilgan hisobot tahrirlangach qayta «yuborildi» holatiga o'tadi.
    Nazorat organi har qanday o'zgarish haqida xabardor qilinadi.
    """
    row = db.query(AgencyReport).filter(AgencyReport.id == report_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")

    fields = payload.model_fields_set
    if not fields:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "O'zgartirish uchun maydon yuborilmadi")

    changes: list[str] = []
    if "title" in fields:
        if not payload.title or len(payload.title.strip()) < 5:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "Sarlavha kamida 5 belgidan iborat bo'lsin"
            )
        row.title = payload.title.strip()
        changes.append("sarlavha")
    if "summary" in fields:
        row.summary = (payload.summary or "").strip() or None
        changes.append("xulosa")
    if "file_path" in fields:
        new_path = (payload.file_path or "").strip() or None
        if new_path and not new_path.startswith("/static/uploads/"):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Fayl manzili noto'g'ri")
        row.file_path = new_path
        changes.append("fayl almashtirildi" if new_path else "fayl olib tashlandi")

    resubmitted = row.status == "returned"
    if resubmitted:
        row.status = "sent"
        row.sent_at = datetime.utcnow()
        row.reviewed_by = None
        row.reviewed_at = None

    db.commit()
    db.refresh(row)

    # Saytda e'lon qilingan nusxasi ham yangilanadi
    from app.api.v1.public_reports import sync_agency_report

    sync_agency_report(db, row)

    title = "Hisobot qayta topshirildi" if resubmitted else "Hisobot yangilandi"
    for viewer in db.query(User).filter(User.role == Role.AGENCY, User.is_active.is_(True)).all():
        notify(
            db,
            viewer.user_id,
            title,
            f"{row.month} oyi hisoboti: {', '.join(changes)}",
            "info",
            "/nazorat",
        )

    log_action(
        db, chief.user_id, "agency_report_edited", f"{row.month}: {', '.join(changes)}", client_ip(request)
    )
    return _report_out(db, row)


@admin_router.delete("/{report_id}", response_model=dict)
def withdraw_report(report_id: int, chief: ChiefUser, db: DbSession, request: Request):
    """Hisobotni butunlay o'chirish (bosh administrator, istalgan holatda)."""
    row = db.query(AgencyReport).filter(AgencyReport.id == report_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    month, was = row.month, row.status
    db.delete(row)
    db.commit()

    from app.api.v1.public_reports import drop_agency_report

    drop_agency_report(db, report_id)

    if was != "sent":
        for viewer in db.query(User).filter(User.role == Role.AGENCY, User.is_active.is_(True)).all():
            notify(
                db,
                viewer.user_id,
                "Hisobot o'chirildi",
                f"{month} oyi hisoboti bosh administrator tomonidan o'chirildi",
                "warning",
                "/nazorat",
            )
    log_action(db, chief.user_id, "agency_report_deleted", f"{month} ({was})", client_ip(request))
    return {"detail": "Hisobot o'chirildi"}
