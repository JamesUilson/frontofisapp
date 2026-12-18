"""Sektor A (OTMlar) va Sektor B (tumanlar).

Uch qism:
  • `/sectors/*`            — ochiq statistika (Front-ofislar sahifasi uchun).
                              Faqat tumanlar xaritasida Sektor B koordinatorlarining
                              F.I.SH, lavozimi va rasmi ko'rsatiladi (aloqa ma'lumotlarisiz).
  • `/admin/sector-units`   — OTM va tumanlar ro'yxatini boshqarish
  • `/my/sector`            — sektor paneli (alohida: `sector_panel.py`)
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import AdminUser, CurrentUser, DbSession, client_ip
from app.api.scope import in_scope, scoped_codes
from app.models import (
    Report,
    ReportStatus,
    Role,
    SectorKind,
    SectorUnit,
    TaskSubmission,
    User,
)
from app.services import card_service, sector_service
from app.services.logging_service import log_action, notify
from app.utils.regions import REGIONS, region_name

router = APIRouter(tags=["sectors"])

Lang = Annotated[Literal["uz", "ru", "en"], Query(description="Til")]
Kind = Literal["otm", "district"]


# ------------------------------------------------------------------- sxemalar
class UnitStat(BaseModel):
    id: int
    name: str
    short_name: str | None = None
    covered: bool = False
    reports: int = 0
    tasks_done: int = 0


class SectorBlock(BaseModel):
    kind: str
    total: int = 0
    covered: int = 0
    coverage: float = 0.0
    reports: int = 0
    tasks_done: int = 0
    has_lead: bool = False
    items: list[UnitStat] = []


class RegionSectors(BaseModel):
    code: str
    name: str
    otm: SectorBlock
    district: SectorBlock


class RegionSummary(BaseModel):
    code: str
    name: str
    otm_total: int = 0
    otm_covered: int = 0
    district_total: int = 0
    district_covered: int = 0


class SectorOverview(BaseModel):
    otm_total: int = 0
    otm_covered: int = 0
    district_total: int = 0
    district_covered: int = 0
    regions: list[RegionSummary] = []


class UnitAdminOut(BaseModel):
    id: int
    kind: str
    region_code: str
    region_name: str | None = None
    name_uz: str
    name_ru: str | None = None
    name_en: str | None = None
    short_name: str | None = None
    sort_order: int = 0
    is_active: bool = True
    coordinator_id: str | None = None
    coordinator_name: str | None = None
    #: Birlikka biriktirilgan barcha odamlar (koordinatorlar va a'zolar)
    people: list["UnitPerson"] = []
    coordinators_count: int = 0
    members_count: int = 0


class UnitPerson(BaseModel):
    user_id: str
    full_name: str | None = None
    role: str
    phone: str | None = None
    approval_status: str | None = None


class AttachIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)


class UnlistedGroup(BaseModel):
    """Ro'yxatdan o'tishda qo'lda yozilgan (ro'yxatda yo'q) OTM/tuman nomi."""

    name: str
    count: int
    people: list[UnitPerson]


class FromNoteIn(BaseModel):
    region_code: str = Field(pattern=r"^\d{2}$")
    kind: Kind
    #: A'zolar yozgan nom (guruhlash kaliti)
    note: str = Field(min_length=1, max_length=255)
    #: Ro'yxatga qo'shiladigan rasmiy nom
    name_uz: str = Field(min_length=2, max_length=255)
    short_name: str | None = Field(default=None, max_length=64)


class UnitIn(BaseModel):
    kind: Kind
    region_code: str = Field(pattern=r"^\d{2}$")
    name_uz: str = Field(min_length=2, max_length=255)
    name_ru: str | None = Field(default=None, max_length=255)
    name_en: str | None = Field(default=None, max_length=255)
    short_name: str | None = Field(default=None, max_length=64)
    sort_order: int = 0
    is_active: bool = True


