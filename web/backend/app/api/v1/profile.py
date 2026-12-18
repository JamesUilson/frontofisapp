"""Profil va bildirishnomalar."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_

from app.api.deps import CurrentUser, DbSession
from app.models import Notification
from app.schemas.auth import UserOut
from app.schemas.common import Message
from app.schemas.dashboard import NotificationOut, ProfileUpdate

router = APIRouter(tags=["profile"])


#: Foydalanuvchi o'zi o'zgartira olmaydigan maydonlar — faqat administrator
LOCKED_FIELDS = ("position",)


@router.put("/profile", response_model=UserOut)
def update_profile(payload: ProfileUpdate, user: CurrentUser, db: DbSession):
    data = payload.model_dump(exclude_unset=True, exclude_none=True)
    if payload.email is not None and payload.email != "":
        if "@" not in payload.email:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Elektron pochta manzili noto'g'ri")

    # Lavozimni faqat administrator o'zgartiradi (jimgina e'tiborsiz qoldiramiz)
    for field in LOCKED_FIELDS:
        data.pop(field, None)

    for key, value in data.items():
        setattr(user, key, value)
    user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/notifications", response_model=list[NotificationOut])
def notifications(user: CurrentUser, db: DbSession, limit: int = Query(30, ge=1, le=100)):
    rows = (
        db.query(Notification)
        .filter(or_(Notification.user_id == user.user_id, Notification.user_id.is_(None)))
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        NotificationOut(
            id=row.id,
            title=row.title,
            body=row.body,
            type=row.type,
            link=row.link,
            is_read=bool(row.is_read),
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.post("/notifications/{notification_id}/read", response_model=Message)
def mark_read(notification_id: int, user: CurrentUser, db: DbSession):
    row = db.query(Notification).filter(Notification.id == notification_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bildirishnoma topilmadi")
    if row.user_id and row.user_id != user.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    row.is_read = True
    db.commit()
    return Message(detail="O'qilgan deb belgilandi")


@router.post("/notifications/read-all", response_model=Message)
def mark_all_read(user: CurrentUser, db: DbSession):
    db.query(Notification).filter(
        Notification.user_id == user.user_id, Notification.is_read.is_(False)
    ).update({Notification.is_read: True})
    db.commit()
    return Message(detail="Barcha bildirishnomalar o'qilgan deb belgilandi")
