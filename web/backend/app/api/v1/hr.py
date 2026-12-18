"""Kadrlar (HR) paneli API.

  GET  /hr/me                    — imkoniyatlar va ko'rinadigan hududlar
  GET  /hr/people                — nazoratdagi xodimlar (holat ranglari bilan) + analitika
  GET  /hr/people/{id}           — bitta xodim: oylar kesimi, ogohlantirishlar, so'rovlar
  POST /hr/warnings              — ogohlantirish (bir yoki bir nechta xodimga)
  GET  /hr/warnings              — ogohlantirishlar jurnali
  GET  /hr/requests              — kadr so'rovlari (ochiq / yakunlangan)
  POST /hr/requests              — so'rov / taklif / to'g'ridan-to'g'ri amal
  POST /hr/requests/{id}/decide  — approve | forward | reject | cancel
  GET  /hr/candidates            — o'ringa nomzodlar (a'zolar)
  GET  /hr/frozen                — muzlatilgan (tushirilgan) hisoblar
  GET  /hr/leaderboard           — faollar peshtaxtasi (tavsiya)
  POST /hr/honors                — peshtaxtani e'lon qilish
  GET  /hr/honors                — e'lon qilingan peshtaxta

Kabinet uchun:
  GET  /me/warnings              — menga berilgan ogohlantirishlar
  POST /me/warnings/{id}/ack     — «Tanishdim»
  GET  /honor-board              — oxirgi peshtaxta (ochiq: sektor xodimlarisiz)
"""
from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession, OptionalUser, client_ip
from app.models import REPUBLIC_CODE, HrHonor, HrRequest, HrStage, HrWarning, Role, User
from app.services import hr_service, hr_structure
from app.services.logging_service import log_action
from app.utils.regions import region_name

router = APIRouter(tags=["hr"])


def _user(db, user_id: str) -> User:
    user = db.query(User).filter(User.user_id == user_id).first()
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Xodim topilmadi")
    return user


def _names(db, ids) -> dict[str, User]:
    ids = [i for i in set(ids) if i]
    if not ids:
        return {}
    return {u.user_id: u for u in db.query(User).filter(User.user_id.in_(ids)).all()}


# ------------------------------------------------------------------ panel
@router.get("/hr/me")
def hr_me(user: CurrentUser):
    access = hr_service.require(user)
    return {**access.as_dict(), "role": user.role}


@router.get("/hr/people")
def hr_people(user: CurrentUser, db: DbSession):
    access = hr_service.require(user)
    data = hr_service.people(db, access)
    data["summary"] = hr_service.summary(data["items"], data["months"], access.codes)
    return data


@router.get("/hr/people/{user_id}")
def hr_person(user_id: str, user: CurrentUser, db: DbSession):
    access = hr_service.require(user)
    target = _user(db, user_id)
    hr_service.ensure_sees(access, target)
    months = hr_service.rotation_service.recent_months()
    allm = months + [hr_service.current_month()]
    table = hr_service.score_table(db, [target.user_id], allm)
    warnings = db.query(HrWarning).filter(HrWarning.user_id == target.user_id).order_by(HrWarning.id.desc()).all()
    requests = db.query(HrRequest).filter(HrRequest.target_id == target.user_id).order_by(HrRequest.id.desc()).all()
    names = _names(db, [w.issued_by for w in warnings] + [r.proposed_by for r in requests])
    return {
        "user_id": target.user_id,
        "full_name": target.full_name,
        "role": target.role,
        "position": hr_service.position_title(target),
        "region_name": region_name(target.district) if target.district else None,
        "phone": target.phone,
        "telegram": target.telegram,
        "last_login": target.last_login,
        "joined_at": hr_service.joined_at(target),
        "is_frozen": bool(target.is_frozen),
        "months": [table[(target.user_id, m)] | {"counted": m in hr_service.counted_months(target, months)} for m in months],
        "current": table[(target.user_id, allm[-1])],
        "warnings": [_warning_out(w, names) for w in warnings],
        "requests": [_request_out(r, names) for r in requests],
    }


