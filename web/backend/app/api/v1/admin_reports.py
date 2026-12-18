"""Hisobotlarni ko'rib chiqish va baholash (administrator)."""
from __future__ import annotations

from datetime import datetime
from io import BytesIO

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import AdminUser, DbSession, client_ip
from app.api.scope import ensure_can_manage, is_global, visible_user_ids
from app.models import Rating, Report, ReportStatus, User
from app.schemas.admin import AdminReportOut, ReportDecision, ReportReview
from app.schemas.common import Message, Page as PageSchema
from app.services import rating_service
from app.services.logging_service import log_action, notify
from app.utils.regions import region_name

router = APIRouter(prefix="/admin/reports", tags=["admin:reports"])


def _to_out(db, report: Report, user: User | None) -> AdminReportOut:
    rating = db.query(Rating).filter(Rating.report_id == report.id).order_by(Rating.id.desc()).first()
    return AdminReportOut(
        id=report.id,
        user_id=report.user_id,
        full_name=user.full_name if user else None,
        district=region_name(user.district) if user else None,
        month_year=report.month_year,
        event_count=report.event_count or 0,
        material_count=report.material_count or 0,
        message_count=report.message_count or 0,
        safety_score=report.safety_score or 0,
        description=report.description,
        challenges=report.challenges,
        suggestions=report.suggestions,
        file_path=report.file_path,
        status=report.status,
        admin_comment=report.admin_comment,
        submitted_date=report.submitted_date,
        reviewed_at=report.reviewed_at,
        rating_total=rating.total if rating else None,
        rating_detail=
        {
            "faollik": rating.faollik,
            "tashabbus": rating.tashabbus,
            "intizom": rating.intizom,
            "tasir": rating.tasir,
        }
        if rating
        else None,
    )


def _scoped_query(db, admin):
    """Adminga tekshirish uchun ko'rinadigan hisobotlar.

    O'z hisobotini hech kim o'zi baholay olmaydi — u faqat yuqoridagi
    rahbarga ko'rinadi (hudud administratorining hisobotini respublika
    koordinatori va bosh administrator tekshiradi).
    """
    query = db.query(Report).filter(Report.user_id != admin.user_id)
    allowed = visible_user_ids(db, admin)
    if allowed is not None:
        query = query.filter(Report.user_id.in_(allowed or [""]))
    return query


