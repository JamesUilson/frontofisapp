"""Tadbir sertifikatlari: shablon, ruxsat so'rovi va sertifikat berish.

Qoidalar:

  • Shablonni **faqat bosh koordinator (debugger)** yuklay oladi
  • Hududiy koordinator o'z tadbiri uchun **ruxsat so'raydi** — bosh
    koordinator tasdiqlagach shablon yuklashi mumkin bo'ladi
  • Sertifikat faqat tadbirda qatnashgan (keldi/kechikdi) a'zolarga beriladi
  • Har bir sertifikatning kodi bor va u ochiq sahifada tekshiriladi
"""
from __future__ import annotations

import secrets
from datetime import datetime

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession, SuperAdminUser, client_ip
from app.api.scope import in_scope, is_global
from app.api.v1.attendance import can_manage_events
from app.models import (
    AttendanceEvent,
    AttendanceRecord,
    CertificateRequest,
    CertificateTemplate,
    Role,
    User,
)
from app.schemas.common import Message
from app.services import event_certificate
from app.services.logging_service import log_action, notify

router = APIRouter(tags=["attendance:certificates"])

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_TEMPLATE_MB = 10


# ------------------------------------------------------------------ sxemalar
class RequestIn(BaseModel):
    comment: str | None = Field(None, max_length=1000)


class DecisionIn(BaseModel):
    approve: bool
    note: str | None = Field(None, max_length=1000)
    #: Tasdiqlashda beriladigan sertifikat shabloni
    template_id: int | None = None


class TemplateOut(BaseModel):
    id: int
    name: str
    kind: str
    source: str
    description: str | None = None
    created_by: str | None = None
    created_at: datetime
    preview_url: str
    used_by_events: int = 0


class RequestOut(BaseModel):
    id: int
    event_code: str
    template_id: int | None = None
    template_name: str | None = None
    event_title: str | None = None
    requested_by: str
    requester_name: str | None = None
    region_code: str | None = None
    region_name: str | None = None
    comment: str | None = None
    status: str
    decided_by: str | None = None
    decision_note: str | None = None
    decided_at: datetime | None = None
    created_at: datetime
    participants: int = 0


class IssueOut(BaseModel):
    issued: int
    skipped: int
    detail: str


class MyCertificateOut(BaseModel):
    code: str
    event_title: str
    issued_at: datetime | None = None
    image_url: str


def _event(db, code: str) -> AttendanceEvent:
    row = db.query(AttendanceEvent).filter(AttendanceEvent.code == code.upper()).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    return row


def _can_touch(user: User, event: AttendanceEvent) -> bool:
    if is_global(user):
        return True
    if event.created_by == user.user_id:
        return True
    if user.role in (Role.ADMIN, Role.REPUBLIC):
        return in_scope(user, event.region_code)
    return False


def _request_out(db, row: CertificateRequest) -> RequestOut:
    from app.utils.regions import region_name

    event = db.query(AttendanceEvent).filter(AttendanceEvent.id == row.event_id).first()
    requester = db.query(User).filter(User.user_id == row.requested_by).first()
    participants = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.event_id == row.event_id, AttendanceRecord.status.in_(["present", "late"]))
        .count()
    )
    template = (
        db.query(CertificateTemplate).filter(CertificateTemplate.id == row.template_id).first()
        if row.template_id
        else None
    )
    return RequestOut(
        id=row.id,
        event_code=row.event_code,
        template_id=row.template_id,
        template_name=template.name if template else None,
        event_title=event.title if event else None,
        requested_by=row.requested_by,
        requester_name=requester.full_name if requester else None,
        region_code=row.region_code,
        region_name=region_name(row.region_code),
        comment=row.comment,
        status=row.status,
        decided_by=row.decided_by,
        decision_note=row.decision_note,
        decided_at=row.decided_at,
        created_at=row.created_at,
        participants=participants,
    )


