"""Sektor A/B oylik hisobotlari (shablon + KPI + zanjir + Word).

Muallif uchun (`/my/sector-reports`):
  • GET    /form?month=         — shablon: ochiq oylar, KPI'lar, zanjir, jamoa ijrosi
  • GET    /                    — mening hisobotlarim
  • POST   /                    — topshirish
  • PUT    /{id}                — tahrirlash / qayta topshirish
  • DELETE /{id}                — hali ko'rilmagan hisobotni o'chirish
  • POST   /photo               — rasm yuklash (avtomatik kichraytiriladi)

Rahbarlar uchun (`/sector-reports`):
  • GET  /                      — ko'rinadigan hisobotlar (box=todo — mening navbatim)
  • GET  /{id}                  — batafsil (jamoa hisobotlari bilan)
  • GET  /{id}/docx             — rasmiy Word hujjat
  • POST /{id}/rate             — baholash (zanjirning 1-bosqichi)
  • POST /{id}/approve          — tasdiqlash (keyingi bosqichlar)
  • POST /{id}/return           — qayta ishlashga qaytarish
  • POST /{id}/reject           — rad etish
"""
from __future__ import annotations

import secrets
from datetime import datetime
from io import BytesIO

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession, client_ip
from app.core.config import settings
from app.models import REPUBLIC_CODE, Role, SectorReport, SectorReportStatus, SectorUnit, User
from app.services import rating_service, report_window, sector_docx, sector_service
from app.services import sector_report_service as srs
from app.services.logging_service import log_action, notify
from app.utils.regions import region_name

router = APIRouter(tags=["sector-reports"])

UPLOAD_URL = r"^/static/uploads/[A-Za-z0-9._-]+$"
PHOTO_MAX_MB = 20
PHOTO_MAX_SIDE = 1600


# --------------------------------------------------------------------- sxemalar
class PhotoIn(BaseModel):
    url: str = Field(pattern=UPLOAD_URL, max_length=500)
    caption: str | None = Field(default=None, max_length=500)


class ItemIn(BaseModel):
    kpi_id: int | None = None
    #: Qo'shimcha ish uchun nom (KPI bo'lmasa)
    title: str | None = Field(default=None, max_length=255)
    fact: int = Field(0, ge=0, le=1_000_000)
    note: str | None = Field(default=None, max_length=4000)
    photos: list[PhotoIn] = Field(default_factory=list, max_length=12)


class ReportIn(BaseModel):
    month_year: str = Field(pattern=r"^\d{4}-\d{2}$")
    items: list[ItemIn] = Field(default_factory=list, max_length=40)
    summary: str | None = Field(default=None, max_length=5000)
    challenges: str | None = Field(default=None, max_length=5000)
    suggestions: str | None = Field(default=None, max_length=5000)
    attachment: str | None = Field(default=None, pattern=UPLOAD_URL, max_length=500)


class RateIn(BaseModel):
    faollik: int = Field(ge=0, le=5)
    tashabbus: int = Field(ge=0, le=5)
    intizom: int = Field(ge=0, le=5)
    tasir: int = Field(ge=0, le=5)
    comment: str | None = Field(default=None, max_length=2000)


