"""Ommaviy amallar — bir vaqtda ko'p yozuv ustida ish.

Har bir amal rol va hudud cheklovlarini hisobga oladi: hudud administratori
faqat o'z hududidagi yozuvlarga ta'sir qila oladi, sayt kontenti esa faqat
bosh administrator ixtiyorida.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import AdminUser, DbSession, SuperAdminUser, client_ip
from app.api.scope import in_scope, is_global, scope_column, scope_users, scoped_codes
from app.models import (
    Announcement,
    ContactMessage,
    News,
    Rating,
    Report,
    Role,
    TaskSubmission,
    User,
    UserTask,
)
from app.services import rotation_service
from app.services.logging_service import log_action

router = APIRouter(prefix="/admin/bulk", tags=["admin:bulk"])

MAX_ITEMS = 500


class BulkIds(BaseModel):
    ids: list[str | int] = Field(min_length=1, max_length=MAX_ITEMS)
    action: str = "delete"
    #: Ixtiyoriy izoh (masalan, a'zoga tushirish sababi)
    reason: str | None = Field(default=None, max_length=1000)


class BulkResult(BaseModel):
    affected: int = 0
    skipped: int = 0
    detail: str


@router.post("/users", response_model=BulkResult)
def bulk_users(payload: BulkIds, admin: AdminUser, db: DbSession, request: Request):
    """action: delete | block | unblock | reset-rating | demote"""
    if payload.action not in ("delete", "block", "unblock", "reset-rating", "demote"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noma'lum amal")
    if payload.action == "demote":
        return _bulk_demote(payload, admin, db, request)

    ids = [str(item) for item in payload.ids]
    users = db.query(User).filter(User.user_id.in_(ids)).all()

    from app.api.scope import ensure_can_manage
    from app.services import user_purge

    affected = skipped = 0
    for user in users:
        # o'zini, boshqa hududni va bosh administratorni himoya qilamiz
        if user.user_id == admin.user_id or user.role == Role.SUPERADMIN:
            skipped += 1
            continue
        if not in_scope(admin, user.district):
            skipped += 1
            continue
        try:
            # Yakka tahrirlashdagi qoidalar bilan bir xil (HR, respublika xodimi va h.k.)
            ensure_can_manage(admin, user)
        except HTTPException:
            skipped += 1
            continue

        if payload.action == "delete":
            has_reports = db.query(func.count(Report.id)).filter(Report.user_id == user.user_id).scalar() or 0
            if has_reports:
                # Hisobotlari saqlanadi, hisob arxivga o'tadi (ro'yxatda ko'rinmaydi)
                user_purge.archive(db, user)
            else:
                user_purge.purge(db, user.user_id)
                db.delete(user)
        elif payload.action == "block":
            user.is_active = False
        elif payload.action == "unblock":
            user.is_active = True
        elif payload.action == "reset-rating":
            user.rating = 0
        affected += 1

    db.commit()
    skipped += len(ids) - len(users)
    log_action(db, admin.user_id, f"bulk_users_{payload.action}", f"{affected} ta", client_ip(request))
    return BulkResult(affected=affected, skipped=skipped, detail=f"{affected} ta yozuv o'zgartirildi")


def _bulk_demote(payload: BulkIds, admin, db, request: Request) -> BulkResult:
    """Tanlangan koordinatorlarni a'zoga tushirish — faqat bosh administrator."""
    if not is_global(admin):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "A'zoga tushirishni faqat bosh administrator bajaradi"
        )
    ids = [str(item) for item in payload.ids]
    users = db.query(User).filter(User.user_id.in_(ids)).all()

    affected = skipped = 0
    for user in users:
        try:
            rotation_service.demote_to_member(db, user, admin, payload.reason, commit=False)
            affected += 1
        except ValueError:
            skipped += 1
    db.commit()
    skipped += len(ids) - len(users)
    log_action(db, admin.user_id, "bulk_users_demote", f"{affected} ta", client_ip(request))
    detail = f"{affected} ta foydalanuvchi a'zoga tushirildi"
    if skipped:
        detail += f", {skipped} tasi o'tkazib yuborildi"
    return BulkResult(affected=affected, skipped=skipped, detail=detail)


