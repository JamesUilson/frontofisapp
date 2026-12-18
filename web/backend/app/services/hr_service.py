"""Kadrlar (HR) bo'limi mantig'i.

Kim nima qiladi
---------------
  • Bosh administrator va respublika HR — barcha hududlar: ogohlantirish,
    tushirish, almashtirish, tiklash, tayinlash to'g'ridan-to'g'ri bajariladi;
    viloyat HR so'rovlari va takliflarni tasdiqlaydi.
  • Viloyat HR — o'z viloyati: ogohlantiradi, kadr so'rovini yuboradi
    (respublika HR ruxsatidan keyin bajariladi), takliflarni ko'rib chiqadi.
  • Yoshlar ishlari agentligi mas'ul xodimi — biriktirilgan hududlar (bo'sh —
    hammasi): nazorat, ogohlantirish va HR'ga taklif.
  • Respublika koordinatori (birinchi o'rinbosar ham) — faqat biriktirilgan
    hududlari; hudud administratori — o'z hududi: ko'radi va taklif yuboradi.

Faollik holati
--------------
Rotatsiyadagi ball (`rotation_service.month_score`) bilan bir xil: so'nggi
3 ta tugagan oyning o'rtachasi. Ammo 2 000+ kishini bittalab hisoblash sekin,
shuning uchun bu yerda **bir nechta umumiy so'rov** bilan hisoblanadi.

  • yashil (`ok`)      — o'rtacha ≥ 12
  • sariq (`warn`)     — 8 … 12
  • qizil (`demote`)   — < 8 (almashtirish tavsiya etiladi)
  • ko'k (`new`)       — yangi qo'shilgan: hali birorta to'liq oy ishlamagan

Yangi qo'shilganlarga qo'shilgan oyidan oldingi oylar hisoblanmaydi
(oyning 10-sanasigacha qo'shilgan bo'lsa — o'sha oy hisobga olinadi).
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    REPUBLIC_CODE,
    HrHonor,
    HrKind,
    HrRequest,
    HrStage,
    HrWarning,
    Rating,
    Report,
    Role,
    SectorReport,
    SectorReportStatus,
    SectorUnit,
    User,
    UserTask,
)
from app.services import card_service, rotation_service, sector_service
from app.services.logging_service import log_action, notify
from app.utils.regions import REGIONS, region_name, region_order

#: HR nazoratidagi xodimlar (koordinatorlar) — asosiy tarkib va sektorlar
STAFF_ROLES = (Role.USER, Role.ADMIN, Role.SECTOR_LEAD, Role.SECTOR_CHIEF, Role.SECTOR_COORD)
#: Tushirish/almashtirish mumkin bo'lgan rollar
ACTIONABLE_ROLES = STAFF_ROLES
#: Tayinlashda tanlash mumkin bo'lgan rollar
APPOINT_ROLES = (Role.USER, Role.SECTOR_CHIEF, Role.SECTOR_COORD, Role.SECTOR_LEAD, Role.ADMIN)

NO_LOGIN_DAYS = 30
WARNING_WINDOW_DAYS = 90
WARNING_LEVELS = {1: "Ogohlantirish", 2: "Qattiq ogohlantirish", 3: "Oxirgi ogohlantirish"}
#: Oyning shu sanasigacha qo'shilgan bo'lsa — o'sha oy ham hisobga olinadi
JOIN_GRACE_DAY = 10

ROLE_TITLES = {
    Role.USER: "Koordinator",
    Role.ADMIN: "Hudud administratori",
    Role.SECTOR_LEAD: "Sektor muvofiqlashtiruvchisi",
    Role.SECTOR_CHIEF: "Sektor bosh koordinatori",
    Role.SECTOR_COORD: "Sektor koordinatori",
    Role.MEMBER: "A'zo",
}


# ================================================================== huquqlar
class Access:
    """Joriy foydalanuvchining HR panelidagi imkoniyatlari."""

    def __init__(self, user: User):
        self.user = user
        role = user.role
        if role in (Role.SUPERADMIN, Role.HR_HEAD):
            self.level = "head"
        elif role == Role.HR:
            self.level = "hr"
        elif role == Role.CURATOR:
            self.level = "curator"
        elif role in (Role.REPUBLIC, Role.ADMIN):
            self.level = "observer"
        else:
            self.level = None

    # --- hududlar
    @property
    def codes(self) -> list[str] | None:
        """Ko'rinadigan hudud kodlari (`None` — butun respublika)."""
        role = self.user.role
        if self.level == "head":
            return None
        if role == Role.CURATOR:
            # Hududiy kurator: o'z viloyati (+ qo'shimcha biriktirilganlar);
            # respublika darajasidagi («00») kurator — barcha hududlar
            return curator_codes(self.user)
        if role == Role.REPUBLIC:
            return self.user.supervised_codes
        district = (self.user.district or "").zfill(2) if self.user.district else ""
        return [district] if district and district != REPUBLIC_CODE else []

    def sees(self, code: str | None) -> bool:
        codes = self.codes
        return codes is None or (bool(code) and code in codes)

    # --- amallar
    @property
    def can_view(self) -> bool:
        return self.level is not None

    @property
    def can_warn(self) -> bool:
        return self.level in ("head", "hr", "curator")

    @property
    def can_act(self) -> bool:
        """Kadr amalini ruxsatsiz bajarish (respublika HR, bosh administrator)."""
        return self.level == "head"

    @property
    def can_request(self) -> bool:
        """Respublika HR ruxsatini so'rab kadr so'rovi yuborish (viloyat HR)."""
        return self.level == "hr"

    @property
    def can_propose(self) -> bool:
        return self.level in ("curator", "observer")

    @property
    def can_review(self) -> bool:
        """Takliflarni ko'rib chiqish (viloyat HR va respublika HR)."""
        return self.level in ("head", "hr")

    @property
    def can_announce(self) -> bool:
        return self.level in ("head", "hr")

    def as_dict(self) -> dict:
        codes = self.codes
        return {
            "level": self.level,
            "codes": codes,
            "regions": [
                {"code": r["code"], "name": r["uz"]}
                for r in REGIONS
                if codes is None or r["code"] in codes
            ],
            "can_warn": self.can_warn,
            "can_act": self.can_act,
            "can_request": self.can_request,
            "can_propose": self.can_propose,
            "can_review": self.can_review,
            "can_announce": self.can_announce,
        }


