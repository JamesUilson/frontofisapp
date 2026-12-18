"""Guvohnomani avtomatik rasmiylashtirish va chizish.

Qoida sodda: **saytda koordinator bo'lsa — guvohnoma bor**. Alohida ariza,
telefon tasdiqlash yoki raqam kiritish kerak emas. Rasm (3×4) yuklangach
guvohnomaning old tomoni to'liq chiziladi.

Bot ham aynan shu funksiyalardan foydalanadi (ichki API orqali), shuning
uchun saytdagi va botdagi guvohnoma bir xil bo'ladi.
"""
from __future__ import annotations

import logging
import random
import re
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import MemberCard, Role, User
from app.services import bot_data, membership_card

log = logging.getLogger("card_service")

#: Guvohnoma amal qilish muddati (botdagi bilan bir xil)
EXPIRE_DATE = membership_card.EXPIRE_DATE

REGION_NAMES = membership_card.REGIONS


def split_name(full_name: str | None) -> tuple[str, str, str]:
    """«Familiya Ism Otasining ismi» → uchta bo'lakka ajratadi."""
    parts = [part for part in re.split(r"\s+", (full_name or "").strip()) if part]
    if not parts:
        return "", "", ""
    if len(parts) == 1:
        return "", parts[0], ""
    if len(parts) == 2:
        return parts[0], parts[1], ""
    return parts[0], parts[1], " ".join(parts[2:])


def _taken(db: Session, card_id: str) -> bool:
    """Raqam saytda yoki botdagi eski guvohnomalarda band emasmi?"""
    if db.query(MemberCard).filter(MemberCard.card_id == card_id).first():
        return True
    try:
        if bot_data.available(db):
            row = db.execute(
                text("SELECT 1 FROM bot.membership_cards WHERE card_id = :cid"),
                {"cid": card_id},
            ).first()
            return bool(row)
    except Exception as exc:  # pragma: no cover
        log.debug("Bot guvohnomalari tekshirilmadi: %s", exc)
    return False


def normalize_login(user_id: str | None) -> str:
    """Login raqamini guvohnoma ID ko'rinishiga keltiradi."""
    return re.sub(r"[^0-9A-Za-z]", "", (user_id or "")).upper()


def make_card_id(
    db: Session,
    region_code: str | None,
    telegram_id: int | None = None,
    user_id: str | None = None,
) -> str:
    """Guvohnoma raqami — **koordinatorning login raqami**.

    Login guvohnomada ham, tizimga kirishda ham bir xil bo'lishi kerak: odam
    kartasidagi raqam bilan kabinetiga kiradi. Login band bo'lsa (masalan
    botdagi eski guvohnomada shu raqam bor) — eski tartibda raqam beriladi.
    """
    login = normalize_login(user_id)
    if login:
        card = db.query(MemberCard).filter(MemberCard.card_id == login).first()
        if card is None or card.user_id == user_id:
            if not _taken(db, login) or (card and card.user_id == user_id):
                return login

    code = (region_code or "00").zfill(2)[:2]

    # Login ishlatib bo'lmasa — botdagi tartib: Telegram ID ning oxirgi 4 raqami
    if telegram_id:
        candidate = f"{code}{str(telegram_id)[-4:].zfill(4)}"
        if not _taken(db, candidate):
            return candidate

    for _ in range(300):
        candidate = f"{code}{random.randint(0, 9999):04d}"
        if not _taken(db, candidate):
            return candidate
    return f"{code}{int(datetime.utcnow().timestamp()) % 10000:04d}"


def position_of(user: User) -> str:
    """Guvohnomadagi lavozim matni."""
    if user.role in Role.SECTOR_ROLES:
        # Sektor xodimida lavozim OTM/tuman (yoki viloyat) nomi bilan yoziladi
        from sqlalchemy.orm import object_session

        from app.services import sector_service

        session = object_session(user)
        if session is not None:
            return sector_service.position_of(session, user)
    if user.position:
        return user.position
    region = REGION_NAMES.get((user.district or "").zfill(2), "")
    if user.role == Role.ADMIN:
        return f"{region} front-ofisi administratori".strip()
    if user.role == Role.REPUBLIC:
        return "Respublika koordinatori"
    if user.role == Role.CONTENT:
        return "Matbuot xizmati koordinatori"
    if user.role == Role.SUPERADMIN:
        return "Bosh koordinator"
    if user.role == Role.HR_HEAD:
        return "Kadrlar bo'yicha respublika mas'uli"
    if user.role == Role.HR:
        return f"{region} kadrlar bo'yicha mas'uli".strip()
    return f"{region} koordinatori".strip()


def eligible(user: User) -> bool:
    """Guvohnoma faqat faol koordinatorlarga beriladi."""
    return (
        user is not None
        and user.role in Role.CARD_ROLES
        and bool(user.is_active)
        and not user.is_frozen
        and (user.approval_status or "approved") == "approved"
    )


