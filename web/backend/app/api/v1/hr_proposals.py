"""HR arizasi — koordinatorlarni almashtirish (a'zolikka tushirish / ko'tarish) taklifi.

Namuna: «Ariza — Pulatova J.» (loyiha rahbariga). Blanka tepasida faqat
Yoshlar Front Ofisi nomi va logotipi bo'ladi; hujjat raqami va havolalar
saytniki. Oqim:

  • Viloyat HR      → respublika HR ko'rib chiqadi
  • Respublika HR   → loyiha rahbari (bosh administrator) ko'rib chiqadi
  • Tasdiqlansa — rasmiy hujjat yaratiladi: raqam, tasdiq kodi va QR
    (`/hujjat/{kod}`), qaytarilsa — HR tuzatib qayta yuboradi.

  GET  /hr/proposals/draft         — avtomatik to'ldirilgan qoralama
  POST /hr/proposals               — yuborish
  PUT  /hr/proposals/{id}          — qaytarilganini tuzatib qayta yuborish
  GET  /hr/proposals/mine
  GET  /hr/proposals/inbox
  GET  /hr/proposals/{id}
  POST /hr/proposals/{id}/review   — tasdiqlash (QR) yoki qaytarish
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession, client_ip
from app.core.config import settings
from app.models import REPUBLIC_CODE, HrProposal, OfficialDocument, Role, User
from app.services import hr_service, official_service
from app.services.logging_service import log_action, notify
from app.utils.regions import REGIONS, region_name

router = APIRouter(prefix="/hr/proposals", tags=["hr:proposals"])

AUTHOR_ROLES = (Role.HR_HEAD, Role.HR)
STATUS_LABELS = {"pending": "Ko'rib chiqilmoqda", "approved": "Tasdiqlandi", "returned": "Qaytarildi"}

DEFAULT_POSITIONS = {
    Role.HR_HEAD: "Yoshlar Front ofisi kadrlar va ma'muriy-moliyaviy ishlar mutaxassisi (HR)",
    Role.HR: "Yoshlar Front ofisi viloyat kadrlar va hujjat mas'uli (HR)",
}


# ------------------------------------------------------------------ ism shakllari
def _parts(full_name: str | None) -> list[str]:
    return [p for p in (full_name or "").replace("  ", " ").strip().split(" ") if p]


def short_intro(full_name: str | None) -> str:
    """«Pulatova Jasmina Akmalovna» → «Pulatova J.»"""
    p = _parts(full_name)
    return f"{p[0]} {p[1][0]}." if len(p) >= 2 else (p[0] if p else "")


def short_sign(full_name: str | None) -> str:
    """«Pulatova Jasmina Akmalovna» → «J.Pulatova»"""
    p = _parts(full_name)
    return f"{p[1][0]}.{p[0]}" if len(p) >= 2 else (p[0] if p else "")


def short_to(full_name: str | None) -> str:
    """«Bahodirov Baxtiyor Bahodirovich» → «Bahodirov B.B.ga»"""
    p = _parts(full_name)
    if len(p) >= 3:
        return f"{p[0]} {p[1][0]}.{p[2][0]}.ga"
    if len(p) == 2:
        return f"{p[0]} {p[1][0]}.ga"
    return f"{p[0]}ga" if p else ""


# ------------------------------------------------------------------ yordamchilar
def _require_author(user: User) -> None:
    if user.role not in AUTHOR_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Arizani HR yuboradi")


def _reviewer_role(author: User) -> str:
    return Role.HR_HEAD if author.role == Role.HR else Role.SUPERADMIN


def _reviewer(db, role: str) -> User | None:
    return (
        db.query(User).filter(User.role == role, User.is_active.is_(True)).order_by(User.id).first()
    )


def _can_review(user: User, row: HrProposal) -> bool:
    if user.role == Role.SUPERADMIN:
        return True
    return user.role == row.reviewer_role


def _position(user: User) -> str:
    return (user.position or "").strip() or DEFAULT_POSITIONS.get(user.role, hr_service.position_title(user))


def _this_month() -> str:
    return datetime.utcnow().strftime("%Y-%m")


def _out(db, row: HrProposal) -> dict:
    ids = {row.user_id} | ({row.reviewed_by} if row.reviewed_by else set())
    users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_(ids)).all()}
    author = users.get(row.user_id)
    reviewer = users.get(row.reviewed_by) if row.reviewed_by else None
    document = db.get(OfficialDocument, row.document_id) if row.document_id else None
    return {
        "id": row.id,
        "user_id": row.user_id,
        "author_name": author.full_name if author else row.user_id,
        "author_role": row.author_role,
        "month": row.month,
        "scope_codes": [c for c in (row.scope_codes or "").split(",") if c],
        "content": json.loads(row.content or "{}"),
        "status": row.status,
        "status_label": STATUS_LABELS.get(row.status, row.status),
        "reviewer_role": row.reviewer_role,
        "reviewed_by_name": reviewer.full_name if reviewer else None,
        "reviewed_at": row.reviewed_at,
        "review_comment": row.review_comment,
        "doc_number": document.doc_number if document else None,
        "verify_code": document.verify_code if document else None,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


# ------------------------------------------------------------------ qoralama
@router.get("/draft")
def draft(user: CurrentUser, db: DbSession):
    """Avtomatik to'ldirilgan ariza: matnlar, hududlar va tavsiya etilgan ro'yxatlar."""
    _require_author(user)
    access = hr_service.require(user)
    data = hr_service.people(db, access)
    codes = access.codes
    regions = [r for r in REGIONS if codes is None or r["code"] in codes]

    # Tushirishga tavsiya: o'rtacha ball «tushirish» darajasida bo'lganlar
    by_region: dict[str, dict] = {r["code"]: {"coordinators": [], "members": []} for r in regions}
    for row in data["items"]:
        code = row["district"]
        if code not in by_region:
            continue
        by_region[code]["coordinators"].append({
            "user_id": row["user_id"],
            "name": row["full_name"] or row["user_id"],
            "position": row["position"],
            "average": row["average"],
            "current": (row["current"] or {}).get("score"),
            "status": row["status"],
        })
    for code in by_region:
        for person in hr_service.candidates(db, access, code, None, limit=25):
            by_region[code]["members"].append({
                "user_id": person["user_id"],
                "name": person["full_name"] or person["user_id"],
                "rating": person["rating"],
                "was_coordinator": person["was_coordinator"],
            })
        by_region[code]["coordinators"].sort(key=lambda p: (p["average"] is None, p["average"] or 0))

    reviewer_role = _reviewer_role(user)
    reviewer = _reviewer(db, reviewer_role)
    recipient_title = (
        "Yoshlar Front ofisi loyihasi rahbari"
        if reviewer_role == Role.SUPERADMIN
        else "Yoshlar Front ofisi kadrlar va ma'muriy-moliyaviy ishlar mutaxassisi"
    )
    region_names = [r["uz"] for r in regions] if codes is not None else []
    scope_text = (
        f"biriktirilgan hududim **{' va '.join(region_names)}**"
        if region_names and len(region_names) <= 3
        else "barcha hududlar"
    )
    position = _position(user)
    content = {
        "recipient": f"{recipient_title}\n{short_to(reviewer.full_name) if reviewer else ''}".strip(),
        "intro": (
            f"Men, **{position} {short_intro(user.full_name)}**, {scope_text} bo'yicha Yoshlar Front ofisi "
            "koordinatorlarining navbatdagi oylik monitoringi hamda faoliyat natijalarini tahlil qildim.\n"
            "Monitoring natijalariga ko'ra, faoliyat ko'rsatkichlari va to'plagan ballari belgilangan talab "
            "darajasidan past bo'lgan koordinatorlarni koordinatorlik maqomidan tushirib, **a'zolik maqomiga "
            "o'tkazishni** so'rayman."
        ),
        "promote_intro": (
            "Shuningdek, monitoring natijalarida faol ishtirok etib, belgilangan mezonlarga muvofiq yuqori "
            "natija qayd etgan a'zolarni koordinatorlik lavozimiga ko'tarish maqsadga muvofiq deb hisoblayman."
        ),
        "closing": (
            "Yuqorida qayd etilgan holatlarni tasdiqlovchi dalil sifatida Yoshlar Front ofisi rasmiy saytida "
            "shakllantirilgan reyting natijalari ilova qilinadi.\n"
            "Shu munosabat bilan, monitoring natijalarini inobatga olgan holda, yuqorida ko'rsatilgan "
            "koordinatorlarni a'zolik maqomiga tushirish hamda yuqori natija ko'rsatgan a'zolarni "
            "koordinatorlikka ko'tarish masalasini ko'rib chiqishingizni so'rayman."
        ),
        "attachment": f"Yoshlar Front ofisi rasmiy saytidagi reyting natijalari ({settings.public_url or 'https://frontofis.uz'}/rating).",
        "signer_position": position,
        "signer_name": short_sign(user.full_name),
        "regions": [
            {
                "code": r["code"],
                "name": r["uz"],
                "demote": [],
                "promote": [],
                # Viloyat HR uchun — tayyor jumla; respublika HR (14 hudud) uchun bo'sh
                "note": (
                    f"{r['uz']}da faoliyat yuritayotgan koordinatorlar bo'yicha muammo mavjud emasligini ma'lum qilamiz."
                    if len(regions) <= 3 else ""
                ),
            }
            for r in regions
        ],
    }
    head = {**official_service.letterhead(db), "org_top": ""}
    return {
        "month": _this_month(),
        "letterhead": head,
        "content": content,
        "people": by_region,
        "reviewer_role": reviewer_role,
        "reviewer_name": reviewer.full_name if reviewer else None,
    }


# ------------------------------------------------------------------ yuborish
class PersonIn(BaseModel):
    user_id: str | None = Field(default=None, max_length=64)
    name: str = Field(min_length=2, max_length=255)


class RegionIn(BaseModel):
    code: str = Field(max_length=8)
    name: str = Field(max_length=120)
    demote: list[PersonIn] = Field(default_factory=list, max_length=200)
    promote: list[PersonIn] = Field(default_factory=list, max_length=200)
    note: str | None = Field(default=None, max_length=2000)


class ContentIn(BaseModel):
    recipient: str = Field(min_length=3, max_length=500)
    intro: str = Field(min_length=10, max_length=6000)
    promote_intro: str | None = Field(default=None, max_length=3000)
    closing: str | None = Field(default=None, max_length=6000)
    attachment: str | None = Field(default=None, max_length=1000)
    signer_position: str = Field(min_length=3, max_length=300)
    signer_name: str = Field(min_length=2, max_length=120)
    regions: list[RegionIn] = Field(default_factory=list, max_length=20)


class ProposalIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    content: ContentIn


def _check_scope(user: User, content: ContentIn) -> list[str]:
    access = hr_service.require(user)
    codes = []
    for region in content.regions:
        if not access.sees(region.code):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"«{region.name}» hududi sizga biriktirilmagan")
        if region.demote or region.promote or (region.note or "").strip():
            codes.append(region.code)
    if not any(r.demote or r.promote for r in content.regions):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Kamida bitta koordinator yoki a'zoni ro'yxatga kiriting")
    return codes


def _notify_reviewers(db, row: HrProposal, author: User, title: str) -> None:
    targets = db.query(User).filter(User.role == row.reviewer_role, User.is_active.is_(True)).all()
    for person in targets:
        notify(db, person.user_id, title, f"{author.full_name or author.user_id} — {row.month}", "info",
               "/cabinet/hr-reports?tab=proposals")


@router.post("")
def submit(payload: ProposalIn, user: CurrentUser, db: DbSession, request: Request):
    _require_author(user)
    codes = _check_scope(user, payload.content)
    row = HrProposal(
        user_id=user.user_id,
        author_role=user.role,
        scope_codes=",".join(codes),
        month=payload.month,
        content=payload.content.model_dump_json(),
        status="pending",
        reviewer_role=_reviewer_role(user),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    _notify_reviewers(db, row, user, "Yangi HR arizasi (kadr taklifi)")
    log_action(db, user.user_id, "hr_proposal", f"#{row.id} {row.scope_codes}", client_ip(request))
    return _out(db, row)


@router.put("/{proposal_id}")
def resubmit(proposal_id: int, payload: ProposalIn, user: CurrentUser, db: DbSession, request: Request):
    row = db.get(HrProposal, proposal_id)
    if row is None or row.user_id != user.user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ariza topilmadi")
    if row.status == "approved":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Tasdiqlangan arizani o'zgartirib bo'lmaydi")
    codes = _check_scope(user, payload.content)
    row.scope_codes = ",".join(codes)
    row.month = payload.month
    row.content = payload.content.model_dump_json()
    row.status = "pending"
    row.review_comment = None
    row.reviewed_by = None
    row.reviewed_at = None
    row.updated_at = datetime.utcnow()
    db.commit()
    _notify_reviewers(db, row, user, "HR arizasi tuzatilib qayta yuborildi")
    log_action(db, user.user_id, "hr_proposal_resubmit", f"#{row.id}", client_ip(request))
    return _out(db, row)


@router.get("/mine")
def mine(user: CurrentUser, db: DbSession):
    _require_author(user)
    rows = db.query(HrProposal).filter(HrProposal.user_id == user.user_id).order_by(HrProposal.id.desc()).all()
    return [_out(db, r) for r in rows]


@router.get("/inbox")
def inbox(user: CurrentUser, db: DbSession):
    if user.role not in (Role.SUPERADMIN, Role.HR_HEAD):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    query = db.query(HrProposal)
    if user.role == Role.HR_HEAD:
        query = query.filter(HrProposal.reviewer_role == Role.HR_HEAD)
    rows = query.order_by(HrProposal.updated_at.desc()).limit(300).all()
    return [_out(db, r) for r in rows]


@router.get("/{proposal_id}")
def detail(proposal_id: int, user: CurrentUser, db: DbSession):
    row = db.get(HrProposal, proposal_id)
    if row is None or (row.user_id != user.user_id and not _can_review(user, row)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ariza topilmadi")
    return _out(db, row)


class ReviewIn(BaseModel):
    action: str = Field(pattern="^(approve|return)$")
    comment: str | None = Field(default=None, max_length=2000)


def plain_text(content: dict[str, Any]) -> str:
    """Blanka matnining oddiy ko'rinishi (qidiruv va zaxira uchun)."""
    lines = [content.get("intro", "")]
    demote = [r for r in content.get("regions", []) if r.get("demote")]
    if demote:
        lines.append("A'zolik maqomiga tushirilishi taklif etilayotgan koordinatorlar:")
        for region in demote:
            lines.append(f"{region['name']} bo'yicha:")
            lines += [f"{i}. {p['name']}" for i, p in enumerate(region["demote"], start=1)]
    promote = [r for r in content.get("regions", []) if r.get("promote")]
    if promote:
        lines.append(content.get("promote_intro") or "")
        lines.append("Koordinatorlikka ko'tarilishi taklif etilayotgan a'zolar:")
        for region in promote:
            lines.append(f"{region['name']} bo'yicha:")
            lines += [f"{i}. {p['name']}" for i, p in enumerate(region["promote"], start=1)]
    for region in content.get("regions", []):
        if not region.get("demote") and not region.get("promote") and (region.get("note") or "").strip():
            lines.append(f"{region['name']} bo'yicha: {region['note']}")
    lines.append(content.get("closing") or "")
    if content.get("attachment"):
        lines.append(f"Ilova: {content['attachment']}")
    return "\n".join(line for line in lines if line).replace("**", "")


