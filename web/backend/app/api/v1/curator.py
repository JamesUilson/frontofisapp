"""Kurator (mas'ul xodim) paneli — Yoshlar ishlari agentligining hududiy xodimi.

HR kadr qarorlarini qiladi; kurator esa o'z hududidagi front-ofis faoliyatini
kuzatadi: faollik reytingi, hisobot ijrosi, tadbirlar, jamoa qamrovi.
Ogohlantirish va HR'ga taklif — umumiy HR API orqali.

  GET /curator/overview — barcha ko'rsatkichlar bitta so'rovda
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession
from app.models import (
    AttendanceEvent,
    AttendanceRecord,
    HrRequest,
    HrWarning,
    Role,
    SectorKind,
    SectorUnit,
    User,
)
from app.services import hr_service
from app.utils.regions import REGIONS, region_name

router = APIRouter(prefix="/curator", tags=["curator"])

VIEWERS = (Role.CURATOR, Role.SUPERADMIN, Role.HR_HEAD)


@router.get("/overview")
def overview(user: CurrentUser, db: DbSession):
    if user.role not in VIEWERS:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Kurator paneli sizga ochilmagan")
    access = hr_service.Access(user)
    codes = access.codes
    data = hr_service.people(db, access)
    rows = data["items"]
    months = data["months"]
    current = data["current_month"]
    summary = hr_service.summary(rows, months, codes)

    # ---------------------------------------------------- faollik reytingi
    ranking = sorted(
        rows,
        key=lambda r: (-(r["rating"] or 0), -(r["average"] or 0), r["full_name"] or ""),
    )
    for index, row in enumerate(ranking, start=1):
        row["rank"] = index

    # ---------------------------------------------------- hisobot ijrosi
    last_month = months[-1] if months else current
    compliance = []
    for code in [r["code"] for r in summary["regions"]]:
        people = [r for r in rows if r["district"] == code]
        due = [r for r in people if any(m["month"] == last_month and m.get("counted") for m in r["months"])]
        submitted = [r for r in due if any(m["month"] == last_month and m["has_report"] for m in r["months"])]
        current_done = [r for r in people if (r["current"] or {}).get("has_report")]
        tasks = sum((r["current"] or {}).get("tasks", 0) for r in people)
        compliance.append(
            {
                "code": code,
                "name": region_name(code),
                "people": len(people),
                "due": len(due),
                "submitted": len(submitted),
                "pct": round(100 * len(submitted) / len(due)) if due else None,
                "current_submitted": len(current_done),
                "current_tasks": tasks,
            }
        )
    missing = [
        {
            "user_id": r["user_id"],
            "full_name": r["full_name"],
            "position": r["position"],
            "region_name": r["region_name"],
            "track": r["track"],
        }
        for r in rows
        if any(m["month"] == last_month and m.get("counted") and not m["has_report"] for m in r["months"])
    ]

    # ---------------------------------------------------- tadbirlar (90 kun)
    since = datetime.utcnow() - timedelta(days=90)
    events_q = db.query(AttendanceEvent).filter(AttendanceEvent.starts_at >= since)
    if codes is not None:
        events_q = events_q.filter(AttendanceEvent.region_code.in_(codes or [""]))
    events = events_q.order_by(AttendanceEvent.starts_at.desc()).limit(200).all()
    attendance = dict(
        db.query(AttendanceRecord.event_id, func.count(AttendanceRecord.id))
        .filter(AttendanceRecord.event_id.in_([e.id for e in events] or [0]))
        .group_by(AttendanceRecord.event_id)
        .all()
    )
    by_month: Counter = Counter(e.starts_at.strftime("%Y-%m") for e in events)
    creators = {u.user_id: u for u in db.query(User).filter(User.user_id.in_({e.created_by for e in events} or {""})).all()}

    # ---------------------------------------------------- jamoa qamrovi
    members_q = db.query(User.district, func.count(User.id)).filter(
        User.role == Role.MEMBER, User.is_active.is_(True), User.approval_status == "approved"
    )
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    new_members_q = db.query(User.district, func.count(User.id)).filter(
        User.role == Role.MEMBER, User.approved_at >= month_start
    )
    units_q = db.query(SectorUnit).filter(SectorUnit.is_active.is_(True))
    if codes is not None:
        members_q = members_q.filter(User.district.in_(codes or [""]))
        new_members_q = new_members_q.filter(User.district.in_(codes or [""]))
        units_q = units_q.filter(SectorUnit.region_code.in_(codes or [""]))
    members = dict(members_q.group_by(User.district).all())
    new_members = dict(new_members_q.group_by(User.district).all())
    units = units_q.all()
    staffed = defaultdict(set)
    for r in rows:
        if r["unit_id"]:
            staffed[r["unit_id"]].add(r["user_id"])
    coverage = []
    for region in REGIONS:
        code = region["code"]
        if codes is not None and code not in codes:
            continue
        mine = [u for u in units if u.region_code == code]
        otm = [u for u in mine if u.kind == SectorKind.OTM]
        dist = [u for u in mine if u.kind == SectorKind.DISTRICT]
        coverage.append(
            {
                "code": code,
                "name": region["uz"],
                "members": members.get(code, 0),
                "new_members": new_members.get(code, 0),
                "otm_total": len(otm),
                "otm_staffed": sum(1 for u in otm if staffed.get(u.id)),
                "district_total": len(dist),
                "district_staffed": sum(1 for u in dist if staffed.get(u.id)),
            }
        )
    empty_units = [
        {"id": u.id, "name": u.name_uz, "kind": u.kind, "region_name": region_name(u.region_code)}
        for u in units
        if not staffed.get(u.id)
    ][:100]

    # ---------------------------------------------------- tumanlar / OTMlar kesimi
    unit_members = dict(
        db.query(User.unit_id, func.count(User.id))
        .filter(User.role == Role.MEMBER, User.is_active.is_(True), User.approval_status == "approved",
                User.unit_id.in_([u.id for u in units] or [0]))
        .group_by(User.unit_id)
        .all()
    )
    by_unit: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        if r["unit_id"]:
            by_unit[r["unit_id"]].append(r)
    unit_rows = []
    for u in sorted(units, key=lambda x: (x.region_code, x.kind != SectorKind.DISTRICT, x.sort_order or 0, x.name_uz)):
        people = by_unit.get(u.id, [])
        scored = [r["average"] for r in people if r["average"] is not None]
        counts = Counter(r["status"] for r in people)
        due = [r for r in people if any(m["month"] == last_month and m.get("counted") for m in r["months"])]
        submitted = [r for r in due if any(m["month"] == last_month and m["has_report"] for m in r["months"])]
        chief = next((r for r in people if r.get("role") == Role.SECTOR_CHIEF), None)
        unit_rows.append(
            {
                "id": u.id,
                "kind": u.kind,
                "code": u.region_code,
                "name": u.name_uz,
                "staff": len(people),
                "ok": counts.get("ok", 0),
                "warn": counts.get("warn", 0),
                "demote": counts.get("demote", 0),
                "new": counts.get("new", 0),
                "active_pct": round(100 * counts.get("ok", 0) / len(people)) if people else None,
                "average": round(sum(scored) / len(scored), 2) if scored else None,
                "due": len(due),
                "submitted": len(submitted),
                "report_pct": round(100 * len(submitted) / len(due)) if due else None,
                "current_submitted": sum(1 for r in people if (r["current"] or {}).get("has_report")),
                "members": unit_members.get(u.id, 0),
                "chief": chief["full_name"] if chief else None,
                "chief_id": chief["user_id"] if chief else None,
            }
        )

    # ---------------------------------------------------- mening faoliyatim
    my_warnings = db.query(func.count(HrWarning.id)).filter(HrWarning.issued_by == user.user_id).scalar() or 0
    my_requests = db.query(HrRequest).filter(HrRequest.proposed_by == user.user_id).all()

    return {
        "months": months,
        "current_month": current,
        "last_month": last_month,
        "regions": access.as_dict()["regions"],
        "summary": summary,
        "ranking": ranking,
        "compliance": compliance,
        "missing_reports": missing,
        "events": {
            "total": len(events),
            "by_month": dict(sorted(by_month.items())),
            "attendees": sum(attendance.values()),
            "items": [
                {
                    "id": e.id,
                    "title": e.title,
                    "region_name": region_name(e.region_code) if e.region_code else None,
                    "starts_at": e.starts_at,
                    "location": e.location,
                    "event_type": e.event_type,
                    "attendees": attendance.get(e.id, 0),
                    "created_by": (creators.get(e.created_by).full_name if creators.get(e.created_by) else e.created_by),
                }
                for e in events[:30]
            ],
        },
        "coverage": coverage,
        "empty_units": empty_units,
        "units": unit_rows,
        "mine": {
            "warnings": my_warnings,
            "proposals": len(my_requests),
            "proposals_done": sum(1 for r in my_requests if r.stage == "done"),
            "proposals_open": sum(1 for r in my_requests if r.stage in ("hr_review", "head_review")),
        },
    }