def ensure_card(db: Session, user: User, commit: bool = True) -> MemberCard | None:
    """Koordinatorga guvohnoma yaratadi yoki mavjudini yangilaydi.

    Guvohnoma egasi bilan birga «yashaydi»: ismi, hududi yoki lavozimi
    o'zgarsa — kartochkadagi ma'lumot ham yangilanadi. Raqam esa hech qachon
    o'zgarmaydi.
    """
    if not eligible(user):
        # Koordinatorlikdan tushgan bo'lsa — guvohnoma muzlatiladi
        card = db.query(MemberCard).filter(MemberCard.user_id == user.user_id).first()
        if card and card.is_active:
            card.is_active = False
            card.revoked_reason = "Koordinatorlik to'xtatilgan"
            card.updated_at = datetime.utcnow()
            if commit:
                db.commit()
        return None

    card = db.query(MemberCard).filter(MemberCard.user_id == user.user_id).first()
    last, first, middle = split_name(user.full_name)
    region_code = (user.district or "00").zfill(2)

    if not card:
        card = MemberCard(
            user_id=user.user_id,
            card_id=make_card_id(db, region_code, user.telegram_id, user.user_id),
            issued_date=datetime.utcnow().strftime("%d.%m.%Y"),
            expires_date=EXPIRE_DATE,
        )
        card.serial = card.card_id[-4:]
        db.add(card)
        log.info("Guvohnoma rasmiylashtirildi: %s → %s", user.user_id, card.card_id)

    # Guvohnoma raqami login bilan bir xil bo'lishi kerak — eski kartalarni
    # ham imkon qadar tekislaymiz (raqam boshqa kartada band bo'lmasa)
    login = normalize_login(user.user_id)
    if login and card.card_id != login and not _taken(db, login):
        log.info("Guvohnoma raqami loginga tekislandi: %s → %s", card.card_id, login)
        card.card_id = login
        card.serial = login[-4:]

    card.last_name = last
    card.first_name = first
    card.middle_name = middle
    card.region_code = region_code
    card.region = REGION_NAMES.get(region_code, "")
    card.position = membership_card.position_text(position_of(user))
    card.phone = user.phone
    card.is_active = True
    card.revoked_reason = None
    card.updated_at = datetime.utcnow()
    if commit:
        db.commit()
        db.refresh(card)
    return card


def sync_all(db: Session) -> dict:
    """Barcha koordinatorlarga guvohnoma borligini ta'minlaydi."""
    created = updated = revoked = 0
    for user in db.query(User).filter(User.role.in_(Role.CARD_ROLES)).all():
        before = db.query(MemberCard).filter(MemberCard.user_id == user.user_id).first()
        card = ensure_card(db, user, commit=False)
        if card and not before:
            created += 1
        elif card:
            updated += 1
        elif before and not before.is_active:
            revoked += 1
    db.commit()
    return {"created": created, "updated": updated, "revoked": revoked}


def photo_bytes(user_id: str, card_id: str | None = None) -> bytes | None:
    """Guvohnomaga qo'yiladigan 3×4 rasm."""
    photo = settings.UPLOAD_DIR / "photos" / f"{user_id}.jpg"
    if photo.exists():
        return photo.read_bytes()
    if card_id:
        return membership_card.local_photo(card_id)
    return None


def as_dict(card: MemberCard) -> dict:
    """Chizuvchi kutadigan ko'rinish."""
    from sqlalchemy.orm import object_session

    session = object_session(card)
    owner = session.query(User.role).filter(User.user_id == card.user_id).first() if session else None
    return {
        "role": owner[0] if owner else None,
        "card_id": card.card_id,
        "serial": card.serial,
        "last_name": card.last_name,
        "first_name": card.first_name,
        "middle_name": card.middle_name,
        "region": card.region,
        "region_code": card.region_code,
        "position": card.position,
        "phone": card.phone,
        "issued_date": card.issued_date,
        "expires_date": card.expires_date,
    }


def verify_code(card_id: str) -> str:
    """QR koddagi imzolangan kod — ketma-ket raqamni terib chiqib bo'lmaydi."""
    from app.services import verify_token

    return verify_token.sign("card", card_id)


def verify_url(card_id: str) -> str:
    return f"{settings.public_url}/verify/{verify_code(card_id)}"


def render_card(db: Session, user: User) -> tuple[bytes | None, bytes | None, MemberCard | None]:
    """Koordinator guvohnomasining old va orqa tomoni."""
    card = ensure_card(db, user)
    if not card:
        return None, None, None
    photo = photo_bytes(user.user_id, card.card_id)
    front, back = membership_card.render(
        as_dict(card), photo_bytes=photo, verify_url=verify_url(card.card_id)
    )
    return front, back, card


def find_card(db: Session, code: str) -> dict | None:
    """Raqam bo'yicha guvohnoma: avval sayt, keyin botdagi eskilari.

    Guvohnoma raqami — login (raqam yoki harf-raqam), shu sababli avval
    kiritilgan qiymatning o'zi, keyin faqat raqamlari qidiriladi.
    """
    value = normalize_login(code)
    if not value:
        return None

    card = db.query(MemberCard).filter(MemberCard.card_id == value).first()
    if not card and not re.search(r"[A-Za-z]", value):
        # Faqat raqamli kodlar uchun ajratgichlarsiz variantni ham qidiramiz.
        # Harfli kod (masalan sertifikat kodi «AB12-CD34») raqamga aylantirilmaydi —
        # aks holda begona guvohnoma topilib qolardi.
        digits = re.sub(r"\D", "", code or "")
        if digits and digits != value:
            card = db.query(MemberCard).filter(MemberCard.card_id == digits).first()
            value = digits
    if not card and re.fullmatch(r"\d{3,}", value):
        # Guvohnomadagi ID — hudud kodi + login (011212 → 1212, hudud 01)
        card = (
            db.query(MemberCard)
            .filter(MemberCard.card_id == value[2:], MemberCard.region_code == value[:2])
            .first()
        )
    if card:
        data = as_dict(card)
        data["source"] = "site"
        data["is_active"] = card.is_active
        data["revoked_reason"] = card.revoked_reason
        return data

    row = bot_data.card_by_id(db, value)
    if row:
        row = dict(row)
        row["source"] = "bot"
        row.setdefault("is_active", True)
        row["expires_date"] = row.get("expires_date") or EXPIRE_DATE
        return row
    return None
