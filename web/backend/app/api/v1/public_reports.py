"""Davriy hisobotlar — saytdagi «Faoliyat → Hisobotlar» bo'limi.

  • `/public-reports`        — e'lon qilingan hisobotlar (hamma uchun ochiq)
  • `/admin/public-reports`  — matbuot xizmati va bosh administrator boshqaradi

Nazorat organi qabul qilgan oylik hisobot `publish_from_agency()` orqali
avtomatik e'lon qilinadi; hisobot tahrirlansa yoki o'chirilsa, saytdagi
nusxasi ham yangilanadi.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import ContentUser, DbSession, client_ip
from app.models import AgencyReport, PublicReport
from app.services.logging_service import log_action

router = APIRouter(tags=["public:reports"])
admin_router = APIRouter(prefix="/admin/public-reports", tags=["admin:public-reports"])

Lang = Annotated[Literal["uz", "ru", "en"], Query(description="Kontent tili")]

MONTHS_UZ = [
    "yanvar", "fevral", "mart", "aprel", "may", "iyun",
    "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
]

#: Saytda ko'rsatiladigan ko'rsatkichlar (nazorat organi hisobotidagi nomlar)
STAT_KEYS = (
    "reports",
    "events",
    "participants",
    "materials",
    "certificates",
    "messages",
    "answered",
)


# ------------------------------------------------------------------- sxemalar
class PublicReportOut(BaseModel):
    id: int
    title: str
    period: str | None = None
    summary: str | None = None
    file_path: str | None = None
    stats: dict[str, float | int] | None = None
    source: str
    published_at: datetime | None = None


class PublicReportAdminOut(BaseModel):
    id: int
    title_uz: str
    title_ru: str | None = None
    title_en: str | None = None
    period: str | None = None
    summary_uz: str | None = None
    summary_ru: str | None = None
    summary_en: str | None = None
    file_path: str | None = None
    stats: dict[str, float | int] | None = None
    source: str
    agency_report_id: int | None = None
    is_published: bool
    published_at: datetime | None = None
    created_at: datetime


class PublicReportIn(BaseModel):
    title_uz: str = Field(min_length=3, max_length=500)
    title_ru: str | None = Field(default=None, max_length=500)
    title_en: str | None = Field(default=None, max_length=500)
    period: str | None = Field(default=None, max_length=64)
    summary_uz: str | None = Field(default=None, max_length=8000)
    summary_ru: str | None = Field(default=None, max_length=8000)
    summary_en: str | None = Field(default=None, max_length=8000)
    file_path: str | None = Field(default=None, max_length=500)
    is_published: bool = True


# ------------------------------------------------------------------ yordamchi
def _stats(raw: str | None) -> dict | None:
    if not raw:
        return None
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _pick(row: PublicReport, field: str, lang: str) -> str | None:
    """Tanlangan tildagi matn, bo'lmasa o'zbekchasi."""
    return getattr(row, f"{field}_{lang}", None) or getattr(row, f"{field}_uz", None)


def _public_out(row: PublicReport, lang: str) -> PublicReportOut:
    return PublicReportOut(
        id=row.id,
        title=_pick(row, "title", lang) or "",
        period=row.period,
        summary=_pick(row, "summary", lang),
        file_path=row.file_path,
        stats=_stats(row.stats),
        source=row.source,
        published_at=row.published_at,
    )


def _admin_out(row: PublicReport) -> PublicReportAdminOut:
    return PublicReportAdminOut(
        id=row.id,
        title_uz=row.title_uz,
        title_ru=row.title_ru,
        title_en=row.title_en,
        period=row.period,
        summary_uz=row.summary_uz,
        summary_ru=row.summary_ru,
        summary_en=row.summary_en,
        file_path=row.file_path,
        stats=_stats(row.stats),
        source=row.source,
        agency_report_id=row.agency_report_id,
        is_published=bool(row.is_published),
        published_at=row.published_at,
        created_at=row.created_at,
    )


def _clean_file(path: str | None) -> str | None:
    value = (path or "").strip() or None
    if value and not value.startswith("/static/"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Fayl manzili noto'g'ri")
    return value


def period_label(month: str) -> str:
    """«2026-09» → «2026-yil sentabr»"""
    try:
        year, number = month.split("-")
        return f"{year}-yil {MONTHS_UZ[int(number) - 1]}"
    except (ValueError, IndexError):
        return month


# ---------------------------------------------------- nazorat organi bilan bog'liq
def publish_from_agency(db: Session, report: AgencyReport) -> PublicReport:
    """Nazorat organi qabul qilgan hisobotni saytda e'lon qiladi (yoki yangilaydi)."""
    row = (
        db.query(PublicReport)
        .filter(PublicReport.agency_report_id == report.id)
        .first()
    )
    if row is None:
        row = PublicReport(
            source="agency",
            agency_report_id=report.id,
            created_by=report.sent_by,
            created_at=datetime.utcnow(),
            published_at=datetime.utcnow(),
        )
        db.add(row)

    snapshot = _stats(report.snapshot) or {}
    row.title_uz = report.title
    row.period = report.month
    row.summary_uz = report.summary
    row.file_path = report.file_path
    row.stats = json.dumps(
        {key: snapshot[key] for key in STAT_KEYS if isinstance(snapshot.get(key), (int, float))},
        ensure_ascii=False,
    )
    row.is_published = True
    row.updated_at = datetime.utcnow()
    db.commit()
    return row


