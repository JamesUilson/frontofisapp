"""Shaxsiy 3×4 rasm: yuklash, tekshirish va guvohnomaga qo'yish.

Yuklangan rasm avtomatik ravishda 3:4 nisbatga keltiriladi va guvohnoma
chizilganda ishlatiladi — ya'ni foydalanuvchi rasmni almashtirsa,
guvohnomaning old tomoni ham yangilanadi.
"""
from __future__ import annotations

import io
import logging
from datetime import datetime

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from pydantic import BaseModel

from app.api.deps import CurrentUser, DbSession, client_ip
from app.core.config import settings
from app.schemas.common import Message
from app.services import bot_data, card_service
from app.services.logging_service import log_action

log = logging.getLogger("photo")
router = APIRouter(prefix="/me/photo", tags=["profile:photo"])

#: Saqlanadigan rasm o'lchami — 3:4 standarti.
#: Guvohnoma chizilganda ramkaga mos ravishda avtomatik kesiladi.
TARGET_SIZE = (750, 1000)
MAX_BYTES = 8 * 1024 * 1024
ALLOWED = {"image/jpeg", "image/png", "image/webp"}

#: Namuna rasm — talablarga mos misol
SAMPLE_URL = "/static/cards/namuna.jpg"

#: Rasmga qo'yiladigan talablar (interfeysda ham shu ro'yxat ko'rsatiladi)
REQUIREMENTS = [
    "Fon oq va bir tekis bo'lsin",
    "Rasmiy kiyimda, to'g'ri qarab turgan holatda",
    "Yuzni to'suvchi narsalar bo'lmasin: ko'zoynak, niqob, bosh kiyim",
    "Yuz aniq ko'rinsin, soya va yorug'lik dog'lari bo'lmasin",
    "Rasm 3×4 nisbatda, kamida 600×800 piksel",
    "Fayl hajmi 8 MB gacha (JPG, PNG yoki WEBP)",
]


class PhotoOut(BaseModel):
    url: str | None = None
    sample_url: str = SAMPLE_URL
    requirements: list[str] = REQUIREMENTS
    updated_at: datetime | None = None
    on_card: bool = False       # guvohnomada ham ishlatiladimi


def _photo_dir():
    path = settings.UPLOAD_DIR / "photos"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _card_dir():
    path = settings.UPLOAD_DIR / "cards"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _fit_3x4(image):
    """Rasmni 3:4 nisbatga keltiradi (yuz qismini saqlab kesadi)."""
    from PIL import Image, ImageOps

    image = ImageOps.exif_transpose(image).convert("RGB")
    width, height = TARGET_SIZE
    scale = max(width / image.width, height / image.height)
    image = image.resize(
        (max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS
    )
    left = max(0, (image.width - width) // 2)
    top = max(0, int((image.height - height) * 0.15))    # yuz yuqoriroqda bo'ladi
    return image.crop((left, top, left + width, top + height))


@router.get("", response_model=PhotoOut)
def my_photo(user: CurrentUser, db: DbSession):
    """Joriy rasm, namuna va talablar."""
    path = _photo_dir() / f"{user.user_id}.jpg"
    site_card = card_service.ensure_card(db, user)
    card = bot_data.card_by_telegram(db, user.telegram_id) if (not site_card and user.telegram_id) else None
    card_id = site_card.card_id if site_card else (card or {}).get("card_id")
    card_photo = (_card_dir() / f"{card_id}.jpg") if card_id else None

    return PhotoOut(
        url=f"/static/uploads/photos/{user.user_id}.jpg?v={int(path.stat().st_mtime)}"
        if path.exists()
        else None,
        updated_at=datetime.fromtimestamp(path.stat().st_mtime) if path.exists() else None,
        on_card=bool(card_photo and card_photo.exists()),
    )


@router.post("", response_model=PhotoOut)
async def upload_photo(user: CurrentUser, db: DbSession, file: UploadFile = File(...)):
    """3×4 rasm yuklash. Guvohnomasi bo'lsa — undagi rasm ham yangilanadi."""
    if file.content_type not in ALLOWED:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Faqat JPG, PNG yoki WEBP rasm yuklash mumkin"
        )

    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Rasm hajmi 8 MB dan katta")

    try:
        from PIL import Image

        image = Image.open(io.BytesIO(data))
        image.verify()                       # buzilgan fayllarni rad etamiz
        image = Image.open(io.BytesIO(data))
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rasmni o'qib bo'lmadi") from None

    if min(image.size) < 200:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Rasm juda kichik. Kamida 600×800 piksel bo'lgan rasm yuklang",
        )

    prepared = _fit_3x4(image)
    target = _photo_dir() / f"{user.user_id}.jpg"
    prepared.save(target, format="JPEG", quality=92, optimize=True)

    user.avatar = f"/static/uploads/photos/{user.user_id}.jpg"
    user.updated_at = datetime.utcnow()
    db.commit()

    # Guvohnoma koordinatorga avtomatik beriladi — rasm shu zahoti unga tushadi
    on_card = False
    site_card = card_service.ensure_card(db, user)
    if site_card:
        prepared.save(_card_dir() / f"{site_card.card_id}.jpg", format="JPEG", quality=95)
        on_card = True
    else:
        card = bot_data.card_by_telegram(db, user.telegram_id) if user.telegram_id else None
        if card:
            prepared.save(_card_dir() / f"{card['card_id']}.jpg", format="JPEG", quality=95)
            on_card = True

    log_action(db, user.user_id, "photo_uploaded", f"3x4 ({'guvohnoma' if on_card else 'profil'})", "-")
    return PhotoOut(
        url=f"{user.avatar}?v={int(datetime.utcnow().timestamp())}",
        updated_at=datetime.utcnow(),
        on_card=on_card,
    )


@router.delete("", response_model=Message)
def delete_photo(user: CurrentUser, db: DbSession):
    """Rasmni o'chirish."""
    path = _photo_dir() / f"{user.user_id}.jpg"
    if path.exists():
        path.unlink()
    user.avatar = None
    db.commit()
    return Message(detail="Rasm o'chirildi")
