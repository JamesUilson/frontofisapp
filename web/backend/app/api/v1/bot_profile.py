"""Profil: a'zolik guvohnomasi va sertifikatlar (Telegram botdagi ma'lumotlar).

Bot va sayt bitta bazadan ishlaydi — shu sababli botda olingan guvohnoma va
sertifikatlar shu yerda ham darhol ko'rinadi.
"""
from __future__ import annotations

import re
from datetime import datetime

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.schemas.common import Message
from app.services import bot_data, card_service, membership_card, verify_token
from app.services.logging_service import log_action
from app.utils.regions import region_name

router = APIRouter(tags=["profile:bot"])


# ------------------------------------------------------------------ sxemalar
class CardOut(BaseModel):
    card_id: str
    #: Guvohnomada yozilgan ID: hudud kodi + login (masalan 011212)
    number: str | None = None
    serial: str | None = None
    last_name: str | None = None
    first_name: str | None = None
    middle_name: str | None = None
    full_name: str | None = None
    region: str | None = None
    region_code: str | None = None
    position: str | None = None
    phone: str | None = None
    issued_date: str | None = None
    expires_date: str | None = None
    front_url: str
    back_url: str
    #: Ochiq tekshiruv kodi (imzolangan) — /verify/{verify_code}
    verify_code: str | None = None


class CertificateOut(BaseModel):
    kind: str                      # test | volunteer
    code: str
    title: str | None = None
    score: int | None = None
    total: int | None = None
    percent: int | None = None
    issued_at: datetime | None = None


class BotProfileOut(BaseModel):
    linked: bool
    telegram_id: int | None = None
    bot_name: str | None = None
    card: CardOut | None = None
    certificates: list[CertificateOut] = []
    attempts: int = 0
    front_member: dict | None = None
    data_available: bool = True
    #: 3×4 rasm yuklanganmi — guvohnoma rasmi shunga bog'liq
    has_photo: bool = False
    #: Rotatsiyada tushirilgan hisob — guvohnoma va maqolalar muzlatilgan
    frozen: bool = False


class LinkIn(BaseModel):
    phone: str = Field(min_length=7, max_length=32)


def phone_key(phone: str | None) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-9:] if len(digits) >= 9 else ""


def _card_out(row: dict) -> CardOut:
    parts = [row.get("last_name"), row.get("first_name"), row.get("middle_name")]
    return CardOut(
        card_id=row["card_id"],
        number=membership_card.card_number(row),
        serial=row.get("serial"),
        last_name=row.get("last_name"),
        first_name=row.get("first_name"),
        middle_name=row.get("middle_name"),
        full_name=" ".join(part for part in parts if part),
        region=row.get("region"),
        region_code=row.get("region_code"),
        position=membership_card.position_text(row.get("position")),
        phone=row.get("phone"),
        issued_date=row.get("issued_date"),
        expires_date=row.get("expires_date") or membership_card.EXPIRE_DATE,
        front_url=f"{settings.API_V1_PREFIX}/me/card/front.png",
        back_url=f"{settings.API_V1_PREFIX}/me/card/back.png",
        verify_code=card_service.verify_code(row["card_id"]),
    )


def _certificates(db, telegram_id: int) -> list[CertificateOut]:
    items: list[CertificateOut] = []

    for row in bot_data.test_certificates(db, telegram_id):
        score, total = row.get("score") or 0, row.get("total") or 0
        items.append(
            CertificateOut(
                kind="test",
                code=row["cert_code"],
                title=row.get("test_title"),
                score=score,
                total=total,
                percent=round(score / total * 100) if total else None,
                issued_at=row.get("finished_at"),
            )
        )

    for row in bot_data.volunteer_certificates(db, telegram_id):
        items.append(
            CertificateOut(
                kind="volunteer",
                code=row["cert_code"],
                title=row.get("event_title"),
                issued_at=row.get("issued_at"),
            )
        )

    items.sort(key=lambda item: item.issued_at or datetime.min, reverse=True)
    return items


def _site_card_out(card) -> CardOut:
    """Sayt guvohnomasi (koordinator uchun avtomatik rasmiylashtirilgan)."""
    return _card_out(card_service.as_dict(card))


