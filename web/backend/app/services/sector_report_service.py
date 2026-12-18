"""Sektor hisobotlari: KPI'lar, hisobot zanjiri va huquqlar.

Zanjir (tashkiliy tuzilmaning 10-ilovasi asosida):

  muallif            → bosqichlar
  ─────────────────────────────────────────────────────────────────────
  koordinator        → [chief]          sektor bosh koordinatori baholaydi
  bosh koordinator   → [lead, head]     viloyat muvofiq. baholaydi,
                                        bosh muvofiq. tasdiqlaydi
  viloyat muvofiq.   → [head]           bosh muvofiqlashtiruvchi baholaydi
  bosh muvofiq.      → [admin]          bosh administrator baholaydi

Birinchi bosqich — **baholash** (4 mezon, ball reytingga yoziladi), keyingilari
— **tasdiqlash**. Biror bosqichdagi rahbar bo'lmasa, hisobot yuqoriroqqa
o'tadi (masalan, OTMda bosh koordinator bo'lmasa — viloyat muvofiq.ga).
Har bosqichda «qaytarish» mumkin: hisobot muallifga qaytadi, qo'yilgan
ball bekor qilinadi va qayta topshirilgach zanjir boshidan boshlanadi.
Bosh administrator har qanday bosqichda harakat qila oladi.
"""
from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Role, SectorKpi, SectorReport, SectorReportStatus, User
from app.services import sector_service

STAGES = ("chief", "lead", "head", "admin")
DONE = "done"
AUTHOR = "author"

STAGE_TITLES = {
    "chief": "Sektor bosh koordinatori",
    "lead": "Viloyat sektor muvofiqlashtiruvchisi",
    "head": "Sektor bosh muvofiqlashtiruvchisi",
    "admin": "Bosh administrator",
    DONE: "Yakunlandi",
    AUTHOR: "Muallif (qayta ishlash)",
}

#: Rol → KPI auditoriyasidagi daraja
KPI_LEVEL = {
    Role.SECTOR_COORD: "coord",
    Role.SECTOR_CHIEF: "chief",
    Role.SECTOR_LEAD: "lead",
    Role.SECTOR_HEAD: "lead",
}
KPI_AUDIENCES = ("all", "coord", "chief", "lead")

#: Hech qachon KPI kiritilmagan sektor uchun boshlang'ich namunalar.
#: Bosh muvofiqlashtiruvchi ularni o'zgartiradi yoki o'chiradi.
DEFAULT_KPIS: dict[str, list[dict]] = {
    "A": [
        {"title": "Targ'ibot tadbirlari (uchrashuv, davra suhbati, trening)", "target": 4, "unit_label": "ta",
         "hint": "Har tadbirdan 1–3 ta rasm va qisqa izoh: mavzu, joy, ishtirokchilar soni"},
        {"title": "Qamrab olingan talabalar", "target": 200, "unit_label": "nafar", "photo_required": 0,
         "hint": "Barcha tadbirlardagi ishtirokchilar jami"},
        {"title": "Talabalar turar joyidagi (TTJ) suhbatlar", "target": 2, "unit_label": "ta"},
        {"title": "Ijtimoiy tarmoqlardagi postlar", "target": 8, "unit_label": "ta",
         "hint": "Post havolasi yoki skrinshot"},
    ],
    "B": [
        {"title": "Mahallalardagi targ'ibot tadbirlari", "target": 4, "unit_label": "ta",
         "hint": "Har tadbirdan 1–3 ta rasm va qisqa izoh: mahalla, mavzu, ishtirokchilar soni"},
        {"title": "Qamrab olingan yoshlar", "target": 200, "unit_label": "nafar", "photo_required": 0,
         "hint": "Barcha tadbirlardagi ishtirokchilar jami"},
        {"title": "Ta'lim muassasalaridagi uchrashuvlar (maktab, kollej, litsey)", "target": 2, "unit_label": "ta"},
        {"title": "«Qizil hudud»dagi profilaktika tadbirlari", "target": 1, "unit_label": "ta"},
        {"title": "Ijtimoiy tarmoqlardagi postlar", "target": 8, "unit_label": "ta",
         "hint": "Post havolasi yoki skrinshot"},
    ],
}

MONTHS_UZ = (
    "yanvar", "fevral", "mart", "aprel", "may", "iyun",
    "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
)


def month_title(month: str) -> str:
    """«2026-10» → «2026-yil oktabr»."""
    try:
        return f"{month[:4]}-yil {MONTHS_UZ[int(month[5:7]) - 1]}"
    except (ValueError, IndexError):
        return month


# ------------------------------------------------------------------ JSON
def loads(raw: str | None, default):
    if not raw:
        return default
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


def dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False)