@router.get("", response_model=PageSchema[AdminReportOut])
def list_reports(
    admin: AdminUser,
    db: DbSession,
    status_filter: str | None = Query(None, alias="status"),
    month: str | None = None,
    user_id: str | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    query = _scoped_query(db, admin)
    if status_filter == "pending":
        query = query.filter(Report.status.in_([ReportStatus.PENDING, ReportStatus.REVISION]))
    elif status_filter:
        query = query.filter(Report.status == status_filter)
    if month:
        query = query.filter(Report.month_year == month)
    if user_id:
        query = query.filter(Report.user_id == user_id)

    total = query.count()
    rows = (
        query.order_by(Report.submitted_date.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    users = {
        row.user_id: row
        for row in db.query(User).filter(User.user_id.in_([r.user_id for r in rows] or [""])).all()
    }
    items = [_to_out(db, row, users.get(row.user_id)) for row in rows]

    if q:
        needle = q.lower().strip()
        items = [
            item
            for item in items
            if needle in (item.full_name or "").lower() or needle in item.user_id.lower()
        ]

    return PageSchema[AdminReportOut](
        items=items, total=total, page=page, per_page=per_page, pages=max(1, -(-total // per_page))
    )


@router.get("/{report_id}", response_model=AdminReportOut)
def report_detail(report_id: int, admin: AdminUser, db: DbSession):
    report = _scoped_query(db, admin).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    user = db.query(User).filter(User.user_id == report.user_id).first()
    return _to_out(db, report, user)


class ReportOnBehalf(BaseModel):
    """Admin koordinator nomidan hisobot kiritadi (u yuklay olmagan bo'lsa)."""

    user_id: str = Field(min_length=1, max_length=64)
    month_year: str = Field(pattern=r"^\d{4}-\d{2}$")
    event_count: int = Field(0, ge=0, le=1000)
    material_count: int = Field(0, ge=0, le=1000)
    message_count: int = Field(0, ge=0, le=1000)
    safety_score: int = Field(0, ge=0, le=10)
    description: str | None = Field(default=None, max_length=5000)
    file_path: str | None = Field(default=None, max_length=500)


@router.post("/on-behalf", response_model=AdminReportOut, status_code=status.HTTP_201_CREATED)
def create_on_behalf(
    payload: ReportOnBehalf, admin: AdminUser, db: DbSession, request: Request
):
    """Koordinator o'zi yuklay olmagan hisobotni admin kiritadi.

    «E'tibor talab qiladi» ro'yxatidan ishlatiladi: hisobot topshirilgach
    o'sha oy «topshirilmagan» ro'yxatidan chiqadi va jarima bekor qilinadi.
    """
    target = db.query(User).filter(User.user_id == payload.user_id).first()
    if not target:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Koordinator topilmadi")
    ensure_can_manage(admin, target)

    existing = (
        db.query(Report)
        .filter(
            Report.user_id == target.user_id,
            Report.month_year == payload.month_year,
            Report.status != ReportStatus.REJECTED,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"{payload.month_year} oyi uchun hisobot allaqachon bor"
        )

    report = Report(
        user_id=target.user_id,
        month_year=payload.month_year,
        event_count=payload.event_count,
        material_count=payload.material_count,
        message_count=payload.message_count,
        safety_score=payload.safety_score,
        description=payload.description,
        file_path=payload.file_path,
        status=ReportStatus.PENDING,
        submitted_date=datetime.utcnow(),
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    # Jarima yozilgan bo'lsa — bekor qilamiz, oy endi yopilgan emas
    rating_service.revoke(
        db,
        target.user_id,
        source_type="report_missed",
        source_id=payload.month_year,
        changed_by=admin.user_id,
        reason=f"{payload.month_year} hisoboti kiritildi — jarima bekor qilindi",
    )

    notify(
        db,
        target.user_id,
        "Hisobotingiz kiritildi",
        f"{payload.month_year} oyi hisoboti administrator tomonidan tizimga kiritildi",
        "info",
        "/cabinet/reports",
    )
    log_action(
        db,
        admin.user_id,
        "report_on_behalf",
        f"{target.user_id} — {payload.month_year}",
        client_ip(request),
    )
    return _to_out(db, report, target)


@router.post("/{report_id}/review", response_model=AdminReportOut)
def review_report(
    report_id: int, payload: ReportReview, admin: AdminUser, db: DbSession, request: Request
):
    """4 mezon bo'yicha baholash. Umumiy ball foydalanuvchi reytingiga qo'shiladi."""
    report = _scoped_query(db, admin).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")

    already_rated = db.query(Rating).filter(Rating.report_id == report_id).first()
    # Qayta baholashni faqat bosh administrator qila oladi: eski ball
    # reytingdan olib tashlanadi va yangisi qo'yiladi
    regrading = False
    if already_rated:
        if not is_global(admin):
            raise HTTPException(status.HTTP_409_CONFLICT, "Bu hisobot allaqachon baholangan")
        regrading = True
        rating_service.revoke(
            db,
            report.user_id,
            source_type="report",
            source_id=str(report_id),
            changed_by=admin.user_id,
            reason=f"{report.month_year} hisoboti qayta baholanmoqda",
        )

    total = payload.faollik + payload.tashabbus + payload.intizom + payload.tasir
    # 4 mezon yig'indisi 0–20 oralig'ida. Reytingga esa uning o'rtachasi (0–5 ball)
    # qo'shiladi — aks holda bitta hisobot reytingni maksimumga ko'tarib yuborardi.
    rating_points = round(total / 4, 2)

    if already_rated:
        already_rated.faollik = payload.faollik
        already_rated.tashabbus = payload.tashabbus
        already_rated.intizom = payload.intizom
        already_rated.tasir = payload.tasir
        already_rated.total = total
        already_rated.admin_comment = payload.comment
        already_rated.rated_by = admin.user_id
    else:
        db.add(
            Rating(
                report_id=report_id,
                faollik=payload.faollik,
                tashabbus=payload.tashabbus,
                intizom=payload.intizom,
                tasir=payload.tasir,
                total=total,
                admin_comment=payload.comment,
                rated_by=admin.user_id,
            )
        )
    report.status = ReportStatus.APPROVED
    report.admin_comment = payload.comment
    report.reviewed_by = admin.user_id
    report.reviewed_at = datetime.utcnow()
    db.commit()

    change = rating_service.award(
        db,
        report.user_id,
        points=rating_points,
        source_type="report",
        source_id=str(report_id),
        reason=f"{report.month_year} hisoboti baholandi ({total}/20 → {rating_points} ball)",
        changed_by=admin.user_id,
        # Ball hisobot oyiga tegishli — qaysi oyda baholanganidan qat'i nazar
        period=report.month_year,
    )

    notify(
        db,
        report.user_id,
        "Hisobotingiz qayta baholandi" if regrading else "Hisobotingiz baholandi",
        f"{report.month_year} — {total}/20 ball. Reyting: {change.old_rating} → {change.new_rating}"
        if change
        else f"{report.month_year} — {total}/20 ball",
        "success",
        "/cabinet/reports",
    )
    log_action(
        db,
        admin.user_id,
        "report_regraded" if regrading else "report_reviewed",
        f"#{report_id} — {total} ball",
        client_ip(request),
    )

    user = db.query(User).filter(User.user_id == report.user_id).first()
    rating_service.recalc_republics_for_region(db, user.district if user else None)
    return _to_out(db, report, user)


@router.post("/{report_id}/decision", response_model=AdminReportOut)
def decide_report(
    report_id: int, payload: ReportDecision, admin: AdminUser, db: DbSession, request: Request
):
    """Baholamasdan qaror qabul qilish: qaytarish yoki rad etish."""
    report = _scoped_query(db, admin).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")

    report.status = payload.status
    report.admin_comment = payload.comment
    report.reviewed_by = admin.user_id
    report.reviewed_at = datetime.utcnow()
    db.commit()

    titles = {
        "approved": "Hisobotingiz qabul qilindi",
        "rejected": "Hisobotingiz rad etildi",
        "revision": "Hisobotingiz qayta ishlashga qaytarildi",
    }
    notify(
        db,
        report.user_id,
        titles.get(payload.status, "Hisobot holati o'zgardi"),
        payload.comment or f"{report.month_year}",
        "success" if payload.status == "approved" else "warning",
        "/cabinet/reports",
    )
    log_action(db, admin.user_id, "report_decision", f"#{report_id} → {payload.status}", client_ip(request))

    user = db.query(User).filter(User.user_id == report.user_id).first()
    rating_service.recalc_republics_for_region(db, user.district if user else None)
    return _to_out(db, report, user)


@router.delete("/{report_id}", response_model=Message)
def delete_report(report_id: int, admin: AdminUser, db: DbSession, request: Request):
    report = _scoped_query(db, admin).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    db.query(Rating).filter(Rating.report_id == report_id).delete()
    db.delete(report)
    db.commit()
    log_action(db, admin.user_id, "report_deleted", f"#{report_id}", client_ip(request))
    return Message(detail="Hisobot o'chirildi")


@router.get("/export/excel")
def export_reports(admin: AdminUser, db: DbSession, month: str | None = None):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    query = _scoped_query(db, admin)
    if month:
        query = query.filter(Report.month_year == month)
    rows = query.order_by(Report.month_year.desc()).all()

    users = {row.user_id: row for row in db.query(User).all()}
    ratings = {
        row.report_id: row
        for row in db.query(Rating).filter(Rating.report_id.in_([r.id for r in rows] or [0])).all()
    }

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Hisobotlar"
    sheet.append(
        ["ID", "Xodim", "Hudud", "Oy", "Tadbirlar", "Materiallar", "Xabarlar", "Xavfsizlik", "Holat", "Ball", "Sana"]
    )
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", start_color="004387")

    for report in rows:
        user = users.get(report.user_id)
        rating = ratings.get(report.id)
        sheet.append([
            report.id,
            user.full_name if user else report.user_id,
            region_name(user.district) if user else "",
            report.month_year,
            report.event_count or 0,
            report.material_count or 0,
            report.message_count or 0,
            report.safety_score or 0,
            report.status,
            rating.total if rating else "",
            report.submitted_date.strftime("%Y-%m-%d") if report.submitted_date else "",
        ])

    for index, width in enumerate([8, 32, 22, 10, 12, 13, 11, 12, 14, 8, 12], start=1):
        sheet.column_dimensions[chr(64 + index)].width = width
    sheet.freeze_panes = "A2"

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="hisobotlar_{datetime.now():%Y%m%d}.xlsx"'},
    )


@router.get("/stats/summary", response_model=dict)
def reports_summary(admin: AdminUser, db: DbSession):
    query = _scoped_query(db, admin)
    by_status = dict(
        db.query(Report.status, func.count(Report.id))
        .filter(Report.id.in_([r.id for r in query.all()] or [0]))
        .group_by(Report.status)
        .all()
    )
    return {
        "total": sum(by_status.values()),
        "by_status": by_status,
        "pending": by_status.get(ReportStatus.PENDING, 0) + by_status.get(ReportStatus.REVISION, 0),
    }
