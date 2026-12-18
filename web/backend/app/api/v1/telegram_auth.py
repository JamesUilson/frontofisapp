"""Telegram WebApp orqali kirish.

Bot menyusidagi «Sayt» tugmasi bosilganda sayt Telegram ichida ochiladi.
Telegram `initData` satrini uzatadi — u bot tokeni bilan imzolangan, shu
sababli foydalanuvchini parolsiz, ishonchli tarzda taniy olamiz.

Tekshiruv algoritmi (Telegram hujjatidagi tartib):

    secret_key      = HMAC_SHA256(key="WebAppData", msg=<bot_token>)
    data_check_str  = "key=value" juftliklari (hash'siz), \\n bilan, alifbo tartibida
    hash            = HMAC_SHA256(key=secret_key, msg=data_check_str)

Imzo mos kelmasa yoki ma'lumot eskirgan bo'lsa — kirish rad etiladi.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from datetime import datetime
from urllib.parse import parse_qsl

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession, client_ip
from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token
from app.models import Role, User
from app.schemas.auth import TokenResponse, UserOut
from app.schemas.common import Message
from app.services import bot_data
from app.services.logging_service import log_action
from app.utils.regions import REGIONS

log = logging.getLogger("telegram_auth")
router = APIRouter(prefix="/auth/telegram", tags=["auth:telegram"])

#: initData qancha vaqt amal qiladi (soniya)
MAX_AGE = 24 * 60 * 60

#: Hudud nomidan kod topish uchun oddiy lug'at
_REGION_BY_NAME = {}
for region in REGIONS:
    for key in (region["uz"], region["ru"], region["en"]):
        _REGION_BY_NAME[key.lower()] = region["code"]
_REGION_BY_NAME.update({
    "toshkent": "01", "qoraqalpog'iston": "14", "qoraqalpogiston": "14",
    "farg'ona": "04", "fargona": "04", "samarqand": "06", "andijon": "03",
    "namangan": "05", "buxoro": "07", "xorazm": "08", "surxondaryo": "09",
    "qashqadaryo": "10", "jizzax": "11", "sirdaryo": "12", "navoiy": "13",
})


class TelegramIn(BaseModel):
    init_data: str = Field(min_length=10, max_length=4096)


def verify_init_data(init_data: str, bot_token: str) -> dict | None:
    """initData imzosini tekshiradi va ma'lumotlarni qaytaradi."""
    if not bot_token:
        return None

    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    except Exception:  # pragma: no cover
        return None

    received_hash = pairs.pop("hash", "")
    if not received_hash:
        return None

    check_string = "\n".join(f"{key}={pairs[key]}" for key in sorted(pairs))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(expected, received_hash):
        return None

    auth_date = int(pairs.get("auth_date", 0) or 0)
    if auth_date and time.time() - auth_date > MAX_AGE:
        return None

    user_raw = pairs.get("user")
    if not user_raw:
        return None
    try:
        pairs["user"] = json.loads(user_raw)
    except json.JSONDecodeError:
        return None
    return pairs


def region_code_of(name: str | None) -> str | None:
    if not name:
        return None
    key = name.strip().lower()
    for char in ("‘", "’", "`", "ʻ", "ʼ", "'"):
        key = key.replace(char, "")
    if key in _REGION_BY_NAME:
        return _REGION_BY_NAME[key]
    for candidate, code in _REGION_BY_NAME.items():
        if candidate and candidate.split()[0] in key:
            return code
    return None