@router.post("/reports", response_model=BulkResult)
def bulk_reports(payload: BulkIds, admin: AdminUser, db: DbSession, request: Request):
    """action: delete | approve | reject"""
    ids = [int(item) for item in payload.ids]
    reports = db.query(Report).filter(Report.id.in_(ids)).all()

    allowed_ids = None
    if not is_global(admin):
        allowed_ids = {row[0] for row in scope_users(db.query(User.user_id), admin).all()}

    affected = skipped = 0
    for report in reports:
        if allowed_ids is not None and report.user_id not in allowed_ids:
            skipped += 1
            continue

        if payload.action == "delete":
            db.query(Rating).filter(Rating.report_id == report.id).delete()
            db.delete(report)
        elif payload.action in ("approved", "approve"):
            report.status = "approved"
            report.reviewed_by = admin.user_id
        elif payload.action in ("rejected", "reject"):
            report.status = "rejected"
            report.reviewed_by = admin.user_id
        else:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noma'lum amal")
        affected += 1

    db.commit()
    log_action(db, admin.user_id, f"bulk_reports_{payload.action}", f"{affected} ta", client_ip(request))
    return BulkResult(affected=affected, skipped=skipped, detail=f"{affected} ta hisobot o'zgartirildi")


@router.post("/tasks", response_model=BulkResult)
def bulk_tasks(payload: BulkIds, admin: AdminUser, db: DbSession, request: Request):
    """action: delete"""
    ids = [str(item) for item in payload.ids]
    tasks = db.query(UserTask).filter(UserTask.task_id.in_(ids)).all()

    affected = skipped = 0
    for task in tasks:
        if not is_global(admin) and task.assigned_by != admin.user_id:
            allowed = task.assigned_to in [
                f"district:{code}" for code in (scoped_codes(admin) or [])
            ]
            if not allowed:
                skipped += 1
                continue

        approved = (
            db.query(func.count(TaskSubmission.id))
            .filter(TaskSubmission.task_id == task.task_id, TaskSubmission.status == "approved")
            .scalar()
            or 0
        )
        if approved:
            skipped += 1
            continue

        db.query(TaskSubmission).filter(TaskSubmission.task_id == task.task_id).delete()
        db.delete(task)
        affected += 1

    db.commit()
    log_action(db, admin.user_id, "bulk_tasks_delete", f"{affected} ta", client_ip(request))
    return BulkResult(
        affected=affected,
        skipped=skipped,
        detail=f"{affected} ta topshiriq o'chirildi"
        + (f", {skipped} tasi o'tkazib yuborildi (baholangan javoblari bor)" if skipped else ""),
    )


@router.post("/reception", response_model=BulkResult)
def bulk_reception(payload: BulkIds, admin: AdminUser, db: DbSession, request: Request):
    """action: delete | close"""
    ids = [int(item) for item in payload.ids]
    query = db.query(ContactMessage).filter(ContactMessage.id.in_(ids))
    query = scope_column(query, ContactMessage.region_code, admin)
    rows = query.all()

    for row in rows:
        if payload.action == "close":
            row.status = "closed"
        else:
            db.delete(row)

    db.commit()
    log_action(db, admin.user_id, f"bulk_reception_{payload.action}", f"{len(rows)} ta", client_ip(request))
    return BulkResult(
        affected=len(rows), skipped=len(ids) - len(rows), detail=f"{len(rows)} ta murojaat o'zgartirildi"
    )


@router.post("/news", response_model=BulkResult)
def bulk_news(payload: BulkIds, admin: SuperAdminUser, db: DbSession, request: Request):
    """action: delete | publish | unpublish | feature | unfeature"""
    ids = [int(item) for item in payload.ids]
    rows = db.query(News).filter(News.id.in_(ids)).all()

    for row in rows:
        if payload.action == "delete":
            db.delete(row)
        elif payload.action == "publish":
            row.is_published = True
        elif payload.action == "unpublish":
            row.is_published = False
        elif payload.action == "feature":
            row.is_featured = True
        elif payload.action == "unfeature":
            row.is_featured = False
        else:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noma'lum amal")

    db.commit()
    log_action(db, admin.user_id, f"bulk_news_{payload.action}", f"{len(rows)} ta", client_ip(request))
    return BulkResult(affected=len(rows), skipped=len(ids) - len(rows), detail=f"{len(rows)} ta yangilik o'zgartirildi")


@router.post("/announcements", response_model=BulkResult)
def bulk_announcements(payload: BulkIds, admin: SuperAdminUser, db: DbSession, request: Request):
    """action: delete | activate | deactivate"""
    ids = [int(item) for item in payload.ids]
    rows = db.query(Announcement).filter(Announcement.id.in_(ids)).all()

    for row in rows:
        if payload.action == "delete":
            db.delete(row)
        elif payload.action == "activate":
            row.is_active = True
        elif payload.action == "deactivate":
            row.is_active = False
        else:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noma'lum amal")

    db.commit()
    log_action(db, admin.user_id, f"bulk_announcements_{payload.action}", f"{len(rows)} ta", client_ip(request))
    return BulkResult(affected=len(rows), skipped=len(ids) - len(rows), detail=f"{len(rows)} ta e'lon o'zgartirildi")
