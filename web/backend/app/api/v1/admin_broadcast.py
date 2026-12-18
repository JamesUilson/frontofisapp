"""Xodimlarga ommaviy bildirishnoma va muddat eslatmalari."""
from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, Field

from app.api.deps import AdminUser, DbSession, client_ip
from app.api.scope import is_global, scope_column
from app.models import Notification, TaskSubmission, User, UserTask
from app.schemas.common import Message
from app.services.logging_service import log_action

router = APIRouter(prefix="/admin/broadcast", tags=["admin:broadcast"])


class BroadcastPayload(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    body: str | None = Field(None, max_length=2000)
    type: str = Field("info", pattern="^(info|success|warning|danger)$")
    audience: str = Field("district", description="all | district | inactive | low_rating")
    link: str | None = None


def _targets(db, admin: User, audience: str) -> list[User]:
    query = db.query(User).filter(User.role == "user", User.is_active.is_(True))
    if not is_global(admin):
        query = scope_column(query, User.district, admin)
    elif audience == "district" and admin.district:
        query = query.filter(User.district == admin.district)

    users = query.all()
    now = datetime.utcnow()

    if audience == "inactive":
        return [u for u in users if not u.last_login or (now - u.last_login).days > 30]
    if audience == "low_rating":
        return [u for u in users if (u.rating or 0) < 5]
    return users


@router.post("", response_model=Message, status_code=status.HTTP_201_CREATED)
def broadcast(payload: BroadcastPayload, admin: AdminUser, db: DbSession, request: Request):
    """Tanlangan guruhga bildirishnoma yuborish."""
    targets = _targets(db, admin, payload.audience)
    for user in targets:
        db.add(
            Notification(
                user_id=user.user_id,
                title=payload.title,
                body=payload.body,
                type=payload.type,
                link=payload.link,
            )
        )
    db.commit()

    log_action(
        db, admin.user_id, "broadcast_sent", f"{payload.audience}: {len(targets)} ta", client_ip(request)
    )
    return Message(detail=f"{len(targets)} ta koordinatorga yuborildi")


@router.post("/deadline-reminders", response_model=Message)
def deadline_reminders(admin: AdminUser, db: DbSession, request: Request, days: int = 3):
    """Muddati yaqinlashgan yoki o'tgan topshiriqlar bo'yicha eslatma yuborish."""
    staff_query = db.query(User).filter(User.role == "user", User.is_active.is_(True))
    staff_query = scope_column(staff_query, User.district, admin)
    staff = staff_query.all()

    tasks = db.query(UserTask).filter(UserTask.deadline.isnot(None)).all()
    submitted = {
        (row.task_id, row.user_id)
        for row in db.query(TaskSubmission).filter(TaskSubmission.status.in_(["submitted", "approved"])).all()
    }

    today = date.today()
    sent = 0
    for task in tasks:
        try:
            deadline = datetime.strptime(str(task.deadline)[:10], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            continue
        left = (deadline - today).days
        if left > days:
            continue

        for user in staff:
            targeted = task.assigned_to in (user.user_id, "all") or (
                user.district and task.assigned_to == f"district:{user.district}"
            )
            if not targeted or (task.task_id, user.user_id) in submitted:
                continue

            db.add(
                Notification(
                    user_id=user.user_id,
                    title="Topshiriq muddati" + (" o'tdi" if left < 0 else " yaqinlashmoqda"),
                    body=f"«{task.title}» — "
                    + (f"{abs(left)} kun kechikdi" if left < 0 else f"{left} kun qoldi"),
                    type="danger" if left < 0 else "warning",
                    link="/cabinet/tasks",
                )
            )
            sent += 1

    db.commit()
    log_action(db, admin.user_id, "deadline_reminders", f"{sent} ta eslatma", client_ip(request))
    return Message(detail=f"{sent} ta eslatma yuborildi")
