"""Sertifikatlar — sayt va bot uchun yagona nuqta.

  • `/certificates/{code}.png`  — sertifikat rasmi (ochiq, QR bilan)
  • `/certificates/{code}`      — sertifikat ma'lumoti (tekshiruv sahifasi uchun)
  • `/me/certificates`          — mening sertifikatlarim (sayt + bot)
  • `/admin/certificate-layout` — shablon ko'rinishini sozlash

Botda berilgan sertifikatlar ham shu yerda chiziladi: kod bo'yicha bot
bazasidan ma'lumot olinadi, shablon esa saytdagi kutubxonadan tanlanadi.
Shu sababli QR kod oddiy kamera bilan skanerlansa ham saytdagi tekshiruv
sahifasi ochiladi.
"""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import or_
from pydantic import BaseModel

from app.api.deps import AdminUser, CurrentUser, DbSession, client_ip
from app.core.config import settings
from app.models import (
    AttendanceEvent,
    AttendanceRecord,
    CertificateTemplate,
    Quiz,
    QuizAttempt,
    Role,
    User,
)
from app.services import bot_data, event_certificate, template_layout
from app.services.logging_service import log_action

log = logging.getLogger("certificates")
router = APIRouter(tags=["certificates"])


class CertificateInfo(BaseModel):
    code: str
    kind: str                       # event | test | volunteer
    source: str                     # site | bot
    #: Botdagi test raqami — shu testga alohida shablon biriktirilgan bo'lishi mumkin
    test_id: int | None = None
    #: Saytdagi test (yo'nalish testi) raqami
    quiz_id: int | None = None
    full_name: str | None = None
    title: str | None = None
    date_text: str | None = None
    issued_at: datetime | None = None
    score: int | None = None
    total: int | None = None
    percent: int | None = None
    image_url: str
    verify_url: str


def verify_url(code: str) -> str:
    return f"{settings.public_url}/verify/{code}"


def image_url(code: str) -> str:
    return f"{settings.API_V1_PREFIX}/certificates/{code}.png"


# --------------------------------------------------------------- ma'lumot
def find(db, code: str) -> CertificateInfo | None:
    """Kod bo'yicha sertifikat — avval saytdan, keyin botdan."""
    value = (code or "").strip().upper()
    for prefix in ("CERT_", "SERTIFIKAT_"):
        if value.startswith(prefix):
            value = value[len(prefix):]
    if not value:
        return None

    record = db.query(AttendanceRecord).filter(AttendanceRecord.cert_code == value).first()
    if record:
        event = db.query(AttendanceEvent).filter(AttendanceEvent.id == record.event_id).first()
        owner = db.query(User).filter(User.user_id == record.user_id).first()
        issued = record.cert_issued_at or datetime.utcnow()
        # Saytda hisobi bo'lmagan ishtirokchi — ismi yozuvning o'zida saqlanadi
        full_name = (owner.full_name if owner else None) or record.guest_name or record.user_id
        return CertificateInfo(
            code=value,
            kind="event",
            source="site",
            full_name=full_name,
            title=event.title if event else None,
            date_text=issued.strftime("%d.%m.%Y"),
            issued_at=record.cert_issued_at,
            image_url=image_url(value),
            verify_url=verify_url(value),
        )

    # Saytdagi yo'nalish testlari
    attempt = db.query(QuizAttempt).filter(QuizAttempt.cert_code == value).first()
    if attempt:
        quiz = db.query(Quiz).filter(Quiz.id == attempt.quiz_id).first()
        owner = db.query(User).filter(User.user_id == attempt.user_id).first()
        issued = attempt.cert_issued_at or attempt.finished_at or datetime.utcnow()
        return CertificateInfo(
            code=value,
            kind="test",
            source="site",
            quiz_id=attempt.quiz_id,
            full_name=(owner.full_name if owner else None) or attempt.user_id,
            title=quiz.title if quiz else None,
            date_text=issued.strftime("%d.%m.%Y"),
            issued_at=issued,
            score=attempt.score,
            total=attempt.total,
            percent=attempt.percent,
            image_url=image_url(value),
            verify_url=verify_url(value),
        )

    cert = bot_data.find_certificate(db, value)
    if cert:
        issued = cert.get("issued_at")
        score, total = cert.get("score"), cert.get("total")
        return CertificateInfo(
            code=value,
            kind=cert.get("kind") or "test",
            source="bot",
            test_id=int(cert["test_id"]) if cert.get("test_id") else None,
            full_name=cert.get("full_name"),
            title=cert.get("title"),
            date_text=issued.strftime("%d.%m.%Y") if isinstance(issued, datetime) else None,
            issued_at=issued if isinstance(issued, datetime) else None,
            score=score,
            total=total,
            percent=round(score / total * 100) if score is not None and total else None,
            image_url=image_url(value),
            verify_url=verify_url(value),
        )
    return None