class CommentIn(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


class ReasonIn(BaseModel):
    comment: str = Field(min_length=3, max_length=2000)


class PhotoOut(BaseModel):
    url: str
    caption: str | None = None


class ItemOut(BaseModel):
    kpi_id: int | None = None
    title: str
    target: int = 0
    unit_label: str | None = None
    fact: int = 0
    note: str | None = None
    photos: list[PhotoOut] = []
    percent: float | None = None


class HistoryOut(BaseModel):
    at: str
    by: str
    name: str | None = None
    role: str | None = None
    stage: str | None = None
    action: str
    comment: str | None = None
    score: int | None = None


class TeamRow(BaseModel):
    user_id: str
    full_name: str | None = None
    position: str | None = None
    report_id: int | None = None
    status: str | None = None
    score: int | None = None
    kpi_percent: float | None = None


class SectorReportOut(BaseModel):
    id: int
    user_id: str
    full_name: str | None = None
    position: str | None = None
    author_role: str
    sector: str
    region_code: str | None = None
    region_name: str | None = None
    unit_id: int | None = None
    unit_name: str | None = None
    month_year: str
    month_title: str
    items: list[ItemOut] = []
    summary: str | None = None
    challenges: str | None = None
    suggestions: str | None = None
    attachment: str | None = None
    status: str
    stage: str
    stage_title: str
    chain: list[str] = []
    history: list[HistoryOut] = []
    faollik: int | None = None
    tashabbus: int | None = None
    intizom: int | None = None
    tasir: int | None = None
    score: int | None = None
    review_comment: str | None = None
    kpi_percent: float | None = None
    photos_count: int = 0
    submitted_at: datetime
    updated_at: datetime | None = None
    finished_at: datetime | None = None
    #: Joriy foydalanuvchi uchun
    can_act: bool = False
    can_rate: bool = False
    can_edit: bool = False
    can_reopen: bool = False
    #: Sektor bosh koordinatori hisobotida — jamoa hisobotlari
    team: list[TeamRow] | None = None


class ReportsPage(BaseModel):
    items: list[SectorReportOut]
    total: int
    page: int
    pages: int
    todo: int = 0


class MonthOption(BaseModel):
    month: str
    title: str
    deadline: str


class ChainStep(BaseModel):
    stage: str
    title: str
    names: list[str] = []
    rates: bool = False


class TeamProgress(BaseModel):
    month: str
    done: int
    total: int
    missing: list[dict] = []
    rows: list[TeamRow] = []


class FormOut(BaseModel):
    role: str
    sector: str
    position: str
    unit_name: str | None = None
    region_name: str | None = None
    month: str | None = None
    months: list[MonthOption] = []
    deadline: str | None = None
    kpis: list[dict] = []
    chain: list[ChainStep] = []
    existing: SectorReportOut | None = None
    missed_months: list[str] = []
    team: TeamProgress | None = None


# ------------------------------------------------------------------ yordamchi
def _sector_author(user: User) -> User:
    if user.role not in Role.SECTOR_ROLES or not user.sector:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sektor hisobotini faqat sektor xodimlari topshiradi")
    return user


def _items_out(raw: list[dict]) -> list[ItemOut]:
    result = []
    for item in raw:
        target = int(item.get("target") or 0)
        fact = int(item.get("fact") or 0)
        result.append(
            ItemOut(
                kpi_id=item.get("kpi_id"),
                title=item.get("title") or "",
                target=target,
                unit_label=item.get("unit_label"),
                fact=fact,
                note=item.get("note"),
                photos=[PhotoOut(**photo) for photo in item.get("photos") or [] if photo.get("url")],
                percent=round(min(1.0, fact / target) * 100, 1) if item.get("kpi_id") and target else None,
            )
        )
    return result


def _to_out(db, report: SectorReport, viewer: User, *, people: dict[str, User] | None = None,
            units: dict[int, SectorUnit] | None = None, full: bool = True) -> SectorReportOut:
    author = (people or {}).get(report.user_id) or db.query(User).filter(User.user_id == report.user_id).first()
    unit = (units or {}).get(report.unit_id) if units is not None else sector_service.load_unit(db, report.unit_id)
    raw_items = srs.loads(report.items, [])
    is_author = viewer.user_id == report.user_id
    acting = srs.can_act(db, viewer, report)
    out = SectorReportOut(
        id=report.id,
        user_id=report.user_id,
        full_name=author.full_name if author else None,
        position=report.author_position,
        author_role=report.author_role,
        sector=report.sector,
        region_code=report.region_code,
        region_name=region_name(report.region_code),
        unit_id=report.unit_id,
        unit_name=unit.name_uz if unit else None,
        month_year=report.month_year,
        month_title=srs.month_title(report.month_year),
        items=_items_out(raw_items) if full else [],
        summary=report.summary if full else None,
        challenges=report.challenges if full else None,
        suggestions=report.suggestions if full else None,
        attachment=report.attachment,
        status=report.status,
        stage=report.stage,
        stage_title=srs.STAGE_TITLES.get(report.stage, report.stage),
        chain=srs.chain_of(report),
        history=[HistoryOut(**entry) for entry in srs.loads(report.history, [])] if full else [],
        faollik=report.faollik,
        tashabbus=report.tashabbus,
        intizom=report.intizom,
        tasir=report.tasir,
        score=report.score,
        review_comment=report.review_comment,
        kpi_percent=srs.kpi_percent(raw_items),
        photos_count=sum(len(item.get("photos") or []) for item in raw_items),
        submitted_at=report.submitted_at,
        updated_at=report.updated_at,
        finished_at=report.finished_at,
        can_act=acting,
        can_rate=acting and srs.is_rating_stage(report),
        can_edit=is_author and _editable(report),
        can_reopen=viewer.role == Role.SUPERADMIN and report.status == SectorReportStatus.APPROVED,
    )
    if full and report.author_role == Role.SECTOR_CHIEF and report.unit_id:
        out.team = _team_rows(db, report.unit_id, report.month_year, exclude=report.user_id)
    return out


def _editable(report: SectorReport) -> bool:
    """Muallif tahrirlay oladimi: qaytarilgan yoki hali hech kim ko'rmagan."""
    if report.status == SectorReportStatus.REVISION:
        return True
    if report.status != SectorReportStatus.PENDING:
        return False
    actions = {entry.get("action") for entry in srs.loads(report.history, [])}
    return actions <= {"submit", "resubmit"}


def _team_rows(db, unit_id: int, month: str, exclude: str | None = None) -> list[TeamRow]:
    """OTM/tuman koordinatorlari va ularning shu oydagi hisobotlari."""
    members = (
        db.query(User)
        .filter(
            User.role == Role.SECTOR_COORD,
            User.unit_id == unit_id,
            User.is_active.is_(True),
            User.is_frozen.isnot(True),
        )
        .order_by(User.full_name)
        .all()
    )
    reports = {
        row.user_id: row
        for row in db.query(SectorReport)
        .filter(
            SectorReport.unit_id == unit_id,
            SectorReport.month_year == month,
            SectorReport.author_role == Role.SECTOR_COORD,
            SectorReport.status != SectorReportStatus.REJECTED,
        )
        .all()
    }
    rows: list[TeamRow] = []
    seen: set[str] = set()
    for person in members:
        if person.user_id == exclude:
            continue
        seen.add(person.user_id)
        report = reports.get(person.user_id)
        rows.append(
            TeamRow(
                user_id=person.user_id,
                full_name=person.full_name,
                position=(person.position or "").strip() or None,
                report_id=report.id if report else None,
                status=report.status if report else None,
                score=report.score if report else None,
                kpi_percent=srs.kpi_percent(srs.loads(report.items, [])) if report else None,
            )
        )
    # Jamoadan ketgan, lekin hisobot topshirgan koordinatorlar ham ko'rinadi
    for user_id, report in reports.items():
        if user_id in seen or user_id == exclude:
            continue
        person = db.query(User).filter(User.user_id == user_id).first()
        rows.append(
            TeamRow(
                user_id=user_id,
                full_name=person.full_name if person else None,
                position=report.author_position,
                report_id=report.id,
                status=report.status,
                score=report.score,
                kpi_percent=srs.kpi_percent(srs.loads(report.items, [])),
            )
        )
    return rows


def _build_items(db, user: User, month: str, payload: ReportIn) -> list[dict]:
    kpis = srs.kpis_for_user(db, user, month)
    known = {row.id: row for row in kpis}
    given: dict[int, ItemIn] = {}
    for item in payload.items:
        if item.kpi_id is None:
            continue
        if item.kpi_id not in known:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "KPI ro'yxati yangilangan — sahifani yangilab, hisobotni qayta to'ldiring",
            )
        given[item.kpi_id] = item

    result: list[dict] = []
    for kpi in kpis:
        item = given.get(kpi.id)
        photos = [photo.model_dump() for photo in item.photos] if item else []
        fact = item.fact if item else 0
        if kpi.photo_required and fact > 0 and not photos:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"«{kpi.title}» bo'yicha kamida bitta rasm yuklang (dalil sifatida)",
            )
        result.append(
            {
                "kpi_id": kpi.id,
                "title": kpi.title,
                "target": int(kpi.target or 0),
                "unit_label": kpi.unit_label or "ta",
                "fact": fact,
                "note": ((item.note or "").strip() or None) if item else None,
                "photos": photos,
            }
        )
    for item in payload.items:
        if item.kpi_id is not None:
            continue
        title = (item.title or "").strip()
        note = (item.note or "").strip() or None
        if not title and not note and not item.photos:
            continue
        if len(title) < 3:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Qo'shimcha ish nomini yozing (kamida 3 harf)")
        result.append(
            {
                "kpi_id": None,
                "title": title,
                "target": 0,
                "unit_label": None,
                "fact": item.fact,
                "note": note,
                "photos": [photo.model_dump() for photo in item.photos],
            }
        )

    filled = any(entry["fact"] or entry["note"] or entry["photos"] for entry in result)
    if not filled and not (payload.summary or "").strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Hisobot bo'sh — kamida bitta ko'rsatkichni to'ldiring")
    return result


