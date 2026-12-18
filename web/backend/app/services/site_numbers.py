"""Bosh sahifadagi aniq ko'rsatkichlar.

  • Koordinatorlar — saytdagi barcha faol koordinatorlik lavozimlari
    (hududiy, hudud administratori, respublika tarkibi, sektor xodimlari)
    hamda Telegram botdagi tasdiqlangan koordinatorlar ro'yxati. Bir kishi
    ikkala joyda bo'lsa (Telegram ID yoki telefon bir xil) — bir marta.
  • Qabul qilingan hisobotlar — tasdiqlangan (va eski tizimda baholangan)
    barcha hisobotlar.
  • Bajarilgan topshiriqlar — har bir ijrochining qabul qilingan javobi
    alohida sanaladi: bitta topshiriqni 14 hududdan 14 kishi bajarsa — 14.
"""
from __future__ import annotations

import logging

from sqlalchemy import or_, text
from sqlalchemy.orm import Session

from app.models import Report, ReportStatus, Role, TaskSubmission, User, UserTask
from app.services import bot_data

log = logging.getLogger("site_numbers")

#: Koordinatorlik lavozimlari (a'zo, nazorat organi va bosh administrator kirmaydi)
COORDINATOR_ROLES = (
    Role.USER,
    Role.ADMIN,
    Role.REPUBLIC,
    Role.CONTENT,
    *Role.SECTOR_ROLES,
)


def _phone_key(value: str | None) -> str | None:
    digits = "".join(char for char in str(value or "") if char.isdigit())
    return digits[-9:] if len(digits) >= 9 else None


def coordinators(db: Session) -> int:
    rows = (
        db.query(User.telegram_id, User.phone)
        .filter(
            User.role.in_(COORDINATOR_ROLES),
            User.is_active.is_(True),
            or_(User.is_frozen.is_(False), User.is_frozen.is_(None)),
            or_(User.approval_status == "approved", User.approval_status.is_(None)),
        )
        .all()
    )
    telegram_ids = {int(tg) for tg, _ in rows if tg}
    phones = {key for _, phone in rows if (key := _phone_key(phone))}
    total = len(rows)

    # Botda tasdiqlangan, lekin saytda hisobi ochilmagan koordinatorlar
    try:
        if bot_data.available(db):
            for tg_id, phone in db.execute(
                text("SELECT tg_id, COALESCE(phone_key, phone) FROM bot.approved_members")
            ).all():
                if tg_id and int(tg_id) in telegram_ids:
                    continue
                key = _phone_key(phone)
                if key and key in phones:
                    continue
                total += 1
                if tg_id:
                    telegram_ids.add(int(tg_id))
                if key:
                    phones.add(key)
    except Exception as exc:  # pragma: no cover — bot bazasi bo'lmasa sayt ishlayveradi
        log.warning("Botdagi koordinatorlarni o'qib bo'lmadi: %s", exc)
        try:
            db.rollback()
        except Exception:
            pass
    return total


def accepted_reports(db: Session) -> int:
    return db.query(Report.id).filter(Report.status.in_(ReportStatus.DONE)).count()


def completed_tasks(db: Session) -> int:
    """Har bir ijrochining bajarib, qabul qilingan topshirig'i — alohida."""
    done = {
        (task_id, user_id)
        for task_id, user_id in db.query(TaskSubmission.task_id, TaskSubmission.user_id)
        .filter(TaskSubmission.status == "approved")
        .all()
    }
    # Eski tizimdan qolgan, javobsiz «bajarildi» deb belgilangan shaxsiy topshiriqlar
    for task_id, user_id in (
        db.query(UserTask.task_id, UserTask.completed_by)
        .filter(UserTask.status == "completed", UserTask.completed_by.isnot(None))
        .all()
    ):
        done.add((task_id, user_id))
    return len(done)
