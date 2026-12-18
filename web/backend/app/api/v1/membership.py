"""A'zolikni tasdiqlash va rotatsiya — bosh koordinator paneli.

  • `/admin/membership/pending` — Telegram orqali ro'yxatdan o'tgan a'zolar
  • `/admin/membership/{user_id}/decide` — tasdiqlash yoki rad etish
  • `/admin/rotation` — koordinatorlarning 2 oylik o'rtacha bali
  • `/admin/rotation/{user_id}/rotate` — passivni tushirib, a'zoni ko'tarish
  • `/admin/rotation/{user_id}/restore` — muzlatilgan koordinatorni qaytarish
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from app.api.deps import AdminUser, DbSession, client_ip
from app.api.scope import is_global, scoped_codes
from app.models import Role, User
from app.schemas.common import Message
from app.services import card_service, rotation_service, sector_service
from app.services.logging_service import log_action, notify
from app.utils.regions import region_name

router = APIRouter(prefix="/admin", tags=["admin:membership"])


def _ensure_superadmin(admin: User) -> None:
    if admin.role != Role.SUPERADMIN:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Bu amalni faqat bosh koordinator bajaradi",
        )


# ------------------------------------------------------------ a'zolarni tasdiqlash
class PendingOut(BaseModel):
    user_id: str
    full_name: str | None = None
    district: str | None = None
    region_name: str | None = None
    phone: str | None = None
    telegram_id: int | None = None
    joined_date: str | None = None
    mentor_id: str | None = None
    #: Ro'yxatdan o'tishda tanlangan yo'nalish va OTM/tuman
    sector: str | None = None
    unit_name: str | None = None
    #: Ro'yxatda bo'lmagani uchun qo'lda yozilgan OTM/tuman nomi
    unit_note: str | None = None


class DecisionIn(BaseModel):
    approve: bool
    #: Tasdiqlashda a'zoni qaysi hududga biriktiramiz
    district: str | None = None
    #: Qaysi koordinatorga biriktiriladi
    mentor_id: str | None = None
    comment: str | None = Field(default=None, max_length=500)


@router.get("/membership/pending", response_model=list[PendingOut])
def pending_members(admin: AdminUser, db: DbSession, lang: str = "uz"):
    """Tasdiqlanishi kutilayotgan a'zolar (Telegram orqali kelganlar)."""
    _ensure_superadmin(admin)
    rows = (
        db.query(User)
        .filter(User.approval_status == "pending")
        .order_by(User.id.desc())
        .all()
    )
    return [
        PendingOut(
            user_id=row.user_id,
            full_name=row.full_name,
            district=row.district,
            region_name=region_name(row.district, lang) if row.district else None,
            phone=row.phone,
            telegram_id=row.telegram_id,
            joined_date=row.joined_date,
            mentor_id=row.mentor_id,
            sector=row.sector,
            unit_name=sector_service.unit_name(sector_service.load_unit(db, row.unit_id), lang)
            if row.unit_id
            else None,
            unit_note=row.unit_note,
        )
        for row in rows
    ]


@router.get("/membership/pending/count", response_model=dict)
def pending_count(admin: AdminUser, db: DbSession):
    """Panel belgisidagi son."""
    if admin.role != Role.SUPERADMIN:
        return {"count": 0}
    return {"count": db.query(User).filter(User.approval_status == "pending").count()}


def _apply_decision(db, user: User, payload: DecisionIn, admin: User) -> None:
    """Bitta arizani tasdiqlash yoki rad etish (bazaga yozadi, xabar yuboradi)."""
    user.approval_status = "approved" if payload.approve else "rejected"
    user.approved_by = admin.user_id
    user.approved_at = datetime.utcnow()
    if payload.approve:
        # A'zo sifatida qoladi — koordinatorlikka faqat rotatsiya orqali chiqadi
        user.role = Role.MEMBER
        if payload.district:
            user.district = payload.district
            user.region_code = payload.district
        if payload.mentor_id:
            user.mentor_id = payload.mentor_id
        notify(
            db,
            user.user_id,
            "A'zolik tasdiqlandi",
            "Tabriklaymiz! Siz Yoshlar front-ofisi a'zosisiz.",
            type_="success",
            link="/cabinet",
        )
    else:
        user.is_active = False
        notify(
            db,
            user.user_id,
            "A'zolik arizasi rad etildi",
            payload.comment or "Ariza rad etildi.",
            type_="warning",
        )
    db.commit()


@router.post("/membership/{user_id}/decide", response_model=Message)
def decide_member(
    user_id: str,
    payload: DecisionIn,
    admin: AdminUser,
    db: DbSession,
    request: Request,
):
    """A'zolikni tasdiqlash yoki rad etish."""
    _ensure_superadmin(admin)
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    if (user.approval_status or "approved") != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu ariza allaqachon ko'rib chiqilgan")

    _apply_decision(db, user, payload, admin)

    log_action(
        db,
        admin.user_id,
        "membership_decided",
        f"{user.user_id}: {user.approval_status}",
        client_ip(request),
    )
    return Message(
        detail="A'zolik tasdiqlandi" if payload.approve else "Ariza rad etildi",
    )


class BulkDecisionIn(BaseModel):
    user_ids: list[str] = Field(min_length=1, max_length=500)
    approve: bool
    comment: str | None = Field(default=None, max_length=500)