def _template_for(db, info: CertificateInfo) -> tuple[str | None, CertificateTemplate | None]:
    """Sertifikat uchun shablon fayli va uning yozuvi (ko'rinishi bilan)."""
    rows = (
        db.query(CertificateTemplate)
        .filter(CertificateTemplate.is_active.is_(True))
        .order_by(CertificateTemplate.id)
        .all()
    )
    by_path = {row.file_path: row for row in rows}

    if info.source == "site":
        record = db.query(AttendanceRecord).filter(AttendanceRecord.cert_code == info.code).first()
        event = (
            db.query(AttendanceEvent).filter(AttendanceEvent.id == record.event_id).first()
            if record
            else None
        )
        if event and event.certificate_template and Path(event.certificate_template).exists():
            return event.certificate_template, by_path.get(event.certificate_template)

    # Saytdagi testga tanlangan shablon
    if info.quiz_id:
        quiz = db.query(Quiz).filter(Quiz.id == info.quiz_id).first()
        if quiz and quiz.template_id:
            row = next((item for item in rows if item.id == quiz.template_id), None)
            if row and Path(row.file_path).exists():
                return row.file_path, row

    # Botdagi aniq testga biriktirilgan shablon — eng ustuvor
    if info.test_id:
        for row in rows:
            if row.bot_test_id == info.test_id and Path(row.file_path).exists():
                return row.file_path, row

    # Botdagi sertifikatlar uchun kutubxonadan mos shablon.
    # Aniq testga biriktirilganlari bu yerda hisobga olinmaydi — ular
    # faqat o'z testi uchun ishlatiladi.
    for row in rows:
        if row.bot_test_id:
            continue
        if row.kind == info.kind and Path(row.file_path).exists():
            return row.file_path, row
    for row in rows:
        if not row.bot_test_id and Path(row.file_path).exists():
            return row.file_path, row
    return None, None


@router.get("/certificates/{code}.png")
def certificate_image(code: str, db: DbSession, download: bool = False):
    """Sertifikat rasmi (ochiq) — QR kodi saytdagi tekshiruvga olib boradi."""
    info = find(db, code)
    if not info:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sertifikat topilmadi")

    template, template_row = _template_for(db, info)
    if not template:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sertifikat shabloni topilmadi")

    image = event_certificate.render(
        template,
        full_name=info.full_name or "—",
        event_title=info.title or "",
        date_text=info.date_text or datetime.utcnow().strftime("%d.%m.%Y"),
        code=info.code,
        verify_url=info.verify_url,
        layout=template_layout.load_for_template(db, template_row),
    )
    if not image:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Sertifikat chizilmadi")

    disposition = "attachment" if download else "inline"
    return Response(
        content=image,
        media_type="image/png",
        headers={
            "Content-Disposition": f'{disposition}; filename="sertifikat_{info.code}.png"',
            "Cache-Control": "public, max-age=600",
        },
    )


@router.get("/certificates/{code}", response_model=CertificateInfo)
def certificate_info(code: str, db: DbSession):
    """Sertifikat ma'lumoti (ochiq)."""
    info = find(db, code)
    if not info:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sertifikat topilmadi")
    return info


# ------------------------------------------------------ mening sertifikatlarim
class MyCertificate(BaseModel):
    code: str
    kind: str
    title: str | None = None
    issued_at: datetime | None = None
    score: int | None = None
    total: int | None = None
    percent: int | None = None
    image_url: str
    verify_url: str