def _apply_payload(report: SectorReport, items: list[dict], payload: ReportIn) -> None:
    report.items = srs.dumps(items)
    report.summary = (payload.summary or "").strip() or None
    report.challenges = (payload.challenges or "").strip() or None
    report.suggestions = (payload.suggestions or "").strip() or None
    report.attachment = payload.attachment
    report.updated_at = datetime.utcnow()


def _notify_stage(db, report: SectorReport, author_name: str) -> None:
    rates = srs.is_rating_stage(report)
    for person in srs.stage_holders(db, report, report.stage):
        if person.user_id == report.user_id:
            continue
        notify(
            db,
            person.user_id,
            "Sektor hisoboti baholashni kutmoqda" if rates else "Sektor hisoboti tasdiqlashni kutmoqda",
            f"{author_name} — {srs.month_title(report.month_year)} oyi hisoboti",
            "info",
            "/cabinet/sector?tab=reports" if person.role != Role.SUPERADMIN else "/admin/reports?category=sector",
        )


def _load(db, report_id: int) -> SectorReport:
    report = db.query(SectorReport).filter(SectorReport.id == report_id).first()
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    return report


def _author_name(db, report: SectorReport) -> str:
    person = db.query(User).filter(User.user_id == report.user_id).first()
    return (person.full_name if person else None) or report.user_id


