"""Sektor paneli — bosh muvofiqlashtiruvchi, viloyat muvofiqlashtiruvchisi
va sektor bosh koordinatori uchun to'liq boshqaruv.

  • GET  /my/sector                         — umumiy ko'rinish (doiraga qarab)
  • GET  /my/sector/people                  — jamoa ro'yxati (filtrlar bilan)
  • POST /my/sector/people                  — xodim qo'shish (rol + lavozim)
  • PUT  /my/sector/people/{id}             — tahrirlash (rol, lavozim, birlik)
  • POST /my/sector/people/{id}/password    — yangi parol
  • POST /my/sector/people/{id}/demote      — a'zoga tushirish
  • POST /my/sector/units, PUT .../{id}     — OTM / tuman qo'shish va tahrirlash
  • GET/PUT /my/sector/kpis                 — oylik KPI'lar (bosh muvofiq.)
  • GET/POST /my/sector/tasks               — topshiriq berish
  • GET  /my/sector/tasks/submissions       — javoblar; POST .../{id}/review
  • GET  /my/sector/rating                  — OTM/tuman va xodimlar reytingi

Doira:
  • bosh muvofiqlashtiruvchi — o'z sektori, biriktirilgan viloyatlar (yoki hammasi)
  • viloyat muvofiqlashtiruvchisi — o'z sektori va viloyati
  • sektor bosh koordinatori — o'z OTM/tumani (faqat ko'radi, baholaydi va
    topshiriq beradi; odam qo'shmaydi)
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from secrets import token_hex

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_

from app.api.deps import CurrentUser, DbSession, client_ip
from app.core.security import generate_password, hash_password
from app.models import (
    REPUBLIC_CODE,
    Report,
    Role,
    SectorKpi,
    SectorReport,
    SectorReportStatus,
    SectorUnit,
    TaskSubmission,
    User,
    UserTask,
)
from app.schemas.admin import SubmissionReview
from app.services import card_service, report_window, rotation_service, sector_service
from app.services import sector_report_service as srs
from app.services.logging_service import log_action, notify
from app.services.task_categories import PATTERN as TASK_CATEGORY_PATTERN
from app.utils.regions import REGIONS, region_name

router = APIRouter(tags=["sector-panel"])


# ------------------------------------------------------------------- sxemalar
class TeamMember(BaseModel):
    user_id: str
    full_name: str | None = None
    phone: str | None = None
    role: str
    #: Rahbar kiritgan lavozim (bo'sh bo'lishi mumkin)
    position: str | None = None
    #: Guvohnomadagi to'liq lavozim
    title: str | None = None
    region_code: str | None = None
    region_name: str | None = None
    unit_id: int | None = None
    unit_name: str | None = None
    rating: float = 0
    is_active: bool = True
    report_month: str
    report_status: str | None = None     # None — topshirilmagan
    report_id: int | None = None
    report_score: int | None = None
    kpi_percent: float | None = None
    tasks_done: int = 0
    can_manage: bool = False


class TeamUnit(BaseModel):
    id: int
    name: str
    short_name: str | None = None
    region_code: str | None = None
    is_active: bool = True
    #: Birinchi koordinator (eski mijozlar uchun)
    coordinator: TeamMember | None = None
    chief: TeamMember | None = None
    coordinators: list[TeamMember] = []
    submitted: int = 0
    people: int = 0


class TeamRegion(BaseModel):
    code: str
    name: str
    lead: TeamMember | None = None
    units_total: int = 0
    units_covered: int = 0
    chiefs: int = 0
    people: int = 0
    reports_submitted: int = 0
    avg_kpi: float | None = None


class MySectorOut(BaseModel):
    role: str
    #: Loyiha rahbarining o'rinbosari (bosh muvofiqlashtiruvchini nazorat qiladi)
    deputy: bool = False
    deputy_title: str | None = None
    sector: str
    sector_title: str
    region_code: str | None = None
    region_name: str | None = None
    report_month: str
    #: Ko'rinadigan viloyatlar (bosh muvofiqlashtiruvchi uchun)
    scope_codes: list[str] = []
    #: Shu foydalanuvchi tayinlay oladigan rollar
    manage_roles: list[str] = []
    can_manage_units: bool = False
    can_edit_kpis: bool = False
    #: Baholash/tasdiqlash kutayotgan hisobotlar
    todo_reports: int = 0
    position_presets: dict[str, list[str]] = {}
    units: list[TeamUnit] = []
    regions: list[TeamRegion] = []
    team: dict | None = None
    totals: dict[str, int | float] = {}


class PersonIn(BaseModel):
    user_id: str = Field(min_length=3, max_length=64)
    full_name: str = Field(min_length=3, max_length=255)
    role: str = Role.SECTOR_COORD
    unit_id: int | None = None
    region_code: str | None = Field(default=None, pattern=r"^\d{2}$")
    phone: str | None = Field(default=None, max_length=32)
    position: str | None = Field(default=None, max_length=120)
    password: str | None = Field(default=None, min_length=6, max_length=128)


class PersonUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=255)
    role: str | None = None
    unit_id: int | None = None
    region_code: str | None = Field(default=None, pattern=r"^\d{2}$")
    phone: str | None = Field(default=None, max_length=32)
    #: "" — lavozimni tozalash (roldan avtomatik olinadi)
    position: str | None = Field(default=None, max_length=120)


class CoordinatorIn(BaseModel):
    """Eski mijozlar uchun: koordinator qo'shish."""

    user_id: str = Field(min_length=3, max_length=64)
    full_name: str = Field(min_length=3, max_length=255)
    unit_id: int
    phone: str | None = Field(default=None, max_length=32)
    password: str | None = Field(default=None, min_length=6, max_length=128)
    position: str | None = Field(default=None, max_length=120)


class CoordinatorUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=255)
    unit_id: int | None = None
    phone: str | None = Field(default=None, max_length=32)
    position: str | None = Field(default=None, max_length=120)


class DemoteIn(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class UnitIn(BaseModel):
    name_uz: str = Field(min_length=2, max_length=255)
    short_name: str | None = Field(default=None, max_length=64)
    region_code: str | None = Field(default=None, pattern=r"^\d{2}$")
    is_active: bool = True


class KpiIn(BaseModel):
    id: int | None = None
    title: str = Field(min_length=3, max_length=255)
    target: int = Field(0, ge=0, le=1_000_000)
    unit_label: str | None = Field(default="ta", max_length=32)
    hint: str | None = Field(default=None, max_length=1000)
    audience: str = Field("all", pattern="^(all|coord|chief|lead)$")
    photo_required: bool = True


class KpiSetIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    sector: str | None = Field(default=None, pattern="^[AB]$")
    items: list[KpiIn] = Field(default_factory=list, max_length=30)


class KpiSetOut(BaseModel):
    sector: str
    month: str
    month_title: str
    editable: bool
    items: list[dict]


class SectorTaskIn(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    deadline: date | None = None
    points: int = Field(5, ge=0, le=20)
    priority: str = Field("medium", pattern="^(low|medium|high|urgent)$")
    category: str = Field("other", pattern=TASK_CATEGORY_PATTERN)
    #: Kimga: lead | chief | coord (daraja) yoki aniq odam (user_id)
    level: str | None = Field(default="coord", pattern="^(lead|chief|coord)$")
    region_code: str | None = Field(default=None, pattern=r"^\d{2}$")
    unit_id: int | None = None
    user_id: str | None = Field(default=None, max_length=64)


class SectorTaskOut(BaseModel):
    task_id: str
    title: str
    description: str | None = None
    assigned_to: str | None = None
    assigned_to_label: str | None = None
    deadline: date | None = None
    points: int = 5
    priority: str = "medium"
    category: str | None = None
    status: str = "pending"
    created_at: datetime
    target_count: int = 0
    submissions_total: int = 0
    submissions_pending: int = 0
    submissions_approved: int = 0


class SectorSubmissionOut(BaseModel):
    id: int
    task_id: str
    task_title: str | None = None
    user_id: str
    full_name: str | None = None
    unit_name: str | None = None
    comment: str | None = None
    file_path: str | None = None
    status: str
    score: int | None = None
    reviewer_comment: str | None = None
    created_at: datetime


class RatingUnit(BaseModel):
    id: int
    name: str
    region_name: str | None = None
    people: int = 0
    submitted: int = 0
    avg_score: float | None = None
    avg_kpi: float | None = None
    avg_rating: float = 0
    index: float = 0


class RatingOut(BaseModel):
    month: str
    month_title: str
    units: list[RatingUnit] = []
    people: list[TeamMember] = []
    regions: list[TeamRegion] = []


# ------------------------------------------------------------------ yordamchi
def _pr(user: User) -> str | None:
    """Paneldagi daraja (respublika koordinatori + yo'nalish = «sector_head»)."""
    return sector_service.panel_role(user)


def _previous_month() -> str:
    first = date.today().replace(day=1)
    return (first - timedelta(days=1)).strftime("%Y-%m")


def _manager(user: User) -> User:
    if sector_service.panel_role(user) is None or not user.sector:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sektor paneli faqat sektor rahbarlari uchun")
    return user


def _people_manager(user: User) -> User:
    me = _manager(user)
    if _pr(me) == Role.SECTOR_CHIEF:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Xodimlarni viloyat muvofiqlashtiruvchisi yoki bosh muvofiqlashtiruvchi tayinlaydi",
        )
    return me


def _scope_people(db, me: User, roles=None):
    """Panel doirasidagi sektor xodimlari (o'zidan tashqari)."""
    lower = [role for role, rank in sector_service.RANK.items() if rank > sector_service.rank_of(me)]
    wanted = list(roles or lower)
    deputy = sector_service.is_sector_deputy(me)
    if deputy and Role.SECTOR_HEAD in wanted:
        # O'rinbosar sektor bosh muvofiqlashtiruvchisini nazorat qiladi — u
        # respublika koordinatori (yo'nalish bilan) sifatida saqlanadi
        wanted.append(Role.REPUBLIC)
    query = db.query(User).filter(
        User.role.in_(wanted),
        User.sector == me.sector,
        User.is_frozen.isnot(True),
        User.user_id != me.user_id,
    )
    if Role.REPUBLIC in wanted:
        # Boshqa o'rinbosar ro'yxatga tushmaydi — faqat bosh muvofiqlashtiruvchi(lar)
        query = query.filter(or_(User.sector_level.is_(None), User.sector_level != sector_service.DEPUTY))
    if _pr(me) == Role.SECTOR_HEAD:
        codes = sector_service.head_codes(me)
        if codes is not None:
            query = query.filter(User.district.in_(codes))
    elif _pr(me) == Role.SECTOR_LEAD:
        query = query.filter(User.district == me.district)
    else:
        query = query.filter(User.unit_id == (me.unit_id or -1))
    return query


def _scope_units(db, me: User, include_inactive: bool = False):
    query = db.query(SectorUnit).filter(SectorUnit.kind == sector_service.unit_kind(me.sector))
    if not include_inactive:
        query = query.filter(SectorUnit.is_active.is_(True))
    if _pr(me) == Role.SECTOR_HEAD:
        codes = sector_service.head_codes(me)
        if codes is not None:
            query = query.filter(SectorUnit.region_code.in_(codes))
    elif _pr(me) == Role.SECTOR_LEAD:
        query = query.filter(SectorUnit.region_code == me.district)
    else:
        query = query.filter(SectorUnit.id == (me.unit_id or -1))
    return query.order_by(SectorUnit.region_code, SectorUnit.sort_order, SectorUnit.name_uz)


def _report_map(db, user_ids: list[str], month: str) -> dict[str, dict]:
    """Shu oy hisobotlari: sektor hisoboti, bo'lmasa oddiy oylik hisobot."""
    if not user_ids:
        return {}
    result: dict[str, dict] = {}
    for row in (
        db.query(Report.user_id, Report.status, Report.id)
        .filter(Report.user_id.in_(user_ids), Report.month_year == month)
        .order_by(Report.id)
        .all()
    ):
        result[row[0]] = {"status": row[1], "id": None, "score": None, "kpi": None}
    for row in (
        db.query(SectorReport)
        .filter(
            SectorReport.user_id.in_(user_ids),
            SectorReport.month_year == month,
            SectorReport.status != SectorReportStatus.REJECTED,
        )
        .order_by(SectorReport.id)
        .all()
    ):
        result[row.user_id] = {
            "status": row.status,
            "id": row.id,
            "score": row.score,
            "kpi": srs.kpi_percent(srs.loads(row.items, [])),
        }
    return result


def _task_counts(db, user_ids: list[str]) -> dict[str, int]:
    if not user_ids:
        return {}
    return dict(
        db.query(TaskSubmission.user_id, func.count(TaskSubmission.id))
        .filter(TaskSubmission.user_id.in_(user_ids), TaskSubmission.status == "approved")
        .group_by(TaskSubmission.user_id)
        .all()
    )


def _member(db, me: User, person: User, month: str, units: dict[int, SectorUnit],
            reports: dict[str, dict], tasks: dict[str, int]) -> TeamMember:
    report = reports.get(person.user_id) or {}
    unit = units.get(person.unit_id) if person.unit_id else None
    if person.unit_id and unit is None:
        unit = sector_service.load_unit(db, person.unit_id)
    return TeamMember(
        user_id=person.user_id,
        full_name=person.full_name,
        phone=person.phone,
        # Bosh muvofiqlashtiruvchi — respublika koordinatori + yo'nalish
        role=sector_service.panel_role(person) or person.role,
        position=(person.position or "").strip() or None,
        title=sector_service.position_of(db, person),
        region_code=person.district,
        region_name=region_name(person.district),
        unit_id=person.unit_id,
        unit_name=unit.name_uz if unit else None,
        rating=round(float(person.rating or 0), 2),
        is_active=bool(person.is_active),
        report_month=month,
        report_status=report.get("status"),
        report_id=report.get("id"),
        report_score=report.get("score"),
        kpi_percent=report.get("kpi"),
        tasks_done=tasks.get(person.user_id, 0),
        can_manage=sector_service.can_manage_user(me, person),
    )


def _avg(values) -> float | None:
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 1) if values else None