# ------------------------------------------------------------------ ogohlantirish
class WarnIn(BaseModel):
    user_ids: list[str] = Field(min_length=1, max_length=500)
    level: int = Field(default=1, ge=1, le=3)
    reason: str = Field(min_length=5, max_length=2000)


def _warning_out(row: HrWarning, names: dict[str, User]) -> dict:
    issuer = names.get(row.issued_by)
    return {
        "id": row.id,
        "user_id": row.user_id,
        "level": row.level,
        "level_label": hr_service.WARNING_LEVELS.get(row.level),
        "reason": row.reason,
        "issued_by": row.issued_by,
        "issued_by_name": issuer.full_name if issuer else None,
        "issuer_role": row.issuer_role,
        "region_name": region_name(row.region_code) if row.region_code else None,
        "created_at": row.created_at,
        "acknowledged_at": row.acknowledged_at,
    }


@router.post("/hr/warnings")
def hr_warn(payload: WarnIn, user: CurrentUser, db: DbSession, request: Request):
    access = hr_service.require(user)
    if not access.can_warn:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ogohlantirish berish huquqi yo'q")
    done, skipped = 0, []
    for uid in dict.fromkeys(payload.user_ids):
        target = db.query(User).filter(User.user_id == uid).first()
        if target is None or not access.sees(target.district) or target.role not in hr_service.STAFF_ROLES:
            skipped.append(uid)
            continue
        hr_service.warn(db, user, target, payload.level, payload.reason)
        done += 1
    log_action(db, user.user_id, "hr_warning_bulk", f"{done} ta, L{payload.level}", client_ip(request))
    return {"sent": done, "skipped": skipped}


@router.get("/hr/warnings")
def hr_warnings(user: CurrentUser, db: DbSession, limit: int = Query(default=300, le=1000)):
    access = hr_service.require(user)
    query = db.query(HrWarning)
    if access.codes is not None:
        query = query.filter(HrWarning.region_code.in_(access.codes or [""]))
    rows = query.order_by(HrWarning.id.desc()).limit(limit).all()
    names = _names(db, [r.issued_by for r in rows] + [r.user_id for r in rows])
    out = []
    for row in rows:
        item = _warning_out(row, names)
        target = names.get(row.user_id)
        item["full_name"] = target.full_name if target else row.user_id
        out.append(item)
    return out


# ------------------------------------------------------------------ so'rovlar
class SlotIn(BaseModel):
    role: str
    sector: str | None = None
    unit_id: int | None = None
    district: str | None = None
    position: str | None = Field(default=None, max_length=255)


class RequestIn(BaseModel):
    kind: str
    target_id: str
    candidate_id: str | None = None
    reason: str = Field(min_length=5, max_length=2000)
    slot: SlotIn | None = None


class DecideIn(BaseModel):
    action: str = Field(pattern="^(approve|forward|reject|cancel)$")
    comment: str | None = Field(default=None, max_length=2000)


def _request_out(row: HrRequest, names: dict[str, User]) -> dict:
    target = names.get(row.target_id)
    candidate = names.get(row.candidate_id) if row.candidate_id else None
    proposer = names.get(row.proposed_by)
    decider = names.get(row.decided_by) if row.decided_by else None
    return {
        "id": row.id,
        "kind": row.kind,
        "kind_label": hr_service.KIND_LABELS.get(row.kind),
        "stage": row.stage,
        "target_id": row.target_id,
        "target_name": target.full_name if target else row.target_id,
        "target_position": hr_service.position_title(target) if target else None,
        "candidate_id": row.candidate_id,
        "candidate_name": candidate.full_name if candidate else None,
        "region_code": row.region_code,
        "region_name": region_name(row.region_code) if row.region_code else None,
        "reason": row.reason,
        "slot": json.loads(row.payload) if row.payload else None,
        "proposed_by": row.proposed_by,
        "proposed_by_name": proposer.full_name if proposer else None,
        "proposer_role": row.proposer_role,
        "decided_by_name": decider.full_name if decider else None,
        "decision_comment": row.decision_comment,
        "history": json.loads(row.history or "[]"),
        "created_at": row.created_at,
        "decided_at": row.decided_at,
    }