def _revoke_points(db, report: SectorReport, actor: User, reason: str) -> None:
    if report.score is None:
        return
    rating_service.revoke(
        db,
        report.user_id,
        source_type="sector_report",
        source_id=str(report.id),
        changed_by=actor.user_id,
        reason=reason,
    )
    report.faollik = report.tashabbus = report.intizom = report.tasir = None
    report.score = None
    report.rated_by = None


def _month_options(db, user: User) -> list[MonthOption]:
    taken = {
        row[0]
        for row in db.query(SectorReport.month_year)
        .filter(SectorReport.user_id == user.user_id, SectorReport.status != SectorReportStatus.REJECTED)
        .all()
    }
    grace = report_window.grace_days(user.role)
    return [
        MonthOption(
            month=month,
            title=srs.month_title(month),
            deadline=report_window.deadline_for(month, grace).strftime("%d.%m.%Y"),
        )
        for month in report_window.open_months(user, count=3)
        if month not in taken
    ]


# ------------------------------------------------------------- muallif uchun
@router.get("/my/sector-reports/form", response_model=FormOut)
def report_form(user: CurrentUser, db: DbSession, month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$")):
    me = _sector_author(user)
    report_window.apply_penalties(db, me)

    options = _month_options(db, me)
    selected = month or (options[0].month if options else datetime.utcnow().strftime("%Y-%m"))
    grace = report_window.grace_days(me.role)
    unit = sector_service.load_unit(db, me.unit_id)

    existing = (
        db.query(SectorReport)
        .filter(
            SectorReport.user_id == me.user_id,
            SectorReport.month_year == selected,
            SectorReport.status != SectorReportStatus.REJECTED,
        )
        .order_by(SectorReport.id.desc())
        .first()
    )

    chain_steps = []
    preview = SectorReport(sector=me.sector, region_code=me.district, unit_id=me.unit_id, user_id=me.user_id)
    for index, stage in enumerate(srs.build_chain(db, me)):
        holders = srs.stage_holders(db, preview, stage)
        chain_steps.append(
            ChainStep(
                stage=stage,
                title=srs.STAGE_TITLES[stage],
                names=[] if stage == "admin" else [person.full_name or person.user_id for person in holders],
                rates=index == 0,
            )
        )

    team = None
    if me.role == Role.SECTOR_CHIEF:
        progress = report_window.team_progress(db, me, selected)
        team = TeamProgress(**progress, rows=_team_rows(db, me.unit_id, selected, exclude=me.user_id) if me.unit_id else [])

    return FormOut(
        role=me.role,
        sector=me.sector,
        position=sector_service.position_of(db, me),
        unit_name=unit.name_uz if unit else None,
        region_name=region_name(me.district) if me.district != REPUBLIC_CODE else None,
        month=selected,
        months=options,
        deadline=report_window.deadline_for(selected, grace).strftime("%d.%m.%Y"),
        kpis=[srs.kpi_dict(row) for row in srs.kpis_for_user(db, me, selected)],
        chain=chain_steps,
        existing=_to_out(db, existing, me) if existing else None,
        missed_months=report_window.missed_months(db, me),
        team=team,
    )


@router.get("/my/sector-reports", response_model=list[SectorReportOut])
def my_reports(user: CurrentUser, db: DbSession):
    me = _sector_author(user)
    rows = (
        db.query(SectorReport)
        .filter(SectorReport.user_id == me.user_id)
        .order_by(SectorReport.month_year.desc(), SectorReport.id.desc())
        .limit(36)
        .all()
    )
    return [_to_out(db, row, me) for row in rows]


@router.post("/my/sector-reports", response_model=SectorReportOut, status_code=201)
def submit_report(payload: ReportIn, user: CurrentUser, db: DbSession, request: Request):
    me = _sector_author(user)
    month = payload.month_year
    allowed, message = report_window.can_submit(month, grace=report_window.grace_days(me.role))
    if not allowed:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, message)
    if month not in report_window.open_months(me, count=3):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu oy uchun hisobot talab qilinmaydi")
    duplicate = (
        db.query(SectorReport)
        .filter(
            SectorReport.user_id == me.user_id,
            SectorReport.month_year == month,
            SectorReport.status != SectorReportStatus.REJECTED,
        )
        .first()
    )
    if duplicate:
        raise HTTPException(status.HTTP_409_CONFLICT, f"{srs.month_title(month)} oyi hisoboti allaqachon topshirilgan")

    items = _build_items(db, me, month, payload)
    chain = srs.build_chain(db, me)
    report = SectorReport(
        user_id=me.user_id,
        sector=me.sector,
        region_code=me.district if me.district != REPUBLIC_CODE else None,
        unit_id=me.unit_id,
        author_role=me.role,
        author_position=sector_service.position_of(db, me),
        month_year=month,
        status=SectorReportStatus.PENDING,
        stage=chain[0],
        chain=srs.dumps(chain),
        submitted_at=datetime.utcnow(),
    )
    _apply_payload(report, items, payload)
    srs.add_history(report, me, "submit")
    db.add(report)
    db.commit()
    db.refresh(report)

    _notify_stage(db, report, me.full_name or me.user_id)
    log_action(db, me.user_id, "sector_report_submitted", f"#{report.id} {month}", client_ip(request))
    return _to_out(db, report, me)