# --------------------------------------------------------------- ruxsat so'rovi
@router.post("/attendance/events/{code}/certificate-request", response_model=RequestOut)
def request_certificate(
    code: str, payload: RequestIn, user: CurrentUser, db: DbSession, request: Request
):
    """Hududiy koordinator sertifikat uchun ruxsat so'raydi."""
    if not can_manage_events(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")

    event = _event(db, code)
    if not _can_touch(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu tadbir sizga tegishli emas")
    if is_global(user):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Bosh koordinator so'rovsiz shablon yuklay oladi",
        )

    existing = (
        db.query(CertificateRequest)
        .filter(CertificateRequest.event_id == event.id, CertificateRequest.status == "pending")
        .first()
    )
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu tadbir uchun so'rov allaqachon yuborilgan")

    row = CertificateRequest(
        event_id=event.id,
        event_code=event.code,
        requested_by=user.user_id,
        region_code=event.region_code,
        comment=payload.comment,
        status="pending",
    )
    db.add(row)
    event.has_certificate = True
    db.commit()
    db.refresh(row)

    for admin in db.query(User).filter(User.role == Role.SUPERADMIN, User.is_active.is_(True)).all():
        notify(
            db,
            admin.user_id,
            "Sertifikat uchun ruxsat so'ralmoqda",
            f"{user.full_name or user.user_id} — «{event.title}» tadbiri",
            "warning",
            "/admin/certificates",
        )

    log_action(db, user.user_id, "certificate_requested", event.code, client_ip(request))
    return _request_out(db, row)


@router.get("/admin/certificate-requests", response_model=list[RequestOut])
def list_requests(
    user: CurrentUser,
    db: DbSession,
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=300),
):
    """So'rovlar ro'yxati: bosh koordinator hammasini, boshqalar o'zinikini ko'radi."""
    if not can_manage_events(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")

    query = db.query(CertificateRequest)
    if not is_global(user):
        query = query.filter(CertificateRequest.requested_by == user.user_id)
    if status_filter:
        query = query.filter(CertificateRequest.status == status_filter)

    rows = query.order_by(CertificateRequest.created_at.desc()).limit(limit).all()
    return [_request_out(db, row) for row in rows]


@router.post("/admin/certificate-requests/{request_id}/decide", response_model=RequestOut)
def decide_request(
    request_id: int, payload: DecisionIn, admin: SuperAdminUser, db: DbSession, request: Request
):
    """Bosh koordinator so'rovni tasdiqlaydi yoki rad etadi."""
    row = db.query(CertificateRequest).filter(CertificateRequest.id == request_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "So'rov topilmadi")
    if row.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu so'rov bo'yicha qaror qabul qilingan")

    template = None
    if payload.approve:
        if payload.template_id:
            template = (
                db.query(CertificateTemplate)
                .filter(CertificateTemplate.id == payload.template_id, CertificateTemplate.is_active.is_(True))
                .first()
            )
            if not template:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Tanlangan shablon topilmadi")
        else:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Qaysi sertifikat berilishini tanlang (shablon)",
            )

    row.status = "approved" if payload.approve else "rejected"
    row.decided_by = admin.user_id
    row.decision_note = payload.note
    row.decided_at = datetime.utcnow()
    row.template_id = template.id if template else None

    event = db.query(AttendanceEvent).filter(AttendanceEvent.id == row.event_id).first()
    if event:
        event.certificate_allowed = payload.approve
        event.has_certificate = payload.approve or event.has_certificate
        if template:
            event.certificate_template = template.file_path
    db.commit()

    notify(
        db,
        row.requested_by,
        "Sertifikat bo'yicha qaror" if payload.approve else "Sertifikat so'rovi rad etildi",
        (payload.note or "")
        or (
            f"Ruxsat berildi. Sertifikat: «{template.name}» — endi qatnashchilarga bera olasiz"
            if payload.approve and template
            else "So'rov rad etildi"
        ),
        "success" if payload.approve else "warning",
        "/cabinet/events",
    )
    log_action(db, admin.user_id, "certificate_decided", f"#{request_id} → {row.status}", client_ip(request))
    return _request_out(db, row)


