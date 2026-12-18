"""Koordinatorning o'z a'zolari: hisob ochish, davomat va ko'rsatkichlar.

Hududiy koordinator o'z a'zolarini shu bo'limda boshqaradi. Respublika
koordinatori va adminlar esa o'z doirasidagi barcha a'zolarni ko'radi.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_

from app.api.deps import CurrentUser, DbSession, client_ip
from app.api.scope import in_scope, is_global, scoped_codes
from app.core.security import generate_password, hash_password
from app.models import AttendanceRecord, Role, User
from app.schemas.admin import PasswordResetOut
from app.schemas.common import Message
from app.services.logging_service import log_action
from app.utils.regions import region_name

router = APIRouter(prefix="/my/members", tags=["my-team"])


class MemberCreate(BaseModel):
    full_name: str = Field(min_length=3, max_length=255)
    user_id: str | None = Field(None, min_length=3, max_length=64)
    phone: str | None = None
    age: int | None = Field(None, ge=14, le=100)
    email: str | None = None
    position: str | None = None
    organization: str | None = None


class MemberUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=3, max_length=255)
    phone: str | None = None
    age: int | None = Field(None, ge=14, le=100)
    email: str | None = None
    position: str | None = None
    organization: str | None = None
    is_active: bool | None = None


class TeamMemberOut(BaseModel):
    user_id: str
    full_name: str | None = None
    phone: str | None = None
    email: str | None = None
    age: int | None = None
    position: str | None = None
    district: str | None = None
    district_name: str | None = None
    mentor_id: str | None = None
    mentor_name: str | None = None
    rating: float = 0
    is_active: bool = True
    last_login: datetime | None = None
    events_attended: int = 0
    joined_date: str | None = None


def _ensure_can_manage_team(user: User) -> None:
    if user.role not in Role.TEAM_MANAGERS:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A'zolarni boshqarish huquqi yo'q")


def _team_query(db, user: User):
    """Foydalanuvchiga ko'rinadigan a'zolar."""
    query = db.query(User).filter(User.role == Role.MEMBER)
    if is_global(user):
        return query
    if user.role in (Role.ADMIN, Role.REPUBLIC):
        codes = scoped_codes(user) or [""]
        return query.filter(User.district.in_(codes))
    # hududiy koordinator — o'ziga biriktirilganlar
    return query.filter(
        or_(User.mentor_id == user.user_id, (User.mentor_id.is_(None)) & (User.district == user.district))
    )


def _can_touch(user: User, target: User) -> bool:
    if target.role != Role.MEMBER:
        return False
    if is_global(user):
        return True
    if user.role in (Role.ADMIN, Role.REPUBLIC):
        return in_scope(user, target.district)
    return target.mentor_id == user.user_id or (
        target.mentor_id is None and target.district == user.district
    )


def _out(db, row: User, mentors: dict[str, str] | None = None, attended: dict[str, int] | None = None):
    return TeamMemberOut(
        user_id=row.user_id,
        full_name=row.full_name,
        phone=row.phone,
        email=row.email,
        age=row.age,
        position=row.position,
        district=row.district,
        district_name=region_name(row.district) or row.district,
        mentor_id=row.mentor_id,
        mentor_name=(mentors or {}).get(row.mentor_id or ""),
        rating=round(float(row.rating or 0), 2),
        is_active=bool(row.is_active),
        last_login=row.last_login,
        events_attended=int((attended or {}).get(row.user_id, 0)),
        joined_date=row.joined_date,
    )


@router.get("", response_model=list[TeamMemberOut])
def list_members(
    user: CurrentUser,
    db: DbSession,
    q: str | None = None,
    is_active: bool | None = None,
    limit: int = Query(200, ge=1, le=500),
):
    _ensure_can_manage_team(user)
    query = _team_query(db, user)

    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(User.full_name.ilike(like), User.user_id.ilike(like), User.phone.ilike(like)))
    if is_active is not None:
        query = query.filter(User.is_active.is_(is_active))

    rows = query.order_by(User.full_name).limit(limit).all()
    ids = [row.user_id for row in rows] or [""]

    attended = dict(
        db.query(AttendanceRecord.user_id, func.count(AttendanceRecord.id))
        .filter(AttendanceRecord.user_id.in_(ids), AttendanceRecord.status.in_(["present", "late"]))
        .group_by(AttendanceRecord.user_id)
        .all()
    )
    mentor_ids = [row.mentor_id for row in rows if row.mentor_id] or [""]
    mentors = {
        row.user_id: row.full_name or row.user_id
        for row in db.query(User).filter(User.user_id.in_(mentor_ids)).all()
    }
    return [_out(db, row, mentors, {k: int(v) for k, v in attended.items()}) for row in rows]


@router.post("", response_model=PasswordResetOut, status_code=status.HTTP_201_CREATED)
def create_member(payload: MemberCreate, user: CurrentUser, db: DbSession, request: Request):
    """A'zoga hisob ochish — login va parol koordinator tomonidan beriladi."""
    _ensure_can_manage_team(user)
    if not user.district or user.district == "00":
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "A'zo qo'shish uchun hudud kerak — hududiy koordinator hisobidan qo'shing",
        )

    user_id = (payload.user_id or "").strip()
    if not user_id:
        # avtomatik login: a03-001, a03-002 …
        base = f"a{user.district}-"
        count = db.query(func.count(User.id)).filter(User.user_id.like(f"{base}%")).scalar() or 0
        while True:
            count += 1
            user_id = f"{base}{count:03d}"
            if not db.query(User).filter(User.user_id == user_id).first():
                break
    elif db.query(User).filter(User.user_id == user_id).first():
        raise HTTPException(status.HTTP_409_CONFLICT, f"«{user_id}» ID allaqachon band")

    password = generate_password()
    member = User(
        user_id=user_id,
        full_name=payload.full_name.strip(),
        role=Role.MEMBER,
        district=user.district,
        region_code=user.district,
        mentor_id=user.user_id,
        password=hash_password(password),
        phone=payload.phone,
        email=payload.email,
        age=payload.age,
        position=payload.position,
        organization=payload.organization,
        is_active=True,
        must_change_password=True,
        rating=0,
        joined_date=datetime.utcnow().strftime("%Y-%m-%d"),
    )
    db.add(member)
    db.commit()

    log_action(db, user.user_id, "member_created", user_id, client_ip(request))
    return PasswordResetOut(
        user_id=user_id,
        password=password,
        detail="A'zo qo'shildi. Login va parolni unga bering — birinchi kirishda parolni almashtiradi.",
    )


