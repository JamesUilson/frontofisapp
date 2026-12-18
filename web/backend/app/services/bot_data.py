"""Telegram bot ma'lumotlariga murojaat (`bot` sxemasi).

Bot va sayt bitta PostgreSQL bazasidan foydalanadi: bot jadvallari `bot`
sxemasida, sayt jadvallari `public` da. Bu modul bot jadvallarini **faqat
o'qish** uchun ochadi — botning ishiga aralashmaydi.

Agar bot ma'lumotlari hali ko'chirilmagan bo'lsa (masalan, ishlab chiqish
muhitidagi SQLite), barcha funksiyalar bo'sh natija qaytaradi — sayt xatosiz
ishlayveradi.
"""
from __future__ import annotations

import logging
from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.orm import Session

log = logging.getLogger("bot_data")


@lru_cache(maxsize=1)
def _cache_key() -> object:
    return object()


def available(db: Session) -> bool:
    """Bot ma'lumotlari shu bazada bormi?"""
    try:
        if db.bind.dialect.name != "postgresql":
            return False
        row = db.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema = 'bot' AND table_name = 'users'"
            )
        ).scalar()
        return bool(row)
    except Exception as exc:  # pragma: no cover
        log.debug("Bot sxemasi tekshirilmadi: %s", exc)
        return False


def _rows(db: Session, sql: str, params: dict | None = None) -> list[dict]:
    result = db.execute(text(sql), params or {})
    return [dict(row._mapping) for row in result]


def _row(db: Session, sql: str, params: dict | None = None) -> dict | None:
    rows = _rows(db, sql, params)
    return rows[0] if rows else None


# --------------------------------------------------------------- guvohnoma
def card_by_telegram(db: Session, telegram_id: int) -> dict | None:
    if not available(db) or not telegram_id:
        return None
    return _row(
        db,
        "SELECT * FROM bot.membership_cards WHERE user_id = :tid ORDER BY created_at DESC LIMIT 1",
        {"tid": telegram_id},
    )


def card_by_id(db: Session, card_id: str) -> dict | None:
    if not available(db) or not card_id:
        return None
    return _row(db, "SELECT * FROM bot.membership_cards WHERE card_id = :cid", {"cid": card_id})


def approved_by_telegram(db: Session, telegram_id: int) -> dict | None:
    """Guvohnoma olishga ruxsat berilgan ro'yxatdagi yozuv."""
    if not available(db) or not telegram_id:
        return None
    return _row(db, "SELECT * FROM bot.approved_members WHERE tg_id = :tid", {"tid": telegram_id})


def approved_by_phone(db: Session, phone_key: str) -> dict | None:
    if not available(db) or not phone_key:
        return None
    return _row(
        db, "SELECT * FROM bot.approved_members WHERE phone_key = :key", {"key": phone_key}
    )


# ------------------------------------------------------------- sertifikatlar
def test_certificates(db: Session, telegram_id: int) -> list[dict]:
    """Testdan olingan sertifikatlar."""
    if not available(db) or not telegram_id:
        return []
    return _rows(
        db,
        """
        SELECT r.id, r.cert_code, r.score, r.total, r.finished_at,
               r.certificate_issued, t.title AS test_title
          FROM bot.test_results r
          LEFT JOIN bot.tests t ON t.id = r.test_id
         WHERE r.user_id = :tid AND r.passed = 1 AND r.cert_code IS NOT NULL
         ORDER BY r.finished_at DESC
        """,
        {"tid": telegram_id},
    )


def volunteer_certificates(db: Session, telegram_id: int) -> list[dict]:
    """Volontyorlik tadbirlari uchun berilgan sertifikatlar."""
    if not available(db) or not telegram_id:
        return []
    return _rows(
        db,
        """
        SELECT p.id, p.cert_code, p.issued_at, p.full_name, e.title AS event_title
          FROM bot.volunteer_participants p
          LEFT JOIN bot.volunteer_events e ON e.id = p.event_id
         WHERE p.user_id = :tid AND p.cert_issued = 1
         ORDER BY p.issued_at DESC
        """,
        {"tid": telegram_id},
    )


