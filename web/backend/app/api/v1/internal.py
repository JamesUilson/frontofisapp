"""Bot bilan sayt o'rtasidagi ichki API.

Bot endi guvohnoma va sertifikatni **o'zi chizmaydi** — saytdan tayyor rasm
oladi. Shu sababli botdagi va saytdagi hujjatlar bir xil bo'ladi, shablon
sozlamasi bitta joyda turadi va koordinatorlar ro'yxati ikkiga bo'linmaydi.

Himoya: `X-Internal-Token` sarlavhasi. Kalit `.env` dagi `INTERNAL_TOKEN`
bilan bir xil bo'lishi kerak; kalit berilmagan bo'lsa, ichki API yopiq.
"""
from __future__ import annotations

import hmac
import io
import logging
import re
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Header, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field

from sqlalchemy import func

from app.api.deps import DbSession
from app.core.config import settings
from app.models import Role, User
from app.services import card_service, membership_card
from app.services.logging_service import log_action

log = logging.getLogger("internal")
router = APIRouter(prefix="/internal", tags=["internal:bot"])


def require_token(x_internal_token: str = Header(default="")) -> None:
    """Ichki chaqiruvlarni tekshiradi."""
    expected = (settings.INTERNAL_TOKEN or "").strip()
    if not expected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Ichki API sozlanmagan")
    if not hmac.compare_digest(x_internal_token.strip().encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Ichki kalit noto'g'ri")


Guard = Depends(require_token)


def phone_key(phone: str | None) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-9:] if len(digits) >= 9 else ""


def _find_user(db, telegram_id: int) -> User | None:
    return db.query(User).filter(User.telegram_id == telegram_id).first()


# ------------------------------------------------------------------ sxemalar
class CardInfo(BaseModel):
    card_id: str
    serial: str | None = None
    full_name: str | None = None
    region: str | None = None
    position: str | None = None
    issued_date: str | None = None
    expires_date: str | None = None
    verify_url: str


class ProfileOut(BaseModel):
    found: bool = False
    user_id: str | None = None
    full_name: str | None = None
    role: str | None = None
    region_code: str | None = None
    phone: str | None = None
    #: Saytda koordinatormi (guvohnoma shunga bog'liq)
    is_coordinator: bool = False
    #: 3×4 rasm yuklanganmi
    has_photo: bool = False
    #: Guvohnoma tayyormi (koordinator + rasm)
    card_ready: bool = False
    card: CardInfo | None = None
    #: Foydalanuvchiga ko'rsatiladigan izoh
    hint: str | None = None


class LinkIn(BaseModel):
    telegram_id: int
    phone: str = Field(min_length=7, max_length=32)
    full_name: str | None = None


def _profile(db, user: User | None) -> ProfileOut:
    if not user:
        return ProfileOut(
            found=False,
            hint="Bu Telegram hisobi saytdagi koordinator bilan bog'lanmagan.",
        )

    card = card_service.ensure_card(db, user)
    has_photo = bool(card_service.photo_bytes(user.user_id, card.card_id if card else None))

    hint = None
    if not card:
        hint = "Guvohnoma faqat koordinatorlarga beriladi."
    elif not has_photo:
        hint = "Guvohnoma tayyor, faqat 3×4 rasmingizni yuboring."

    return ProfileOut(
        found=True,
        user_id=user.user_id,
        full_name=user.full_name,
        role=user.role,
        region_code=user.district,
        phone=user.phone,
        is_coordinator=bool(card),
        has_photo=has_photo,
        card_ready=bool(card and has_photo),
        card=CardInfo(
            card_id=card.card_id,
            serial=card.serial,
            full_name=" ".join(
                part for part in [card.last_name, card.first_name, card.middle_name] if part
            ),
            region=card.region,
            position=card.position,
            issued_date=card.issued_date,
            expires_date=card.expires_date,
            verify_url=card_service.verify_url(card.card_id),
        )
        if card
        else None,
        hint=hint,
    )