def _todo_count(db, me: User) -> int:
    rows = srs.visible_query(db, me).filter(SectorReport.status == SectorReportStatus.PENDING).all()
    return sum(1 for row in rows if srs.can_act(db, me, row))


# ------------------------------------------------------------------ ko'rinish
@router.get("/my/sector", response_model=MySectorOut)
def my_sector(user: CurrentUser, db: DbSession):
    me = _manager(user)
    month = _previous_month()
    if _pr(me) == Role.SECTOR_CHIEF:
        report_window.apply_team_penalties(db, me)

    units = {unit.id: unit for unit in _scope_units(db, me).all()}
    people = [p for p in _scope_people(db, me).all() if p.is_active]
    ids = [p.user_id for p in people]
    reports = _report_map(db, ids, month)
    tasks = _task_counts(db, ids)
    members = {p.user_id: _member(db, me, p, month, units, reports, tasks) for p in people}

    by_unit: dict[int, list[User]] = {}
    for person in people:
        if person.role in Role.SECTOR_UNIT_ROLES and person.unit_id in units:
            by_unit.setdefault(person.unit_id, []).append(person)

    def team_unit(unit: SectorUnit) -> TeamUnit:
        rows = by_unit.get(unit.id, [])
        chief = next((p for p in rows if p.role == Role.SECTOR_CHIEF), None)
        coords = [members[p.user_id] for p in rows if p.role == Role.SECTOR_COORD]
        return TeamUnit(
            id=unit.id,
            name=unit.name_uz,
            short_name=unit.short_name,
            region_code=unit.region_code,
            is_active=bool(unit.is_active),
            coordinator=coords[0] if coords else None,
            chief=members[chief.user_id] if chief else None,
            coordinators=coords,
            submitted=sum(1 for p in rows if reports.get(p.user_id)),
            people=len(rows),
        )

    unit_people = [p for p in people if p.role in Role.SECTOR_UNIT_ROLES]
    covered = len(by_unit)
    codes = sector_service.head_codes(me) if _pr(me) == Role.SECTOR_HEAD else None
    out = MySectorOut(
        role=_pr(me),
        deputy=sector_service.is_sector_deputy(me),
        deputy_title=sector_service.DEPUTY_TITLES.get(me.sector) if sector_service.is_sector_deputy(me) else None,
        sector=me.sector,
        sector_title=sector_service.SECTOR_TITLES[me.sector],
        region_code=me.district if _pr(me) != Role.SECTOR_HEAD else None,
        region_name=region_name(me.district) if _pr(me) != Role.SECTOR_HEAD else None,
        report_month=month,
        scope_codes=list(codes or sector_service.ALL_CODES) if _pr(me) == Role.SECTOR_HEAD else [me.district],
        manage_roles=list(sector_service.manageable_roles(me)),
        can_manage_units=_pr(me) in (Role.SECTOR_HEAD, Role.SECTOR_LEAD),
        can_edit_kpis=_pr(me) == Role.SECTOR_HEAD,
        todo_reports=_todo_count(db, me),
        position_presets=sector_service.POSITION_PRESETS.get(me.sector, {}),
        totals={
            "units": len(units),
            "covered": covered,
            "coverage": round(covered / len(units) * 100, 1) if units else 0.0,
            "people": len(people),
            "chiefs": sum(1 for p in people if p.role == Role.SECTOR_CHIEF),
            "reports_submitted": sum(1 for p in people if reports.get(p.user_id)),
            "reports_expected": len(people),
            "avg_kpi": _avg(reports[p.user_id]["kpi"] for p in people if p.user_id in reports) or 0,
        },
    )

    if _pr(me) == Role.SECTOR_CHIEF:
        out.units = [team_unit(unit) for unit in units.values()]
        out.team = report_window.team_progress(db, me, month)
        return out

    if _pr(me) == Role.SECTOR_LEAD:
        out.units = [team_unit(unit) for unit in units.values()]
        return out

    # Bosh muvofiqlashtiruvchi — viloyatlar kesimi (+ birliklar ro'yxati)
    out.units = [team_unit(unit) for unit in units.values()]
    leads = {p.district: p for p in people if p.role == Role.SECTOR_LEAD}
    for region in REGIONS:
        code = region["code"]
        if code not in out.scope_codes:
            continue
        region_units = [u for u in units.values() if u.region_code == code]
        region_people = [p for p in people if p.district == code]
        region_unit_people = [p for p in unit_people if p.district == code]
        out.regions.append(
            TeamRegion(
                code=code,
                name=region["uz"],
                lead=members[leads[code].user_id] if code in leads else None,
                units_total=len(region_units),
                units_covered=len({p.unit_id for p in region_unit_people if p.unit_id in units}),
                chiefs=sum(1 for p in region_unit_people if p.role == Role.SECTOR_CHIEF),
                people=len(region_people),
                reports_submitted=sum(1 for p in region_people if reports.get(p.user_id)),
                avg_kpi=_avg(reports[p.user_id]["kpi"] for p in region_people if p.user_id in reports),
            )
        )
    return out