@router.get("/hr/requests")
def hr_requests(user: CurrentUser, db: DbSession, scope: str = Query(default="open", pattern="^(open|closed|all)$")):
    access = hr_service.require(user)
    query = db.query(HrRequest)
    if access.codes is not None:
        query = query.filter(HrRequest.region_code.in_(access.codes or [""]))
    if scope == "open":
        query = query.filter(HrRequest.stage.in_(HrStage.OPEN))
    elif scope == "closed":
        query = query.filter(HrRequest.stage.notin_(HrStage.OPEN))
    rows = query.order_by(HrRequest.id.desc()).limit(500).all()
    names = _names(db, [r.target_id for r in rows] + [r.candidate_id for r in rows]
                   + [r.proposed_by for r in rows] + [r.decided_by for r in rows])
    return [_request_out(row, names) for row in rows]


@router.get("/hr/requests/count")
def hr_requests_count(user: CurrentUser, db: DbSession):
    """Menyudagi belgi: menga tegishli ochiq so'rovlar soni.

    Ruxsat ro'yxat bilan bir xil: HR paneliga kira olmaydigan foydalanuvchiga
    son ham berilmaydi (403).
    """
    access = hr_service.require(user)
    if not access.can_review:
        return {"count": 0}
    stage = HrStage.HEAD_REVIEW if access.can_act else HrStage.HR_REVIEW
    query = db.query(HrRequest).filter(HrRequest.stage.in_(HrStage.OPEN if access.can_act else (stage,)))
    if access.codes is not None:
        query = query.filter(HrRequest.region_code.in_(access.codes or [""]))
    return {"count": query.count()}


@router.post("/hr/requests")
def hr_create_request(payload: RequestIn, user: CurrentUser, db: DbSession, request: Request):
    access = hr_service.require(user)
    target = _user(db, payload.target_id)
    candidate = _user(db, payload.candidate_id) if payload.candidate_id else None
    slot = payload.slot.model_dump() if payload.slot else None
    if slot and slot.get("sector"):
        slot["sector"] = slot["sector"].upper()
    if slot and not slot.get("district"):
        slot["district"] = target.district
    row = hr_service.create_request(db, access, user, payload.kind, target, candidate, payload.reason, slot)
    log_action(db, user.user_id, "hr_request", f"#{row.id} {row.kind} {row.target_id} [{row.stage}]", client_ip(request))
    names = _names(db, [row.target_id, row.candidate_id, row.proposed_by, row.decided_by])
    return _request_out(row, names)


@router.post("/hr/requests/{request_id}/decide")
def hr_decide(request_id: int, payload: DecideIn, user: CurrentUser, db: DbSession, request: Request):
    access = hr_service.require(user)
    row = db.query(HrRequest).filter(HrRequest.id == request_id).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "So'rov topilmadi")
    row = hr_service.decide(db, access, user, row, payload.action, payload.comment)
    log_action(db, user.user_id, f"hr_{payload.action}", f"#{row.id}", client_ip(request))
    names = _names(db, [row.target_id, row.candidate_id, row.proposed_by, row.decided_by])
    return _request_out(row, names)


# ------------------------------------------------------------------ nomzodlar
@router.get("/hr/candidates")
def hr_candidates(user: CurrentUser, db: DbSession, region: str | None = None, q: str | None = None):
    access = hr_service.require(user)
    return hr_service.candidates(db, access, region, q)


@router.get("/hr/frozen")
def hr_frozen(user: CurrentUser, db: DbSession):
    access = hr_service.require(user)
    return hr_service.frozen(db, access)


# ------------------------------------------------------------------ peshtaxta
@router.get("/hr/leaderboard")
def hr_leaderboard(user: CurrentUser, db: DbSession, region: str | None = None, limit: int = Query(default=10, le=30)):
    access = hr_service.require(user)
    if region and not access.sees(region):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    data = hr_service.people(db, access)
    rows = [r for r in data["items"] if not region or r["district"] == region]
    return {"months": data["months"], "items": hr_service.leaderboard(rows, limit)}


class HonorEntry(BaseModel):
    user_id: str
    score: float | None = None
    note: str | None = Field(default=None, max_length=255)


class HonorIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    scope_code: str = Field(default=REPUBLIC_CODE, max_length=8)
    entries: list[HonorEntry] = Field(min_length=1, max_length=20)