def curator_codes(user: User) -> list[str] | None:
    district = (user.district or "").zfill(2) if user.district else ""
    codes = [district] if district and district != REPUBLIC_CODE else []
    for code in user.supervised_codes:
        if code not in codes:
            codes.append(code)
    if not codes and district == REPUBLIC_CODE:
        return None
    return codes


def require(user: User) -> Access:
    access = Access(user)
    if not access.can_view:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "HR paneli sizga ochilmagan")
    return access


def ensure_sees(access: Access, target: User) -> None:
    if not access.sees(target.district):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu xodim sizga biriktirilgan hududda emas")


# ================================================================== sanalar
def _parse_date(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(text[: len(datetime.now().strftime(fmt))], fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text[:19])
    except ValueError:
        return None


def joined_at(user: User) -> datetime | None:
    """Xodim tizimga qachon qo'shilgan (eng erta ma'lum sana)."""
    dates = [d for d in (_parse_date(user.joined_date), _parse_date(user.registered_date), user.approved_at) if d]
    return min(dates) if dates else None


def counted_months(user: User, months: list[str]) -> list[str]:
    """Xodim uchun hisobga olinadigan oylar (qo'shilishidan keyingilari)."""
    start = joined_at(user)
    if start is None:
        return months
    result = []
    for month in months:
        first = datetime.strptime(f"{month}-01", "%Y-%m-%d")
        cutoff = first + timedelta(days=JOIN_GRACE_DAY - 1)
        if start <= cutoff.replace(hour=23, minute=59):
            result.append(month)
    return result


def current_month(today: datetime | None = None) -> str:
    return (today or datetime.utcnow()).strftime("%Y-%m")


# ================================================================== ballar
def score_table(db: Session, user_ids: list[str], months: list[str]) -> dict[tuple[str, str], dict]:
    """(user_id, oy) → {score, report_score, has_report, tasks} — umumiy so'rovlar bilan.

    Natija `rotation_service.month_score` bilan bir xil qoidada hisoblanadi.
    """
    ids = set(user_ids)
    if not ids or not months:
        return {}
    month_set = set(months)

    # 1) Oylik hisobotlar: har oy uchun eng oxirgisi
    latest: dict[tuple[str, str], Report] = {}
    for report in db.query(Report).filter(Report.month_year.in_(month_set)).order_by(Report.id).all():
        if report.user_id in ids:
            latest[(report.user_id, report.month_year)] = report
    ratings = {}
    if latest:
        report_ids = [r.id for r in latest.values()]
        for chunk in range(0, len(report_ids), 800):
            for rating in db.query(Rating).filter(Rating.report_id.in_(report_ids[chunk:chunk + 800])).all():
                ratings.setdefault(rating.report_id, rating)

    # 2) Sektor hisobotlari (oylik hisobot bo'lmaganda)
    sector_latest: dict[tuple[str, str], SectorReport] = {}
    for row in (
        db.query(SectorReport)
        .filter(SectorReport.month_year.in_(month_set), SectorReport.status != SectorReportStatus.REJECTED)
        .order_by(SectorReport.id)
        .all()
    ):
        if row.user_id in ids:
            sector_latest[(row.user_id, row.month_year)] = row

    # 3) Bajarilgan topshiriqlar
    first = datetime.strptime(f"{min(months)}-01", "%Y-%m-%d")
    tasks: dict[tuple[str, str], int] = defaultdict(int)
    for completed_by, completed_at in (
        db.query(UserTask.completed_by, UserTask.completed_at)
        .filter(UserTask.status == "completed", UserTask.completed_at >= first)
        .all()
    ):
        if completed_by in ids and completed_at is not None:
            key = (completed_by, completed_at.strftime("%Y-%m"))
            if key[1] in month_set:
                tasks[key] += 1

    table: dict[tuple[str, str], dict] = {}
    for uid in ids:
        for month in months:
            report = latest.get((uid, month))
            report_score = 0.0
            if report is not None:
                rating = ratings.get(report.id)
                if rating is not None:
                    report_score = float(rating.total or 0)
                elif (report.status or "") in ("submitted", "pending", "reviewed", "approved"):
                    report_score = 10.0
            else:
                sector_report = sector_latest.get((uid, month))
                if sector_report is not None:
                    report_score = float(sector_report.score) if sector_report.score is not None else 10.0
            done = tasks.get((uid, month), 0)
            task_score = min(float(done), rotation_service.TASKS_FOR_FULL) / rotation_service.TASKS_FOR_FULL * 20.0
            table[(uid, month)] = {
                "month": month,
                "has_report": report is not None or (uid, month) in sector_latest,
                "report_score": round(report_score, 2),
                "tasks": int(done),
                "score": round(
                    rotation_service.REPORT_WEIGHT * report_score + rotation_service.TASK_WEIGHT * task_score, 2
                ),
            }
    return table


def status_for(average: float | None) -> str:
    if average is None:
        return "new"
    return rotation_service.status_of(average)


# ================================================================== ro'yxat
def _units(db: Session) -> dict[int, SectorUnit]:
    return {unit.id: unit for unit in db.query(SectorUnit).all()}


def track_of(user: User) -> str:
    if user.role in (Role.SECTOR_LEAD, Role.SECTOR_CHIEF, Role.SECTOR_COORD) and user.sector in ("A", "B"):
        return user.sector
    return "main"


def position_title(user: User) -> str:
    custom = (user.position or "").strip()
    if custom:
        return custom
    if user.role in Role.SECTOR_ROLES:
        return sector_service.role_title(user.role, user.sector)
    return ROLE_TITLES.get(user.role, user.role)


def staff_query(db: Session, access: Access):
    query = db.query(User).filter(
        User.role.in_(STAFF_ROLES),
        User.is_active.is_(True),
        User.is_frozen.isnot(True),
    )
    codes = access.codes
    if codes is not None:
        query = query.filter(User.district.in_(codes or [""]))
    return query


def _warning_stats(db: Session, user_ids: list[str]) -> dict[str, dict]:
    since = datetime.utcnow() - timedelta(days=WARNING_WINDOW_DAYS)
    stats: dict[str, dict] = {}
    ids = set(user_ids)
    for row in (
        db.query(HrWarning).filter(HrWarning.created_at >= since).order_by(HrWarning.created_at).all()
    ):
        if row.user_id not in ids:
            continue
        item = stats.setdefault(row.user_id, {"count": 0, "max_level": 0, "last_at": None})
        item["count"] += 1
        item["max_level"] = max(item["max_level"], row.level)
        item["last_at"] = row.created_at
    return stats


def _open_requests(db: Session) -> dict[str, dict]:
    result = {}
    for row in db.query(HrRequest).filter(HrRequest.stage.in_(HrStage.OPEN)).all():
        result[row.target_id] = {"id": row.id, "kind": row.kind, "stage": row.stage}
    return result


def people(db: Session, access: Access, today: datetime | None = None) -> dict:
    """Nazoratdagi barcha xodimlar: holat ranglari, oylar kesimi va signal."""
    now = today or datetime.utcnow()
    months = rotation_service.recent_months(today=now)
    this_month = current_month(now)
    users = staff_query(db, access).all()
    ids = [u.user_id for u in users]
    table = score_table(db, ids, months + [this_month])
    warnings = _warning_stats(db, ids)
    requests = _open_requests(db)
    units = _units(db)

    rows = []
    for user in users:
        counted = counted_months(user, months)
        month_rows = [table.get((user.user_id, m)) for m in months]
        if counted:
            average = round(sum(table[(user.user_id, m)]["score"] for m in counted) / len(counted), 2)
        else:
            average = None
        last_login = user.last_login
        days = (now - last_login).days if last_login else None
        unit = units.get(user.unit_id) if user.unit_id else None
        warn = warnings.get(user.user_id, {})
        rows.append(
            {
                "user_id": user.user_id,
                "full_name": user.full_name,
                "avatar": user.avatar,
                "phone": user.phone,
                "role": user.role,
                "track": track_of(user),
                "sector": user.sector,
                "district": user.district,
                "region_name": region_name(user.district) if user.district else None,
                "unit_id": user.unit_id,
                "unit_name": unit.name_uz if unit else None,
                "position": position_title(user),
                "rating": round(float(user.rating or 0), 2),
                "average": average,
                "status": status_for(average),
                "months": [
                    {**(row or {"month": m, "score": 0, "has_report": False, "tasks": 0}),
                     "counted": m in counted}
                    for m, row in zip(months, month_rows)
                ],
                "current": table.get((user.user_id, this_month)),
                "joined_at": joined_at(user),
                "last_login": last_login,
                "days_since_login": days,
                "no_login": days is None or days >= NO_LOGIN_DAYS,
                "warnings": warn.get("count", 0),
                "warning_level": warn.get("max_level", 0),
                "last_warning_at": warn.get("last_at"),
                "open_request": requests.get(user.user_id),
            }
        )
    rows.sort(
        key=lambda r: (
            region_order(r["district"]),
            {"main": 0, "A": 1, "B": 2}.get(r["track"], 3),
            r["unit_name"] or "",
            {Role.ADMIN: 0, Role.SECTOR_LEAD: 0, Role.SECTOR_CHIEF: 1}.get(r["role"], 2),
            r["full_name"] or "",
        )
    )
    return {"months": months, "current_month": this_month, "items": rows}


def summary(rows: list[dict], months: list[str], codes: list[str] | None) -> dict:
    """Hududlar kesimidagi umumiy ko'rsatkichlar (analitika)."""
    def blank():
        return {"total": 0, "ok": 0, "warn": 0, "demote": 0, "new": 0, "no_login": 0,
                "main": 0, "A": 0, "B": 0, "score_sum": 0.0, "scored": 0, "warned": 0}

    total = blank()
    regions: dict[str, dict] = {}
    trend = {m: [0.0, 0] for m in months}
    for row in rows:
        code = row["district"] or "—"
        bucket = regions.setdefault(code, blank())
        for target in (total, bucket):
            target["total"] += 1
            target[row["status"]] += 1
            target[row["track"]] += 1
            if row["no_login"]:
                target["no_login"] += 1
            if row["warnings"]:
                target["warned"] += 1
            if row["average"] is not None:
                target["score_sum"] += row["average"]
                target["scored"] += 1
        for item in row["months"]:
            if item.get("counted"):
                trend[item["month"]][0] += item["score"]
                trend[item["month"]][1] += 1

    def finish(item: dict) -> dict:
        scored = item.pop("scored")
        item["average"] = round(item.pop("score_sum") / scored, 2) if scored else None
        item["active_pct"] = round(100 * item["ok"] / item["total"]) if item["total"] else 0
        return item

    region_rows = []
    for region in REGIONS:
        code = region["code"]
        if codes is not None and code not in codes:
            continue
        item = finish(regions.get(code, blank()))
        region_rows.append({"code": code, "name": region["uz"], **item})
    return {
        "total": finish(total),
        "regions": region_rows,
        "trend": [
            {"month": m, "average": round(s / n, 2) if n else None, "people": n}
            for m, (s, n) in trend.items()
        ],
    }


# ================================================================== ogohlantirish
def warn(db: Session, actor: User, target: User, level: int, reason: str) -> HrWarning:
    level = max(1, min(3, int(level or 1)))
    row = HrWarning(
        user_id=target.user_id,
        region_code=target.district,
        level=level,
        reason=reason.strip()[:2000],
        issued_by=actor.user_id,
        issuer_role=actor.role,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    title = WARNING_LEVELS[level]
    notify(
        db,
        target.user_id,
        f"{title}: faoliyatingiz bo'yicha",
        f"{row.reason}\n\nFaolligingizni oshirmasangiz, rotatsiya qoidasiga ko'ra o'rningizga "
        "faolroq a'zo tayinlanishi mumkin.",
        "danger" if level >= 2 else "warning",
        "/cabinet/warnings",
    )
    log_action(db, actor.user_id, "hr_warning", f"{target.user_id}: L{level} {row.reason[:200]}")
    return row


# ================================================================== so'rovlar
def _history_add(row: HrRequest, actor: User, action: str, comment: str | None = None) -> None:
    items = json.loads(row.history or "[]")
    items.append(
        {
            "at": datetime.utcnow().isoformat(timespec="seconds"),
            "by": actor.user_id,
            "name": actor.full_name,
            "role": actor.role,
            "action": action,
            "comment": (comment or "").strip() or None,
        }
    )
    row.history = json.dumps(items, ensure_ascii=False)
    row.updated_at = datetime.utcnow()


def snapshot_of(user: User) -> dict:
    return {
        "role": user.role,
        "sector": user.sector,
        "unit_id": user.unit_id,
        "district": user.district,
        "position": user.position,
        "supervised_regions": user.supervised_regions,
    }


def _apply_slot(db: Session, user: User, slot: dict, actor: User) -> None:
    """Kishini lavozimga qo'yish (tiklash, tayinlash, almashtirish)."""
    role = slot.get("role") or Role.USER
    if role not in APPOINT_ROLES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu lavozimga HR orqali tayinlab bo'lmaydi")
    rotation_service.unfreeze(db, user)
    user.role = role
    user.sector = slot.get("sector")
    user.unit_id = slot.get("unit_id")
    if slot.get("district"):
        user.district = slot["district"]
        user.region_code = slot["district"]
    if "position" in slot:
        user.position = slot.get("position")
    user.supervised_regions = slot.get("supervised_regions")
    user.is_active = True
    user.approval_status = "approved"
    user.approved_by = actor.user_id
    user.approved_at = datetime.utcnow()
    user.updated_at = datetime.utcnow()
    sector_service.normalize(db, user, exclude_id=user.id)


def validate(db: Session, access: Access, kind: str, target: User, candidate: User | None,
             slot: dict | None) -> None:
    """So'rov mazmunini tekshirish (yaratishda va bajarishda)."""
    if kind not in HrKind.ALL:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noma'lum amal")
    ensure_sees(access, target)
    if kind in (HrKind.DEMOTE, HrKind.REPLACE):
        if target.role not in ACTIONABLE_ROLES or target.is_frozen:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu xodim faol koordinator emas")
    if kind == HrKind.REPLACE:
        if candidate is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "O'ringa keladigan nomzodni tanlang")
        if candidate.user_id == target.user_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nomzod tushiriladigan xodimning o'zi bo'lmasin")
        if candidate.role != Role.MEMBER:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nomzod a'zo bo'lishi kerak")
        ensure_sees(access, candidate)
    if kind == HrKind.RESTORE:
        if not target.is_frozen and target.role != Role.MEMBER:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu hisob muzlatilmagan")
    if kind == HrKind.APPOINT:
        if target.role != Role.MEMBER:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat a'zoni tayinlash mumkin")
        if not slot or slot.get("role") not in APPOINT_ROLES:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Lavozimni tanlang")
        if slot.get("district") and not access.sees(slot["district"]):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")


def _last_snapshot(db: Session, user_id: str) -> dict | None:
    row = (
        db.query(HrRequest)
        .filter(
            HrRequest.target_id == user_id,
            HrRequest.stage == HrStage.DONE,
            HrRequest.kind.in_((HrKind.DEMOTE, HrKind.REPLACE)),
            HrRequest.snapshot.isnot(None),
        )
        .order_by(HrRequest.id.desc())
        .first()
    )
    return json.loads(row.snapshot) if row else None


def execute(db: Session, row: HrRequest, actor: User) -> dict:
    """Tasdiqlangan so'rovni bajarish."""
    target = db.query(User).filter(User.user_id == row.target_id).first()
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Xodim topilmadi")
    candidate = (
        db.query(User).filter(User.user_id == row.candidate_id).first() if row.candidate_id else None
    )
    slot = json.loads(row.payload) if row.payload else None
    validate(db, Access(actor), row.kind, target, candidate, slot)
    result: dict = {"kind": row.kind, "target": target.user_id}

    if row.kind in (HrKind.DEMOTE, HrKind.REPLACE):
        snap = snapshot_of(target)
        row.snapshot = json.dumps(snap, ensure_ascii=False)
        try:
            rotation_service.demote_to_member(db, target, actor, row.reason, commit=False)
        except ValueError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
        db.flush()
        if row.kind == HrKind.REPLACE and candidate is not None:
            _apply_slot(db, candidate, snap, actor)
            result["candidate"] = candidate.user_id
    elif row.kind == HrKind.RESTORE:
        snap = _last_snapshot(db, target.user_id) or {"role": Role.USER, "district": target.district}
        _apply_slot(db, target, snap, actor)
    elif row.kind == HrKind.APPOINT:
        _apply_slot(db, target, slot or {}, actor)

    row.stage = HrStage.DONE
    row.decided_by = actor.user_id
    row.decided_at = datetime.utcnow()
    db.commit()

    # Guvohnomalar yangi holatga moslanadi
    for person in (target, candidate):
        if person is not None:
            db.refresh(person)
            card_service.ensure_card(db, person)

    if row.kind == HrKind.REPLACE and candidate is not None:
        notify(db, candidate.user_id, "Siz koordinator etib tayinlandingiz",
               f"Lavozim: {position_title(candidate)}. Kabinetingizda yangi bo'limlar ochildi.",
               "success", "/cabinet")
    if row.kind in (HrKind.RESTORE, HrKind.APPOINT):
        notify(db, target.user_id,
               "Lavozimingiz tiklandi" if row.kind == HrKind.RESTORE else "Siz lavozimga tayinlandingiz",
               f"Lavozim: {position_title(target)}. Guvohnomangiz va maqolalaringiz ochildi.",
               "success", "/cabinet")
    log_action(db, actor.user_id, f"hr_{row.kind}", f"#{row.id} {target.user_id} → {row.candidate_id or '—'}")
    return result


def notify_reviewers(db: Session, row: HrRequest, title: str, body: str) -> None:
    """So'rovni ko'rib chiquvchilarga xabar: viloyat HR yoki respublika HR."""
    if row.stage == HrStage.HR_REVIEW:
        reviewers = db.query(User).filter(
            User.role == Role.HR, User.district == row.region_code, User.is_active.is_(True)
        ).all()
        if not reviewers:
            reviewers = db.query(User).filter(User.role == Role.HR_HEAD, User.is_active.is_(True)).all()
    else:
        reviewers = db.query(User).filter(User.role == Role.HR_HEAD, User.is_active.is_(True)).all()
    for person in reviewers:
        notify(db, person.user_id, title, body, "info", "/admin/hr?tab=requests")


def create_request(db: Session, access: Access, actor: User, kind: str, target: User,
                   candidate: User | None, reason: str, slot: dict | None) -> HrRequest:
    validate(db, access, kind, target, candidate, slot)
    existing = db.query(HrRequest).filter(
        HrRequest.target_id == target.user_id, HrRequest.stage.in_(HrStage.OPEN)
    ).first()
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Bu xodim bo'yicha ochiq so'rov bor (#{existing.id})")
    if access.can_act:
        stage = HrStage.HEAD_REVIEW  # darhol bajariladi
    elif access.can_request:
        stage = HrStage.HEAD_REVIEW
    elif access.can_propose:
        stage = HrStage.HR_REVIEW
    else:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Kadr so'rovi yuborish huquqi yo'q")
    row = HrRequest(
        kind=kind,
        stage=stage,
        target_id=target.user_id,
        candidate_id=candidate.user_id if candidate else None,
        region_code=target.district,
        reason=reason.strip()[:2000],
        payload=json.dumps(slot, ensure_ascii=False) if slot else None,
        proposed_by=actor.user_id,
        proposer_role=actor.role,
    )
    if access.can_request:
        row.endorsed_by = actor.user_id
        row.endorsed_at = datetime.utcnow()
    _history_add(row, actor, "created", reason)
    db.add(row)
    db.commit()
    db.refresh(row)

    if access.can_act:
        _history_add(row, actor, "approved", "Respublika HR qarori")
        execute(db, row, actor)
        db.refresh(row)
    else:
        notify_reviewers(
            db, row,
            "Yangi kadr so'rovi" if stage == HrStage.HEAD_REVIEW else "Kadr bo'yicha yangi taklif",
            f"#{row.id}: {target.full_name or target.user_id} — {KIND_LABELS[kind]}. Sabab: {row.reason[:300]}",
        )
    return row


KIND_LABELS = {
    HrKind.DEMOTE: "a'zolikka tushirish",
    HrKind.REPLACE: "almashtirish",
    HrKind.RESTORE: "lavozimga qaytarish",
    HrKind.APPOINT: "lavozimga tayinlash",
}


def decide(db: Session, access: Access, actor: User, row: HrRequest, action: str, comment: str | None) -> HrRequest:
    """approve | forward | reject | cancel"""
    if row.stage not in HrStage.OPEN:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "So'rov allaqachon yakunlangan")
    if not access.sees(row.region_code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu so'rov sizga tegishli emas")

    if action == "cancel":
        if row.proposed_by != actor.user_id and not access.can_act:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "So'rovni faqat yuborgan kishi bekor qiladi")
        row.stage = HrStage.CANCELLED
        _history_add(row, actor, "cancelled", comment)
        db.commit()
        return row

    if action == "reject":
        allowed = access.can_act or (access.level == "hr" and row.stage == HrStage.HR_REVIEW)
        if not allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Rad etish huquqi yo'q")
        if not (comment or "").strip():
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rad etish sababini yozing")
        row.stage = HrStage.REJECTED
        row.decided_by = actor.user_id
        row.decided_at = datetime.utcnow()
        row.decision_comment = comment.strip()[:2000]
        _history_add(row, actor, "rejected", comment)
        db.commit()
        notify(db, row.proposed_by, f"Kadr so'rovi #{row.id} rad etildi", row.decision_comment, "warning",
               "/admin/hr?tab=requests")
        return row

    if action == "forward":
        if access.level != "hr" or row.stage != HrStage.HR_REVIEW:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Taklifni faqat viloyat HR ma'qullab yuboradi")
        row.stage = HrStage.HEAD_REVIEW
        row.endorsed_by = actor.user_id
        row.endorsed_at = datetime.utcnow()
        _history_add(row, actor, "forwarded", comment)
        db.commit()
        notify_reviewers(db, row, "Kadr so'rovi ruxsatingizni kutmoqda",
                         f"#{row.id}: {KIND_LABELS[row.kind]}. Viloyat HR ma'qulladi.")
        return row

    if action == "approve":
        if not access.can_act:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Tasdiqlash — respublika HR vakolati")
        row.decision_comment = (comment or "").strip()[:2000] or None
        _history_add(row, actor, "approved", comment)
        db.commit()
        execute(db, row, actor)
        db.refresh(row)
        if row.proposed_by != actor.user_id:
            notify(db, row.proposed_by, f"Kadr so'rovi #{row.id} tasdiqlandi va bajarildi",
                   row.decision_comment or KIND_LABELS[row.kind], "success", "/admin/hr?tab=requests")
        return row

    raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noma'lum amal")


# ================================================================== nomzodlar
def candidates(db: Session, access: Access, region: str | None, q: str | None, limit: int = 40) -> list[dict]:
    """O'ringa nomzodlar: hududdagi tasdiqlangan faol a'zolar (reyting bo'yicha)."""
    query = db.query(User).filter(
        User.role == Role.MEMBER,
        User.is_active.is_(True),
        User.approval_status == "approved",
    )
    codes = [region] if region else access.codes
    if region and not access.sees(region):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    if codes is not None:
        query = query.filter(User.district.in_(codes or [""]))
    if q:
        like = f"%{q.strip()}%"
        query = query.filter((User.full_name.ilike(like)) | (User.user_id.ilike(like)) | (User.phone.ilike(like)))
    rows = query.order_by(User.is_frozen.asc(), User.rating.desc(), User.full_name).limit(limit).all()
    return [
        {
            "user_id": row.user_id,
            "full_name": row.full_name,
            "avatar": row.avatar,
            "district": row.district,
            "region_name": region_name(row.district) if row.district else None,
            "rating": round(float(row.rating or 0), 2),
            "was_coordinator": bool(row.is_frozen),
            "sector": row.sector,
        }
        for row in rows
    ]


def frozen(db: Session, access: Access) -> list[dict]:
    query = db.query(User).filter(User.is_frozen.is_(True))
    codes = access.codes
    if codes is not None:
        query = query.filter(User.district.in_(codes or [""]))
    result = []
    for row in query.order_by(User.frozen_at.desc()).limit(500).all():
        snap = _last_snapshot(db, row.user_id)
        result.append(
            {
                "user_id": row.user_id,
                "full_name": row.full_name,
                "district": row.district,
                "region_name": region_name(row.district) if row.district else None,
                "frozen_at": row.frozen_at,
                "frozen_reason": row.frozen_reason,
                "rating": round(float(row.rating or 0), 2),
                "previous_role": (snap or {}).get("role"),
                "previous_position": (snap or {}).get("position"),
            }
        )
    return result


# ================================================================== peshtaxta
def leaderboard(rows: list[dict], limit: int = 10) -> list[dict]:
    """Eng faollar: 3 oylik o'rtacha, so'ng joriy oy va reyting bo'yicha."""
    scored = [r for r in rows if r["average"] is not None]
    scored.sort(
        key=lambda r: (-(r["average"] or 0), -((r["current"] or {}).get("score") or 0), -r["rating"])
    )
    return scored[:limit]


def announce(db: Session, access: Access, actor: User, month: str, scope_code: str,
             entries: list[dict]) -> list[HrHonor]:
    if not access.can_announce:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Peshtaxtani HR e'lon qiladi")
    if scope_code != REPUBLIC_CODE and not access.sees(scope_code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    if scope_code == REPUBLIC_CODE and access.codes is not None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Respublika peshtaxtasini respublika HR e'lon qiladi")
    db.query(HrHonor).filter(HrHonor.month == month, HrHonor.scope_code == scope_code).delete()
    rows = []
    for rank, entry in enumerate(entries[:20], start=1):
        user = db.query(User).filter(User.user_id == entry["user_id"]).first()
        if user is None or (scope_code != REPUBLIC_CODE and user.district != scope_code):
            continue
        row = HrHonor(
            month=month, scope_code=scope_code, user_id=user.user_id, rank=rank,
            score=float(entry.get("score") or 0), note=(entry.get("note") or "")[:255] or None,
            announced_by=actor.user_id,
        )
        db.add(row)
        rows.append(row)
        notify(db, user.user_id, "Siz faollar peshtaxtasiga kiritildingiz! 🎉",
               f"{rank}-o'rin · {month}. Faol ishingiz uchun rahmat!", "success", "/cabinet")
    db.commit()
    if rows:
        _honor_news(db, actor, month, scope_code, rows)
    log_action(db, actor.user_id, "hr_honor", f"{month} {scope_code}: {len(rows)} ta")
    return rows


MONTHS_UZ = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]


def month_label(month: str) -> str:
    try:
        return f"{month[:4]}-yil {MONTHS_UZ[int(month[5:7]) - 1]}"
    except (ValueError, IndexError):
        return month


def _honor_news(db: Session, actor: User, month: str, scope_code: str, rows: list[HrHonor]) -> None:
    """Peshtaxta e'loni saytdagi «Yangiliklar»ga ham chiqadi (sektor xodimlari ismi yashiriladi)."""
    from app.services import news_autopost

    users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_([r.user_id for r in rows])).all()}
    people = [
        (users[r.user_id].full_name or r.user_id, region_name(users[r.user_id].district))
        for r in sorted(rows, key=lambda r: r.rank)
        if r.user_id in users and users[r.user_id].role not in Role.SECTOR_ROLES
    ]
    if not people:
        return
    scope = "Respublika" if scope_code == REPUBLIC_CODE else (region_name(scope_code) or scope_code)
    label = month_label(month)
    news_autopost.upsert(
        db,
        slug=f"faollar-peshtaxtasi-{month}-{scope_code}",
        title=f"{label}: faollar peshtaxtasi — {scope}",
        excerpt=f"{scope} bo'yicha {label} oyining eng faol koordinatorlari faollar peshtaxtasiga kiritildi.",
        body_html=news_autopost.people_list_html(
            f"Yoshlar Front Ofisi kadrlar xizmati so'nggi uch oylik faollik natijalari asosida {scope} bo'yicha "
            f"{label} oyining faollar peshtaxtasini e'lon qiladi:",
            people,
            "Faol ishtirokingiz uchun rahmat! Peshtaxta har oy yangilanadi.",
        ),
        author_id=actor.user_id,
        region_code=None if scope_code == REPUBLIC_CODE else scope_code,
        tags="faollar peshtaxtasi, e'lon",
    )


