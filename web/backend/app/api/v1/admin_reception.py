"""Virtual qabulxona murojaatlari — hudud bo'yicha ajratilgan holda.

  • Hudud administratori — faqat o'z hududiga kelgan murojaatlar
  • Bosh administrator — barcha hududlar + hududlar kesimida nazorat paneli

Har bir murojaatga javob berish muddati (15 kun) belgilanadi. Muddati o'tgan
murojaatlar alohida belgilanadi va mas'ul adminlarga eslatma yuborish mumkin.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import func

from app.api.deps import AdminUser, DbSession, SuperAdminUser, client_ip
from app.api.scope import is_global, scope_column
from app.models import ContactMessage, Member, Notification, Role, User
from app.schemas.cms import ContactOut
from app.schemas.common import Message, Page as PageSchema
from app.services import mail_service
from app.services.logging_service import log_action
from app.utils.regions import REGIONS, region_name

router = APIRouter(prefix="/admin/reception", tags=["admin:reception"])

STATUSES = ("new", "in_review", "answered", "closed")
OPEN_STATUSES = ("new", "in_review")


def _scoped(db, admin):
    query = db.query(ContactMessage)
    query = scope_column(query, ContactMessage.region_code, admin)
    return query


def _to_out(
    row: ContactMessage,
    members: dict[int, str] | None = None,
    people: dict[str, str] | None = None,
) -> ContactOut:
    data = ContactOut.model_validate(row)
    now = datetime.utcnow()

    if row.due_at:
        data.days_left = (row.due_at - now).days
        data.is_overdue = row.status in OPEN_STATUSES and row.due_at < now
    if members and row.member_id in members:
        data.member_name = members[row.member_id]
    if people:
        # Kimga yuborilgan va kim javob bergan — ismi bilan
        data.assigned_name = people.get(row.assigned_to or "")
        data.answered_name = people.get(row.answered_by or "")
    return data


def _members_map(db, rows: list[ContactMessage]) -> dict[int, str]:
    """Murojaat kimga yuborilgan: koordinator hisobi yoki rahbariyat kartochkasi."""
    ids = [row.member_id for row in rows if row.member_id]
    if not ids:
        return {}
    result = {row.id: row.full_name for row in db.query(Member).filter(Member.id.in_(ids)).all()}
    for row in db.query(User).filter(User.id.in_(ids)).all():
        result.setdefault(row.id, row.full_name or row.user_id)
    return result


def _people_map(db, rows: list[ContactMessage]) -> dict[str, str]:
    """Login → ism-familiya (biriktirilgan va javob bergan xodimlar)."""
    logins = {row.assigned_to for row in rows if row.assigned_to}
    logins |= {row.answered_by for row in rows if row.answered_by}
    if not logins:
        return {}
    return {
        row.user_id: row.full_name or row.user_id
        for row in db.query(User).filter(User.user_id.in_(list(logins))).all()
    }


@router.get("", response_model=PageSchema[ContactOut])
def list_messages(
    admin: AdminUser,
    db: DbSession,
    status_filter: str | None = Query(None, alias="status"),
    region_code: str | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    query = _scoped(db, admin)

    if status_filter == "overdue":
        query = query.filter(
            ContactMessage.status.in_(OPEN_STATUSES),
            ContactMessage.due_at.isnot(None),
            ContactMessage.due_at < datetime.utcnow(),
        )
    elif status_filter and status_filter != "all":
        query = query.filter(ContactMessage.status == status_filter)

    if region_code and is_global(admin):
        query = query.filter(ContactMessage.region_code == region_code)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            (ContactMessage.full_name.ilike(like))
            | (ContactMessage.subject.ilike(like))
            | (ContactMessage.ticket.ilike(like))
        )

    total = query.count()
    rows = (
        query.order_by(ContactMessage.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    members = _members_map(db, rows)
    people = _people_map(db, rows)

    return PageSchema[ContactOut](
        items=[_to_out(row, members, people) for row in rows],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


@router.get("/stats", response_model=dict)
def stats(admin: AdminUser, db: DbSession):
    rows = _scoped(db, admin).all()
    now = datetime.utcnow()

    overdue = [r for r in rows if r.status in OPEN_STATUSES and r.due_at and r.due_at < now]
    answered = [r for r in rows if r.answered_at and r.created_at]
    response_days = [
        (r.answered_at - r.created_at).days for r in answered if r.answered_at >= r.created_at
    ]

    return {
        "total": len(rows),
        **{name: sum(1 for row in rows if row.status == name) for name in STATUSES},
        "overdue": len(overdue),
        "avg_response_days": round(sum(response_days) / len(response_days), 1) if response_days else 0,
    }


@router.get("/overview", response_model=list[dict])
def overview(_: SuperAdminUser, db: DbSession):
    """Hududlar kesimida nazorat — kim javob bermayotganini ko'rsatadi."""
    rows = db.query(ContactMessage).all()
    now = datetime.utcnow()

    admins: dict[str, list[str]] = {}
    for user in db.query(User).filter(User.role == Role.ADMIN, User.is_active.is_(True)).all():
        admins.setdefault(user.district or "-", []).append(user.full_name or user.user_id)

    result = []
    for region in REGIONS + [{"code": None, "uz": "Hudud ko'rsatilmagan"}]:  # type: ignore[list-item]
        code = region["code"]
        subset = [row for row in rows if (row.region_code or None) == code]
        if not subset:
            continue

        overdue = [r for r in subset if r.status in OPEN_STATUSES and r.due_at and r.due_at < now]
        answered = [r for r in subset if r.answered_at and r.created_at and r.answered_at >= r.created_at]
        response_days = [(r.answered_at - r.created_at).days for r in answered]

        result.append({
            "code": code,
            "name": region["uz"],
            "total": len(subset),
            "new": sum(1 for r in subset if r.status == "new"),
            "in_review": sum(1 for r in subset if r.status == "in_review"),
            "answered": len(answered),
            "overdue": len(overdue),
            "avg_response_days": round(sum(response_days) / len(response_days), 1) if response_days else 0,
            "responsible": ", ".join(admins.get(code or "-", [])) or "—",
        })

    result.sort(key=lambda item: (-item["overdue"], -item["new"]))
    return result