# ------------------------------------------------------------------ yordamchi
def _previous_month() -> str:
    first = date.today().replace(day=1)
    return (first - timedelta(days=1)).strftime("%Y-%m")


def _active_sector_users(db, roles=Role.SECTOR_UNIT_ROLES):
    return db.query(User).filter(
        User.role.in_(roles),
        User.is_active.is_(True),
        User.is_frozen.isnot(True),
    )


def _report_counts(db, user_ids: list[str]) -> dict[str, int]:
    if not user_ids:
        return {}
    from app.models import SectorReport, SectorReportStatus

    counts = dict(
        db.query(Report.user_id, func.count(Report.id))
        .filter(Report.user_id.in_(user_ids), Report.status.in_(ReportStatus.DONE))
        .group_by(Report.user_id)
        .all()
    )
    for user_id, count in (
        db.query(SectorReport.user_id, func.count(SectorReport.id))
        .filter(SectorReport.user_id.in_(user_ids), SectorReport.status == SectorReportStatus.APPROVED)
        .group_by(SectorReport.user_id)
        .all()
    ):
        counts[user_id] = counts.get(user_id, 0) + count
    return counts


def _task_counts(db, user_ids: list[str]) -> dict[str, int]:
    if not user_ids:
        return {}
    return dict(
        db.query(TaskSubmission.user_id, func.count(TaskSubmission.id))
        .filter(TaskSubmission.user_id.in_(user_ids), TaskSubmission.status == "approved")
        .group_by(TaskSubmission.user_id)
        .all()
    )


def _block(db, code: str, kind: str, lang: str) -> SectorBlock:
    units = (
        db.query(SectorUnit)
        .filter(SectorUnit.region_code == code, SectorUnit.kind == kind, SectorUnit.is_active.is_(True))
        .order_by(SectorUnit.sort_order, SectorUnit.name_uz)
        .all()
    )
    sector = "A" if kind == SectorKind.OTM else "B"
    coords = (
        _active_sector_users(db)
        .filter(User.sector == sector, User.unit_id.in_([u.id for u in units] or [0]))
        .all()
    )
    by_unit: dict[int, list[str]] = {}
    for person in coords:
        by_unit.setdefault(person.unit_id, []).append(person.user_id)
    ids = [person.user_id for person in coords]
    reports = _report_counts(db, ids)
    tasks = _task_counts(db, ids)

    items = []
    for unit in units:
        people = by_unit.get(unit.id, [])
        items.append(
            UnitStat(
                id=unit.id,
                name=sector_service.unit_name(unit, lang) or unit.name_uz,
                short_name=unit.short_name,
                covered=bool(people),
                reports=sum(reports.get(uid, 0) for uid in people),
                tasks_done=sum(tasks.get(uid, 0) for uid in people),
            )
        )
    covered = sum(1 for item in items if item.covered)
    has_lead = (
        _active_sector_users(db, (Role.SECTOR_LEAD,))
        .filter(User.sector == sector, User.district == code)
        .first()
        is not None
    )
    return SectorBlock(
        kind=kind,
        total=len(items),
        covered=covered,
        coverage=round(covered / len(items) * 100, 1) if items else 0.0,
        reports=sum(item.reports for item in items),
        tasks_done=sum(item.tasks_done for item in items),
        has_lead=has_lead,
        items=items,
    )