# --------------------------------------------------------------------- shablon
@router.post("/attendance/events/{code}/certificate-template", response_model=Message)
async def upload_template(
    code: str,
    user: CurrentUser,
    db: DbSession,
    request: Request,
    file: UploadFile = File(...),
    has_certificate: bool = Form(True),
):
    """Sertifikat shabloni (rasm). Faqat bosh koordinator yoki ruxsat olgan koordinator."""
    event = _event(db, code)
    if not can_manage_events(user) or not _can_touch(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    if not is_global(user) and not event.certificate_allowed:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Shablon yuklash uchun avval bosh koordinatordan ruxsat so'rang",
        )
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat JPG, PNG yoki WEBP")

    data = await file.read()
    if len(data) > MAX_TEMPLATE_MB * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Fayl {MAX_TEMPLATE_MB} MB dan katta"
        )

    try:
        from PIL import Image

        Image.open(__import__("io").BytesIO(data)).verify()
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rasmni o'qib bo'lmadi") from None

    target = event_certificate.template_dir() / f"{event.code}.png"
    target.write_bytes(data)

    event.certificate_template = str(target)
    event.has_certificate = has_certificate
    db.commit()

    log_action(db, user.user_id, "certificate_template", event.code, client_ip(request))
    return Message(detail="Shablon saqlandi. Endi sertifikat berishingiz mumkin")


@router.post("/attendance/events/{code}/issue-certificates", response_model=IssueOut)
def issue_certificates(code: str, user: CurrentUser, db: DbSession, request: Request):
    """Tadbirda qatnashganlarga sertifikat berish."""
    event = _event(db, code)
    if not can_manage_events(user) or not _can_touch(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    if not event.certificate_template:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Avval sertifikat shablonini yuklang")
    if not is_global(user) and not event.certificate_allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bosh koordinatordan ruxsat olinmagan")

    records = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.event_id == event.id,
            AttendanceRecord.status.in_(["present", "late"]),
        )
        .all()
    )

    issued = skipped = 0
    for record in records:
        if record.cert_code:
            skipped += 1
            continue
        raw = secrets.token_hex(4).upper()
        record.cert_code = f"{raw[:4]}-{raw[4:]}"
        record.cert_issued_at = datetime.utcnow()
        issued += 1

        notify(
            db,
            record.user_id,
            "Sizga sertifikat berildi",
            f"«{event.title}» tadbiri uchun sertifikat: {record.cert_code}",
            "success",
            "/cabinet/card",
        )

    db.commit()
    log_action(db, user.user_id, "certificates_issued", f"{event.code}: {issued}", client_ip(request))
    return IssueOut(
        issued=issued,
        skipped=skipped,
        detail=f"{issued} ta sertifikat berildi"
        + (f", {skipped} tasi avval berilgan" if skipped else ""),
    )


@router.get("/me/event-certificates", response_model=list[MyCertificateOut])
def my_event_certificates(user: CurrentUser, db: DbSession):
    """Foydalanuvchining tadbirlar bo'yicha sertifikatlari."""
    rows = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.user_id == user.user_id, AttendanceRecord.cert_code.isnot(None))
        .order_by(AttendanceRecord.cert_issued_at.desc())
        .all()
    )
    events = {
        row.id: row
        for row in db.query(AttendanceEvent)
        .filter(AttendanceEvent.id.in_([r.event_id for r in rows] or [0]))
        .all()
    }
    return [
        MyCertificateOut(
            code=row.cert_code,
            event_title=events[row.event_id].title if row.event_id in events else "—",
            issued_at=row.cert_issued_at,
            image_url=f"/api/v1/certificate/{row.cert_code}.png",
        )
        for row in rows
    ]