@router.get("/my/sector/people", response_model=list[TeamMember])
def list_people(
    user: CurrentUser,
    db: DbSession,
    region: str | None = Query(None, pattern=r"^\d{2}$"),
    unit_id: int | None = None,
    role: str | None = None,
    q: str | None = Query(None, max_length=100),
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
):
    me = _manager(user)
    month = month or _previous_month()
    query = _scope_people(db, me).filter(User.is_active.is_(True))
    if region:
        query = query.filter(User.district == region)
    if unit_id:
        query = query.filter(User.unit_id == unit_id)
    if role == Role.SECTOR_HEAD:
        query = query.filter(User.role.in_(sector_service.HEAD_ROLES))
    elif role in Role.SECTOR_ROLES:
        query = query.filter(User.role == role)
    if q:
        needle = f"%{q.strip().lower()}%"
        query = query.filter(func.lower(User.full_name).like(needle) | func.lower(User.user_id).like(needle))
    people = query.order_by(User.district, User.full_name).limit(500).all()
    units = {u.id: u for u in _scope_units(db, me, include_inactive=True).all()}
    ids = [p.user_id for p in people]
    reports = _report_map(db, ids, month)
    tasks = _task_counts(db, ids)
    rank = sector_service.RANK
    rows = [_member(db, me, p, month, units, reports, tasks) for p in people]
    rows.sort(key=lambda m: (m.region_code or "", m.unit_name or "", rank.get(m.role, 9), (m.full_name or "").lower()))
    return rows


# ---------------------------------------------------------- xodimlar boshqaruvi
def _resolve_place(db, me: User, role: str, unit_id: int | None, region_code: str | None) -> tuple[str, int | None]:
    """Yangi/tahrirlanayotgan xodimning viloyati va birligi."""
    if role in Role.SECTOR_UNIT_ROLES:
        unit = sector_service.load_unit(db, unit_id)
        if unit is None or not unit.is_active:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "OTMni tanlang" if me.sector == "A" else "Tumanni tanlang"
            )
        if unit.kind != sector_service.unit_kind(me.sector):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Sektor A — OTMga, Sektor B — tumanga biriktiriladi")
        return unit.region_code, unit.id
    code = region_code or (me.district if _pr(me) == Role.SECTOR_LEAD else None)
    if not code or not region_name(code) or code == REPUBLIC_CODE:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Viloyatni tanlang")
    return code, None


