"""Foydalanuvchi hisobotlari."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, DbSession, client_ip
from app.core.config import settings
from app.models import Rating, Report, ReportStatus
from app.schemas.common import Message, Page as PageSchema
from app.schemas.report import ReportCreate, ReportOut, ReportRatingOut, ReportStats
from app.services import report_window
from app.services.logging_service import log_action, notify

router = APIRouter(prefix="/reports", tags=["reports"])


def _to_out(db, report: Report) -> ReportOut:
    rating = db.query(Rating).filter(Rating.report_id == report.id).order_by(Rating.id.desc()).first()
    data = ReportOut.model_validate(report)
    data.rating = ReportRatingOut.model_validate(rating) if rating else None
    return data


@router.get("", response_model=PageSchema[ReportOut])
def my_reports(
    user: CurrentUser,
    db: DbSession,
    status_filter: str | None = Query(None, alias="status"),
    year: int | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(12, ge=1, le=50),
):
    query = db.query(Report).filter(Report.user_id == user.user_id)
    if status_filter:
        query = query.filter(Report.status == status_filter)
    if year:
        query = query.filter(Report.month_year.like(f"{year}-%"))

    total = query.count()
    rows = (
        query.order_by(Report.month_year.desc(), Report.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return PageSchema[ReportOut](
        items=[_to_out(db, row) for row in rows],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


@router.get("/stats", response_model=ReportStats)
def my_report_stats(user: CurrentUser, db: DbSession):
    # Muddati o'tgan oylar uchun jarima bir marta yoziladi
    report_window.apply_penalties(db, user)

    rows = db.query(Report).filter(Report.user_id == user.user_id).all()
    approved = [r for r in rows if r.status == ReportStatus.APPROVED]

    scores = [
        rating.total
        for rating in db.query(Rating)
        .filter(Rating.report_id.in_([r.id for r in rows] or [0]))
        .all()
    ]

    return ReportStats(
        total=len(rows),
        pending=sum(1 for r in rows if r.status == ReportStatus.PENDING),
        approved=len(approved),
        rejected=sum(1 for r in rows if r.status == ReportStatus.REJECTED),
        revision=sum(1 for r in rows if r.status == ReportStatus.REVISION),
        total_events=sum(r.event_count or 0 for r in rows),
        total_materials=sum(r.material_count or 0 for r in rows),
        total_messages=sum(r.message_count or 0 for r in rows),
        average_score=round(sum(scores) / len(scores), 2) if scores else 0,
        missed_months=report_window.missed_months(db, user),
        next_deadline=report_window.deadline_for(
            datetime.utcnow().strftime("%Y-%m"), report_window.grace_days(user.role)
        ).strftime("%d.%m.%Y"),
    )


@router.get("/available-months", response_model=list[str])
def available_months(user: CurrentUser, db: DbSession, count: int = Query(12, ge=1, le=36)):
    """Hisobot topshirish mumkin bo'lgan oylar (allaqachon topshirilganlari chiqarib tashlanadi)."""
    taken = {
        row.month_year
        for row in db.query(Report.month_year, Report.status)
        .filter(Report.user_id == user.user_id, Report.status != ReportStatus.REJECTED)
        .all()
    }

    # Muddati o'tib ketgan oylar ro'yxatga tushmaydi
    return [
        month
        for month in report_window.open_months(user, count=count)
        if month not in taken
    ]


@router.get("/{report_id}", response_model=ReportOut)
def report_detail(report_id: int, user: CurrentUser, db: DbSession):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    if report.user_id != user.user_id and not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hisobotni ko'rish huquqingiz yo'q")
    return _to_out(db, report)