# --------------------------------------------------------------------- ochiq
@router.get("/sectors/overview", response_model=SectorOverview)
def sectors_overview(db: DbSession, lang: Lang = "uz"):
    """Viloyatlar kesimida OTM va tumanlar soni hamda qamrovi."""
    totals = dict(
        ((code, kind), count)
        for code, kind, count in db.query(
            SectorUnit.region_code, SectorUnit.kind, func.count(SectorUnit.id)
        )
        .filter(SectorUnit.is_active.is_(True))
        .group_by(SectorUnit.region_code, SectorUnit.kind)
        .all()
    )
    covered: dict[tuple[str, str], int] = {}
    active_units = {
        unit.id: unit
        for unit in db.query(SectorUnit).filter(SectorUnit.is_active.is_(True)).all()
    }
    seen: set[int] = set()
    for person in _active_sector_users(db).filter(User.unit_id.isnot(None)).all():
        unit = active_units.get(person.unit_id)
        if unit is None or unit.id in seen:
            continue
        seen.add(unit.id)
        key = (unit.region_code, unit.kind)
        covered[key] = covered.get(key, 0) + 1

    regions = []
    for region in REGIONS:
        code = region["code"]
        regions.append(
            RegionSummary(
                code=code,
                name=region.get(lang, region["uz"]),
                otm_total=totals.get((code, SectorKind.OTM), 0),
                otm_covered=covered.get((code, SectorKind.OTM), 0),
                district_total=totals.get((code, SectorKind.DISTRICT), 0),
                district_covered=covered.get((code, SectorKind.DISTRICT), 0),
            )
        )
    return SectorOverview(
        otm_total=sum(r.otm_total for r in regions),
        otm_covered=sum(r.otm_covered for r in regions),
        district_total=sum(r.district_total for r in regions),
        district_covered=sum(r.district_covered for r in regions),
        regions=regions,
    )


@router.get("/sectors/regions/{code}", response_model=RegionSectors)
def region_sectors(code: str, db: DbSession, lang: Lang = "uz"):
    """Bitta viloyat: OTMlar (Sektor A) va tumanlar (Sektor B) statistikasi."""
    code = code.zfill(2)
    name = region_name(code, lang)
    if not name:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hudud topilmadi")
    return RegionSectors(
        code=code,
        name=name,
        otm=_block(db, code, SectorKind.OTM, lang),
        district=_block(db, code, SectorKind.DISTRICT, lang),
    )


# ------------------------------------------------------- tumanlar xaritasi
class MapPerson(BaseModel):
    full_name: str
    position: str | None = None
    avatar: str | None = None
    is_chief: bool = False


class MapDistrict(BaseModel):
    #: Xaritadagi kalit: birlik bo'lsa «u<id>», faqat shakl bo'lsa «s<n>»
    key: str
    unit_id: int | None = None
    name: str
    #: SVG yo'li; tuman xaritada bo'lmasa — null (faqat ro'yxatda ko'rinadi)
    path: str | None = None
    chief: MapPerson | None = None
    members: list[MapPerson] = []


class RegionDistrictMap(BaseModel):
    code: str
    name: str
    view_box: str | None = None
    districts: list[MapDistrict] = []


#: Jamoa ichidagi tartib — lavozim nomidagi kalit so'zlar bo'yicha
_POSITION_ORDER = ("oʻrinbosar", "monitoring", "taʼlim", "qizil", "media", "targʻibot")


def _person_rank(person: User) -> tuple:
    text = (person.position or "").lower().replace("'", "ʻ")
    rank = next((i for i, word in enumerate(_POSITION_ORDER) if word in text), len(_POSITION_ORDER))
    return (person.role != Role.SECTOR_CHIEF, rank, (person.full_name or "").lower())