@router.post("/membership/bulk-decide", response_model=dict)
def bulk_decide(payload: BulkDecisionIn, admin: AdminUser, db: DbSession, request: Request):
    """Belgilangan arizalarni birdaniga tasdiqlash yoki rad etish."""
    _ensure_superadmin(admin)
    users = (
        db.query(User)
        .filter(User.user_id.in_(payload.user_ids), User.approval_status == "pending")
        .all()
    )
    decision = DecisionIn(approve=payload.approve, comment=payload.comment)
    for user in users:
        _apply_decision(db, user, decision, admin)

    done = len(users)
    skipped = len(set(payload.user_ids)) - done
    log_action(
        db,
        admin.user_id,
        "membership_bulk_decided",
        f"{'approved' if payload.approve else 'rejected'}: {done} ta",
        client_ip(request),
    )
    action = "tasdiqlandi" if payload.approve else "rad etildi"
    detail = f"{done} ta ariza {action}"
    if skipped > 0:
        detail += f", {skipped} tasi o'tkazib yuborildi (allaqachon ko'rib chiqilgan)"
    return {"affected": done, "skipped": max(skipped, 0), "detail": detail}


@router.post("/cards/sync", response_model=dict)
def sync_cards(admin: AdminUser, db: DbSession, request: Request):
    """Barcha koordinatorlarga guvohnoma borligini ta'minlaydi.

    Odatda kerak emas — guvohnoma koordinator qo'shilganda avtomatik
    rasmiylashtiriladi. Bu tugma eski ma'lumotlarni bir marta tekislash uchun.
    """
    _ensure_superadmin(admin)
    result = card_service.sync_all(db)
    log_action(db, admin.user_id, "cards_synced", str(result), client_ip(request))
    return {
        **result,
        "detail": f"{result['created']} ta yangi guvohnoma, "
        f"{result['updated']} tasi yangilandi",
    }


# ------------------------------------------------------------------- rotatsiya
class RotateIn(BaseModel):
    #: Kim koordinator bo'ladi (bo'sh bo'lsa — eng yaxshi a'zo tanlanadi)
    candidate_id: str | None = None
    reason: str | None = Field(default=None, max_length=500)


@router.get("/rotation", response_model=list[dict])
def rotation_review(
    admin: AdminUser,
    db: DbSession,
    region_code: str | None = Query(default=None),
):
    """Koordinatorlarning 3 oylik bali va rotatsiya tavsiyasi."""
    codes = scoped_codes(admin)
    if region_code:
        if codes is not None and region_code not in codes:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
        codes = [region_code]
    return rotation_service.review(db, codes)


@router.get("/rotation/candidates", response_model=list[dict])
def rotation_candidates(
    admin: AdminUser,
    db: DbSession,
    region_code: str | None = Query(default=None),
):
    """Koordinatordan ketma-ket 3 oy yuqori ball olgan a'zolar.

    Tizim o'zi aniqlaydi: shu ro'yxatdagi a'zoni bir bosishda
    koordinatorlikka ko'tarish mumkin.
    """
    codes = scoped_codes(admin)
    if region_code:
        if codes is not None and region_code not in codes:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
        codes = [region_code]

    if codes is None:
        from app.utils.regions import REGIONS

        codes = [item["code"] for item in REGIONS]

    result: list[dict] = []
    for code in codes:
        for item in rotation_service.promotion_candidates(db, code):
            result.append({**item, "region_code": code})
    return result


@router.post("/rotation/{user_id}/rotate", response_model=dict)
def rotate_coordinator(
    user_id: str,
    payload: RotateIn,
    admin: AdminUser,
    db: DbSession,
    request: Request,
):
    """Passiv koordinatorni a'zolikka tushirib, o'rniga a'zoni ko'tarish."""
    _ensure_superadmin(admin)
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Koordinator topilmadi")

    try:
        result = rotation_service.rotate(db, user, admin, payload.candidate_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    notify(
        db,
        user.user_id,
        "Koordinatorlik to'xtatildi",
        payload.reason
        or "So'nggi 2 oylik o'rtacha ball talab darajasidan past. Hisobingiz a'zo maqomiga o'tkazildi.",
        type_="warning",
    )
    promoted = result.get("promoted")
    if promoted:
        notify(
            db,
            promoted["user_id"],
            "Siz koordinator etib tayinlandingiz",
            "Faol ishtirokingiz uchun rahmat. Kabinetda yangi bo'limlar ochildi.",
            type_="success",
            link="/cabinet",
        )
    log_action(db, admin.user_id, "rotation", f"{user.user_id} → {promoted or '—'}", client_ip(request))
    return result


@router.post("/rotation/{user_id}/restore", response_model=dict)
def restore_coordinator(
    user_id: str,
    admin: AdminUser,
    db: DbSession,
    request: Request,
):
    """Muzlatilgan (avval tushirilgan) koordinatorni qaytarish."""
    _ensure_superadmin(admin)
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")

    result = rotation_service.promote(db, user, admin)
    notify(
        db,
        user.user_id,
        "Koordinatorlik tiklandi",
        "Hisobingiz qayta faollashtirildi: maqolalaringiz va guvohnomangiz ochildi.",
        type_="success",
        link="/cabinet",
    )
    log_action(db, admin.user_id, "rotation_restore", user.user_id, client_ip(request))
    return result


@router.get("/rotation/frozen", response_model=list[dict])
def frozen_users(admin: AdminUser, db: DbSession):
    """Muzlatilgan (rotatsiyada tushirilgan) hisoblar."""
    if not is_global(admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    rows = db.query(User).filter(User.is_frozen.is_(True)).order_by(User.frozen_at.desc()).all()
    return [
        {
            "user_id": row.user_id,
            "full_name": row.full_name,
            "district": row.district,
            "frozen_at": row.frozen_at,
            "frozen_reason": row.frozen_reason,
            "rating": round(float(row.rating or 0), 2),
        }
        for row in rows
    ]