@router.post("/{message_id}/answer", response_model=ContactOut)
def answer(message_id: int, payload: dict, admin: AdminUser, db: DbSession, request: Request):
    message = _scoped(db, admin).filter(ContactMessage.id == message_id).first()
    if not message:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Murojaat topilmadi")

    new_status = str(payload.get("status", "answered"))
    if new_status not in STATUSES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noto'g'ri holat")

    answer_text = str(payload.get("answer", "")).strip()
    if new_status == "answered" and not answer_text:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Javob matni bo'sh bo'lmasligi kerak")

    message.answer = answer_text or message.answer
    message.status = new_status
    message.answered_by = admin.user_id
    message.answered_at = datetime.utcnow()
    db.commit()
    db.refresh(message)

    if new_status == "answered":
        mail_service.reception_answered(
            message.email, message.full_name, message.ticket, message.answer or ""
        )

    log_action(db, admin.user_id, "reception_answered", message.ticket, client_ip(request))
    return _to_out(message, _members_map(db, [message]), _people_map(db, [message]))


@router.post("/{message_id}/assign", response_model=ContactOut)
def assign(message_id: int, payload: dict, admin: SuperAdminUser, db: DbSession, request: Request):
    """Murojaatni hududga yoki aniq xodimga biriktirish (bosh administrator)."""
    message = db.query(ContactMessage).filter(ContactMessage.id == message_id).first()
    if not message:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Murojaat topilmadi")

    region_code = payload.get("region_code")
    assigned_to = payload.get("assigned_to")

    if region_code:
        message.region_code = str(region_code)
    if assigned_to:
        message.assigned_to = str(assigned_to)

    if message.status == "new":
        message.status = "in_review"
    db.commit()
    db.refresh(message)

    targets = db.query(User).filter(
        User.role == Role.ADMIN, User.is_active.is_(True), User.district == message.region_code
    ).all()
    for target in targets:
        db.add(
            Notification(
                user_id=target.user_id,
                title="Sizga murojaat biriktirildi",
                body=f"{message.ticket} · {message.subject[:80]}",
                type="warning",
                link="/admin/reception",
            )
        )
    db.commit()

    log_action(db, admin.user_id, "reception_assigned", f"{message.ticket} → {message.region_code}", client_ip(request))
    return _to_out(message, _members_map(db, [message]), _people_map(db, [message]))