def _telegram_of(db, user) -> int | None:
    """Telegram hisobi: bog'langan bo'lsa — o'sha, bo'lmasa telefon orqali topamiz."""
    if user.telegram_id:
        return user.telegram_id

    from app.api.v1.bot_profile import phone_key

    found = bot_data.find_by_phone(db, phone_key(user.phone))
    if found and found.get("telegram_id"):
        # Topilgan bog'lanishni saqlab qo'yamiz — keyingi safar tez bo'ladi
        user.telegram_id = int(found["telegram_id"])
        db.commit()
        return user.telegram_id
    return None


@router.get("/me/certificates", response_model=list[MyCertificate])
def my_certificates(user: CurrentUser, db: DbSession):
    """Foydalanuvchining barcha sertifikatlari: saytdagi tadbirlar + botdagilar."""
    items: list[MyCertificate] = []
    telegram_id = _telegram_of(db, user)

    # Sayt tadbirlari: o'z hisobiga va (bog'langan bo'lsa) botdan mehmon
    # sifatida olingan sertifikatlar ham shu yerda ko'rinadi
    owners = [user.user_id]
    if telegram_id:
        owners.append(f"tg{telegram_id}")

    rows = (
        db.query(AttendanceRecord, AttendanceEvent)
        .join(AttendanceEvent, AttendanceEvent.id == AttendanceRecord.event_id)
        .filter(
            or_(
                AttendanceRecord.user_id.in_(owners),
                AttendanceRecord.guest_telegram_id == (telegram_id or -1),
            ),
            AttendanceRecord.cert_code.isnot(None),
        )
        .all()
    )
    for record, event in rows:
        items.append(
            MyCertificate(
                code=record.cert_code,
                kind="event",
                title=event.title,
                issued_at=record.cert_issued_at,
                image_url=image_url(record.cert_code),
                verify_url=verify_url(record.cert_code),
            )
        )

    # Saytdagi yo'nalish testlari bo'yicha sertifikatlar
    quiz_titles = {row.id: row.title for row in db.query(Quiz).all()}
    for row in (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.user_id, QuizAttempt.cert_code.isnot(None))
        .all()
    ):
        items.append(
            MyCertificate(
                code=row.cert_code,
                kind="test",
                title=quiz_titles.get(row.quiz_id),
                issued_at=row.cert_issued_at or row.finished_at,
                score=row.score,
                total=row.total,
                percent=row.percent,
                image_url=image_url(row.cert_code),
                verify_url=verify_url(row.cert_code),
            )
        )

    if telegram_id:
        for row in bot_data.test_certificates(db, telegram_id):
            score, total = row.get("score") or 0, row.get("total") or 0
            items.append(
                MyCertificate(
                    code=row["cert_code"],
                    kind="test",
                    title=row.get("test_title"),
                    issued_at=row.get("finished_at"),
                    score=score,
                    total=total,
                    percent=round(score / total * 100) if total else None,
                    image_url=image_url(row["cert_code"]),
                    verify_url=verify_url(row["cert_code"]),
                )
            )
        for row in bot_data.volunteer_certificates(db, telegram_id):
            items.append(
                MyCertificate(
                    code=row["cert_code"],
                    kind="volunteer",
                    title=row.get("event_title"),
                    issued_at=row.get("issued_at"),
                    image_url=image_url(row["cert_code"]),
                    verify_url=verify_url(row["cert_code"]),
                )
            )

    # Bir kod ikki marta chiqmasin (sayt + bot ro'yxatlari kesishishi mumkin)
    unique: dict[str, MyCertificate] = {}
    for item in items:
        unique.setdefault(item.code, item)

    result = list(unique.values())
    result.sort(key=lambda item: item.issued_at or datetime.min, reverse=True)
    return result