def _site_certificates(db, user) -> list[CertificateOut]:
    """Saytdagi tadbirlar uchun berilgan sertifikatlar."""
    from app.models import AttendanceEvent, AttendanceRecord

    rows = (
        db.query(AttendanceRecord, AttendanceEvent)
        .join(AttendanceEvent, AttendanceEvent.id == AttendanceRecord.event_id)
        .filter(
            AttendanceRecord.user_id == user.user_id,
            AttendanceRecord.cert_code.isnot(None),
        )
        .order_by(AttendanceRecord.cert_issued_at.desc())
        .all()
    )
    return [
        CertificateOut(
            kind="event",
            code=record.cert_code,
            title=event.title,
            issued_at=record.cert_issued_at,
        )
        for record, event in rows
    ]


# -------------------------------------------------------------------- profil
@router.get("/me/bot-profile", response_model=BotProfileOut)
def bot_profile(user: CurrentUser, db: DbSession):
    """Guvohnoma, sertifikatlar va bot profili."""
    if user.is_frozen:
        # Rotatsiyada tushirilgan hisob — guvohnoma muzlatilgan
        return BotProfileOut(linked=False, data_available=False, frozen=True)

    # Guvohnoma sayt hisobidan avtomatik rasmiylashtiriladi (koordinator bo'lsa)
    site_card = card_service.ensure_card(db, user)
    card_out = _site_card_out(site_card) if site_card else None
    has_photo = bool(card_service.photo_bytes(user.user_id, site_card.card_id if site_card else None))

    if not bot_data.available(db):
        return BotProfileOut(
            linked=bool(user.telegram_id),
            telegram_id=user.telegram_id,
            data_available=False,
            card=card_out,
            has_photo=has_photo,
            certificates=_site_certificates(db, user),
        )

    telegram_id = user.telegram_id
    if not telegram_id:
        # Telefon raqami bo'yicha avtomatik topishga urinamiz
        found = bot_data.find_by_phone(db, phone_key(user.phone))
        if found:
            telegram_id = int(found["telegram_id"])
            user.telegram_id = telegram_id
            db.commit()

    if not telegram_id:
        return BotProfileOut(
            linked=False,
            card=card_out,
            has_photo=has_photo,
            certificates=_site_certificates(db, user),
        )

    profile = bot_data.bot_user(db, telegram_id)
    if not card_out:
        # Saytda koordinator emas — botdagi eski guvohnomasi bo'lsa ko'rsatamiz
        card_row = bot_data.card_by_telegram(db, telegram_id)
        card_out = _card_out(card_row) if card_row else None

    return BotProfileOut(
        linked=True,
        telegram_id=telegram_id,
        bot_name=(profile or {}).get("full_name"),
        card=card_out,
        has_photo=has_photo,
        certificates=_site_certificates(db, user) + _certificates(db, telegram_id),
        attempts=len(bot_data.test_results(db, telegram_id)),
        front_member=bot_data.front_member(db, telegram_id),
    )


@router.post("/me/link-telegram", response_model=Message)
def link_telegram(payload: LinkIn, user: CurrentUser, db: DbSession):
    """Telefon raqami orqali Telegram hisobini bog'lash."""
    key = phone_key(payload.phone)
    if not key:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Telefon raqami noto'g'ri")

    found = bot_data.find_by_phone(db, key)
    if not found:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Bu raqam bilan botda ro'yxatdan o'tilmagan. Avval botga /start yuboring",
        )

    taken = db.execute(
        __import__("sqlalchemy").text(
            "SELECT user_id FROM users WHERE telegram_id = :tid AND user_id <> :uid"
        ),
        {"tid": int(found["telegram_id"]), "uid": user.user_id},
    ).first()
    if taken:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu Telegram hisobi boshqa foydalanuvchiga bog'langan")

    user.telegram_id = int(found["telegram_id"])
    if not user.phone:
        user.phone = payload.phone
    db.commit()
    log_action(db, user.user_id, "telegram_linked", str(user.telegram_id), "-")
    return Message(detail="Telegram hisobi bog'landi")


# --------------------------------------------------------- guvohnoma rasmi
def _card_signature(row: dict, photo: bytes | None) -> str:
    """Guvohnoma mazmunining qisqa izi — o'zgarsa, kesh yangilanadi."""
    import hashlib

    parts = [
        # Chizish usuli o'zgarsa (dizayn tuzatildi) — hamma guvohnoma yangidan chiziladi
        membership_card.render_version(),
        str(row.get("region_code") or ""),
        str(row.get("role") or ""),
        str(row.get("card_id") or ""),
        str(row.get("last_name") or ""),
        str(row.get("first_name") or ""),
        str(row.get("middle_name") or ""),
        str(row.get("position") or ""),
        str(row.get("region") or ""),
        str(row.get("issued_date") or ""),
        str(row.get("expires_date") or ""),
        str(len(photo or b"")),
        # QR manzili (imzo) o'zgarsa — guvohnoma qayta chiziladi
        card_service.verify_url(str(row.get("card_id") or "")),
    ]
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:16]