@router.post("/remind", response_model=Message)
def remind(admin: AdminUser, db: DbSession, request: Request):
    """Javobsiz qolgan murojaatlar bo'yicha mas'ullarga ogohlantirish yuborish."""
    now = datetime.utcnow()
    query = db.query(ContactMessage).filter(ContactMessage.status.in_(OPEN_STATUSES))
    query = scope_column(query, ContactMessage.region_code, admin)

    pending = [row for row in query.all() if row.due_at]
    overdue = [row for row in pending if row.due_at < now]
    soon = [row for row in pending if now <= row.due_at and (row.due_at - now).days <= 3]

    by_region: dict[str | None, dict[str, int]] = {}
    for row in overdue:
        by_region.setdefault(row.region_code, {"overdue": 0, "soon": 0})["overdue"] += 1
    for row in soon:
        by_region.setdefault(row.region_code, {"overdue": 0, "soon": 0})["soon"] += 1

    sent = 0
    for code, counts in by_region.items():
        targets = (
            db.query(User)
            .filter(User.role == Role.ADMIN, User.is_active.is_(True), User.district == code)
            .all()
            if code
            else db.query(User).filter(User.role == Role.SUPERADMIN).all()
        )
        for target in targets:
            db.add(
                Notification(
                    user_id=target.user_id,
                    title="Javobsiz murojaatlar",
                    body=(
                        f"{region_name(code) or 'Hudud ko‘rsatilmagan'}: "
                        f"{counts['overdue']} ta muddati o'tgan, {counts['soon']} ta muddati yaqin"
                    ),
                    type="danger" if counts["overdue"] else "warning",
                    link="/admin/reception?status=overdue",
                )
            )
            sent += 1

    for row in overdue + soon:
        row.reminded_at = now
    db.commit()

    log_action(db, admin.user_id, "reception_reminders", f"{sent} ta ogohlantirish", client_ip(request))
    return Message(
        detail=f"{len(overdue)} ta kechikkan va {len(soon)} ta muddati yaqin murojaat bo'yicha "
        f"{sent} ta ogohlantirish yuborildi"
    )


@router.delete("/{message_id}", response_model=Message)
def delete_message(message_id: int, admin: AdminUser, db: DbSession):
    message = _scoped(db, admin).filter(ContactMessage.id == message_id).first()
    if not message:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Murojaat topilmadi")
    db.delete(message)
    db.commit()
    return Message(detail="Murojaat o'chirildi")


@router.get("/count", response_model=dict)
def open_count(admin: AdminUser, db: DbSession):
    """Sarlavhadagi nishon uchun ochiq murojaatlar soni."""
    now = datetime.utcnow()
    base = _scoped(db, admin).filter(ContactMessage.status.in_(OPEN_STATUSES))
    return {
        "open": base.count(),
        "overdue": base.filter(ContactMessage.due_at.isnot(None), ContactMessage.due_at < now).count(),
        "unassigned": db.query(func.count(ContactMessage.id))
        .filter(ContactMessage.region_code.is_(None), ContactMessage.status.in_(OPEN_STATUSES))
        .scalar()
        or 0,
    }