def sync_agency_report(db: Session, report: AgencyReport) -> None:
    """Hisobot tahrirlansa — e'lon qilingan nusxa ham yangilanadi.

    Qabul qilingan holatdan chiqqan bo'lsa (qaytarilgan), saytdan olinadi.
    """
    row = db.query(PublicReport).filter(PublicReport.agency_report_id == report.id).first()
    if report.status == "accepted":
        publish_from_agency(db, report)
    elif row is not None:
        row.is_published = False
        row.updated_at = datetime.utcnow()
        db.commit()


def drop_agency_report(db: Session, report_id: int) -> None:
    """Nazorat organi hisoboti o'chirilsa — saytdagi nusxasi ham o'chiriladi."""
    db.query(PublicReport).filter(PublicReport.agency_report_id == report_id).delete()
    db.commit()


# ------------------------------------------------------------------ ommaviy
@router.get("/public-reports", response_model=list[PublicReportOut])
def public_reports(db: DbSession, lang: Lang = "uz"):
    """E'lon qilingan davriy hisobotlar — eng yangisi birinchi."""
    rows = (
        db.query(PublicReport)
        .filter(PublicReport.is_published.is_(True))
        .order_by(PublicReport.period.desc(), PublicReport.published_at.desc(), PublicReport.id.desc())
        .all()
    )
    return [_public_out(row, lang) for row in rows]


# ------------------------------------------------------------------ boshqaruv
@admin_router.get("", response_model=list[PublicReportAdminOut])
def admin_list(_: ContentUser, db: DbSession):
    rows = (
        db.query(PublicReport)
        .order_by(PublicReport.period.desc(), PublicReport.id.desc())
        .all()
    )
    return [_admin_out(row) for row in rows]


@admin_router.post("", response_model=PublicReportAdminOut, status_code=201)
def admin_create(payload: PublicReportIn, editor: ContentUser, db: DbSession, request: Request):
    row = PublicReport(
        title_uz=payload.title_uz.strip(),
        title_ru=(payload.title_ru or "").strip() or None,
        title_en=(payload.title_en or "").strip() or None,
        period=(payload.period or "").strip() or None,
        summary_uz=(payload.summary_uz or "").strip() or None,
        summary_ru=(payload.summary_ru or "").strip() or None,
        summary_en=(payload.summary_en or "").strip() or None,
        file_path=_clean_file(payload.file_path),
        source="manual",
        is_published=payload.is_published,
        published_at=datetime.utcnow() if payload.is_published else None,
        created_by=editor.user_id,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_action(db, editor.user_id, "public_report_created", row.title_uz, client_ip(request))
    return _admin_out(row)


@admin_router.put("/{report_id}", response_model=PublicReportAdminOut)
def admin_update(
    report_id: int, payload: PublicReportIn, editor: ContentUser, db: DbSession, request: Request
):
    row = db.query(PublicReport).filter(PublicReport.id == report_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")

    row.title_uz = payload.title_uz.strip()
    row.title_ru = (payload.title_ru or "").strip() or None
    row.title_en = (payload.title_en or "").strip() or None
    row.period = (payload.period or "").strip() or None
    row.summary_uz = (payload.summary_uz or "").strip() or None
    row.summary_ru = (payload.summary_ru or "").strip() or None
    row.summary_en = (payload.summary_en or "").strip() or None
    row.file_path = _clean_file(payload.file_path)
    if payload.is_published and not row.is_published:
        row.published_at = datetime.utcnow()
    row.is_published = payload.is_published
    row.updated_at = datetime.utcnow()
    db.commit()
    log_action(db, editor.user_id, "public_report_updated", row.title_uz, client_ip(request))
    return _admin_out(row)


@admin_router.delete("/{report_id}", response_model=dict)
def admin_delete(report_id: int, editor: ContentUser, db: DbSession, request: Request):
    row = db.query(PublicReport).filter(PublicReport.id == report_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hisobot topilmadi")
    title = row.title_uz
    db.delete(row)
    db.commit()
    log_action(db, editor.user_id, "public_report_deleted", title, client_ip(request))
    return {"detail": "Hisobot o'chirildi"}