@router.delete("/me/certificates/{code}", response_model=dict)
def delete_my_certificate(code: str, user: CurrentUser, db: DbSession, request: Request):
    """Sertifikatni butunlay o'chirish.

    O'chirilgan sertifikat bazadan yo'qoladi: kabinetda ham, botda ham
    ko'rinmaydi va `/verify` da topilmaydi. Faqat **egasi** yoki bosh
    koordinator o'chira oladi.
    """
    value = (code or "").strip().upper()
    info = find(db, value)
    if not info:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sertifikat topilmadi")

    is_owner = False

    # 1) Saytdagi tadbir sertifikati
    record = db.query(AttendanceRecord).filter(AttendanceRecord.cert_code == value).first()
    if record:
        is_owner = record.user_id == user.user_id
        if not (is_owner or user.role == Role.SUPERADMIN):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu sertifikat sizniki emas")
        record.cert_code = None
        record.cert_issued_at = None
        db.commit()
        log_action(db, user.user_id, "certificate_deleted", value, client_ip(request))
        return {"detail": "Sertifikat o'chirildi", "code": value, "source": "site"}

    # 2) Botdagi sertifikat — egasini telegram_id bo'yicha aniqlaymiz
    owner_ids = {
        row.get("cert_code"): row
        for row in (
            bot_data.test_certificates(db, user.telegram_id)
            + bot_data.volunteer_certificates(db, user.telegram_id)
        )
        if user.telegram_id
    }
    is_owner = value in {key.upper() for key in owner_ids if key}
    if not (is_owner or user.role == Role.SUPERADMIN):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu sertifikat sizniki emas")

    kind = bot_data.delete_certificate(db, value)
    if not kind:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sertifikat topilmadi")

    log_action(db, user.user_id, "certificate_deleted", f"{value} ({kind})", client_ip(request))
    return {"detail": "Sertifikat o'chirildi", "code": value, "source": "bot"}


# ------------------------------------------------------ shablon ko'rinishi
class LayoutIn(BaseModel):
    layout: dict


@router.get("/admin/certificate-layout", response_model=dict)
def get_layout(admin: AdminUser, db: DbSession):
    """Sertifikat shablonining joriy sozlamasi."""
    return {"layout": template_layout.load(db), "default": template_layout.CERTIFICATE_DEFAULT}


@router.put("/admin/certificate-layout", response_model=dict)
def update_layout(payload: LayoutIn, admin: AdminUser, db: DbSession, request: Request):
    """Sertifikat ko'rinishini saqlash (matn, rang, shrift, joylashuv)."""
    if admin.role not in (Role.SUPERADMIN, Role.CONTENT):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    merged = template_layout.save(db, payload.layout)
    log_action(db, admin.user_id, "certificate_layout_saved", "", client_ip(request))
    return {"layout": merged, "detail": "Sertifikat ko'rinishi saqlandi"}


@router.post("/admin/certificate-layout/reset", response_model=dict)
def reset_layout(admin: AdminUser, db: DbSession):
    """Standart ko'rinishga qaytarish."""
    if admin.role not in (Role.SUPERADMIN, Role.CONTENT):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    return {"layout": template_layout.reset(db), "detail": "Standart ko'rinish tiklandi"}


@router.post("/admin/certificate-layout/preview.png")
def preview_layout(payload: LayoutIn, admin: AdminUser, db: DbSession, template_id: int | None = None):
    """Sozlamani saqlamasdan namunaviy sertifikatda ko'rish."""
    rows = (
        db.query(CertificateTemplate)
        .filter(CertificateTemplate.is_active.is_(True))
        .order_by(CertificateTemplate.id)
        .all()
    )
    chosen = None
    for row in rows:
        if template_id and row.id != template_id:
            continue
        if Path(row.file_path).exists():
            chosen = row
            break
    if not chosen:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shablon topilmadi")

    image = event_certificate.render(
        chosen.file_path,
        full_name="Baxodirov Baxtiyor Shuhrat o‘g‘li",
        event_title=chosen.name or "Yoshlar front-ofisi tadbiri",
        date_text=datetime.utcnow().strftime("%d.%m.%Y"),
        code="NAMUNA-2026",
        verify_url=verify_url("NAMUNA-2026"),
        layout=template_layout._merge(template_layout.CERTIFICATE_DEFAULT, payload.layout),
    )
    if not image:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Namuna chizilmadi")
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "no-store"})