@router.post("/{proposal_id}/review")
def review(proposal_id: int, payload: ReviewIn, user: CurrentUser, db: DbSession, request: Request):
    row = db.get(HrProposal, proposal_id)
    if row is None or not _can_review(user, row):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ariza topilmadi")
    if row.status == "approved":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ariza allaqachon tasdiqlangan")
    if payload.action == "return" and not (payload.comment or "").strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Qaytarish sababini yozing")
    row.reviewed_by = user.user_id
    row.reviewed_at = datetime.utcnow()
    row.review_comment = (payload.comment or "").strip() or None
    if payload.action == "approve":
        content = json.loads(row.content)
        author = db.query(User).filter(User.user_id == row.user_id).first()
        document = OfficialDocument(
            kind="kadr",
            user_id=row.user_id,
            subject="ARIZA",
            body=plain_text(content),
            recipient=content.get("recipient"),
            status="pending",
            executor_name=author.full_name if author else None,
            executor_phone=author.phone if author else None,
            created_at=datetime.utcnow(),
        )
        db.add(document)
        db.flush()
        official_service.approve(db, document, user)  # raqam, tasdiq kodi va imzo (commit)
        row.document_id = document.id
        row.status = "approved"
        db.commit()
        notify(db, row.user_id, "HR arizangiz tasdiqlandi",
               f"Hujjat raqami: {document.doc_number}. QR tasdiq kodi: {document.verify_code}",
               "success", f"/hujjat/{document.verify_code}")
    else:
        row.status = "returned"
        db.commit()
        notify(db, row.user_id, "HR arizangiz qaytarildi", row.review_comment or "", "warning",
               "/cabinet/hr-reports?tab=proposals")
    log_action(db, user.user_id, f"hr_proposal_{payload.action}", f"#{row.id}", client_ip(request))
    return _out(db, row)