def _check_rights(me: User, role: str, district: str) -> None:
    if role not in sector_service.manageable_roles(me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu rolni tayinlash huquqingiz yo'q")
    if not sector_service.can_manage(me, role, me.sector, district):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu viloyat sizga biriktirilmagan")


ROLE_NOTICE = {
    Role.SECTOR_LEAD: "Siz sektor muvofiqlashtiruvchisi etib tayinlandingiz",
    Role.SECTOR_CHIEF: "Siz sektor bosh koordinatori etib tayinlandingiz",
    Role.SECTOR_COORD: "Siz sektor koordinatori etib tayinlandingiz",
}


@router.post("/my/sector/people", response_model=dict, status_code=201)
def add_person(payload: PersonIn, user: CurrentUser, db: DbSession, request: Request):
    me = _people_manager(user)
    district, unit_id = _resolve_place(db, me, payload.role, payload.unit_id, payload.region_code)
    _check_rights(me, payload.role, district)
    login = payload.user_id.strip()
    if db.query(User).filter(User.user_id == login).first():
        raise HTTPException(status.HTTP_409_CONFLICT, f"«{login}» ID allaqachon band")

    password = payload.password or generate_password()
    person = User(
        user_id=login,
        full_name=payload.full_name.strip(),
        role=payload.role,
        sector=me.sector,
        unit_id=unit_id,
        district=district,
        region_code=district,
        phone=(payload.phone or "").strip() or None,
        position=(payload.position or "").strip() or None,
        password=hash_password(password),
        is_active=True,
        must_change_password=True,
        joined_date=datetime.utcnow().strftime("%Y-%m-%d"),
        approval_status="approved",
        approved_by=me.user_id,
        approved_at=datetime.utcnow(),
    )
    sector_service.normalize(db, person)
    db.add(person)
    db.commit()
    card_service.ensure_card(db, person)
    notify(
        db,
        person.user_id,
        ROLE_NOTICE.get(person.role, "Siz sektorga tayinlandingiz"),
        sector_service.position_of(db, person),
        "success",
        "/cabinet",
    )
    log_action(db, me.user_id, "sector_person_created", f"{person.user_id} ({person.role})", client_ip(request))
    return {
        "user_id": person.user_id,
        "password": password,
        "detail": "Xodim qo'shildi. Parolni unga yetkazing — birinchi kirishda almashtirish so'raladi.",
    }


def _target(db, me: User, user_id: str) -> User:
    person = db.query(User).filter(User.user_id == user_id).first()
    if person is None or not sector_service.can_manage_user(me, person):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Xodim topilmadi yoki sizning doirangizda emas")
    return person


@router.put("/my/sector/people/{user_id}", response_model=dict)
def update_person(user_id: str, payload: PersonUpdate, user: CurrentUser, db: DbSession, request: Request):
    me = _people_manager(user)
    person = _target(db, me, user_id)
    data = payload.model_dump(exclude_unset=True)

    role = data.get("role") or person.role
    moving = "role" in data or "unit_id" in data or "region_code" in data
    if moving:
        unit_id = data.get("unit_id", person.unit_id)
        region_code = data.get("region_code") or (person.district if role not in Role.SECTOR_UNIT_ROLES else None)
        district, unit_id = _resolve_place(db, me, role, unit_id, region_code)
        _check_rights(me, role, district)
        previous_role = person.role
        person.role = role
        person.unit_id = unit_id
        person.district = district
        person.region_code = district
    if data.get("full_name"):
        person.full_name = data["full_name"].strip()
    if "phone" in data:
        person.phone = (data["phone"] or "").strip() or None
    if "position" in data:
        if not sector_service.can_edit_position(me, person):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Lavozimni o'zgartirish huquqingiz yo'q")
        person.position = (data["position"] or "").strip() or None
    person.updated_at = datetime.utcnow()
    sector_service.normalize(db, person, exclude_id=person.id)
    db.commit()
    card_service.ensure_card(db, person)
    if moving and person.role != previous_role:
        notify(
            db,
            person.user_id,
            ROLE_NOTICE.get(person.role, "Lavozimingiz o'zgardi"),
            sector_service.position_of(db, person),
            "info",
            "/cabinet",
        )
    log_action(db, me.user_id, "sector_person_updated", person.user_id, client_ip(request))
    return {"detail": "Saqlandi"}


@router.post("/my/sector/people/{user_id}/password", response_model=dict)
def reset_password(user_id: str, user: CurrentUser, db: DbSession, request: Request):
    me = _people_manager(user)
    person = _target(db, me, user_id)
    password = generate_password()
    person.password = hash_password(password)
    person.must_change_password = True
    person.failed_attempts = 0
    person.locked_until = None
    db.commit()
    log_action(db, me.user_id, "sector_password_reset", person.user_id, client_ip(request))
    return {"user_id": person.user_id, "password": password, "detail": "Yangi parol yaratildi"}


@router.post("/my/sector/people/{user_id}/demote", response_model=dict)
def demote_person(user_id: str, payload: DemoteIn, user: CurrentUser, db: DbSession):
    me = _people_manager(user)
    person = _target(db, me, user_id)
    try:
        rotation_service.demote_to_member(db, person, me, payload.reason)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return {"detail": "A'zoga tushirildi"}


# Eski mijozlar (koordinator qo'shish/tahrirlash) — yangi oqimga yo'naltiriladi
@router.post("/my/sector/coordinators", response_model=dict, status_code=201)
def add_coordinator(payload: CoordinatorIn, user: CurrentUser, db: DbSession, request: Request):
    return add_person(
        PersonIn(
            user_id=payload.user_id,
            full_name=payload.full_name,
            role=Role.SECTOR_COORD,
            unit_id=payload.unit_id,
            phone=payload.phone,
            password=payload.password,
            position=payload.position,
        ),
        user,
        db,
        request,
    )


@router.put("/my/sector/coordinators/{user_id}", response_model=dict)
def update_coordinator(user_id: str, payload: CoordinatorUpdate, user: CurrentUser, db: DbSession, request: Request):
    return update_person(
        user_id, PersonUpdate(**payload.model_dump(exclude_unset=True, exclude_none=True)), user, db, request
    )


# ------------------------------------------------------------ OTM / tumanlar
@router.post("/my/sector/units", response_model=TeamUnit, status_code=201)
def add_unit(payload: UnitIn, user: CurrentUser, db: DbSession, request: Request):
    me = _people_manager(user)
    code = payload.region_code or (me.district if _pr(me) == Role.SECTOR_LEAD else None)
    if not code or not sector_service.in_region_scope(me, code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Viloyatni tanlang (sizga biriktirilganlaridan)")
    kind = sector_service.unit_kind(me.sector)
    name = payload.name_uz.strip()
    duplicate = (
        db.query(SectorUnit)
        .filter(SectorUnit.region_code == code, SectorUnit.kind == kind, func.lower(SectorUnit.name_uz) == name.lower())
        .first()
    )
    if duplicate:
        if duplicate.is_active:
            raise HTTPException(status.HTTP_409_CONFLICT, "Bu nom allaqachon ro'yxatda bor")
        duplicate.is_active = True
        db.commit()
        unit = duplicate
    else:
        unit = SectorUnit(
            kind=kind,
            region_code=code,
            name_uz=name,
            short_name=(payload.short_name or "").strip() or None,
            sort_order=0,
            is_active=True,
            created_at=datetime.utcnow(),
        )
        db.add(unit)
        db.commit()
        db.refresh(unit)
    log_action(db, me.user_id, "sector_unit_created", f"{unit.kind}: {unit.name_uz}", client_ip(request))
    return TeamUnit(id=unit.id, name=unit.name_uz, short_name=unit.short_name, region_code=unit.region_code)


@router.put("/my/sector/units/{unit_id}", response_model=TeamUnit)
def update_unit(unit_id: int, payload: UnitIn, user: CurrentUser, db: DbSession, request: Request):
    me = _people_manager(user)
    unit = db.query(SectorUnit).filter(SectorUnit.id == unit_id).first()
    if (
        unit is None
        or unit.kind != sector_service.unit_kind(me.sector)
        or not sector_service.in_region_scope(me, unit.region_code)
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Birlik topilmadi")
    if not payload.is_active and unit.is_active:
        busy = (
            db.query(User.id)
            .filter(User.unit_id == unit.id, User.role.in_(Role.SECTOR_UNIT_ROLES), User.is_active.is_(True))
            .first()
        )
        if busy:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Birlikka xodim biriktirilgan — avval ularni boshqa birlikka o'tkazing"
            )
    unit.name_uz = payload.name_uz.strip()
    unit.short_name = (payload.short_name or "").strip() or None
    unit.is_active = payload.is_active
    db.commit()
    for person in db.query(User).filter(User.unit_id == unit.id).all():
        card_service.ensure_card(db, person)
    log_action(db, me.user_id, "sector_unit_updated", unit.name_uz, client_ip(request))
    return TeamUnit(
        id=unit.id, name=unit.name_uz, short_name=unit.short_name, region_code=unit.region_code,
        is_active=bool(unit.is_active),
    )


# ---------------------------------------------------------------------- KPI
def _kpi_sector(user: User, sector: str | None) -> str:
    if user.role == Role.SUPERADMIN:
        if sector not in sector_service.SECTORS:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Sektorni tanlang")
        return sector
    if (user.role not in Role.SECTOR_ROLES and not sector_service.is_sector_head(user)) or not user.sector:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    return user.sector


def _kpi_editable(user: User, month: str) -> bool:
    if user.role != Role.SUPERADMIN and not sector_service.is_sector_head(user):
        return False
    today = date.today()
    previous = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    following = (today.replace(day=28) + timedelta(days=5)).strftime("%Y-%m")
    return previous <= month <= following and (month != previous or report_window.can_submit(month)[0])


@router.get("/my/sector/kpis", response_model=KpiSetOut)
def get_kpis(
    user: CurrentUser,
    db: DbSession,
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    sector: str | None = Query(None, pattern="^[AB]$"),
):
    letter = _kpi_sector(user, sector)
    month = month or date.today().strftime("%Y-%m")
    rows = srs.kpis_for(db, letter, month, ensure=month <= date.today().strftime("%Y-%m") or _kpi_editable(user, month))
    return KpiSetOut(
        sector=letter,
        month=month,
        month_title=srs.month_title(month),
        editable=_kpi_editable(user, month),
        items=[srs.kpi_dict(row) for row in rows],
    )


@router.put("/my/sector/kpis", response_model=KpiSetOut)
def save_kpis(payload: KpiSetIn, user: CurrentUser, db: DbSession, request: Request):
    letter = _kpi_sector(user, payload.sector)
    if not _kpi_editable(user, payload.month):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "KPI'ni bosh muvofiqlashtiruvchi joriy, keyingi yoki muddati tugamagan o'tgan oy uchun o'zgartiradi",
        )
    existing = {row.id: row for row in srs.kpis_for(db, letter, payload.month)}
    keep: set[int] = set()
    for index, item in enumerate(payload.items):
        row = existing.get(item.id) if item.id else None
        if row is None:
            row = SectorKpi(sector=letter, month_year=payload.month, created_by=user.user_id, created_at=datetime.utcnow())
            db.add(row)
        row.title = item.title.strip()
        row.target = item.target
        row.unit_label = (item.unit_label or "").strip() or "ta"
        row.hint = (item.hint or "").strip() or None
        row.audience = item.audience
        row.photo_required = 1 if item.photo_required else 0
        row.sort_order = index
        if row.id:
            keep.add(row.id)
    for row_id, row in existing.items():
        if row_id not in keep:
            db.delete(row)
    db.commit()
    log_action(db, user.user_id, "sector_kpis_saved", f"{letter} {payload.month}: {len(payload.items)} ta", client_ip(request))
    rows = srs.kpis_for(db, letter, payload.month, ensure=False)
    return KpiSetOut(
        sector=letter,
        month=payload.month,
        month_title=srs.month_title(payload.month),
        editable=True,
        items=[srs.kpi_dict(row) for row in rows],
    )


# ----------------------------------------------------------------- topshiriq
def _task_out(db, task: UserTask) -> SectorTaskOut:
    counts = dict(
        db.query(TaskSubmission.status, func.count(TaskSubmission.id))
        .filter(TaskSubmission.task_id == task.task_id)
        .group_by(TaskSubmission.status)
        .all()
    )
    key = task.assigned_to or ""
    if key.startswith("sector:"):
        query = sector_service.target_query(db, key)
        target_count = query.count() if query is not None else 0
        label = sector_service.target_label(key, db)
    else:
        target_count = 1
        person = db.query(User.full_name).filter(User.user_id == key).scalar()
        label = person or key
    return SectorTaskOut(
        task_id=task.task_id,
        title=task.title,
        description=task.description,
        assigned_to=task.assigned_to,
        assigned_to_label=label,
        deadline=task.deadline,
        points=task.points or 0,
        priority=task.priority or "medium",
        category=task.category,
        status=task.status or "pending",
        created_at=task.created_at,
        target_count=target_count,
        submissions_total=sum(counts.values()),
        submissions_pending=counts.get("submitted", 0),
        submissions_approved=counts.get("approved", 0),
    )


@router.get("/my/sector/tasks", response_model=list[SectorTaskOut])
def my_tasks(user: CurrentUser, db: DbSession):
    me = _manager(user)
    rows = (
        db.query(UserTask)
        .filter(UserTask.assigned_by == me.user_id)
        .order_by(UserTask.created_at.desc())
        .limit(100)
        .all()
    )
    return [_task_out(db, row) for row in rows]


@router.post("/my/sector/tasks", response_model=SectorTaskOut, status_code=201)
def create_task(payload: SectorTaskIn, user: CurrentUser, db: DbSession, request: Request):
    me = _manager(user)
    if payload.user_id:
        person = db.query(User).filter(User.user_id == payload.user_id.strip()).first()
        visible = person is not None and _scope_people(db, me).filter(User.id == person.id).first() is not None
        if not visible:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Xodim topilmadi yoki sizning doirangizda emas")
        assigned_to = person.user_id
    else:
        level = payload.level or "coord"
        allowed = {
            Role.SECTOR_HEAD: ("lead", "chief", "coord"),
            Role.SECTOR_LEAD: ("chief", "coord"),
            Role.SECTOR_CHIEF: ("coord",),
        }[_pr(me)]
        if level not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu darajaga topshiriq bera olmaysiz")
        region = unit = None
        if _pr(me) == Role.SECTOR_CHIEF:
            unit = me.unit_id
        elif payload.unit_id:
            row = _scope_units(db, me).filter(SectorUnit.id == payload.unit_id).first()
            if row is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "OTM/tuman topilmadi")
            unit = row.id
        elif _pr(me) == Role.SECTOR_LEAD:
            region = me.district
        elif payload.region_code:
            if not sector_service.in_region_scope(me, payload.region_code):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu viloyat sizga biriktirilmagan")
            region = payload.region_code
        elif sector_service.head_codes(me) is not None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Viloyatni tanlang")
        assigned_to = sector_service.make_target(me.sector, level, region, unit)

    task = UserTask(
        task_id=f"TASK-{datetime.now():%Y%m%d}-{token_hex(2).upper()}",
        title=payload.title.strip(),
        description=payload.description,
        assigned_to=assigned_to,
        assigned_by=me.user_id,
        deadline=payload.deadline,
        points=payload.points,
        priority=payload.priority,
        task_type="regular",
        category=payload.category,
        status="pending",
        progress=0,
        created_at=datetime.utcnow(),
    )
    db.add(task)
    db.commit()

    if assigned_to.startswith("sector:"):
        query = sector_service.target_query(db, assigned_to)
        targets = [row[0] for row in query.all()] if query is not None else []
    else:
        targets = [assigned_to]
    for user_id in targets:
        if user_id == me.user_id:
            continue
        notify(
            db,
            user_id,
            "Yangi topshiriq",
            f"«{task.title}» · {task.points} ball"
            + (f" · muddat {payload.deadline}" if payload.deadline else "")
            + f" · {me.full_name or me.user_id}",
            "info",
            "/cabinet/tasks",
        )
    log_action(db, me.user_id, "sector_task_created", f"{task.task_id} → {assigned_to}", client_ip(request))
    return _task_out(db, task)