@router.get("/sectors/regions/{code}/districts", response_model=RegionDistrictMap)
def region_district_map(code: str, db: DbSession, lang: Lang = "uz"):
    """Viloyat tumanlari xaritasi va har tumandagi Sektor B koordinatorlari."""
    from app.services import district_map

    code = code.zfill(2)
    name = region_name(code, lang)
    if not name:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hudud topilmadi")
    units = (
        db.query(SectorUnit)
        .filter(SectorUnit.region_code == code, SectorUnit.kind == SectorKind.DISTRICT, SectorUnit.is_active.is_(True))
        .order_by(SectorUnit.sort_order, SectorUnit.name_uz)
        .all()
    )
    people = (
        _active_sector_users(db)
        .filter(User.sector == "B", User.unit_id.in_([u.id for u in units] or [0]))
        .all()
    )
    team: dict[int, list[User]] = {}
    for person in people:
        team.setdefault(person.unit_id, []).append(person)

    def district(key: str, unit: SectorUnit | None, title: str, path: str | None) -> MapDistrict:
        crew = sorted(team.get(unit.id, []), key=_person_rank) if unit else []
        members = [
            MapPerson(
                full_name=" ".join((p.full_name or p.user_id).split()),
                position=p.position,
                avatar=p.avatar,
                is_chief=p.role == Role.SECTOR_CHIEF,
            )
            for p in crew
        ]
        return MapDistrict(
            key=key,
            unit_id=unit.id if unit else None,
            name=(sector_service.unit_name(unit, lang) or unit.name_uz) if unit else title,
            path=path,
            chief=next((m for m in members if m.is_chief), None),
            members=members,
        )

    region = district_map.shapes().get(code)
    rows: list[MapDistrict] = []
    placed: set[int] = set()
    for index, (shape, unit) in enumerate(district_map.match(code, units)):
        if unit is not None:
            placed.add(unit.id)
        rows.append(district(f"u{unit.id}" if unit else f"s{index}", unit, shape["name"], shape["d"]))
    # Xaritada shakli yo'q tumanlar (masalan, viloyatga bo'ysunuvchi shaharlar)
    rows += [district(f"u{unit.id}", unit, unit.name_uz, None) for unit in units if unit.id not in placed]
    rows.sort(key=lambda row: row.name.lower())
    return RegionDistrictMap(code=code, name=name, view_box=region["viewBox"] if region else None, districts=rows)


class PublicUnit(BaseModel):
    id: int
    name: str
    short_name: str | None = None


@router.get("/sectors/units", response_model=list[PublicUnit])
def public_units(
    db: DbSession,
    region: str = Query(pattern=r"^\d{2}$"),
    kind: Kind = "otm",
    lang: Lang = "uz",
):
    """Ro'yxatdan o'tish formasi uchun: hududdagi OTMlar yoki tumanlar (faqat nomlari)."""
    rows = (
        db.query(SectorUnit)
        .filter(SectorUnit.region_code == region, SectorUnit.kind == kind, SectorUnit.is_active.is_(True))
        .order_by(SectorUnit.sort_order, SectorUnit.name_uz)
        .all()
    )
    return [
        PublicUnit(id=row.id, name=sector_service.unit_name(row, lang) or row.name_uz, short_name=row.short_name)
        for row in rows
    ]


# ------------------------------------------------------- OTM / tumanlar ro'yxati
#: Birlikka biriktirilishi mumkin bo'lgan rollar
ATTACHABLE_ROLES = (Role.SECTOR_CHIEF, Role.SECTOR_COORD, Role.MEMBER)


def _unit_people(db, unit_id: int) -> list[User]:
    return (
        db.query(User)
        .filter(
            User.unit_id == unit_id,
            User.role.in_(ATTACHABLE_ROLES),
            User.is_active.is_(True),
            User.is_frozen.isnot(True),
        )
        .order_by(User.role.desc(), User.full_name)
        .all()
    )


def _person(user: User) -> UnitPerson:
    return UnitPerson(
        user_id=user.user_id,
        full_name=user.full_name,
        role=user.role,
        phone=user.phone,
        approval_status=user.approval_status,
    )


def _unit_out(db, unit: SectorUnit) -> UnitAdminOut:
    people = _unit_people(db, unit.id)
    # Sektor bosh koordinatori ro'yxatda birinchi turadi
    coordinators = sorted(
        (row for row in people if row.role in Role.SECTOR_UNIT_ROLES),
        key=lambda row: 0 if row.role == Role.SECTOR_CHIEF else 1,
    )
    person = coordinators[0] if coordinators else None
    return UnitAdminOut(
        id=unit.id,
        kind=unit.kind,
        region_code=unit.region_code,
        region_name=region_name(unit.region_code),
        name_uz=unit.name_uz,
        name_ru=unit.name_ru,
        name_en=unit.name_en,
        short_name=unit.short_name,
        sort_order=unit.sort_order or 0,
        is_active=bool(unit.is_active),
        coordinator_id=person.user_id if person else None,
        coordinator_name=person.full_name if person else None,
        people=[_person(row) for row in people],
        coordinators_count=len(coordinators),
        members_count=len(people) - len(coordinators),
    )