@router.post("/hr/honors")
def hr_announce(payload: HonorIn, user: CurrentUser, db: DbSession, request: Request):
    access = hr_service.require(user)
    rows = hr_service.announce(db, access, user, payload.month, payload.scope_code,
                               [e.model_dump() for e in payload.entries])
    log_action(db, user.user_id, "hr_honor_announce", f"{payload.month} {payload.scope_code}", client_ip(request))
    return {"announced": len(rows)}


@router.get("/hr/honors")
def hr_honors(user: CurrentUser, db: DbSession, scope_code: str | None = None):
    hr_service.require(user)
    return hr_service.honor_board(db, scope_code) or {"month": None, "items": []}


@router.get("/honor-board")
def public_honor_board(db: DbSession, viewer: OptionalUser, scope_code: str | None = None):
    """Oxirgi peshtaxta. Tizimga kirmaganlarga sektor xodimlari ko'rsatilmaydi."""
    return hr_service.honor_board(db, scope_code, public=viewer is None) or {"month": None, "items": []}


# ------------------------------------------------------------------ kabinet
@router.get("/me/warnings")
def my_warnings(user: CurrentUser, db: DbSession):
    rows = db.query(HrWarning).filter(HrWarning.user_id == user.user_id).order_by(HrWarning.id.desc()).all()
    names = _names(db, [r.issued_by for r in rows])
    return [_warning_out(row, names) for row in rows]


@router.post("/me/warnings/{warning_id}/ack")
def ack_warning(warning_id: int, user: CurrentUser, db: DbSession):
    row = db.query(HrWarning).filter(HrWarning.id == warning_id, HrWarning.user_id == user.user_id).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topilmadi")
    if row.acknowledged_at is None:
        row.acknowledged_at = datetime.utcnow()
        db.commit()
    return {"ok": True}


@router.get("/me/warnings/count")
def my_warnings_count(user: CurrentUser, db: DbSession):
    count = db.query(HrWarning).filter(
        HrWarning.user_id == user.user_id, HrWarning.acknowledged_at.is_(None)
    ).count()
    return {"count": count}


# Avval e'lon qilingan peshtaxtalar oyma-oy
@router.get("/hr/honors/months")
def hr_honor_months(user: CurrentUser, db: DbSession):
    hr_service.require(user)
    rows = db.query(HrHonor.month, HrHonor.scope_code).distinct().order_by(HrHonor.month.desc()).all()
    return [{"month": m, "scope_code": c, "scope_name": "Respublika" if c == REPUBLIC_CODE else region_name(c)}
            for m, c in rows]


# ------------------------------------------------------------------ tuzilma
@router.get("/hr/structure")
def structure_overview(user: CurrentUser, db: DbSession):
    """Hududlar ro'yxati (tuzilma bo'limi uchun)."""
    access = hr_service.require(user)
    return hr_structure.overview(db, access)


@router.get("/hr/structure/{code}")
def structure(code: str, user: CurrentUser, db: DbSession):
    """Hududning lavozimlar daraxti: kim qaysi o'rinda, qaysi o'rin bo'sh."""
    access = hr_service.require(user)
    return hr_structure.build(db, access, code.zfill(2))


class StructureAssignIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    role: str = Field(max_length=32)
    district: str = Field(pattern=r"^\d{2}$")
    sector: str | None = Field(default=None, pattern="^[AB]$")
    unit_id: int | None = None
    position: str | None = Field(default=None, max_length=255)
    reason: str | None = Field(default=None, max_length=2000)


@router.post("/hr/structure/assign")
def structure_assign(payload: StructureAssignIn, user: CurrentUser, db: DbSession, request: Request):
    access = hr_service.require(user)
    target = db.query(User).filter(User.user_id == payload.user_id).first()
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    slot = {
        "role": payload.role,
        "district": payload.district,
        "sector": payload.sector,
        "unit_id": payload.unit_id,
        "position": payload.position,
    }
    result = hr_structure.assign(db, access, user, target, slot, payload.reason or "")
    log_action(db, user.user_id, "hr_structure_assign", f"{target.user_id} → {payload.position}", client_ip(request))
    return result
