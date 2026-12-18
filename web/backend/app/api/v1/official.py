"""Arizalar va rasmiy hujjatlar.

Oqim:

  1. Koordinator «Hisobotlar» bo'limidan ariza yuboradi
  2. Bosh koordinator uni ko'rib chiqadi
  3. Tasdiqlansa — hujjatga raqam, tasdiq kodi va imzo beriladi
  4. Hujjat `/hujjat/{kod}` blankasi sifatida ochiladi, QR kod esa
     `/verify/{kod}` manzilini ko'rsatadi — har kim tekshira oladi
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from app.api.deps import AdminUser, CurrentUser, DbSession, client_ip
from app.api.scope import is_global, visible_user_ids
from app.models import OfficialDocument, Report, User
from app.schemas.common import Message
from app.services import official_service
from app.services.logging_service import log_action, notify

router = APIRouter(tags=["official"])

KINDS = ("ariza", "hisobot", "taqdimnoma")


# --------------------------------------------------------------------- sxemalar
class ApplicationIn(BaseModel):
    kind: str = Field(default="ariza", max_length=32)
    subject: str = Field(min_length=5, max_length=500)
    body: str | None = Field(default=None, max_length=8000)
    recipient: str | None = Field(default=None, max_length=255)
    file_path: str | None = Field(default=None, max_length=500)
    report_id: int | None = None


class DecisionIn(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=1000)


class Letterhead(BaseModel):
    org_top: str
    org_main: str
    address: str
    phone: str
    email: str
    website: str


class DocumentOut(BaseModel):
    #: Blanka sarlavhasidagi rekvizitlar
    letterhead: Letterhead
    #: HR arizasi (kind=kadr) — tuzilgan mazmun: ro'yxatlar, imzo
    content: dict | None = None
    id: int
    kind: str
    subject: str
    body: str | None = None
    recipient: str | None = None
    file_path: str | None = None
    report_id: int | None = None
    status: str
    decision_note: str | None = None
    doc_number: str | None = None
    verify_code: str | None = None
    signed_name: str | None = None
    signed_position: str | None = None
    signed_phone: str | None = None
    signed_at: datetime | None = None
    created_at: datetime
    author_id: str
    author_name: str | None = None
    author_position: str | None = None
    author_region: str | None = None
    author_phone: str | None = None
    executor_name: str | None = None
    executor_phone: str | None = None


# ------------------------------------------------------------------ koordinator
@router.post("/my/applications", response_model=DocumentOut, status_code=201)
def create_application(
    payload: ApplicationIn, user: CurrentUser, db: DbSession, request: Request
):
    """Ariza yuborish — bosh koordinator tasdiqlagach rasmiy hujjat bo'ladi."""
    kind = payload.kind if payload.kind in KINDS else "ariza"

    if payload.report_id:
        report = (
            db.query(Report)
            .filter(Report.id == payload.report_id, Report.user_id == user.user_id)
            .first()
        )
        if not report:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")

    document = OfficialDocument(
        kind=kind,
        user_id=user.user_id,
        subject=payload.subject.strip(),
        body=(payload.body or "").strip() or None,
        recipient=(payload.recipient or "").strip() or None,
        file_path=payload.file_path,
        report_id=payload.report_id,
        status="pending",
        created_at=datetime.utcnow(),
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    signer = official_service.signer(db)
    if signer:
        notify(
            db,
            signer.user_id,
            "Yangi ariza",
            f"{user.full_name or user.user_id}: {document.subject}",
            type_="info",
            link="/admin/applications",
        )

    log_action(db, user.user_id, "application_created", document.subject[:80], client_ip(request))
    return DocumentOut(**official_service.to_dict(db, document))


@router.get("/my/applications", response_model=list[DocumentOut])
def my_applications(user: CurrentUser, db: DbSession):
    rows = (
        db.query(OfficialDocument)
        .filter(OfficialDocument.user_id == user.user_id, OfficialDocument.is_active.is_(True))
        .order_by(OfficialDocument.id.desc())
        .all()
    )
    return [DocumentOut(**official_service.to_dict(db, row)) for row in rows]


@router.delete("/my/applications/{document_id}", response_model=Message)
def withdraw_application(document_id: int, user: CurrentUser, db: DbSession):
    """Ko'rib chiqilmagan arizani qaytarib olish."""
    document = (
        db.query(OfficialDocument)
        .filter(OfficialDocument.id == document_id, OfficialDocument.user_id == user.user_id)
        .first()
    )
    if not document:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ariza topilmadi")
    if document.status != "pending":
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ko'rib chiqilgan arizani qaytarib bo'lmaydi"
        )
    document.is_active = False
    db.commit()
    return Message(detail="Ariza qaytarib olindi")


# ----------------------------------------------------------------------- admin
@router.get("/admin/applications", response_model=list[DocumentOut])
def list_applications(
    admin: AdminUser,
    db: DbSession,
    status_filter: str | None = Query(default=None, alias="status"),
):
    query = db.query(OfficialDocument).filter(OfficialDocument.is_active.is_(True))
    if status_filter and status_filter != "all":
        query = query.filter(OfficialDocument.status == status_filter)

    ids = visible_user_ids(db, admin)
    if ids is not None:
        query = query.filter(OfficialDocument.user_id.in_(ids or ["—"]))

    rows = query.order_by(OfficialDocument.id.desc()).all()
    return [DocumentOut(**official_service.to_dict(db, row)) for row in rows]


@router.post("/admin/applications/{document_id}/decide", response_model=DocumentOut)
def decide_application(
    document_id: int,
    payload: DecisionIn,
    admin: AdminUser,
    db: DbSession,
    request: Request,
):
    """Arizani tasdiqlash yoki rad etish. Tasdiqlansa — rekvizitlar beriladi."""
    if not is_global(admin):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Arizani faqat bosh koordinator tasdiqlaydi"
        )

    document = db.query(OfficialDocument).filter(OfficialDocument.id == document_id).first()
    if not document:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ariza topilmadi")

    document.decision_note = payload.note
    if payload.approve:
        official_service.approve(db, document, admin)
        notify(
            db,
            document.user_id,
            "Arizangiz tasdiqlandi",
            f"Hujjat raqami: {document.doc_number}. Tasdiq kodi: {document.verify_code}",
            type_="success",
            link=f"/hujjat/{document.verify_code}",
        )
    else:
        document.status = "rejected"
        db.commit()
        notify(
            db,
            document.user_id,
            "Ariza rad etildi",
            payload.note or "Ariza qabul qilinmadi",
            type_="warning",
            link="/cabinet/reports",
        )

    log_action(
        db,
        admin.user_id,
        "application_decided",
        f"#{document_id} → {document.status}",
        client_ip(request),
    )
    return DocumentOut(**official_service.to_dict(db, document))


# ------------------------------------------------------------------- ommaviy
@router.get("/official/{code}", response_model=DocumentOut)
def public_document(code: str, db: DbSession):
    """Tasdiq kodi bo'yicha hujjat blankasi — QR kod shu yerga olib keladi."""
    document = (
        db.query(OfficialDocument)
        .filter(
            OfficialDocument.verify_code == code.strip().upper(),
            OfficialDocument.status == "approved",
            OfficialDocument.is_active.is_(True),
        )
        .first()
    )
    if not document:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bunday hujjat topilmadi")
    return DocumentOut(**official_service.to_dict(db, document))