# ------------------------------------------------------------------- KPI
def kpi_dict(row: SectorKpi) -> dict:
    return {
        "id": row.id,
        "sector": row.sector,
        "month_year": row.month_year,
        "audience": row.audience or "all",
        "title": row.title,
        "target": int(row.target or 0),
        "unit_label": row.unit_label or "ta",
        "hint": row.hint,
        "photo_required": bool(row.photo_required),
        "sort_order": row.sort_order or 0,
    }


def kpis_for(db: Session, sector: str, month: str, *, ensure: bool = True) -> list[SectorKpi]:
    """Sektorning shu oydagi KPI'lari.

    Shu oy kiritilmagan bo'lsa — eng yaqin oldingi oyniki ko'chiriladi;
    umuman kiritilmagan bo'lsa — boshlang'ich namunalar yoziladi.
    """
    rows = (
        db.query(SectorKpi)
        .filter(SectorKpi.sector == sector, SectorKpi.month_year == month)
        .order_by(SectorKpi.sort_order, SectorKpi.id)
        .all()
    )
    if rows or not ensure:
        return rows

    previous = (
        db.query(SectorKpi.month_year)
        .filter(SectorKpi.sector == sector, SectorKpi.month_year < month)
        .order_by(SectorKpi.month_year.desc())
        .first()
    )
    if previous is not None:
        source = [
            {
                "title": row.title,
                "target": row.target,
                "unit_label": row.unit_label,
                "hint": row.hint,
                "audience": row.audience,
                "photo_required": row.photo_required,
            }
            for row in db.query(SectorKpi)
            .filter(SectorKpi.sector == sector, SectorKpi.month_year == previous[0])
            .order_by(SectorKpi.sort_order, SectorKpi.id)
            .all()
        ]
        author = "auto-copy"
    elif db.query(SectorKpi.id).filter(SectorKpi.sector == sector).first() is None:
        source = DEFAULT_KPIS.get(sector, [])
        author = "system"
    else:
        source = []
        author = "auto-copy"

    for index, item in enumerate(source):
        db.add(
            SectorKpi(
                sector=sector,
                month_year=month,
                audience=item.get("audience") or "all",
                title=item["title"],
                target=int(item.get("target") or 0),
                unit_label=item.get("unit_label") or "ta",
                hint=item.get("hint"),
                photo_required=int(item.get("photo_required", 1) or 0),
                sort_order=index,
                created_by=author,
                created_at=datetime.utcnow(),
            )
        )
    if source:
        db.commit()
    return (
        db.query(SectorKpi)
        .filter(SectorKpi.sector == sector, SectorKpi.month_year == month)
        .order_by(SectorKpi.sort_order, SectorKpi.id)
        .all()
    )


def kpis_for_user(db: Session, user: User, month: str) -> list[SectorKpi]:
    level = KPI_LEVEL.get(user.role, "coord")
    return [row for row in kpis_for(db, user.sector, month) if (row.audience or "all") in ("all", level)]


def kpi_percent(items: list[dict]) -> float | None:
    """KPI bajarilishi (rejali bandlar bo'yicha o'rtacha, har biri 100% gacha)."""
    parts = []
    for item in items:
        target = int(item.get("target") or 0)
        if item.get("kpi_id") and target > 0:
            parts.append(min(1.0, max(0, int(item.get("fact") or 0)) / target))
    if not parts:
        return None
    return round(sum(parts) / len(parts) * 100, 1)


# ----------------------------------------------------------------- zanjir
def build_chain(db: Session, author: User) -> list[str]:
    sector, code = author.sector, author.district
    has_lead = sector_service.lead_for(db, sector, code) is not None
    has_head = bool(sector_service.head_for(db, sector, code))
    if author.role == Role.SECTOR_COORD:
        if sector_service.unit_chief(db, author.unit_id) is not None:
            return ["chief"]
        if has_lead:
            return ["lead"]
        return ["head"] if has_head else ["admin"]
    if author.role == Role.SECTOR_CHIEF:
        chain = (["lead"] if has_lead else []) + (["head"] if has_head else [])
        return chain or ["admin"]
    if author.role == Role.SECTOR_LEAD:
        return ["head"] if has_head else ["admin"]
    return ["admin"]


def chain_of(report: SectorReport) -> list[str]:
    chain = [stage for stage in loads(report.chain, []) if stage in STAGES]
    return chain or ["admin"]


def holds_stage(db: Session, user: User, report: SectorReport, stage: str) -> bool:
    """Foydalanuvchi shu bosqichdagi rahbarmi."""
    if stage == "admin":
        return user.role == Role.SUPERADMIN
    if user.sector != report.sector:
        return False
    if stage == "chief":
        return user.role == Role.SECTOR_CHIEF and bool(report.unit_id) and user.unit_id == report.unit_id
    if stage == "lead":
        return user.role == Role.SECTOR_LEAD and user.district == report.region_code
    if stage == "head":
        if not sector_service.is_sector_head(user):
            return False
        codes = sector_service.head_codes(user)
        return codes is None or (report.region_code or "") in codes
    return False


