"""«Oy faoli» nishoni va toj.

* **Nishon («Oy faoli»)** — koordinator «oyning eng faol koordinatorlari»
  qatoriga necha marta kirgan bo'lsa, shuncha (doimiy, yo'qolmaydi).
* **Toj** — oxirgi e'lon qilingan oy g'oliblarida turadi. Keyingi oy e'lon
  qilinganda toj yangi g'oliblarga o'tadi.
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.official import TopAward

UZ_MONTHS = [
    "yanvar", "fevral", "mart", "aprel", "may", "iyun",
    "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
]


def month_label(month: str) -> str:
    """«2026-09» → «2026-yil sentabr»"""
    try:
        year, number = month.split("-")
        return f"{year}-yil {UZ_MONTHS[int(number) - 1]}"
    except (ValueError, IndexError):
        return month


def latest_month(db: Session) -> str | None:
    """Oxirgi e'lon qilingan oy (masalan, «2026-09»)."""
    return db.query(func.max(TopAward.month)).scalar()


def merit_map(db: Session, user_ids: list[str]) -> dict[str, tuple[int, bool]]:
    """{user_id: (nishonlar soni, tojmi)} — faqat mukofoti borlar uchun."""
    ids = [uid for uid in user_ids if uid]
    if not ids:
        return {}
    counts = dict(
        db.query(TopAward.user_id, func.count(TopAward.id))
        .filter(TopAward.user_id.in_(ids))
        .group_by(TopAward.user_id)
        .all()
    )
    latest = latest_month(db)
    crowned: set[str] = set()
    if latest:
        crowned = {
            row[0]
            for row in db.query(TopAward.user_id)
            .filter(TopAward.month == latest, TopAward.user_id.in_(ids))
            .all()
        }
    return {uid: (int(count), uid in crowned) for uid, count in counts.items()}


def merit_of(db: Session, user_id: str) -> dict:
    """Bitta koordinator uchun to'liq ma'lumot (kabinet uchun)."""
    months = [
        row[0]
        for row in db.query(TopAward.month)
        .filter(TopAward.user_id == user_id)
        .order_by(TopAward.month.desc())
        .all()
    ]
    latest = latest_month(db)
    return {
        "count": len(months),
        "crowned": bool(latest and latest in months),
        "latest_month": latest,
        "latest_month_label": month_label(latest) if latest else None,
        "months": [{"month": month, "label": month_label(month)} for month in months],
    }