def test_results(db: Session, telegram_id: int) -> list[dict]:
    """Barcha test urinishlari (sertifikatsiz ham)."""
    if not available(db) or not telegram_id:
        return []
    return _rows(
        db,
        """
        SELECT r.id, r.score, r.total, r.passed, r.cert_code, r.finished_at,
               t.title AS test_title
          FROM bot.test_results r
          LEFT JOIN bot.tests t ON t.id = r.test_id
         WHERE r.user_id = :tid
         ORDER BY r.finished_at DESC
         LIMIT 50
        """,
        {"tid": telegram_id},
    )


def find_certificate(db: Session, code: str) -> dict | None:
    """Sertifikat kodini tekshirish (test yoki volontyorlik)."""
    if not available(db) or not code:
        return None

    row = _row(
        db,
        """
        SELECT r.cert_code, r.user_name AS full_name, r.score, r.total,
               r.finished_at AS issued_at, t.title AS title, r.test_id AS test_id
          FROM bot.test_results r
          LEFT JOIN bot.tests t ON t.id = r.test_id
         WHERE UPPER(r.cert_code) = UPPER(:code)
        """,
        {"code": code},
    )
    if row:
        row["kind"] = "test"
        return row

    row = _row(
        db,
        """
        SELECT p.cert_code, p.full_name, p.issued_at, e.title AS title
          FROM bot.volunteer_participants p
          LEFT JOIN bot.volunteer_events e ON e.id = p.event_id
         WHERE UPPER(p.cert_code) = UPPER(:code)
        """,
        {"code": code},
    )
    if row:
        row["kind"] = "volunteer"
    return row


def volunteer_event_by_code(db: Session, code: str) -> dict | None:
    """Botda yaratilgan volontyorlik tadbirini kod bo'yicha topadi."""
    if not available(db) or not code:
        return None
    return _row(
        db,
        "SELECT * FROM bot.volunteer_events WHERE UPPER(event_code) = UPPER(:code)",
        {"code": code},
    )


def issue_volunteer_certificate(
    db: Session,
    event_id: int,
    telegram_id: int,
    full_name: str,
    open_mode: bool = False,
) -> str | None:
    """Botdagi tadbir uchun sertifikat kodini beradi (saytdan so'ralganda ham).

    Ishtirokchi ro'yxatda bo'lsa — mavjud yoki yangi kod qaytariladi.
    Tadbir «ochiq» bo'lsa, ro'yxatda bo'lmagan odam ham qo'shiladi.
    """
    import secrets

    if not available(db):
        return None

    row = _row(
        db,
        "SELECT * FROM bot.volunteer_participants WHERE event_id = :eid AND user_id = :tid",
        {"eid": event_id, "tid": telegram_id},
    )

    if not row:
        if not open_mode:
            return None
        db.execute(
            text(
                "INSERT INTO bot.volunteer_participants (event_id, full_name, user_id) "
                "VALUES (:eid, :name, :tid)"
            ),
            {"eid": event_id, "name": full_name, "tid": telegram_id},
        )
        db.commit()
        row = _row(
            db,
            "SELECT * FROM bot.volunteer_participants WHERE event_id = :eid AND user_id = :tid",
            {"eid": event_id, "tid": telegram_id},
        )
        if not row:
            return None

    if row.get("cert_code"):
        return row["cert_code"]

    raw = secrets.token_hex(4).upper()
    cert_code = f"{raw[:4]}-{raw[4:]}"
    db.execute(
        text(
            "UPDATE bot.volunteer_participants "
            "SET cert_code = :code, cert_issued = 1, issued_at = CURRENT_TIMESTAMP "
            "WHERE id = :id"
        ),
        {"code": cert_code, "id": row["id"]},
    )
    db.commit()
    return cert_code


def delete_certificate(db: Session, code: str) -> str | None:
    """Botdagi sertifikatni butunlay o'chiradi.

    Testdan olingan sertifikat uchun natija yozuvi saqlanadi, faqat
    sertifikat kodi olib tashlanadi (test tarixini yo'qotmaslik uchun).
    Volontyorlik sertifikati esa ishtirokchi yozuvidan o'chiriladi.

    Qaytaradi: o'chirilgan sertifikat turi (`test` | `volunteer`) yoki `None`.
    """
    if not available(db) or not code:
        return None

    result = db.execute(
        text(
            "UPDATE bot.test_results SET cert_code = NULL, certificate_issued = 0 "
            "WHERE UPPER(cert_code) = UPPER(:code)"
        ),
        {"code": code},
    )
    if result.rowcount:
        db.commit()
        return "test"

    result = db.execute(
        text(
            "UPDATE bot.volunteer_participants SET cert_code = NULL, cert_issued = 0 "
            "WHERE UPPER(cert_code) = UPPER(:code)"
        ),
        {"code": code},
    )
    if result.rowcount:
        db.commit()
        return "volunteer"
    return None