def honor_board(db: Session, scope_code: str | None = None, public: bool = False) -> dict | None:
    """Oxirgi e'lon qilingan peshtaxta(lar)."""
    query = db.query(HrHonor)
    if scope_code:
        query = query.filter(HrHonor.scope_code == scope_code)
    latest = query.with_entities(func.max(HrHonor.month)).scalar()
    if not latest:
        return None
    rows = query.filter(HrHonor.month == latest).order_by(HrHonor.scope_code, HrHonor.rank).all()
    if not scope_code and rows:
        # Bir nechta peshtaxta bo'lsa — respublikaniki, bo'lmasa eng kattasi
        scopes: dict[str, int] = {}
        for row in rows:
            scopes[row.scope_code] = scopes.get(row.scope_code, 0) + 1
        chosen = REPUBLIC_CODE if REPUBLIC_CODE in scopes else max(scopes, key=scopes.get)
        rows = [row for row in rows if row.scope_code == chosen]
    users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_([r.user_id for r in rows])).all()}
    units = _units(db)
    items = []
    for row in rows:
        user = users.get(row.user_id)
        if user is None:
            continue
        # Sektor xodimlarining ism-familiyasi saytda ko'rsatilmaydi
        if public and user.role in Role.SECTOR_ROLES:
            continue
        unit = units.get(user.unit_id) if user.unit_id else None
        items.append(
            {
                "user_id": user.user_id,
                "full_name": user.full_name,
                "avatar": user.avatar,
                "region_name": region_name(user.district) if user.district else None,
                "position": position_title(user),
                "unit_name": unit.name_uz if unit else None,
                "scope_code": row.scope_code,
                "scope_name": "Respublika" if row.scope_code == REPUBLIC_CODE else region_name(row.scope_code),
                "rank": row.rank,
                "score": row.score,
                "note": row.note,
            }
        )
    return {"month": latest, "items": items}
