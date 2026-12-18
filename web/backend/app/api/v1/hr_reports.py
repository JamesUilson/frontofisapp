"""HR'ning oylik kadrlar hisoboti.

Hisobotning asosiy qismi avtomatik to'ldiriladi: o'sha oyda bajarilgan kadr
o'zgarishlari (kim kimni almashtirgani, kim tushirilgani/tiklangani),
ogohlantirishlar va so'rovlar statistikasi. HR izoh, muammolar, takliflar va
fayl qo'shib yuboradi.

  • Viloyat HR → respublika HR va bosh administrator ko'rib chiqadi
  • Respublika HR → bosh administrator ko'rib chiqadi

  GET  /hr/reports/draft?month=YYYY-MM   — avtomatik qism (+ shu oy yuborilgani)
  POST /hr/reports                        — yuborish / qaytarilganini qayta yuborish
  GET  /hr/reports/mine                   — mening hisobotlarim
  GET  /hr/reports/inbox                  — ko'rib chiqish uchun kelganlar
  GET  /hr/reports/{id}
  POST /hr/reports/{id}/review            — qabul qilish yoki qaytarish
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession, client_ip
from app.models import REPUBLIC_CODE, HrReport, HrRequest, HrStage, HrWarning, Role, User
from app.services import hr_service
from app.services.logging_service import log_action, notify
from app.utils.regions import region_name

router = APIRouter(prefix="/hr/reports", tags=["hr:reports"])

AUTHOR_ROLES = (Role.HR_HEAD, Role.HR)
STATUS_LABELS = {"submitted": "Ko'rib chiqilmoqda", "accepted": "Qabul qilindi", "returned": "Qaytarildi"}


def _author_scope(user: User) -> str:
    if user.role == Role.HR:
        return (user.district or "").zfill(2)
    return REPUBLIC_CODE


def _require_author(user: User) -> None:
    if user.role not in AUTHOR_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Kadrlar hisobotini HR topshiradi")


def _month_bounds(month: str) -> tuple[datetime, datetime]:
    start = datetime.strptime(f"{month}-01", "%Y-%m-%d")
    end = datetime(start.year + (start.month == 12), start.month % 12 + 1, 1)
    return start, end


def _allowed_months(today: datetime | None = None) -> list[str]:
    now = today or datetime.utcnow()
    year, month = now.year, now.month
    result = []
    for _ in range(3):
        result.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    return result


def build(db, user: User, month: str) -> dict:
    """Hisobotning avtomatik qismi: kadr o'zgarishlari va ko'rsatkichlar."""
    scope = _author_scope(user)
    start, end = _month_bounds(month)

    requests = db.query(HrRequest).filter(HrRequest.created_at < end)
    warnings = db.query(HrWarning).filter(HrWarning.created_at >= start, HrWarning.created_at < end)
    if scope != REPUBLIC_CODE:
        requests = requests.filter(HrRequest.region_code == scope)
        warnings = warnings.filter(HrWarning.region_code == scope)
    requests = requests.all()
    warnings = warnings.all()

    done = sorted(
        (r for r in requests if r.stage == HrStage.DONE and r.decided_at and start <= r.decided_at < end),
        key=lambda r: r.decided_at,
    )
    ids = {r.target_id for r in done} | {r.candidate_id for r in done if r.candidate_id} | {r.decided_by for r in done if r.decided_by}
    users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_(ids or {""})).all()}

    changes = []
    for row in done:
        snap = json.loads(row.snapshot) if row.snapshot else {}
        target = users.get(row.target_id)
        candidate = users.get(row.candidate_id) if row.candidate_id else None
        decider = users.get(row.decided_by) if row.decided_by else None
        previous = snap.get("position") or hr_service.ROLE_TITLES.get(snap.get("role"), snap.get("role") or "")
        changes.append(
            {
                "id": row.id,
                "date": row.decided_at.strftime("%Y-%m-%d"),
                "kind": row.kind,
                "kind_label": hr_service.KIND_LABELS.get(row.kind, row.kind),
                "target_id": row.target_id,
                "target_name": target.full_name if target else row.target_id,
                "position": previous or (hr_service.position_title(target) if target else ""),
                "candidate_id": row.candidate_id,
                "candidate_name": candidate.full_name if candidate else None,
                "region_name": region_name(row.region_code) if row.region_code else None,
                "reason": row.reason,
                "decided_by": decider.full_name if decider else row.decided_by,
            }
        )

    created = [r for r in requests if start <= r.created_at < end]
    kinds = Counter(c["kind"] for c in changes)
    levels = Counter(w.level for w in warnings)
    stats = {
        "replaced": kinds.get("replace", 0),
        "demoted": kinds.get("demote", 0),
        "restored": kinds.get("restore", 0),
        "appointed": kinds.get("appoint", 0),
        "requests_created": len(created),
        "requests_rejected": sum(1 for r in created if r.stage == HrStage.REJECTED),
        "requests_open": sum(1 for r in requests if r.stage in HrStage.OPEN),
        "warnings": len(warnings),
        "warnings_by_level": {str(k): v for k, v in sorted(levels.items())},
        "warned_people": len({w.user_id for w in warnings}),
    }
    # Hozirgi holat (yuborilgan paytdagi surat)
    access = hr_service.Access(user)
    people = hr_service.people(db, access)
    total = hr_service.summary(people["items"], people["months"], access.codes)["total"]
    stats["staff_total"] = total["total"]
    stats["staff_ok"] = total["ok"]
    stats["staff_warn"] = total["warn"]
    stats["staff_demote"] = total["demote"]
    stats["staff_new"] = total["new"]
    return {
        "month": month,
        "scope_code": scope,
        "scope_name": "Respublika" if scope == REPUBLIC_CODE else region_name(scope),
        "changes": changes,
        "stats": stats,
    }


def _out(row: HrReport, names: dict[str, User] | None = None) -> dict:
    names = names or {}
    author = names.get(row.user_id)
    reviewer = names.get(row.reviewed_by) if row.reviewed_by else None
    return {
        "id": row.id,
        "user_id": row.user_id,
        "author_name": author.full_name if author else row.user_id,
        "author_role": row.author_role,
        "scope_code": row.scope_code,
        "scope_name": "Respublika" if row.scope_code == REPUBLIC_CODE else region_name(row.scope_code),
        "month": row.month,
        "summary": row.summary,
        "challenges": row.challenges,
        "suggestions": row.suggestions,
        "attachment": row.attachment,
        "changes": json.loads(row.changes or "[]"),
        "stats": json.loads(row.stats or "{}"),
        "status": row.status,
        "status_label": STATUS_LABELS.get(row.status, row.status),
        "reviewed_by_name": reviewer.full_name if reviewer else None,
        "reviewed_at": row.reviewed_at,
        "review_comment": row.review_comment,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _names(db, rows: list[HrReport]) -> dict[str, User]:
    ids = {r.user_id for r in rows} | {r.reviewed_by for r in rows if r.reviewed_by}
    return {u.user_id: u for u in db.query(User).filter(User.user_id.in_(ids or {""})).all()}


def _can_review(user: User, row: HrReport) -> bool:
    if user.role == Role.SUPERADMIN:
        return True
    return user.role == Role.HR_HEAD and row.author_role == Role.HR


# ------------------------------------------------------------------ yo'llar
@router.get("/draft")
def draft(user: CurrentUser, db: DbSession, month: str = Query(pattern=r"^\d{4}-\d{2}$")):
    _require_author(user)
    if month not in _allowed_months():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat so'nggi 3 oy uchun hisobot tayyorlanadi")
    data = build(db, user, month)
    existing = db.query(HrReport).filter(HrReport.user_id == user.user_id, HrReport.month == month).first()
    data["existing"] = _out(existing, _names(db, [existing])) if existing else None
    data["months"] = _allowed_months()
    return data


class ReportIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    summary: str = Field(min_length=10, max_length=8000)
    challenges: str | None = Field(default=None, max_length=4000)
    suggestions: str | None = Field(default=None, max_length=4000)
    attachment: str | None = Field(default=None, max_length=500)


@router.post("")
def submit(payload: ReportIn, user: CurrentUser, db: DbSession, request: Request):
    _require_author(user)
    if payload.month not in _allowed_months():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat so'nggi 3 oy uchun hisobot topshiriladi")
    row = db.query(HrReport).filter(HrReport.user_id == user.user_id, HrReport.month == payload.month).first()
    if row is not None and row.status == "accepted":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu oy hisoboti qabul qilingan — o'zgartirib bo'lmaydi")
    data = build(db, user, payload.month)
    if row is None:
        row = HrReport(user_id=user.user_id, month=payload.month)
        db.add(row)
    row.author_role = user.role
    row.scope_code = data["scope_code"]
    row.summary = payload.summary.strip()
    row.challenges = (payload.challenges or "").strip() or None
    row.suggestions = (payload.suggestions or "").strip() or None
    row.attachment = payload.attachment
    row.changes = json.dumps(data["changes"], ensure_ascii=False)
    row.stats = json.dumps(data["stats"], ensure_ascii=False)
    row.status = "submitted"
    row.review_comment = None
    row.reviewed_by = None
    row.reviewed_at = None
    row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(row)

    reviewers = db.query(User).filter(User.role == Role.SUPERADMIN, User.is_active.is_(True)).all()
    if user.role == Role.HR:
        reviewers += db.query(User).filter(User.role == Role.HR_HEAD, User.is_active.is_(True)).all()
    for person in reviewers:
        notify(db, person.user_id, "Yangi kadrlar hisoboti",
               f"{user.full_name or user.user_id} — {data['scope_name']}, {payload.month}", "info",
               "/cabinet/hr-reports?tab=inbox")
    log_action(db, user.user_id, "hr_report", f"{payload.month} {data['scope_code']}", client_ip(request))
    return _out(row, _names(db, [row]))


@router.get("/mine")
def mine(user: CurrentUser, db: DbSession):
    _require_author(user)
    rows = db.query(HrReport).filter(HrReport.user_id == user.user_id).order_by(HrReport.month.desc()).all()
    names = _names(db, rows)
    return [_out(r, names) for r in rows]


@router.get("/inbox")
def inbox(user: CurrentUser, db: DbSession):
    if user.role not in (Role.SUPERADMIN, Role.HR_HEAD):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    query = db.query(HrReport)
    if user.role == Role.HR_HEAD:
        query = query.filter(HrReport.author_role == Role.HR)
    rows = query.order_by(HrReport.updated_at.desc()).limit(300).all()
    names = _names(db, rows)
    return [_out(r, names) for r in rows]


@router.get("/{report_id}")
def detail(report_id: int, user: CurrentUser, db: DbSession):
    row = db.get(HrReport, report_id)
    if row is None or (row.user_id != user.user_id and not _can_review(user, row)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    return _out(row, _names(db, [row]))


class ReviewIn(BaseModel):
    action: str = Field(pattern="^(accept|return)$")
    comment: str | None = Field(default=None, max_length=2000)


@router.post("/{report_id}/review")
def review(report_id: int, payload: ReviewIn, user: CurrentUser, db: DbSession, request: Request):
    row = db.get(HrReport, report_id)
    if row is None or not _can_review(user, row):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    if payload.action == "return" and not (payload.comment or "").strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Qaytarish sababini yozing")
    row.status = "accepted" if payload.action == "accept" else "returned"
    row.reviewed_by = user.user_id
    row.reviewed_at = datetime.utcnow()
    row.review_comment = (payload.comment or "").strip() or None
    db.commit()
    notify(
        db, row.user_id,
        f"Kadrlar hisoboti ({row.month}) " + ("qabul qilindi" if row.status == "accepted" else "qaytarildi"),
        row.review_comment or "", "success" if row.status == "accepted" else "warning", "/cabinet/reports",
    )
    log_action(db, user.user_id, f"hr_report_{payload.action}", f"#{row.id}", client_ip(request))
    return _out(row, _names(db, [row]))