def _units_viewer(user: User) -> list[str] | None:
    """Birliklar ro'yxatini ko'ra oladigan hududlar (None — hammasi)."""
    if sector_service.is_sector_head(user):
        return sector_service.head_codes(user)
    if user.role in Role.STAFF_MANAGERS:
        return scoped_codes(user)
    if user.role in (Role.SECTOR_LEAD, Role.SECTOR_CHIEF):
        return [user.district] if user.district else []
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")


@router.get("/admin/sector-units", response_model=list[UnitAdminOut])
def list_units(
    user: CurrentUser,
    db: DbSession,
    region: str | None = Query(default=None, pattern=r"^\d{2}$"),
    kind: Kind | None = None,
    include_inactive: bool = False,
):
    codes = _units_viewer(user)
    query = db.query(SectorUnit)
    if codes is not None:
        query = query.filter(SectorUnit.region_code.in_(codes or [""]))
    if region:
        query = query.filter(SectorUnit.region_code == region)
    if kind:
        query = query.filter(SectorUnit.kind == kind)
    if not include_inactive:
        query = query.filter(SectorUnit.is_active.is_(True))
    rows = query.order_by(SectorUnit.region_code, SectorUnit.kind, SectorUnit.sort_order, SectorUnit.name_uz).all()
    return [_unit_out(db, row) for row in rows]


