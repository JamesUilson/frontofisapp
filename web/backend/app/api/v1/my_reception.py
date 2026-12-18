"""Kabinetdagi murojaatlar — koordinator o'ziga kelgan murojaatga javob beradi.

Saytdagi «Virtual qabulxona» orqali fuqaro aniq koordinatorni tanlab murojaat
yuborishi mumkin. Shunday murojaat o'sha koordinatorning kabinetiga tushadi:
u matnni ko'radi, javob yozadi va javob murojaat egasining sahifasida (ticket
bo'yicha) ko'rinadi.

Bosh koordinator va hudud administratori esa admin paneldan hammasini —
kimga yuborilgani va qanday javob berilganini — ko'radi.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import or_

from app.api.deps import CurrentUser, DbSession, client_ip
from app.models import ContactMessage, Notification, Role, User
from app.schemas.common import Page as PageSchema
from app.services import mail_service
from app.services.logging_service import log_action

router = APIRouter(prefix="/me/reception", tags=["cabinet:reception"])

OPEN_STATUSES = ("new", "in_review")
STATUSES = ("new", "in_review", "answered", "closed")


class MyMessageOut(BaseModel):
    id: int
    ticket: str
    full_name: str
    phone: str | None = None
    email: str | None = None
    subject: str
    message: str
    status: str
    answer: str | None = None
    answered_at: datetime | None = None
    answered_by: str | None = None
    created_at: datetime
    due_at: datetime | None = None
    days_left: int | None = None
    is_overdue: bool = False


class AnswerIn(BaseModel):
    answer: str = Field(min_length=3, max_length=4000)
    status: str = "answered"


def _mine(db, user: User):
    """Foydalanuvchiga tegishli murojaatlar.

    Koordinatorga: aynan unga biriktirilganlar. Hudud administratori va
    respublika koordinatori: o'z hududidagilar ham.
    """
    query = db.query(ContactMessage)
    if user.role in (Role.ADMIN, Role.REPUBLIC, Role.SUPERADMIN):
        codes = (
            user.supervised_codes
            if user.role == Role.REPUBLIC
            else ([user.district] if user.district else [])
        )
        if user.role == Role.SUPERADMIN:
            return query
        return query.filter(
            or_(
                ContactMessage.assigned_to == user.user_id,
                ContactMessage.region_code.in_(codes or [""]),
            )
        )
    return query.filter(ContactMessage.assigned_to == user.user_id)


def _out(row: ContactMessage) -> MyMessageOut:
    data = MyMessageOut.model_validate(row, from_attributes=True)
    if row.due_at:
        data.days_left = (row.due_at - datetime.utcnow()).days
        data.is_overdue = row.status in OPEN_STATUSES and row.due_at < datetime.utcnow()
    return data


@router.get("", response_model=PageSchema[MyMessageOut])
def my_messages(
    user: CurrentUser,
    db: DbSession,
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    """Menga kelgan murojaatlar."""
    query = _mine(db, user)
    if status_filter == "open":
        query = query.filter(ContactMessage.status.in_(OPEN_STATUSES))
    elif status_filter in STATUSES:
        query = query.filter(ContactMessage.status == status_filter)

    total = query.count()
    rows = (
        query.order_by(ContactMessage.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return PageSchema[MyMessageOut](
        items=[_out(row) for row in rows],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


@router.get("/count", response_model=dict)
def open_count(user: CurrentUser, db: DbSession):
    """Javob kutayotgan murojaatlar soni (kabinet belgisidagi raqam)."""
    return {
        "count": _mine(db, user).filter(ContactMessage.status.in_(OPEN_STATUSES)).count()
    }


@router.post("/{message_id}/answer", response_model=MyMessageOut)
def answer(
    message_id: int,
    payload: AnswerIn,
    user: CurrentUser,
    db: DbSession,
    request: Request,
):
    """Murojaatga javob yozish."""
    if payload.status not in STATUSES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noto'g'ri holat")

    message = _mine(db, user).filter(ContactMessage.id == message_id).first()
    if not message:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Murojaat topilmadi")

    message.answer = payload.answer.strip()
    message.status = payload.status
    message.answered_by = user.user_id
    message.answered_at = datetime.utcnow()
    db.commit()
    db.refresh(message)

    # Fuqaroga javob xati (pochtasi ko'rsatilgan bo'lsa)
    mail_service.reception_answered(
        message.email, message.full_name, message.ticket, message.answer
    )

    # Hudud administratori javobdan xabardor bo'ladi
    supervisors = (
        db.query(User)
        .filter(
            User.role.in_((Role.ADMIN, Role.SUPERADMIN)),
            User.is_active.is_(True),
            or_(User.district == message.region_code, User.role == Role.SUPERADMIN),
        )
        .all()
    )
    for supervisor in supervisors:
        if supervisor.user_id == user.user_id:
            continue
        db.add(
            Notification(
                user_id=supervisor.user_id,
                title="Murojaatga javob berildi",
                body=f"{message.ticket} · {user.full_name or user.user_id}",
                type="success",
                link="/admin/reception",
            )
        )
    db.commit()

    log_action(db, user.user_id, "reception_answered", message.ticket, client_ip(request))
    return _out(message)