# ------------------------------------------------------------------ profil
def bot_user(db: Session, telegram_id: int) -> dict | None:
    if not available(db) or not telegram_id:
        return None
    return _row(db, "SELECT * FROM bot.users WHERE id = :tid", {"tid": telegram_id})


def front_member(db: Session, telegram_id: int) -> dict | None:
    """Front-ofis a'zoligi uchun topshirilgan ariza."""
    if not available(db) or not telegram_id:
        return None
    return _row(
        db,
        "SELECT * FROM bot.front_members WHERE user_id = :tid ORDER BY registered_at DESC LIMIT 1",
        {"tid": telegram_id},
    )


def find_by_phone(db: Session, phone_key: str) -> dict | None:
    """Telefon raqamining oxirgi 9 raqami bo'yicha bot foydalanuvchisini topish."""
    if not available(db) or not phone_key:
        return None
    return _row(
        db,
        """
        SELECT id AS telegram_id, full_name, phone, region
          FROM bot.users
         WHERE RIGHT(regexp_replace(COALESCE(phone, ''), '\\D', '', 'g'), 9) = :key
         LIMIT 1
        """,
        {"key": phone_key},
    )


# ---------------------------------------------------------------- statistika
def stats(db: Session) -> dict:
    """Umumiy raqamlar — admin paneli va bosh sahifa uchun."""
    if not available(db):
        return {"available": False}

    row = _row(
        db,
        """
        SELECT
          (SELECT COUNT(*) FROM bot.users)                                   AS users,
          (SELECT COUNT(*) FROM bot.front_members)                           AS front_members,
          (SELECT COUNT(*) FROM bot.test_results)                            AS attempts,
          (SELECT COUNT(*) FROM bot.test_results WHERE certificate_issued=1) AS certificates,
          (SELECT COUNT(*) FROM bot.membership_cards)                        AS cards,
          (SELECT COUNT(*) FROM bot.approved_members)                        AS approved,
          (SELECT COUNT(*) FROM bot.volunteer_participants WHERE cert_issued=1) AS volunteer_certs,
          (SELECT COUNT(*) FROM bot.volunteer_events)                        AS volunteer_events
        """,
    )
    return {"available": True, **(row or {})}


def members_by_region(db: Session) -> list[dict]:
    if not available(db):
        return []
    return _rows(
        db,
        """
        SELECT COALESCE(region, '—') AS region, COUNT(*) AS count
          FROM bot.front_members
         GROUP BY region
         ORDER BY count DESC
        """,
    )


# --------------------------------------------------------------- botdagi testlar
def tests(db: Session) -> list[dict]:
    """Botdagi testlar ro'yxati (savollari soni bilan)."""
    if not available(db):
        return []
    return _rows(
        db,
        """
        SELECT t.id, t.title, t.description, t.time_limit, t.question_count,
               t.is_active,
               (SELECT COUNT(*) FROM bot.questions q WHERE q.test_id = t.id) AS questions_total
          FROM bot.tests t
         ORDER BY t.id DESC
        """,
    )


def test_by_id(db: Session, test_id: int) -> dict | None:
    """Bitta testning ma'lumoti."""
    if not available(db):
        return None
    return _row(
        db,
        "SELECT id, title, description, time_limit, question_count FROM bot.tests WHERE id = :id",
        {"id": test_id},
    )


def test_questions(db: Session, test_id: int) -> list[dict]:
    """Testning savollari — saytga ko'chirish uchun."""
    if not available(db):
        return []
    return _rows(
        db,
        """
        SELECT question_text, option_a, option_b, option_c, option_d, correct_answer
          FROM bot.questions
         WHERE test_id = :id
         ORDER BY id
        """,
        {"id": test_id},
    )