@router.post("/admin/sector-units", response_model=UnitAdminOut, status_code=201)
def create_unit(payload: UnitIn, admin: AdminUser, db: DbSession, request: Request):
    if not region_name(payload.region_code):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Hudud noto'g'ri")
    if not in_scope(admin, payload.region_code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    duplicate = (
        db.query(SectorUnit)
        .filter(
            SectorUnit.region_code == payload.region_code,
            SectorUnit.kind == payload.kind,
            func.lower(SectorUnit.name_uz) == payload.name_uz.strip().lower(),
        )
        .first()
    )
    if duplicate:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu nom allaqachon ro'yxatda bor")

    unit = SectorUnit(
        kind=payload.kind,
        region_code=payload.region_code,
        name_uz=payload.name_uz.strip(),
        name_ru=(payload.name_ru or "").strip() or None,
        name_en=(payload.name_en or "").strip() or None,
        short_name=(payload.short_name or "").strip() or None,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
        created_at=datetime.utcnow(),
    )
    db.add(unit)
    db.commit()
    db.refresh(unit)
    log_action(db, admin.user_id, "sector_unit_created", f"{unit.kind}: {unit.name_uz}", client_ip(request))
    return _unit_out(db, unit)


@router.put("/admin/sector-units/{unit_id}", response_model=UnitAdminOut)
def update_unit(unit_id: int, payload: UnitIn, admin: AdminUser, db: DbSession, request: Request):
    unit = db.query(SectorUnit).filter(SectorUnit.id == unit_id).first()
    if not unit:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Birlik topilmadi")
    if not in_scope(admin, unit.region_code) or not in_scope(admin, payload.region_code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    assigned = _active_sector_users(db).filter(User.unit_id == unit.id).count()
    if assigned and (payload.kind != unit.kind or payload.region_code != unit.region_code):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Koordinator biriktirilgan birlikning turi yoki hududini o'zgartirib bo'lmaydi",
        )

    unit.kind = payload.kind
    unit.region_code = payload.region_code
    unit.name_uz = payload.name_uz.strip()
    unit.name_ru = (payload.name_ru or "").strip() or None
    unit.name_en = (payload.name_en or "").strip() or None
    unit.short_name = (payload.short_name or "").strip() or None
    unit.sort_order = payload.sort_order
    unit.is_active = payload.is_active
    db.commit()

    # Koordinator guvohnomasidagi lavozim matni yangilanadi
    for person in db.query(User).filter(User.unit_id == unit.id).all():
        card_service.ensure_card(db, person)
    log_action(db, admin.user_id, "sector_unit_updated", unit.name_uz, client_ip(request))
    return _unit_out(db, unit)


@router.delete("/admin/sector-units/{unit_id}", response_model=dict)
def delete_unit(unit_id: int, admin: AdminUser, db: DbSession, request: Request):
    unit = db.query(SectorUnit).filter(SectorUnit.id == unit_id).first()
    if not unit:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Birlik topilmadi")
    if not in_scope(admin, unit.region_code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    if _active_sector_users(db).filter(User.unit_id == unit.id).count():
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Birlikka koordinator biriktirilgan — avval koordinatorni boshqa birlikka o'tkazing",
        )
    name = unit.name_uz
    # Tarixda bog'langan hisob bo'lsa — faqat yashiriladi
    if db.query(User).filter(User.unit_id == unit.id).count():
        unit.is_active = False
    else:
        db.delete(unit)
    db.commit()
    log_action(db, admin.user_id, "sector_unit_deleted", name, client_ip(request))
    return {"detail": "O'chirildi"}


# ------------------------------------------------ birlikka odam biriktirish
def _load_unit_for(admin: User, db, unit_id: int) -> SectorUnit:
    unit = db.query(SectorUnit).filter(SectorUnit.id == unit_id).first()
    if not unit:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Birlik topilmadi")
    if not in_scope(admin, unit.region_code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    return unit


@router.post("/admin/sector-units/{unit_id}/people", response_model=UnitAdminOut)
def attach_person(unit_id: int, payload: AttachIn, admin: AdminUser, db: DbSession, request: Request):
    """Mavjud a'zo yoki sektor koordinatorini OTM/tumanga biriktiradi (soni cheklanmaydi)."""
    unit = _load_unit_for(admin, db, unit_id)
    if not unit.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Birlik faol emas")
    person = db.query(User).filter(User.user_id == payload.user_id.strip()).first()
    if person is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    if person.role not in ATTACHABLE_ROLES:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Birlikka faqat a'zo yoki OTM/tuman koordinatori biriktiriladi",
        )
    if not in_scope(admin, person.district):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu foydalanuvchi sizning hududingizda emas")
    if person.unit_id == unit.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu odam allaqachon shu birlikka biriktirilgan")

    person.sector = sector_service.sector_of_kind(unit.kind)
    person.unit_id = unit.id
    person.unit_note = None
    person.district = unit.region_code
    person.region_code = unit.region_code
    sector_service.normalize(db, person)
    db.commit()
    if person.role in Role.SECTOR_UNIT_ROLES:
        # Guvohnomadagi lavozim matni yangi birlik bilan yangilanadi
        card_service.ensure_card(db, person)
    notify(
        db,
        person.user_id,
        "Siz biriktirildingiz",
        f"Siz «{unit.name_uz}» ({'OTM' if unit.kind == SectorKind.OTM else 'tuman'}) ga biriktirildingiz.",
        type_="info",
        link="/cabinet/profile",
    )
    db.commit()
    log_action(db, admin.user_id, "sector_unit_attach", f"{person.user_id} → {unit.name_uz}", client_ip(request))
    return _unit_out(db, unit)


@router.delete("/admin/sector-units/{unit_id}/people/{user_id}", response_model=UnitAdminOut)
def detach_person(unit_id: int, user_id: str, admin: AdminUser, db: DbSession, request: Request):
    unit = _load_unit_for(admin, db, unit_id)
    person = db.query(User).filter(User.user_id == user_id, User.unit_id == unit.id).first()
    if person is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bu odam shu birlikka biriktirilmagan")
    if person.role in Role.SECTOR_UNIT_ROLES:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Koordinatorni birliksiz qoldirib bo'lmaydi — boshqa birlikka o'tkazing yoki a'zoga tushiring",
        )
    person.unit_id = None
    db.commit()
    log_action(db, admin.user_id, "sector_unit_detach", f"{person.user_id} ← {unit.name_uz}", client_ip(request))
    return _unit_out(db, unit)