def _cached_card(row: dict, photo: bytes | None, side: str) -> bytes | None:
    """Chizilgan guvohnomani diskda saqlab turadi.

    Pillow bilan chizish sekin — har safar qayta chizilsa sahifa uzoq
    yuklanadi. Shu sababli natija `static/uploads/cards/` papkasida
    saqlanadi va faqat ma'lumot o'zgarganda qaytadan chiziladi.
    """
    signature = _card_signature(row, photo)
    folder = settings.UPLOAD_DIR / "cards"
    folder.mkdir(parents=True, exist_ok=True)

    cached = folder / f"{row.get('card_id')}-{signature}-{side}.png"
    if cached.exists():
        try:
            return cached.read_bytes()
        except OSError:                                      # pragma: no cover
            pass

    front, back = membership_card.render(
        row,
        photo_bytes=photo,
        verify_url=card_service.verify_url(row["card_id"]),
    )
    # Ikkala tomonni birdan saqlaymiz — ikkinchisi darhol tayyor bo'ladi
    for name, data in (("front", front), ("back", back)):
        if data:
            try:
                (folder / f"{row.get('card_id')}-{signature}-{name}.png").write_bytes(data)
            except OSError:                                  # pragma: no cover
                pass

    # Eski imzoli nusxalarni tozalaymiz
    try:
        for old_file in folder.glob(f"{row.get('card_id')}-*.png"):
            if signature not in old_file.name:
                old_file.unlink(missing_ok=True)
    except OSError:                                          # pragma: no cover
        pass

    return front if side == "front" else back


@router.get("/me/card/{side}.png")
def card_image(side: str, user: CurrentUser, db: DbSession):
    """Guvohnomaning old yoki orqa tomoni — botdagi bilan bir xil PNG."""
    if side not in ("front", "back"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Noto'g'ri tomon")
    if user.is_frozen:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Guvohnoma muzlatilgan")

    # Saytdagi koordinator guvohnomasi (asosiy manba)
    card = card_service.ensure_card(db, user)
    if card:
        row = card_service.as_dict(card)
        photo = card_service.photo_bytes(user.user_id, card.card_id)
        if not photo:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Avval 3×4 rasmingizni yuklang — guvohnoma shundan keyin chiqadi",
            )
    else:
        # Botdagi eski guvohnoma (koordinator bo'lmaganlar uchun)
        if not user.telegram_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Guvohnoma topilmadi")
        row = bot_data.card_by_telegram(db, user.telegram_id)
        if not row:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Guvohnoma topilmadi")
        photo = card_service.photo_bytes(user.user_id, row["card_id"])

    image = _cached_card(row, photo, side)
    if not image:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Guvohnoma shabloni topilmadi")

    return Response(
        content=image,
        media_type="image/png",
        headers={
            "Content-Disposition": f'inline; filename="guvohnoma_{row["card_id"]}_{side}.png"',
            # Manzil hamma uchun bir xil (/me/card/...) — brauzer keshida saqlanmasin,
            # aks holda boshqa hisobga kirganda oldingi odamning guvohnomasi chiqadi.
            # Tezlik serverdagi tayyor PNG keshi hisobiga saqlanadi.
            "Cache-Control": "no-store, private",
            "Vary": "Authorization",
            "ETag": f'"{_card_signature(row, photo)}"',
        },
    )


# ------------------------------------------------------- ochiq tekshiruv
class VerifyOut(BaseModel):
    valid: bool
    kind: str | None = None            # card | test | volunteer | event | document
    #: Ma'lumot qayerdan olingan: site | bot
    source: str | None = None
    code: str | None = None
    #: Sertifikat rasmi (bo'lsa) — tekshiruv sahifasida ko'rsatiladi
    image_url: str | None = None
    #: Qo'shimcha izoh (masalan, guvohnoma bekor qilingan bo'lsa)
    note: str | None = None
    full_name: str | None = None
    title: str | None = None
    region: str | None = None
    position: str | None = None
    card_id: str | None = None
    serial: str | None = None
    issued_date: str | None = None
    expires_date: str | None = None
    score: int | None = None
    total: int | None = None
    percent: int | None = None
    issued_at: datetime | None = None
    #: Imzosiz (faqat raqam) so'rov — ma'lumot qisqartirilgan
    limited: bool = False