# ------------------------------------------- shablonga xos ko'rinish (tahrirchi)
class TemplateLayoutOut(BaseModel):
    template_id: int
    name: str
    kind: str
    source: str
    #: Shablon rasmi (tahrirchi shu ustida ishlaydi)
    image_url: str
    width: int
    height: int
    #: Shu shablonning ko'rinishi
    layout: dict
    #: Umumiy (standart) ko'rinish — «qaytarish» uchun
    default: dict
    #: Bu shablon o'z sozlamasiga egami
    custom: bool
    fonts: list[dict]


def _template_or_404(db, template_id: int) -> CertificateTemplate:
    row = db.query(CertificateTemplate).filter(CertificateTemplate.id == template_id).first()
    if not row or not Path(row.file_path).exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shablon topilmadi")
    return row


def _image_size(path: str) -> tuple[int, int]:
    from PIL import Image

    with Image.open(path) as image:
        return image.size


@router.get("/admin/fonts", response_model=list[dict])
def list_fonts(admin: AdminUser):
    """Sertifikatda ishlatish mumkin bo'lgan shriftlar."""
    return template_layout.fonts()


@router.get("/admin/certificate-templates/{template_id}/layout", response_model=TemplateLayoutOut)
def template_layout_get(template_id: int, admin: AdminUser, db: DbSession):
    """Shablonning ko'rinishi va tahrirlash uchun kerakli ma'lumot."""
    row = _template_or_404(db, template_id)
    width, height = _image_size(row.file_path)
    return TemplateLayoutOut(
        template_id=row.id,
        name=row.name,
        kind=row.kind,
        source=row.source,
        image_url=f"{settings.API_V1_PREFIX}/admin/certificate-templates/{row.id}/raw.png",
        width=width,
        height=height,
        layout=template_layout.load_for_template(db, row),
        default=template_layout.load(db),
        custom=bool(row.layout),
        fonts=template_layout.fonts(),
    )


@router.put("/admin/certificate-templates/{template_id}/layout", response_model=dict)
def template_layout_put(
    template_id: int, payload: LayoutIn, admin: AdminUser, db: DbSession, request: Request
):
    """Shablon ko'rinishini saqlash (faqat shu shablon uchun)."""
    if admin.role not in (Role.SUPERADMIN, Role.CONTENT):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    row = _template_or_404(db, template_id)
    merged = template_layout.save_for_template(db, row, payload.layout)
    log_action(db, admin.user_id, "template_layout_saved", row.name, client_ip(request))
    return {"layout": merged, "detail": f"«{row.name}» ko'rinishi saqlandi"}


@router.post("/admin/certificate-templates/{template_id}/layout/reset", response_model=dict)
def template_layout_reset(template_id: int, admin: AdminUser, db: DbSession):
    """Shablonni umumiy ko'rinishga qaytarish."""
    if admin.role not in (Role.SUPERADMIN, Role.CONTENT):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    row = _template_or_404(db, template_id)
    return {
        "layout": template_layout.reset_template(db, row),
        "detail": "Umumiy ko'rinish tiklandi",
    }


@router.get("/admin/certificate-templates/{template_id}/raw.png")
def template_raw(template_id: int, admin: AdminUser, db: DbSession):
    """Shablonning toza rasmi — tahrirchi fonida turadi."""
    row = _template_or_404(db, template_id)
    return Response(
        content=Path(row.file_path).read_bytes(),
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.post("/admin/certificate-templates/{template_id}/render.png")
def template_render(
    template_id: int,
    payload: LayoutIn,
    admin: AdminUser,
    db: DbSession,
    name: str | None = None,
    title: str | None = None,
):
    """Berilgan ko'rinish bilan namunaviy sertifikat (saqlanmaydi).

    Tahrirchi har bir o'zgarishdan keyin shu manzilni chaqiradi — natija
    darhol ko'rinadi.
    """
    row = _template_or_404(db, template_id)
    image = event_certificate.render(
        row.file_path,
        full_name=name or "Baxodirov Baxtiyor Shuhrat o‘g‘li",
        event_title=title or row.name or "Yoshlar front-ofisi tadbiri",
        date_text=datetime.utcnow().strftime("%d.%m.%Y"),
        code="NAMUNA-2026",
        verify_url=verify_url("NAMUNA-2026"),
        layout=template_layout._merge(template_layout.load(db), payload.layout),
    )
    if not image:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Namuna chizilmadi")
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "no-store"})
