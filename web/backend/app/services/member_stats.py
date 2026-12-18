"""A'zolar soni hududlar kesimida — xarita va bosh sahifa uchun.

A'zolar ikki joyda ro'yxatdan o'tadi:
  • saytda — `users` jadvalida `member` roli bilan (ariza tasdiqlanmagan
    bo'lsa ham hisobga olinadi; rad etilganlari kirmaydi)
  • Telegram botda — `bot.front_members` jadvali (hudud nomi matn ko'rinishida)

Bir kishi ikkala joyda bo'lsa (Telegram ID bir xil) — bir marta sanaladi.
"""
from __future__ import annotations

import logging

from sqlalchemy import or_, text
from sqlalchemy.orm import Session

from app.models import Role, User
from app.services import bot_data
from app.utils.regions import code_by_name

log = logging.getLogger("member_stats")


def _bot_members(db: Session) -> list[tuple[str | None, int | None]]:
    """(hudud kodi, telegram ID) — botda ro'yxatdan o'tgan a'zolar."""
    try:
        if not bot_data.available(db):
            return []
        rows = db.execute(text("SELECT region, user_id FROM bot.front_members")).all()
    except Exception as exc:  # pragma: no cover — bot bazasi bo'lmasa sayt ishlayveradi
        log.warning("Botdagi a'zolarni o'qib bo'lmadi: %s", exc)
        try:
            db.rollback()
        except Exception:
            pass
        return []
    return [(code_by_name(region), user_id) for region, user_id in rows]


def members_by_region(db: Session) -> dict[str, int]:
    """Hudud kodi → a'zolar soni."""
    counts: dict[str, int] = {}
    seen_telegram: set[int] = set()

    # Botdagi ariza — bir kishi bir necha marta yuborgan bo'lishi mumkin
    seen_rows: set[tuple[str | None, int]] = set()
    for code, telegram_id in _bot_members(db):
        if telegram_id is not None:
            if telegram_id in seen_telegram:
                continue
            seen_telegram.add(int(telegram_id))
        if code is None:
            continue
        counts[code] = counts.get(code, 0) + 1
        if telegram_id is None:
            seen_rows.add((code, 0))

    site = (
        db.query(User.district, User.telegram_id)
        .filter(
            User.role == Role.MEMBER,
            User.is_active.is_(True),
            or_(User.approval_status.is_(None), User.approval_status != "rejected"),
        )
        .all()
    )
    for district, telegram_id in site:
        if telegram_id is not None and int(telegram_id) in seen_telegram:
            continue
        code = (district or "").zfill(2) if district else None
        if not code:
            continue
        counts[code] = counts.get(code, 0) + 1
    return counts