def _ensure_user(db, telegram_id: int, profile: dict) -> User:
    """Telegram hisobi bo'yicha sayt foydalanuvchisini topadi yoki yaratadi."""
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if user:
        return user

    # Bot bazasidagi ma'lumotlar bo'yicha bog'lashga urinamiz
    member = bot_data.front_member(db, telegram_id) or {}
    bot_row = bot_data.bot_user(db, telegram_id) or {}
    phone = member.get("phone") or bot_row.get("phone")

    if phone:
        digits = "".join(char for char in phone if char.isdigit())[-9:]
        if digits:
            existing = (
                db.query(User)
                .filter(User.phone.isnot(None), User.telegram_id.is_(None))
                .all()
            )
            for row in existing:
                if "".join(char for char in (row.phone or "") if char.isdigit())[-9:] == digits:
                    row.telegram_id = telegram_id
                    db.commit()
                    return row

    # Topilmadi — a'zo sifatida yangi hisob ochamiz
    full_name = (
        member.get("full_name")
        or bot_row.get("full_name")
        or " ".join(
            part for part in [profile.get("first_name"), profile.get("last_name")] if part
        )
        or f"Telegram {telegram_id}"
    )
    district = region_code_of(member.get("region") or bot_row.get("region"))

    user = User(
        user_id=f"tg{telegram_id}",
        full_name=full_name,
        role=Role.MEMBER,
        district=district,
        region_code=district,
        telegram_id=telegram_id,
        phone=phone,
        password=None,                  # faqat Telegram orqali kiradi
        is_active=True,
        must_change_password=False,
        rating=0,
        joined_date=datetime.utcnow().strftime("%Y-%m-%d"),
        # Telegram orqali kelgan a'zoni bosh koordinator tasdiqlaydi
        approval_status="pending",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    log.info("Telegram orqali yangi a'zo: %s (%s)", user.user_id, full_name)
    return user


@router.post("", response_model=TokenResponse)
def telegram_login(payload: TelegramIn, request: Request, db: DbSession):
    """Telegram WebApp ichidan parolsiz kirish."""
    token = (settings.TELEGRAM_BOT_TOKEN or "").strip()
    if not token:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Telegram orqali kirish sozlanmagan (TELEGRAM_BOT_TOKEN)",
        )

    data = verify_init_data(payload.init_data, token)
    if not data:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Telegram ma'lumoti tasdiqlanmadi")

    profile = data["user"]
    telegram_id = int(profile.get("id") or 0)
    if not telegram_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Telegram hisobi aniqlanmadi")

    user = _ensure_user(db, telegram_id, profile)
    if user.is_pending:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Arizangiz qabul qilindi. Bosh koordinator tasdiqlagach kirishingiz mumkin",
        )
    if (user.approval_status or "") == "rejected":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A'zolik arizangiz rad etilgan")
    if user.is_active is False:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Hisob faol emas. Administrator bilan bog'laning")

    user.last_login = datetime.utcnow()
    user.failed_attempts = 0
    user.locked_until = None
    db.commit()
    db.refresh(user)

    log_action(db, user.user_id, "login_telegram", f"Rol: {user.role} · usul: Telegram · tg:{telegram_id}", client_ip(request))
    from app.services import session_service

    session = session_service.start(db, user.user_id, request, "telegram")
    return TokenResponse(
        access_token=create_access_token(user.user_id, user.role, sid=session.sid),
        refresh_token=create_refresh_token(
            user.user_id, sid=session.sid, jti=session_service.new_refresh_jti(db, session)
        ),
        user=UserOut.model_validate(user),
    )


@router.post("/link", response_model=Message)
def telegram_link(payload: TelegramIn, user: CurrentUser, db: DbSession, request: Request):
    """Allaqachon kirgan foydalanuvchi hisobiga Telegram'ni bog'lash."""
    token = (settings.TELEGRAM_BOT_TOKEN or "").strip()
    data = verify_init_data(payload.init_data, token) if token else None
    if not data:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Telegram ma'lumoti tasdiqlanmadi")

    telegram_id = int(data["user"].get("id") or 0)
    taken = (
        db.query(User)
        .filter(User.telegram_id == telegram_id, User.user_id != user.user_id)
        .first()
    )
    if taken:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu Telegram hisobi band")

    user.telegram_id = telegram_id
    db.commit()
    log_action(db, user.user_id, "telegram_linked", str(telegram_id), client_ip(request))
    return Message(detail="Telegram hisobi bog'landi")