@router.get("/certificate/{code}.png")
def certificate_image(code: str, db: DbSession):
    """Sertifikat rasmi — ochiq (kod bo'yicha)."""
    from fastapi.responses import Response

    record = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.cert_code == code.upper())
        .first()
    )
    if not record:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sertifikat topilmadi")

    event = db.query(AttendanceEvent).filter(AttendanceEvent.id == record.event_id).first()
    if not event or not event.certificate_template:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sertifikat shabloni yo'q")

    owner = db.query(User).filter(User.user_id == record.user_id).first()
    image = event_certificate.render(
        event.certificate_template,
        full_name=(owner.full_name if owner else record.user_id) or record.user_id,
        event_title=event.title,
        date_text=(record.cert_issued_at or datetime.utcnow()).strftime("%d.%m.%Y"),
        code=record.cert_code,
    )
    if not image:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Sertifikat chizilmadi")

    return Response(
        content=image,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="sertifikat_{record.cert_code}.png"'},
    )


# ==========================================================================
#  Sertifikat shablonlari kutubxonasi (bosh koordinator)
# ==========================================================================
def _template_out(db, row: CertificateTemplate) -> TemplateOut:
    used = (
        db.query(AttendanceEvent)
        .filter(AttendanceEvent.certificate_template == row.file_path)
        .count()
    )
    return TemplateOut(
        id=row.id,
        name=row.name,
        kind=row.kind,
        source=row.source,
        description=row.description,
        created_by=row.created_by,
        created_at=row.created_at,
        preview_url=f"/api/v1/admin/certificate-templates/{row.id}/preview.png",
        used_by_events=used,
    )


@router.get("/admin/certificate-templates", response_model=list[TemplateOut])
def list_templates(user: CurrentUser, db: DbSession):
    """Shablonlar ro'yxati — botdan olinganlar ham shu yerda ko'rinadi."""
    if not can_manage_events(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")

    rows = (
        db.query(CertificateTemplate)
        .filter(CertificateTemplate.is_active.is_(True))
        .order_by(CertificateTemplate.created_at.desc())
        .all()
    )
    return [_template_out(db, row) for row in rows]


@router.post("/admin/certificate-templates", response_model=TemplateOut, status_code=201)
async def create_template(
    admin: SuperAdminUser,
    db: DbSession,
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(...),
    kind: str = Form("event"),
    description: str | None = Form(None),
):
    """Yangi sertifikat shabloni yuklash (faqat bosh koordinator)."""
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat JPG, PNG yoki WEBP")

    data = await file.read()
    if len(data) > MAX_TEMPLATE_MB * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Fayl {MAX_TEMPLATE_MB} MB dan katta"
        )

    import io as _io

    try:
        from PIL import Image

        Image.open(_io.BytesIO(data)).verify()
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rasmni o'qib bo'lmadi") from None

    row = CertificateTemplate(
        name=name.strip(),
        file_path="",
        kind=kind if kind in ("event", "volunteer", "test", "other") else "event",
        source="site",
        description=description,
        created_by=admin.user_id,
        is_active=True,
    )
    db.add(row)
    db.flush()

    target = event_certificate.template_dir() / f"tpl_{row.id}.png"
    target.write_bytes(data)
    row.file_path = str(target)
    db.commit()
    db.refresh(row)

    log_action(db, admin.user_id, "certificate_template_added", row.name, client_ip(request))
    return _template_out(db, row)


class TemplateUpdate(BaseModel):
    """Shablon nomi, toifasi (yo'nalishi) va izohini tahrirlash."""

    name: str | None = Field(default=None, min_length=2, max_length=255)
    kind: str | None = Field(default=None, pattern="^(event|volunteer|test|other)$")
    description: str | None = Field(default=None, max_length=2000)


@router.patch("/admin/certificate-templates/{template_id}", response_model=TemplateOut)
def update_template(
    template_id: int, payload: TemplateUpdate, admin: SuperAdminUser, db: DbSession, request: Request
):
    row = db.query(CertificateTemplate).filter(
        CertificateTemplate.id == template_id, CertificateTemplate.is_active.is_(True)
    ).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shablon topilmadi")

    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        row.name = data["name"].strip()
    if "kind" in data and data["kind"]:
        row.kind = data["kind"]
    if "description" in data:
        row.description = (data["description"] or "").strip() or None
    db.commit()
    log_action(db, admin.user_id, "certificate_template_updated", row.name, client_ip(request))
    return _template_out(db, row)