# ------------------------------------------------------------------- profil
@router.get("/profile/{telegram_id}", response_model=ProfileOut, dependencies=[Guard])
def profile(telegram_id: int, db: DbSession):
    """Telegram hisobi bo'yicha sayt profili va guvohnoma holati."""
    return _profile(db, _find_user(db, telegram_id))


@router.post("/link", response_model=ProfileOut, dependencies=[Guard])
def link(payload: LinkIn, db: DbSession):
    """Telefon raqami orqali Telegram hisobini sayt hisobiga bog'lash.

    Koordinator botga telefon raqamini yuborsa, sayt hisobiga ulanadi va
    guvohnomasi darhol tayyor bo'ladi — alohida tasdiqlash kerak emas.
    """
    key = phone_key(payload.phone)
    if not key:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Telefon raqami noto'g'ri")

    existing = _find_user(db, payload.telegram_id)
    if existing:
        return _profile(db, existing)

    match = None
    for row in db.query(User).filter(User.phone.isnot(None)).all():
        if phone_key(row.phone) == key:
            match = row
            break

    if not match:
        return ProfileOut(
            found=False,
            hint="Bu raqam saytdagi koordinatorlar ro'yxatida yo'q. "
            "Bosh koordinatorga murojaat qiling.",
        )

    if match.telegram_id and match.telegram_id != payload.telegram_id:
        # Hisobga allaqachon boshqa Telegram bog'langan — telefon orqali
        # egallab olishga yo'l qo'ymaymiz
        return ProfileOut(
            found=False,
            hint="Bu raqamga boshqa Telegram hisobi bog'langan. "
            "Bosh koordinatorga murojaat qiling.",
        )

    taken = (
        db.query(User)
        .filter(User.telegram_id == payload.telegram_id, User.user_id != match.user_id)
        .first()
    )
    if taken:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu Telegram hisobi band")

    match.telegram_id = payload.telegram_id
    db.commit()
    log_action(db, match.user_id, "telegram_linked_bot", str(payload.telegram_id), "-")
    return _profile(db, match)