@router.put("/my/sector-reports/{report_id}", response_model=SectorReportOut)
def update_report(report_id: int, payload: ReportIn, user: CurrentUser, db: DbSession, request: Request):
    me = _sector_author(user)
    report = _load(db, report_id)
    if report.user_id != me.user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    if not _editable(report):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ko'rib chiqilayotgan hisobotni tahrirlab bo'lmaydi")
    if payload.month_year != report.month_year:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Hisobot oyini o'zgartirib bo'lmaydi")

    items = _build_items(db, me, report.month_year, payload)
    _apply_payload(report, items, payload)
    resubmitting = report.status == SectorReportStatus.REVISION
    if resubmitting:
        chain = srs.build_chain(db, me)
        report.chain = srs.dumps(chain)
        report.stage = chain[0]
        report.status = SectorReportStatus.PENDING
        report.author_position = sector_service.position_of(db, me)
        srs.add_history(report, me, "resubmit")
    db.commit()
    db.refresh(report)
    if resubmitting:
        _notify_stage(db, report, me.full_name or me.user_id)
        log_action(db, me.user_id, "sector_report_resubmitted", f"#{report.id}", client_ip(request))
    return _to_out(db, report, me)


@router.delete("/my/sector-reports/{report_id}", response_model=dict)
def delete_report(report_id: int, user: CurrentUser, db: DbSession):
    me = _sector_author(user)
    report = _load(db, report_id)
    if report.user_id != me.user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    if not _editable(report) or report.score is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ko'rib chiqilgan hisobotni o'chirib bo'lmaydi")
    db.delete(report)
    db.commit()
    return {"detail": "O'chirildi"}