@router.delete("/admin/certificate-templates/{template_id}", response_model=Message)
def delete_template(template_id: int, admin: SuperAdminUser, db: DbSession, request: Request):
    row = db.query(CertificateTemplate).filter(CertificateTemplate.id == template_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shablon topilmadi")

    used = (
        db.query(AttendanceEvent)
        .filter(AttendanceEvent.certificate_template == row.file_path)
        .count()
    )
    if used:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Bu shablon {used} ta tadbirda ishlatilmoqda — o'chirib bo'lmaydi",
        )

    row.is_active = False
    db.commit()
    log_action(db, admin.user_id, "certificate_template_removed", row.name, client_ip(request))
    return Message(detail="Shablon ro'yxatdan olib tashlandi")


@router.get("/admin/certificate-templates/{template_id}/preview.png")
def template_preview(template_id: int, user: CurrentUser, db: DbSession):
    """Shablonni oldindan ko'rish — namunaviy ism bilan chiziladi."""
    from fastapi.responses import Response
    from pathlib import Path

    if not can_manage_events(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")

    row = db.query(CertificateTemplate).filter(CertificateTemplate.id == template_id).first()
    if not row or not Path(row.file_path).exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shablon topilmadi")

    image = event_certificate.render(
        row.file_path,
        full_name="Familiya Ism Otasining ismi",
        event_title=row.name,
        date_text=datetime.utcnow().strftime("%d.%m.%Y"),
        code="NAMUNA",
    )
    if not image:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Shablon chizilmadi")
    return Response(content=image, media_type="image/png",
                    headers={"Cache-Control": "private, max-age=600"})


# ==========================================================================
#  Botdagi tadbir va sertifikatlar (yagona ko'rinish)
# ==========================================================================
class BotOverviewOut(BaseModel):
    available: bool = False
    users: int = 0
    front_members: int = 0
    attempts: int = 0
    certificates: int = 0
    cards: int = 0
    volunteer_certs: int = 0
    volunteer_events: list[dict] = []
    tests: list[dict] = []


@router.get("/admin/bot-overview", response_model=BotOverviewOut)
def bot_overview(user: CurrentUser, db: DbSession):
    """Telegram botdagi tadbirlar va sertifikatlar — sayt paneli ichida."""
    if not can_manage_events(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")

    from sqlalchemy import text as sql_text

    from app.services import bot_data

    if not bot_data.available(db):
        return BotOverviewOut(available=False)

    stats = bot_data.stats(db)
    events = [
        dict(row._mapping)
        for row in db.execute(
            sql_text(
                """
                SELECT e.id, e.title, e.event_code, e.created_at,
                       COUNT(p.id) AS participants,
                       COUNT(p.id) FILTER (WHERE p.cert_issued = 1) AS certificates
                  FROM bot.volunteer_events e
                  LEFT JOIN bot.volunteer_participants p ON p.event_id = e.id
                 GROUP BY e.id, e.title, e.event_code, e.created_at
                 ORDER BY e.created_at DESC
                 LIMIT 50
                """
            )
        )
    ]
    tests = [
        dict(row._mapping)
        for row in db.execute(
            sql_text(
                """
                SELECT t.id, t.title, t.is_active,
                       COUNT(r.id) AS attempts,
                       COUNT(r.id) FILTER (WHERE r.certificate_issued = 1) AS certificates
                  FROM bot.tests t
                  LEFT JOIN bot.test_results r ON r.test_id = t.id
                 GROUP BY t.id, t.title, t.is_active
                 ORDER BY t.id DESC
                """
            )
        )
    ]

    return BotOverviewOut(
        available=True,
        users=int(stats.get("users") or 0),
        front_members=int(stats.get("front_members") or 0),
        attempts=int(stats.get("attempts") or 0),
        certificates=int(stats.get("certificates") or 0),
        cards=int(stats.get("cards") or 0),
        volunteer_certs=int(stats.get("volunteer_certs") or 0),
        volunteer_events=events,
        tests=tests,
    )