@router.post("", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_report(payload: ReportCreate, user: CurrentUser, db: DbSession, request: Request):
    """Oylik hisobot topshirish. Bir oy uchun faqat bitta faol hisobot bo'lishi mumkin."""
    from app.models import Role

    if user.role in Role.SECTOR_ROLES:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Sektor xodimlari oylik hisobotni «Sektor hisoboti» shabloni orqali topshiradi",
        )
    month = payload.month_year
    allowed, message = report_window.can_submit(month)
    if not allowed:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, message)

    existing = (
        db.query(Report)
        .filter(
            Report.user_id == user.user_id,
            Report.month_year == month,
            Report.status != ReportStatus.REJECTED,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"{month} oyi uchun hisobot allaqachon topshirilgan (holati: {existing.status})",
        )

    report = Report(
        user_id=user.user_id,
        **payload.model_dump(),
        status=ReportStatus.PENDING,
        submitted_date=datetime.utcnow(),
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    _notify_supervisors(db, user, month)
    log_action(db, user.user_id, "report_submitted", f"{month}", client_ip(request))
    return _to_out(db, report)


def _notify_supervisors(db, author, month: str) -> None:
    """Hisobot topshirilganda uni tekshiradigan rahbarlarga xabar.

    Zanjir:
      • koordinator/a'zo → o'z hududi administratori + shu hududga mas'ul
        respublika koordinatori
      • hudud administratori → mas'ul respublika koordinatori + bosh administrator
      • respublika koordinatori → bosh administrator
    """
    from app.models import Role, User

    recipients: list[User] = []

    #: Sektor rahbarlariga havola kabinetdagi sektor paneliga olib boradi
    links: dict[str, str] = {}

    if author.role in Role.SECTOR_ROLES:
        if author.role in (Role.SECTOR_COORD, Role.SECTOR_LEAD):
            # Hudud administratori baholaydi
            recipients += (
                db.query(User)
                .filter(
                    User.role == Role.ADMIN,
                    User.is_active.is_(True),
                    User.district == author.district,
                )
                .all()
            )
        # Yuqori turuvchi sektor rahbari xabardor bo'ladi
        above = Role.SECTOR_LEAD if author.role == Role.SECTOR_COORD else Role.SECTOR_HEAD
        query = db.query(User).filter(
            User.role == above, User.sector == author.sector, User.is_active.is_(True)
        )
        if above == Role.SECTOR_LEAD:
            query = query.filter(User.district == author.district)
        for person in query.all():
            recipients.append(person)
            links[person.user_id] = "/cabinet/sector"
        if author.role == Role.SECTOR_HEAD:
            recipients += (
                db.query(User)
                .filter(User.role == Role.SUPERADMIN, User.is_active.is_(True))
                .all()
            )

    if author.role in (Role.USER, Role.MEMBER):
        recipients += (
            db.query(User)
            .filter(
                User.role == Role.ADMIN,
                User.is_active.is_(True),
                User.district == author.district,
            )
            .all()
        )

    if author.role in (Role.USER, Role.MEMBER, Role.ADMIN):
        recipients += [
            row
            for row in db.query(User)
            .filter(User.role == Role.REPUBLIC, User.is_active.is_(True))
            .all()
            if author.district and author.district in row.supervised_codes
        ]

    if author.role in (Role.ADMIN, Role.REPUBLIC):
        # Hudud administratori va respublika koordinatorining hisobotini
        # bosh administrator tekshiradi
        recipients += (
            db.query(User)
            .filter(User.role == Role.SUPERADMIN, User.is_active.is_(True))
            .all()
        )

    seen: set[str] = {author.user_id}
    unique: list[User] = []
    for person in recipients:
        if person.user_id in seen:
            continue
        seen.add(person.user_id)
        unique.append(person)

    for person in unique:
        notify(
            db,
            person.user_id,
            "Yangi hisobot topshirildi",
            f"{author.full_name or author.user_id} — {month} oyi hisoboti baholashni kutmoqda",
            "info",
            links.get(person.user_id, "/admin/reports"),
        )


@router.put("/{report_id}", response_model=ReportOut)
def update_report(report_id: int, payload: ReportCreate, user: CurrentUser, db: DbSession):
    """Faqat ko'rib chiqilmagan yoki qayta ishlashga qaytarilgan hisobotni tahrirlash mumkin."""
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == user.user_id).first()
    if not report:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    if report.status not in (ReportStatus.PENDING, ReportStatus.REVISION):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ko'rib chiqilgan hisobotni tahrirlab bo'lmaydi")

    for key, value in payload.model_dump().items():
        setattr(report, key, value)
    report.status = ReportStatus.PENDING
    db.commit()
    db.refresh(report)
    return _to_out(db, report)


@router.delete("/{report_id}", response_model=Message)
def delete_report(report_id: int, user: CurrentUser, db: DbSession):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == user.user_id).first()
    if not report:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    if report.status != ReportStatus.PENDING:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat ko'rib chiqilmagan hisobotni o'chirish mumkin")

    db.delete(report)
    db.commit()
    return Message(detail="Hisobot o'chirildi")


@router.get("/{report_id}/file")
def download_report_file(report_id: int, user: CurrentUser, db: DbSession):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    if report.user_id != user.user_id and not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    if not report.file_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bu hisobotga fayl biriktirilmagan")

    name = Path(report.file_path).name
    path = settings.UPLOAD_DIR / name
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fayl serverda topilmadi")
    return FileResponse(path, filename=name)