def _note_key(value: str | None) -> str:
    return " ".join((value or "").lower().replace("'", "").replace("`", "").replace("ʻ", "").replace("‘", "").split())


def _noted_members(db, admin: User, region: str, kind: str):
    sector = sector_service.sector_of_kind(kind)
    return (
        db.query(User)
        .filter(
            User.district == region,
            User.sector == sector,
            User.unit_id.is_(None),
            User.unit_note.isnot(None),
            User.unit_note != "",
            User.role.in_(ATTACHABLE_ROLES),
        )
        .order_by(User.id)
        .all()
    )


@router.get("/admin/sector-units/unlisted", response_model=list[UnlistedGroup])
def unlisted_units(
    admin: AdminUser,
    db: DbSession,
    region: str = Query(pattern=r"^\d{2}$"),
    kind: Kind = "otm",
):
    """Ro'yxatdan o'tishda «ro'yxatda yo'q» deb qo'lda yozilgan OTM/tumanlar."""
    if not in_scope(admin, region):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    groups: dict[str, UnlistedGroup] = {}
    for person in _noted_members(db, admin, region, kind):
        key = _note_key(person.unit_note)
        group = groups.get(key)
        if group is None:
            group = groups[key] = UnlistedGroup(name=person.unit_note.strip(), count=0, people=[])
        group.count += 1
        group.people.append(_person(person))
    return sorted(groups.values(), key=lambda item: (-item.count, item.name.lower()))


@router.post("/admin/sector-units/from-note", response_model=UnitAdminOut, status_code=201)
def unit_from_note(payload: FromNoteIn, admin: AdminUser, db: DbSession, request: Request):
    """Qo'lda yozilgan nomni ro'yxatga qo'shadi va shu nomni yozgan a'zolarni biriktiradi.

    Shu nomdagi birlik allaqachon bo'lsa — yangisi yaratilmaydi, a'zolar unga biriktiriladi.
    """
    if not in_scope(admin, payload.region_code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    name = payload.name_uz.strip()
    unit = (
        db.query(SectorUnit)
        .filter(
            SectorUnit.region_code == payload.region_code,
            SectorUnit.kind == payload.kind,
            func.lower(SectorUnit.name_uz) == name.lower(),
        )
        .first()
    )
    if unit is None:
        unit = SectorUnit(
            kind=payload.kind,
            region_code=payload.region_code,
            name_uz=name,
            short_name=(payload.short_name or "").strip() or None,
            sort_order=0,
            is_active=True,
            created_at=datetime.utcnow(),
        )
        db.add(unit)
        db.commit()
        db.refresh(unit)
        log_action(db, admin.user_id, "sector_unit_created", f"{unit.kind}: {unit.name_uz}", client_ip(request))
    elif not unit.is_active:
        unit.is_active = True
        db.commit()

    key = _note_key(payload.note)
    attached = 0
    for person in _noted_members(db, admin, payload.region_code, payload.kind):
        if _note_key(person.unit_note) != key:
            continue
        person.unit_id = unit.id
        person.unit_note = None
        attached += 1
        notify(
            db,
            person.user_id,
            "Siz biriktirildingiz",
            f"Siz «{unit.name_uz}» ga biriktirildingiz.",
            type_="info",
            link="/cabinet/profile",
        )
    db.commit()
    log_action(db, admin.user_id, "sector_unit_from_note", f"{unit.name_uz}: {attached} ta", client_ip(request))
    return _unit_out(db, unit)


UnitAdminOut.model_rebuild()