@router.post("/my/sector-reports/photo", response_model=dict, status_code=201)
async def upload_photo(user: CurrentUser, file: UploadFile = File(...)):
    """Hisobot rasmi: telefon rasmlari kichraytiriladi va to'g'ri buriladi."""
    _sector_author(user)
    content = await file.read()
    if len(content) > PHOTO_MAX_MB * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Rasm {PHOTO_MAX_MB} MB dan oshmasin")
    try:
        image = Image.open(BytesIO(content))
        image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Rasm o'qilmadi — JPG yoki PNG formatdagi rasm yuklang"
        ) from None
    image.thumbnail((PHOTO_MAX_SIDE, PHOTO_MAX_SIDE))
    name = f"sr-{datetime.utcnow():%Y%m%d%H%M%S}-{secrets.token_hex(4)}.jpg"
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    image.save(settings.UPLOAD_DIR / name, "JPEG", quality=84, optimize=True)
    return {"url": f"/static/uploads/{name}", "width": image.width, "height": image.height}


# ------------------------------------------------------------ rahbarlar uchun
@router.get("/sector-reports", response_model=ReportsPage)
def list_reports(
    user: CurrentUser,
    db: DbSession,
    box: str = Query("all", pattern="^(all|todo)$"),
    sector: str | None = Query(None, pattern="^[ABab]$"),
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    status_filter: str | None = Query(None, alias="status"),
    region: str | None = Query(None, pattern=r"^\d{2}$"),
    role: str | None = None,
    unit_id: int | None = None,
    q: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    query = srs.visible_query(db, user)
    if sector:
        query = query.filter(SectorReport.sector == sector.upper())
    if month:
        query = query.filter(SectorReport.month_year == month)
    if status_filter in SectorReportStatus.ALL:
        query = query.filter(SectorReport.status == status_filter)
    if region:
        query = query.filter(SectorReport.region_code == region)
    if role in Role.SECTOR_ROLES:
        query = query.filter(SectorReport.author_role == role)
    if unit_id:
        query = query.filter(SectorReport.unit_id == unit_id)
    if q:
        needle = f"%{q.strip().lower()}%"
        from sqlalchemy import func

        ids = [
            row[0]
            for row in db.query(User.user_id)
            .filter(func.lower(User.full_name).like(needle) | func.lower(User.user_id).like(needle))
            .all()
        ]
        query = query.filter(SectorReport.user_id.in_(ids or [""]))

    pending = query.filter(SectorReport.status == SectorReportStatus.PENDING).all()
    todo_ids = [row.id for row in pending if srs.can_act(db, user, row)]
    if box == "todo":
        query = query.filter(SectorReport.id.in_(todo_ids or [0]))

    total = query.count()
    rows = (
        query.order_by(SectorReport.submitted_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    people = {
        row.user_id: row
        for row in db.query(User).filter(User.user_id.in_([r.user_id for r in rows] or [""])).all()
    }
    units = {
        row.id: row
        for row in db.query(SectorUnit).filter(SectorUnit.id.in_([r.unit_id for r in rows if r.unit_id] or [0])).all()
    }
    return ReportsPage(
        items=[_to_out(db, row, user, people=people, units=units, full=False) for row in rows],
        total=total,
        page=page,
        pages=max(1, -(-total // per_page)),
        todo=len(todo_ids),
    )


@router.get("/sector-reports/{report_id}", response_model=SectorReportOut)
def report_detail(report_id: int, user: CurrentUser, db: DbSession):
    report = _load(db, report_id)
    if not srs.can_view(db, user, report):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    return _to_out(db, report, user)


@router.get("/sector-reports/{report_id}/docx")
def report_docx(report_id: int, user: CurrentUser, db: DbSession):
    report = _load(db, report_id)
    if not srs.can_view(db, user, report):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    data = _to_out(db, report, user).model_dump(mode="json")
    team = data.pop("team", None)
    content = sector_docx.build(data, team=team)
    filename = f"sektor-{report.sector}-hisobot-{report.month_year}-{report.user_id}.docx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )


def _finish_step(db, report: SectorReport, actor: User) -> None:
    """Keyingi bosqichga o'tkazadi yoki zanjirni yakunlaydi."""
    following = srs.next_stage(report)
    report.stage = following
    report.updated_at = datetime.utcnow()
    if following == srs.DONE:
        report.status = SectorReportStatus.APPROVED
        report.finished_at = datetime.utcnow()


@router.post("/sector-reports/{report_id}/rate", response_model=SectorReportOut)
def rate_report(report_id: int, payload: RateIn, user: CurrentUser, db: DbSession, request: Request):
    report = _load(db, report_id)
    if not srs.can_act(db, user, report):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hisobot hozir sizning ko'rib chiqishingizda emas")
    if not srs.is_rating_stage(report):
        raise HTTPException(status.HTTP_409_CONFLICT, "Hisobot allaqachon baholangan — tasdiqlang yoki qaytaring")

    total = payload.faollik + payload.tashabbus + payload.intizom + payload.tasir
    report.faollik, report.tashabbus = payload.faollik, payload.tashabbus
    report.intizom, report.tasir = payload.intizom, payload.tasir
    report.score = total
    report.rated_by = user.user_id
    report.review_comment = (payload.comment or "").strip() or None
    srs.add_history(report, user, "rate", payload.comment, total)
    _finish_step(db, report, user)
    db.commit()

    points = round(total / 4, 2)
    change = rating_service.award(
        db,
        report.user_id,
        points=points,
        source_type="sector_report",
        source_id=str(report.id),
        reason=f"{report.month_year} sektor hisoboti baholandi ({total}/20 → {points} ball)",
        changed_by=user.user_id,
        period=report.month_year,
    )
    notify(
        db,
        report.user_id,
        "Sektor hisobotingiz baholandi",
        f"{srs.month_title(report.month_year)} — {total}/20 ball"
        + (f". Reyting: {change.old_rating} → {change.new_rating}" if change else "")
        + (f". {payload.comment}" if payload.comment else ""),
        "success",
        "/cabinet/reports",
    )
    if report.status == SectorReportStatus.PENDING:
        _notify_stage(db, report, _author_name(db, report))
    log_action(db, user.user_id, "sector_report_rated", f"#{report.id} — {total}", client_ip(request))
    db.refresh(report)
    return _to_out(db, report, user)


@router.post("/sector-reports/{report_id}/approve", response_model=SectorReportOut)
def approve_report(report_id: int, payload: CommentIn, user: CurrentUser, db: DbSession, request: Request):
    report = _load(db, report_id)
    if not srs.can_act(db, user, report):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hisobot hozir sizning ko'rib chiqishingizda emas")
    if srs.is_rating_stage(report):
        raise HTTPException(status.HTTP_409_CONFLICT, "Avval hisobotni baholang")
    srs.add_history(report, user, "approve", payload.comment)
    if payload.comment:
        report.review_comment = payload.comment.strip()
    _finish_step(db, report, user)
    db.commit()
    if report.status == SectorReportStatus.APPROVED:
        notify(
            db,
            report.user_id,
            "Sektor hisobotingiz tasdiqlandi",
            f"{srs.month_title(report.month_year)} oyi hisoboti barcha bosqichlardan o'tdi",
            "success",
            "/cabinet/reports",
        )
    else:
        _notify_stage(db, report, _author_name(db, report))
    log_action(db, user.user_id, "sector_report_approved", f"#{report.id}", client_ip(request))
    db.refresh(report)
    return _to_out(db, report, user)


def _close_back(db, report: SectorReport, user: User, payload: ReasonIn, *, reject: bool, request: Request):
    reopening = user.role == Role.SUPERADMIN and report.status == SectorReportStatus.APPROVED
    if not (srs.can_act(db, user, report) or reopening):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hisobot hozir sizning ko'rib chiqishingizda emas")
    comment = payload.comment.strip()
    _revoke_points(
        db,
        report,
        user,
        f"{report.month_year} sektor hisoboti {'rad etildi' if reject else 'qayta ishlashga qaytarildi'}",
    )
    srs.add_history(report, user, "reject" if reject else "return", comment)
    report.status = SectorReportStatus.REJECTED if reject else SectorReportStatus.REVISION
    report.stage = srs.DONE if reject else srs.AUTHOR
    report.review_comment = comment
    report.finished_at = datetime.utcnow() if reject else None
    report.updated_at = datetime.utcnow()
    db.commit()
    notify(
        db,
        report.user_id,
        "Sektor hisobotingiz rad etildi" if reject else "Sektor hisobotingiz qayta ishlashga qaytarildi",
        f"{srs.month_title(report.month_year)}: {comment}",
        "warning",
        "/cabinet/reports",
    )
    log_action(
        db,
        user.user_id,
        "sector_report_rejected" if reject else "sector_report_returned",
        f"#{report.id}: {comment[:200]}",
        client_ip(request),
    )
    db.refresh(report)
    return _to_out(db, report, user)


@router.post("/sector-reports/{report_id}/return", response_model=SectorReportOut)
def return_report(report_id: int, payload: ReasonIn, user: CurrentUser, db: DbSession, request: Request):
    return _close_back(db, _load(db, report_id), user, payload, reject=False, request=request)


@router.post("/sector-reports/{report_id}/reject", response_model=SectorReportOut)
def reject_report(report_id: int, payload: ReasonIn, user: CurrentUser, db: DbSession, request: Request):
    return _close_back(db, _load(db, report_id), user, payload, reject=True, request=request)