@router.delete("/my/sector/tasks/{task_id}", response_model=dict)
def delete_task(task_id: str, user: CurrentUser, db: DbSession):
    me = _manager(user)
    task = db.query(UserTask).filter(UserTask.task_id == task_id, UserTask.assigned_by == me.user_id).first()
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topshiriq topilmadi")
    if db.query(TaskSubmission.id).filter(TaskSubmission.task_id == task_id).first():
        task.status = "cancelled"
        db.commit()
        return {"detail": "Javoblar bor — topshiriq bekor qilindi"}
    db.delete(task)
    db.commit()
    return {"detail": "O'chirildi"}


@router.get("/my/sector/tasks/submissions", response_model=list[SectorSubmissionOut])
def task_submissions(
    user: CurrentUser,
    db: DbSession,
    task_id: str | None = None,
    status_filter: str = Query("submitted", alias="status"),
):
    me = _manager(user)
    tasks = {
        row.task_id: row
        for row in db.query(UserTask).filter(UserTask.assigned_by == me.user_id).all()
    }
    if task_id and task_id not in tasks:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topshiriq topilmadi")
    query = db.query(TaskSubmission).filter(TaskSubmission.task_id.in_([task_id] if task_id else list(tasks) or [""]))
    if status_filter != "all":
        query = query.filter(TaskSubmission.status == status_filter)
    rows = query.order_by(TaskSubmission.created_at.desc()).limit(300).all()
    people = {p.user_id: p for p in db.query(User).filter(User.user_id.in_([r.user_id for r in rows] or [""])).all()}
    units = {
        u.id: u
        for u in db.query(SectorUnit).filter(SectorUnit.id.in_([p.unit_id for p in people.values() if p.unit_id] or [0])).all()
    }
    result = []
    for row in rows:
        person = people.get(row.user_id)
        unit = units.get(person.unit_id) if person and person.unit_id else None
        result.append(
            SectorSubmissionOut(
                id=row.id,
                task_id=row.task_id,
                task_title=tasks[row.task_id].title if row.task_id in tasks else None,
                user_id=row.user_id,
                full_name=person.full_name if person else None,
                unit_name=unit.name_uz if unit else None,
                comment=row.comment,
                file_path=row.file_path,
                status=row.status,
                score=row.score,
                reviewer_comment=row.reviewer_comment,
                created_at=row.created_at,
            )
        )
    return result