@router.put("/{user_id}", response_model=TeamMemberOut)
def update_member(user_id: str, payload: MemberUpdate, user: CurrentUser, db: DbSession, request: Request):
    _ensure_can_manage_team(user)
    target = db.query(User).filter(User.user_id == user_id).first()
    if not target or not _can_touch(user, target):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "A'zo topilmadi")

    for key, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(target, key, value)
    target.updated_at = datetime.utcnow()
    db.commit()

    log_action(db, user.user_id, "member_updated", user_id, client_ip(request))
    return _out(db, target)


@router.post("/{user_id}/reset-password", response_model=PasswordResetOut)
def reset_member_password(user_id: str, user: CurrentUser, db: DbSession, request: Request):
    _ensure_can_manage_team(user)
    target = db.query(User).filter(User.user_id == user_id).first()
    if not target or not _can_touch(user, target):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "A'zo topilmadi")

    password = generate_password()
    target.password = hash_password(password)
    target.must_change_password = True
    target.failed_attempts = 0
    target.locked_until = None
    db.commit()
    # Parol tiklangach eski seanslar yopiladi
    from app.services import session_service

    session_service.revoke_all(db, target.user_id, "password")

    log_action(db, user.user_id, "member_password_reset", user_id, client_ip(request))
    return PasswordResetOut(user_id=user_id, password=password, detail="Yangi parol yaratildi")


@router.delete("/{user_id}", response_model=Message)
def deactivate_member(user_id: str, user: CurrentUser, db: DbSession, request: Request):
    """A'zo hisobini bloklaydi (ma'lumotlari saqlanadi)."""
    _ensure_can_manage_team(user)
    target = db.query(User).filter(User.user_id == user_id).first()
    if not target or not _can_touch(user, target):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "A'zo topilmadi")

    target.is_active = False
    db.commit()
    log_action(db, user.user_id, "member_blocked", user_id, client_ip(request))
    return Message(detail="A'zo hisobi bloklandi")