#: Imzosiz kod bilan tekshirilganda ko'rsatiladigan izoh
LIMITED_NOTE = (
    "Qisqartirilgan ma'lumot. To'liq tekshirish uchun hujjatdagi QR kodni skanerlang."
)


@router.get("/verify/{code}", response_model=VerifyOut)
def verify(code: str, db: DbSession):
    """Guvohnoma yoki sertifikatni kod bo'yicha tekshirish (ochiq).

    QR kodlar turlicha bo'lishi mumkin:
      • saytdagi yangi QR    → /verify/030147
      • botdagi eski QR      → t.me/bot?start=guv_030147  yoki  ?start=cert_ABC123
    Shu sababli `guv_` va `cert_` prefikslari ham qabul qilinadi.
    """
    value = (code or "").strip()
    for prefix in ("guv_", "cert_", "card_", "sertifikat_"):
        if value.lower().startswith(prefix):
            value = value[len(prefix):]
            break
    # QR kodda raqam imzo bilan keladi: «1125.K7Q2M9XA4BCD»
    value, signature = verify_token.split(value)
    if not value:
        return VerifyOut(valid=False)

    # -------------------------------------------- volontyor bedjigi (VL-0001)
    from app.api.v1.event_registration import badge_label, date_text, parse_badge

    badge_no = parse_badge(value)
    if badge_no:
        from app.models import Event as CmsEvent, EventApplication, EventForm

        application = db.query(EventApplication).filter(EventApplication.badge_no == badge_no).first()
        if application:
            event = db.query(CmsEvent).filter(CmsEvent.id == application.event_id).first()
            form = db.query(EventForm).filter(EventForm.event_id == application.event_id).first()
            approved = application.status == "approved"
            label = badge_label(application.badge_no)
            if not verify_token.check("badge", label or "", signature):
                # Bedjik raqami ketma-ket — imzosiz so'rovga shaxsiy ma'lumot berilmaydi
                return VerifyOut(
                    valid=approved,
                    kind="badge",
                    source="site",
                    code=label,
                    full_name=verify_token.mask_name(
                        " ".join(part for part in (application.last_name, application.first_name) if part)
                    ),
                    title=f"Volontyor bedjigi — {event.title_uz}" if event else "Volontyor bedjigi",
                    limited=True,
                    note=LIMITED_NOTE if approved else "Ariza bekor qilingan",
                )
            return VerifyOut(
                valid=approved,
                kind="badge",
                source="site",
                code=badge_label(application.badge_no),
                full_name=" ".join(
                    part for part in (application.last_name, application.first_name, application.middle_name) if part
                ),
                title=f"Volontyor bedjigi — {event.title_uz}" if event else "Volontyor bedjigi",
                region=region_name(application.region_code) if application.region_code else None,
                issued_date=date_text(event, form.badge_date if form else None) if event else None,
                note=None if approved else "Ariza bekor qilingan",
            )

    # ------------------------------------------------------------ guvohnoma
    # Guvohnoma raqami — koordinatorning login raqami (harfli ham bo'lishi mumkin)
    if 3 <= len(card_service.normalize_login(value)) <= 32:
        row = card_service.find_card(db, value)
        if row:
            parts = [row.get("last_name"), row.get("first_name"), row.get("middle_name")]
            active = row.get("is_active", True)
            if not verify_token.check("card", str(row.get("card_id") or ""), signature):
                # Guvohnoma raqami = login (ketma-ket). Imzosiz so'rovga faqat
                # haqiqiyligi va ism bosh harflari — lavozim/hudud/seriya yo'q.
                return VerifyOut(
                    valid=bool(active),
                    kind="card",
                    source=row.get("source"),
                    full_name=verify_token.mask_name(" ".join(part for part in parts if part)),
                    card_id=membership_card.card_number(row),
                    expires_date=row.get("expires_date") or membership_card.EXPIRE_DATE,
                    limited=True,
                    note=LIMITED_NOTE if active else (row.get("revoked_reason") or "Guvohnoma bekor qilingan"),
                )
            return VerifyOut(
                valid=bool(active),
                kind="card",
                source=row.get("source"),
                full_name=" ".join(part for part in parts if part),
                region=row.get("region"),
                position=membership_card.position_text(row.get("position")),
                card_id=membership_card.card_number(row),
                serial=row.get("serial"),
                issued_date=row.get("issued_date"),
                expires_date=row.get("expires_date") or membership_card.EXPIRE_DATE,
                note=None if active else (row.get("revoked_reason") or "Guvohnoma bekor qilingan"),
            )

    # ------------------------------------------------- rasmiy hujjat (ariza)
    # Tasdiq kodi «VD» bilan boshlanadi — ijro.gov.uz tartibidagi hujjat
    if value.upper().startswith("VD"):
        from app.models import OfficialDocument

        document = (
            db.query(OfficialDocument)
            .filter(
                OfficialDocument.verify_code == value.upper(),
                OfficialDocument.is_active.is_(True),
            )
            .first()
        )
        if document:
            from app.models import User as DocUser

            owner = db.query(DocUser).filter(DocUser.user_id == document.user_id).first()
            approved = document.status == "approved"
            return VerifyOut(
                valid=approved,
                kind="document",
                source="site",
                code=document.verify_code,
                full_name=owner.full_name if owner else None,
                title=document.subject,
                position=document.signed_position,
                serial=document.doc_number,
                issued_date=(
                    document.signed_at.strftime("%d.%m.%Y") if document.signed_at else None
                ),
                note=None if approved else "Hujjat hali tasdiqlanmagan",
            )

    # ------------------------------------- «oyning eng faol koordinatori»
    if value.upper().startswith("FK"):
        from app.models import TopAward

        award = db.query(TopAward).filter(TopAward.code == value.upper()).first()
        if award:
            from app.api.v1.top_coordinators import _period_label, _snapshot

            category = (_snapshot(award) or None)
            return VerifyOut(
                valid=True,
                kind="award",
                source="site",
                code=award.code,
                full_name=award.full_name,
                region=award.region,
                title=f"{category.category if category and category.category else 'Oyning eng faol koordinatori'}"
                f" — {_period_label(award.month)}",
                issued_at=award.created_at,
            )

    # ------------------------------------------- saytdagi yo'nalish testlari
    from app.models import Quiz, QuizAttempt, User as SiteUser

    attempt = (
        db.query(QuizAttempt).filter(QuizAttempt.cert_code == value.upper()).first()
    )
    if attempt:
        quiz = db.query(Quiz).filter(Quiz.id == attempt.quiz_id).first()
        owner = db.query(SiteUser).filter(SiteUser.user_id == attempt.user_id).first()
        return VerifyOut(
            valid=True,
            kind="test",
            source="site",
            code=attempt.cert_code,
            full_name=(owner.full_name if owner else None) or attempt.user_id,
            title=quiz.title if quiz else None,
            score=attempt.score,
            total=attempt.total,
            percent=attempt.percent,
            issued_at=attempt.cert_issued_at or attempt.finished_at,
            image_url=f"{settings.API_V1_PREFIX}/certificates/{attempt.cert_code}.png",
        )

    # -------------------------------------------- saytdagi tadbir sertifikati
    from app.models import AttendanceEvent, AttendanceRecord

    record = (
        db.query(AttendanceRecord).filter(AttendanceRecord.cert_code == value.upper()).first()
    )
    if record:
        event = db.query(AttendanceEvent).filter(AttendanceEvent.id == record.event_id).first()
        owner = db.query(SiteUser).filter(SiteUser.user_id == record.user_id).first()
        return VerifyOut(
            valid=True,
            kind="event",
            source="site",
            code=record.cert_code,
            full_name=(owner.full_name if owner else None) or record.guest_name or record.user_id,
            title=event.title if event else None,
            region=event.region_code if event else None,
            issued_at=record.cert_issued_at,
            image_url=f"{settings.API_V1_PREFIX}/certificates/{record.cert_code}.png",
        )

    # --------------------------------------------- botdagi sertifikatlar
    cert = bot_data.find_certificate(db, value)
    if cert:
        score, total = cert.get("score"), cert.get("total")
        return VerifyOut(
            valid=True,
            kind=cert["kind"],
            source="bot",
            code=value.upper(),
            full_name=cert.get("full_name"),
            title=cert.get("title"),
            score=score,
            total=total,
            percent=round(score / total * 100) if score is not None and total else None,
            issued_at=cert.get("issued_at"),
            image_url=f"{settings.API_V1_PREFIX}/certificates/{value.upper()}.png",
        )

    return VerifyOut(valid=False)