@router.post("/my/sector/tasks/submissions/{submission_id}/review", response_model=dict)
def review_task_submission(
    submission_id: int, payload: SubmissionReview, user: CurrentUser, db: DbSession, request: Request
):
    from app.api.v1.admin_tasks import review_core

    me = _manager(user)
    submission = db.query(TaskSubmission).filter(TaskSubmission.id == submission_id).first()
    task = (
        db.query(UserTask).filter(UserTask.task_id == submission.task_id).first() if submission else None
    )
    if submission is None or task is None or task.assigned_by != me.user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Javob topilmadi")
    review_core(db, submission, payload, me, can_regrade=False)
    log_action(db, me.user_id, "sector_submission_reviewed", f"#{submission_id} → {submission.status}", client_ip(request))
    return {"detail": "Baho saqlandi"}


# -------------------------------------------------------------------- reyting
@router.get("/my/sector/rating", response_model=RatingOut)
def sector_rating(
    user: CurrentUser,
    db: DbSession,
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
):
    """OTM/tumanlar va xodimlar reytingi.

    Birlik indeksi = hisobot topshirganlar ulushi (40%) + KPI ijrosi (40%)
    + hisobot bahosi (20%). Shu bilan birliklar bir-biri bilan adolatli
    solishtiriladi — odam ko'p yoki kamligidan qat'i nazar.
    """
    me = _manager(user)
    month = month or _previous_month()
    units = {unit.id: unit for unit in _scope_units(db, me).all()}
    people = [p for p in _scope_people(db, me).all() if p.is_active]
    ids = [p.user_id for p in people]
    reports = _report_map(db, ids, month)
    tasks = _task_counts(db, ids)

    rows: list[RatingUnit] = []
    for unit in units.values():
        crew = [p for p in people if p.unit_id == unit.id and p.role in Role.SECTOR_UNIT_ROLES]
        if not crew:
            continue
        submitted = [reports[p.user_id] for p in crew if p.user_id in reports]
        share = len(submitted) / len(crew)
        avg_kpi = _avg(r["kpi"] for r in submitted)
        avg_score = _avg(r["score"] for r in submitted)
        index = round(share * 40 + (avg_kpi or 0) * 0.4 + (avg_score or 0) / 20 * 20, 1)
        rows.append(
            RatingUnit(
                id=unit.id,
                name=unit.name_uz,
                region_name=region_name(unit.region_code),
                people=len(crew),
                submitted=len(submitted),
                avg_score=avg_score,
                avg_kpi=avg_kpi,
                avg_rating=round(sum(float(p.rating or 0) for p in crew) / len(crew), 2),
                index=index,
            )
        )
    rows.sort(key=lambda row: (-row.index, -row.avg_rating, row.name))

    members = [_member(db, me, p, month, units, reports, tasks) for p in people]
    members.sort(key=lambda m: (-m.rating, (m.full_name or "").lower()))

    regions: list[TeamRegion] = []
    if _pr(me) == Role.SECTOR_HEAD:
        codes = sector_service.head_codes(me) or sector_service.ALL_CODES
        for region in REGIONS:
            code = region["code"]
            if code not in codes:
                continue
            crew = [p for p in people if p.district == code]
            regions.append(
                TeamRegion(
                    code=code,
                    name=region["uz"],
                    units_total=sum(1 for u in units.values() if u.region_code == code),
                    units_covered=len({p.unit_id for p in crew if p.unit_id in units}),
                    people=len(crew),
                    reports_submitted=sum(1 for p in crew if p.user_id in reports),
                    avg_kpi=_avg(reports[p.user_id]["kpi"] for p in crew if p.user_id in reports),
                )
            )
        regions.sort(key=lambda r: (-(r.reports_submitted / r.people if r.people else 0), -(r.avg_kpi or 0)))

    return RatingOut(month=month, month_title=srs.month_title(month), units=rows, people=members[:100], regions=regions)
