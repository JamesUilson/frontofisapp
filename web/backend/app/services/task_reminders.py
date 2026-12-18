"""Topshiriq muddati haqida ogohlantirish.

Muddatga **3 kun** va **1 kun** qolganda ijrochiga bildirishnoma yuboriladi.
Har bir bosqich bir martadan yuboriladi: yuborilgani `notifications`
jadvalidagi havola (`/cabinet/tasks?task=<id>&d=<kun>`) orqali aniqlanadi,
shuning uchun alohida jadval kerak emas.

Tekshiruv foydalanuvchi o'z topshiriqlari ro'yxatini yoki bosh sahifani
ochganda ishga tushadi — ya'ni alohida fon xizmati talab qilinmaydi.
"""
from __future__ import annotations

import logging
from datetime import date, datetime

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Notification, TaskStatus, TaskSubmission, User, UserTask

log = logging.getLogger("task_reminders")

#: Necha kun qolganda ogohlantiriladi
STAGES = (3, 1)

#: Javobi shu holatda bo'lsa — topshiriq hali ochiq hisoblanadi
OPEN_SUBMISSION = ("in_progress", "rejected")


def _deadline(value) -> date | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _visible(user: User):
    from app.services import sector_service

    conditions = [UserTask.assigned_to == user.user_id, UserTask.assigned_to == "all"]
    if user.district:
        conditions.append(UserTask.assigned_to == f"district:{user.district}")
    conditions += [UserTask.assigned_to == key for key in sector_service.audience_keys(user)]
    return or_(*conditions)


def check_for_user(db: Session, user: User) -> int:
    """Foydalanuvchining yaqinlashgan muddatlari bo'yicha eslatma yaratadi.

    Qaytaradi: yangi yuborilgan eslatmalar soni.
    """
    today = date.today()
    sent = 0

    try:
        tasks = (
            db.query(UserTask)
            .filter(_visible(user), UserTask.deadline.isnot(None))
            .all()
        )
        if not tasks:
            return 0

        done = {
            row.task_id
            for row in db.query(TaskSubmission)
            .filter(
                TaskSubmission.user_id == user.user_id,
                TaskSubmission.status.in_(("submitted", "approved")),
            )
            .all()
        }

        for task in tasks:
            if task.task_id in done or task.status == TaskStatus.CANCELLED:
                continue
            deadline = _deadline(task.deadline)
            if not deadline:
                continue

            days_left = (deadline - today).days
            if days_left not in STAGES:
                continue

            link = f"/cabinet/tasks?task={task.task_id}&d={days_left}"
            already = (
                db.query(Notification)
                .filter(Notification.user_id == user.user_id, Notification.link == link)
                .first()
            )
            if already:
                continue

            word = "1 kun" if days_left == 1 else f"{days_left} kun"
            db.add(
                Notification(
                    user_id=user.user_id,
                    title=f"Topshiriq muddatiga {word} qoldi",
                    body=f"«{task.title}» — {deadline.strftime('%d.%m.%Y')} gacha topshirilishi kerak",
                    type="warning" if days_left > 1 else "error",
                    link=link,
                )
            )
            sent += 1

        if sent:
            db.commit()
    except Exception as error:  # eslatma tizimi asosiy ishni to'xtatmasligi kerak
        db.rollback()
        log.warning("Eslatma yuborilmadi: %s", error)
        return 0

    return sent