def can_act(db: Session, user: User, report: SectorReport) -> bool:
    if report.status != SectorReportStatus.PENDING or report.stage not in STAGES:
        return False
    if user.user_id == report.user_id:
        return False
    return user.role == Role.SUPERADMIN or holds_stage(db, user, report, report.stage)


def is_rating_stage(report: SectorReport) -> bool:
    """Hozirgi bosqich — baholash (zanjirning birinchisi) mi."""
    return report.stage == chain_of(report)[0] and report.score is None


def can_view(db: Session, user: User, report: SectorReport) -> bool:
    if user.user_id == report.user_id or user.role in (Role.SUPERADMIN, Role.AGENCY):
        return True
    if user.role in (Role.ADMIN, Role.REPUBLIC):
        from app.api.scope import in_scope

        # Respublika koordinatori o'z hududlarini ko'radi; yo'nalishi bo'lsa —
        # o'z sektorining hisobotlarini ham (quyida)
        if in_scope(user, report.region_code):
            return True
        if not sector_service.is_sector_head(user):
            return False
    if user.sector != report.sector:
        return False
    author_rank = sector_service.RANK.get(report.author_role, 9)
    my_rank = sector_service.rank_of(user)
    if my_rank >= author_rank:
        return False
    if sector_service.is_sector_head(user):
        codes = sector_service.head_codes(user)
        return codes is None or (report.region_code or "") in codes
    if user.role == Role.SECTOR_LEAD:
        return user.district == report.region_code
    if user.role == Role.SECTOR_CHIEF:
        return bool(report.unit_id) and user.unit_id == report.unit_id
    return False


def visible_query(db: Session, user: User):
    """Foydalanuvchiga ko'rinadigan sektor hisobotlari (o'zinikidan tashqari)."""
    from sqlalchemy import and_, false, or_

    from app.api.scope import scoped_codes

    query = db.query(SectorReport).filter(SectorReport.user_id != user.user_id)
    if user.role in (Role.SUPERADMIN, Role.AGENCY):
        return query
    # Hudud bo'yicha ko'rish (hudud administratori va respublika koordinatori)
    region_view = None
    if user.role in (Role.ADMIN, Role.REPUBLIC):
        codes = scoped_codes(user)
        region_view = SectorReport.region_code.in_(codes or [""]) if codes is not None else None
        if not sector_service.is_sector_head(user):
            return query.filter(region_view if region_view is not None else false())
    if sector_service.panel_role(user) is None or not user.sector:
        return query.filter(false())
    my_rank = sector_service.rank_of(user)
    lower = [role for role, rank in sector_service.RANK.items() if rank > my_rank]
    conditions = [SectorReport.sector == user.sector, SectorReport.author_role.in_(lower)]
    if sector_service.is_sector_head(user):
        codes = sector_service.head_codes(user)
        if codes is not None:
            conditions.append(SectorReport.region_code.in_(codes))
        sector_view = and_(*conditions)
        return query.filter(or_(sector_view, region_view) if region_view is not None else sector_view)
    query = query.filter(*conditions)
    if user.role == Role.SECTOR_LEAD:
        query = query.filter(SectorReport.region_code == user.district)
    else:
        query = query.filter(SectorReport.unit_id == (user.unit_id or -1))
    return query


def stage_holders(db: Session, report: SectorReport, stage: str) -> list[User]:
    """Shu bosqichda harakat qiladiganlar (bildirishnoma uchun)."""
    if stage == "admin":
        return db.query(User).filter(User.role == Role.SUPERADMIN, User.is_active.is_(True)).all()
    if stage == "chief":
        chief = sector_service.unit_chief(db, report.unit_id)
        return [chief] if chief else []
    if stage == "lead":
        lead = sector_service.lead_for(db, report.sector, report.region_code)
        return [lead] if lead else []
    if stage == "head":
        return sector_service.head_for(db, report.sector, report.region_code)
    return []


def add_history(report: SectorReport, actor: User, action: str, comment: str | None = None, score: int | None = None) -> None:
    history = loads(report.history, [])
    history.append(
        {
            "at": datetime.utcnow().isoformat(timespec="seconds"),
            "by": actor.user_id,
            "name": actor.full_name or actor.user_id,
            "role": actor.role,
            "stage": report.stage,
            "action": action,
            "comment": (comment or "").strip() or None,
            "score": score,
        }
    )
    report.history = dumps(history)


def next_stage(report: SectorReport) -> str:
    chain = chain_of(report)
    if report.stage in chain:
        index = chain.index(report.stage)
        if index + 1 < len(chain):
            return chain[index + 1]
    return DONE