# ---------------------------------------------------------------- guvohnoma
@router.get("/card/{telegram_id}/{side}.png", dependencies=[Guard])
def card_image(telegram_id: int, side: str, db: DbSession):
    """Guvohnomaning old yoki orqa tomoni (bot shu rasmni yuboradi)."""
    if side not in ("front", "back"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Noto'g'ri tomon")

    user = _find_user(db, telegram_id)
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisob bog'lanmagan")

    front, back, card = card_service.render_card(db, user)
    if not card:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Guvohnoma faqat koordinatorlarga beriladi")
    if not card_service.photo_bytes(user.user_id, card.card_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Avval 3×4 rasm yuboring")

    image = front if side == "front" else back
    if not image:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Guvohnoma shabloni topilmadi")

    return Response(
        content=image,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="guvohnoma_{card.card_id}_{side}.png"'},
    )


@router.post("/photo/{telegram_id}", response_model=ProfileOut, dependencies=[Guard])
async def upload_photo(telegram_id: int, db: DbSession, file: UploadFile = File(...)):
    """Botga yuborilgan 3×4 rasmni sayt profiliga saqlaydi."""
    user = _find_user(db, telegram_id)
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisob bog'lanmagan")

    data = await file.read()
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Rasm juda katta")

    try:
        from PIL import Image, ImageOps

        image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rasmni o'qib bo'lmadi") from None

    width, height = 750, 1000
    scale = max(width / image.width, height / image.height)
    image = image.resize(
        (max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS
    )
    left = max(0, (image.width - width) // 2)
    top = max(0, int((image.height - height) * 0.15))
    image = image.crop((left, top, left + width, top + height))

    target = settings.UPLOAD_DIR / "photos"
    target.mkdir(parents=True, exist_ok=True)
    image.save(target / f"{user.user_id}.jpg", format="JPEG", quality=92, optimize=True)

    user.avatar = f"/static/uploads/photos/{user.user_id}.jpg"
    user.updated_at = datetime.utcnow()
    db.commit()
    log_action(db, user.user_id, "photo_uploaded_bot", "3x4", "-")
    return _profile(db, user)


# -------------------------------------------------------------- sertifikat
@router.get("/certificate/{code}.png", dependencies=[Guard])
def certificate_image(code: str, db: DbSession):
    """Sertifikat rasmi — bot ham shu chizuvchidan foydalanadi."""
    from app.api.v1.certificates import certificate_image as public_image

    return public_image(code=code, db=db, download=False)


@router.get("/coordinators", response_model=list[dict], dependencies=[Guard])
def coordinators(db: DbSession):
    """Saytdagi barcha koordinatorlar — bot ro'yxati shundan olinadi."""
    rows = (
        db.query(User)
        .filter(User.role.in_(Role.TEAM_MANAGERS), User.is_active.is_(True))
        .order_by(User.district, User.full_name)
        .all()
    )
    return [
        {
            "user_id": row.user_id,
            "full_name": row.full_name,
            "region_code": row.district,
            "phone": row.phone,
            "telegram_id": row.telegram_id,
            "role": row.role,
        }
        for row in rows
        if card_service.eligible(row)
    ]


@router.get("/verify/{code}", response_model=dict, dependencies=[Guard])
def verify(code: str, db: DbSession):
    """Bot ichidagi tekshiruv — sayt bilan bir xil natija."""
    from app.api.v1.bot_profile import verify as public_verify

    return public_verify(code=code, db=db).model_dump()


@router.get("/health", response_model=dict, dependencies=[Guard])
def health(db: DbSession):
    """Bot ishga tushganda ulanishni tekshiradi."""
    from app.models import MemberCard

    return {
        "ok": True,
        "cards": db.query(MemberCard).count(),
        "coordinators": db.query(User).filter(User.role.in_(Role.TEAM_MANAGERS)).count(),
        "templates_ready": membership_card.templates_ready(),
        "public_url": settings.public_url,
    }

def _find_event(db, code: str):
    """Tadbirni kod bo'yicha topadi — katta-kichik harf va bo'sh joyga bardoshli.

    Foydalanuvchilar kodni turlicha kiritadi: kichik harfda, orasida probel
    bilan, «#» yoki qo'shtirnoq bilan. Shularning barchasi bir xil qabul
    qilinadi.
    """
    from app.models import AttendanceEvent

    raw = (code or "").strip()
    if not raw:
        return None

    cleaned = re.sub(r"[^0-9A-Za-z]", "", raw).upper()
    if not cleaned:
        return None

    # 1) To'g'ridan-to'g'ri moslik (eng tez yo'l)
    event = db.query(AttendanceEvent).filter(AttendanceEvent.code == cleaned).first()
    if event:
        return event

    # 2) Kodda ajratuvchi belgilar bo'lsa — hammasini solishtirib chiqamiz
    for row in db.query(AttendanceEvent).all():
        if re.sub(r"[^0-9A-Za-z]", "", row.code or "").upper() == cleaned:
            return row
    return None


# ------------------------------------------------- saytdagi tadbirlar (bot uchun)
class EventOut(BaseModel):
    code: str
    title: str
    description: str | None = None
    location: str | None = None
    region_code: str | None = None
    points: int = 0
    is_open: bool = True
    has_certificate: bool = False
    created_at: datetime | None = None
    participants: int = 0


@router.get("/events", response_model=list[EventOut], dependencies=[Guard])
def events(db: DbSession, only_open: bool = False, limit: int = 50):
    """Saytda yaratilgan tadbirlar — bot ham shu ro'yxatni ko'rsatadi."""
    from app.models import AttendanceEvent, AttendanceRecord

    query = db.query(AttendanceEvent)
    if only_open:
        query = query.filter(AttendanceEvent.is_open.is_(True))
    rows = query.order_by(AttendanceEvent.created_at.desc()).limit(limit).all()

    counts = dict(
        db.query(AttendanceRecord.event_id, func.count(AttendanceRecord.id))
        .filter(AttendanceRecord.event_id.in_([row.id for row in rows] or [0]))
        .group_by(AttendanceRecord.event_id)
        .all()
    )
    return [
        EventOut(
            code=row.code,
            title=row.title,
            description=row.description,
            location=row.location,
            region_code=row.region_code,
            points=row.points or 0,
            is_open=bool(row.is_open),
            has_certificate=bool(row.certificate_template),
            created_at=row.created_at,
            participants=int(counts.get(row.id, 0) or 0),
        )
        for row in rows
    ]


class AttendIn(BaseModel):
    telegram_id: int
    code: str = Field(min_length=3, max_length=32)
    #: Saytda hisobi bo'lmaganlar uchun — sertifikatga yoziladigan ism
    full_name: str | None = None


class AttendOut(BaseModel):
    ok: bool = False
    detail: str = ""
    event_title: str | None = None
    cert_code: str | None = None
    #: Sertifikat tayyor bo'lsa — rasmni shu manzildan olish mumkin
    image_path: str | None = None


@router.post("/attend", response_model=AttendOut, dependencies=[Guard])
def attend(payload: AttendIn, db: DbSession):
    """Botdan tadbir kodini kiritgan a'zoni saytdagi tadbirga yozadi.

    Tadbirda qatnashgan bo'lsa va sertifikat shabloni bo'lsa — sertifikat
    kodi ham shu yerda beriladi. Shu tariqa botdagi va saytdagi tadbirlar
    bitta ro'yxatga aylanadi.
    """
    import secrets

    from app.models import AttendanceEvent, AttendanceRecord

    event = _find_event(db, payload.code)
    if not event:
        # Tadbir kodi emas, sertifikat kodi kiritilgan bo'lishi mumkin
        from app.api.v1.certificates import find as find_certificate

        info = find_certificate(db, payload.code)
        if info:
            return AttendOut(
                ok=True,
                event_title=info.title,
                cert_code=info.code,
                image_path=f"/internal/certificate/{info.code}.png",
                detail="Bu sertifikat kodi — mana sertifikatingiz.",
            )
        return AttendOut(detail="Bunday kodli tadbir saytda topilmadi.")

    # Sertifikat hammaga ochiq: saytda hisobi bo'lmagan botdagi a'zo ham
    # oladi. Uning yozuvi «tg<telegram_id>» nomi bilan saqlanadi, ismi esa
    # botdan keladi. Hisobi bo'lsa — odatdagidek o'z hisobiga yoziladi.
    user = _find_user(db, payload.telegram_id)
    owner_id = user.user_id if user else f"tg{payload.telegram_id}"
    guest_name = None if user else (payload.full_name or "").strip()

    if not user and not guest_name:
        return AttendOut(
            detail="Sertifikatga yoziladigan ism-familiya kerak. Botda ismingizni kiriting.",
        )

    record = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.event_id == event.id,
            AttendanceRecord.user_id == owner_id,
        )
        .first()
    )
    if not record:
        if not event.is_open:
            return AttendOut(
                event_title=event.title,
                detail="Bu tadbir yopilgan — sertifikat berish to'xtatilgan.",
            )
        record = AttendanceRecord(
            event_id=event.id,
            user_id=owner_id,
            status="present",
            method="bot",
            points_awarded=(event.points or 0) if user else 0,
            guest_name=guest_name,
            guest_telegram_id=None if user else payload.telegram_id,
        )
        db.add(record)
        db.flush()
    elif guest_name and not record.guest_name:
        record.guest_name = guest_name
        record.guest_telegram_id = payload.telegram_id

    if not record.cert_code and event.certificate_template:
        raw = secrets.token_hex(4).upper()
        record.cert_code = f"{raw[:4]}-{raw[4:]}"
        record.cert_issued_at = datetime.utcnow()

    db.commit()
    log_action(db, owner_id, "attend_via_bot", f"{event.code}", "-")

    if record.cert_code:
        return AttendOut(
            ok=True,
            event_title=event.title,
            cert_code=record.cert_code,
            image_path=f"/internal/certificate/{record.cert_code}.png",
            detail="Sertifikat tayyor.",
        )
    return AttendOut(
        ok=True,
        event_title=event.title,
        detail="Ishtirokingiz qayd etildi. Sertifikat shabloni hali yuklanmagan.",
    )


class CertificateOut(BaseModel):
    code: str
    kind: str
    title: str | None = None
    issued_at: datetime | None = None
    verify_url: str


@router.get("/certificates/{telegram_id}", response_model=list[CertificateOut], dependencies=[Guard])
def certificates(telegram_id: int, db: DbSession):
    """Foydalanuvchining barcha sertifikatlari (sayt tadbirlari + botdagilar)."""
    from app.api.v1.certificates import my_certificates

    user = _find_user(db, telegram_id)
    if not user:
        # Saytda hisobi yo'q — botdan olingan sertifikatlarini qaytaramiz
        from app.models import AttendanceEvent, AttendanceRecord

        rows = (
            db.query(AttendanceRecord, AttendanceEvent)
            .join(AttendanceEvent, AttendanceEvent.id == AttendanceRecord.event_id)
            .filter(
                AttendanceRecord.guest_telegram_id == telegram_id,
                AttendanceRecord.cert_code.isnot(None),
            )
            .order_by(AttendanceRecord.cert_issued_at.desc())
            .all()
        )
        return [
            CertificateOut(
                code=record.cert_code,
                kind="event",
                title=event.title,
                issued_at=record.cert_issued_at,
                verify_url=f"{settings.public_url}/verify/{record.cert_code}",
            )
            for record, event in rows
        ]

    return [
        CertificateOut(
            code=item.code,
            kind=item.kind,
            title=item.title,
            issued_at=item.issued_at,
            verify_url=item.verify_url,
        )
        for item in my_certificates(user=user, db=db)
    ]


# --------------------------------------------------------------- parol tiklash
class ResetIn(BaseModel):
    """Bot orqali kelgan parol tiklash so'rovi (admin tasdiqlagandan keyin)."""

    user_id: str = Field(min_length=2, max_length=64, description="Saytdagi login")
    full_name: str | None = Field(None, max_length=255)
    approved_by: int | None = Field(None, description="Tasdiqlagan adminning Telegram ID si")
    reason: str | None = Field(None, max_length=500)


class ResetOut(BaseModel):
    ok: bool = True
    user_id: str
    full_name: str | None = None
    password: str
    detail: str = "Yangi parol yaratildi"


@router.post("/password-reset", response_model=ResetOut, dependencies=[Guard])
def internal_password_reset(payload: ResetIn, db: DbSession):
    """Saytdagi parolni tiklab, yangisini qaytaradi.

    Botdagi «Parolni tiklash» so'rovini admin tasdiqlaganda chaqiriladi.
    Parol faqat bir marta — shu javobda qaytariladi va hech qayerda
    ochiq saqlanmaydi.
    """
    from app.core.security import generate_password, hash_password

    login = card_service.normalize_login(payload.user_id)
    user = (
        db.query(User).filter(User.user_id == payload.user_id.strip()).first()
        or db.query(User).filter(func.upper(User.user_id) == login).first()
    )
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bunday login saytda topilmadi")
    if not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Hisob faol emas — administratorga murojaat qiling")

    password = generate_password()
    user.password = hash_password(password)
    user.must_change_password = True
    user.failed_attempts = 0
    user.locked_until = None
    db.commit()
    # Parol tiklangach eski seanslar yopiladi
    from app.services import session_service

    session_service.revoke_all(db, user.user_id, "password")

    log_action(
        db,
        user.user_id,
        "password_reset_bot",
        f"Telegram admin: {payload.approved_by or '—'}",
        None,
    )
    return ResetOut(user_id=user.user_id, full_name=user.full_name, password=password)


@router.get("/user/{user_id}", response_model=dict, dependencies=[Guard])
def internal_user_lookup(user_id: str, db: DbSession):
    """Login bo'yicha qisqa ma'lumot — parol tiklashdan oldin tekshirish uchun."""
    login = card_service.normalize_login(user_id)
    user = (
        db.query(User).filter(User.user_id == user_id.strip()).first()
        or db.query(User).filter(func.upper(User.user_id) == login).first()
    )
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topilmadi")
    return {
        "user_id": user.user_id,
        "full_name": user.full_name,
        "role": user.role,
        "district": user.district,
        "is_active": bool(user.is_active),
    }


# -------------------------------------------- botdagi test sertifikat shabloni
class TestTemplateOut(BaseModel):
    ok: bool = True
    test_id: int
    has_own: bool = False
    template_id: int | None = None
    name: str | None = None
    detail: str = ""


def _test_template_row(db, test_id: int):
    from app.models import CertificateTemplate

    return (
        db.query(CertificateTemplate)
        .filter(CertificateTemplate.bot_test_id == test_id)
        .order_by(CertificateTemplate.id.desc())
        .first()
    )


@router.get("/test-template/{test_id}", response_model=TestTemplateOut, dependencies=[Guard])
def internal_test_template_state(test_id: int, db: DbSession):
    """Shu testga alohida shablon biriktirilganmi?"""
    row = _test_template_row(db, test_id)
    return TestTemplateOut(
        test_id=test_id,
        has_own=bool(row and row.is_active),
        template_id=row.id if row else None,
        name=row.name if row else None,
        detail="O'z shabloni bor" if row and row.is_active else "Umumiy shablon ishlatiladi",
    )


@router.post("/test-template/{test_id}", response_model=TestTemplateOut, dependencies=[Guard])
async def internal_test_template_upload(
    test_id: int,
    db: DbSession,
    title: str | None = None,
    file: UploadFile = File(...),
):
    """Botdagi testga alohida sertifikat shabloni yuklash.

    Shablon **saytda** saqlanadi: shu sababli sertifikat qayerdan
    so'ralmasin (bot yoki sayt) bir xil chiqadi va uni saytdagi
    ko'rinish tahrirchisida sozlash ham mumkin.
    """
    from app.models import CertificateTemplate
    from app.services import event_certificate

    content = await file.read()
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Fayl bo'sh")
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Shablon 15 MB dan katta")

    try:
        from PIL import Image

        Image.open(io.BytesIO(content)).verify()
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Fayl rasm emas (PNG yoki JPG kerak)")

    path = event_certificate.template_dir() / f"bot_test_{test_id}.png"
    path.write_bytes(content)

    row = _test_template_row(db, test_id)
    if row is None:
        row = CertificateTemplate(bot_test_id=test_id, kind="test", source="bot")
        db.add(row)
    row.name = (title or f"Bot testi #{test_id}")[:255]
    row.file_path = str(path)
    row.kind = "test"
    row.source = "bot"
    row.is_active = True
    db.commit()
    db.refresh(row)

    log_action(db, "bot", "test_template_uploaded", f"test {test_id}", None)
    return TestTemplateOut(
        test_id=test_id,
        has_own=True,
        template_id=row.id,
        name=row.name,
        detail="Shablon saqlandi",
    )


@router.delete("/test-template/{test_id}", response_model=TestTemplateOut, dependencies=[Guard])
def internal_test_template_delete(test_id: int, db: DbSession):
    """Testning o'z shablonini olib tashlash — umumiysiga qaytadi."""
    row = _test_template_row(db, test_id)
    if not row:
        return TestTemplateOut(test_id=test_id, has_own=False, detail="Bu testda o'z shabloni yo'q")

    try:
        path = Path(row.file_path)
        if path.exists():
            path.unlink()
    except Exception as exc:  # fayl o'chmasa ham yozuvni olib tashlaymiz
        log.warning("Shablon fayli o'chmadi: %s", exc)

    db.delete(row)
    db.commit()
    log_action(db, "bot", "test_template_removed", f"test {test_id}", None)
    return TestTemplateOut(test_id=test_id, has_own=False, detail="Umumiy shablonga qaytarildi")
