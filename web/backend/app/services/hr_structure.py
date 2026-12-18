"""Hududning tashkiliy tuzilmasi — lavozimlar daraxti (HR uchun).

Tuzilma «Yoshlar Front Ofisi» tashkiliy tuzilmasidan (viloyat tarkibi,
Sektor A — OTM guruhi, Sektor B — tuman jamoasi). Har bir lavozim «o'rin»:
kim egallagan yoki bo'sh. HR bo'sh o'ringa a'zoni tayinlaydi (kadr so'rovi
orqali) yoki mavjud xodimni boshqa o'ringa o'tkazadi.

Moslashtirish: rol + sektor + birlik + lavozim nomi (`User.position`).
Lavozimi ro'yxatdagi nomlarga mos kelmagan xodim shu guruhdagi ko'p
o'rinli lavozimga (koordinator) qo'shiladi — daraxtdan hech kim tushib qolmaydi.
"""
from __future__ import annotations

import re

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import Role, SectorKind, SectorUnit, User
from app.services import hr_service, sector_service
from app.utils.regions import region_name

#: Viloyat apparati lavozimlari (koordinator roli). Oxirgisi — ko'p o'rinli.
REGION_STAFF = [
    "O'rinbosar",
    "Monitoring va hisobot mas'uli",
    "Targ'ibot va media mas'uli",
    "Mentor (metodist)",
    "Kadrlar va hujjat mas'uli",
    "Profilaktika va «qizil hudud» mas'uli",
    "Koordinator",
]
REGION_HEAD_TITLE = "Viloyat bosh koordinatori"


def _norm(text: str | None) -> str:
    value = (text or "").lower()
    for ch in "ʻʼ'`´‘’«»\"()":
        value = value.replace(ch, "")
    return re.sub(r"\s+", " ", value).strip()


def _person(user: User, rows: dict[str, dict]) -> dict:
    row = rows.get(user.user_id) or {}
    return {
        "user_id": user.user_id,
        "name": user.full_name or user.user_id,
        "avatar": user.avatar,
        "phone": user.phone,
        "position": hr_service.position_title(user),
        "average": row.get("average"),
        "current": (row.get("current") or {}).get("score"),
        "status": row.get("status", "new"),
    }


def _slot(key: str, title: str, role: str, district: str, people: list[dict], *, sector: str | None = None,
          unit_id: int | None = None, position: str | None = None, multi: bool = False) -> dict:
    return {
        "key": key,
        "title": title,
        "multi": multi,
        "people": people,
        "slot": {"role": role, "sector": sector, "unit_id": unit_id, "district": district, "position": position},
    }


def _distribute(users: list[User], titles: list[str], rows: dict, prefix: str, role: str, district: str,
                sector: str | None = None, unit_id: int | None = None) -> list[dict]:
    """Xodimlarni lavozim nomi bo'yicha o'rinlarga taqsimlash; oxirgi lavozim — ko'p o'rinli."""
    buckets: dict[str, list[dict]] = {t: [] for t in titles}
    index = {_norm(t): t for t in titles}
    multi_title = titles[-1]
    for user in sorted(users, key=lambda u: u.full_name or ""):
        title = index.get(_norm(user.position))
        if title is None:
            # Qisman moslik: «Monitoring mas'uli» → «Monitoring va hisobot mas'uli»
            words = set(_norm(user.position).split())
            title = next((t for t in titles[:-1] if words and words <= set(_norm(t).split())), None)
        if title is None or (buckets[title] and title != multi_title):
            title = multi_title
        buckets[title].append(_person(user, rows))
    return [
        _slot(f"{prefix}:{i}", t, role, district, buckets[t], sector=sector, unit_id=unit_id,
              position=t, multi=(t == multi_title))
        for i, t in enumerate(titles)
    ]


def build(db: Session, access: hr_service.Access, code: str) -> dict:
    if not access.sees(code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    users = (
        db.query(User)
        .filter(
            User.district == code,
            User.role.in_(hr_service.STAFF_ROLES),
            User.is_active.is_(True),
            User.is_frozen.isnot(True),
        )
        .all()
    )
    people = hr_service.people(db, access)
    rows = {r["user_id"]: r for r in people["items"] if r["district"] == code}

    heads = [u for u in users if u.role == Role.ADMIN]
    region_staff = [u for u in users if u.role == Role.USER]
    head_slot = _slot("head", REGION_HEAD_TITLE, Role.ADMIN, code, [_person(u, rows) for u in heads],
                      position=REGION_HEAD_TITLE, multi=len(heads) > 1)
    apparatus = _distribute(region_staff, REGION_STAFF, rows, "staff", Role.USER, code)

    units = (
        db.query(SectorUnit)
        .filter(SectorUnit.region_code == code, SectorUnit.is_active.is_(True))
        .order_by(SectorUnit.sort_order, SectorUnit.name_uz)
        .all()
    )
    sectors = []
    for sector in ("A", "B"):
        kind = SectorKind.BY_SECTOR[sector]
        presets = sector_service.POSITION_PRESETS[sector]
        lead_title = presets["lead"][0]
        leads = [u for u in users if u.role == Role.SECTOR_LEAD and (u.sector or "").upper() == sector]
        unit_nodes = []
        for unit in (u for u in units if u.kind == kind):
            members = [u for u in users if u.unit_id == unit.id and u.role in (Role.SECTOR_CHIEF, Role.SECTOR_COORD)]
            chiefs = [u for u in members if u.role == Role.SECTOR_CHIEF]
            coords = [u for u in members if u.role == Role.SECTOR_COORD]
            chief_title = presets["chief"][0]
            slots = [
                _slot(f"u{unit.id}:chief", chief_title, Role.SECTOR_CHIEF, code, [_person(u, rows) for u in chiefs],
                      sector=sector, unit_id=unit.id, position=chief_title, multi=False)
            ] + _distribute(coords, presets["coord"], rows, f"u{unit.id}", Role.SECTOR_COORD, code, sector, unit.id)
            filled = sum(1 for s in slots if s["people"])
            unit_nodes.append({
                "id": unit.id,
                "name": unit.name_uz,
                "short_name": unit.short_name,
                "slots": slots,
                "filled": filled,
                "total": len(slots),
                "people": len(members),
            })
        sectors.append({
            "sector": sector,
            "title": sector_service.SECTOR_TITLES[sector],
            "lead": _slot(f"lead{sector}", lead_title, Role.SECTOR_LEAD, code, [_person(u, rows) for u in leads],
                          sector=sector, position=lead_title, multi=False),
            "units": unit_nodes,
        })

    all_slots = [head_slot, *apparatus] + [
        s for sec in sectors for s in [sec["lead"], *(slot for unit in sec["units"] for slot in unit["slots"])]
    ]
    return {
        "region": {"code": code, "name": region_name(code)},
        "can_assign": access.level in ("head", "hr"),
        "direct": access.can_act,
        "head": head_slot,
        "apparatus": apparatus,
        "sectors": sectors,
        "stats": {
            "slots": len(all_slots),
            "filled": sum(1 for s in all_slots if s["people"]),
            "people": len(users),
        },
    }


def overview(db: Session, access: hr_service.Access) -> list[dict]:
    """Hududlar bo'yicha qisqa ko'rsatkich: xodimlar, bo'sh asosiy o'rinlar."""
    from app.utils.regions import REGIONS

    codes = access.codes
    result = []
    staff = db.query(User.district, User.role).filter(
        User.role.in_(hr_service.STAFF_ROLES), User.is_active.is_(True), User.is_frozen.isnot(True)
    ).all()
    for region in REGIONS:
        code = region["code"]
        if codes is not None and code not in codes:
            continue
        roles = [r for d, r in staff if d == code]
        result.append({
            "code": code,
            "name": region["uz"],
            "people": len(roles),
            "has_head": Role.ADMIN in roles,
            "leads": roles.count(Role.SECTOR_LEAD),
            "coordinators": roles.count(Role.USER),
        })
    return result


def assign(db: Session, access: hr_service.Access, actor: User, user: User, slot: dict, reason: str) -> dict:
    """O'ringa odam qo'yish.

    • A'zo → kadr so'rovi «lavozimga tayinlash» (respublika HR darhol bajaradi,
      viloyat HR so'rovi respublika HR ruxsatiga boradi)
    • Mavjud xodim → shu hududda boshqa o'ringa o'tkazish. Rol o'zgarsa —
      faqat respublika HR; rol bir xil (lavozim/birlik) bo'lsa — viloyat HR ham.
    """
    if access.level not in ("head", "hr"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Lavozimga tayinlash — HR vakolati")
    code = slot.get("district")
    if not code or not access.sees(code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")
    if slot.get("role") not in hr_service.APPOINT_ROLES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noto'g'ri lavozim")
    if slot.get("unit_id"):
        unit = db.get(SectorUnit, int(slot["unit_id"]))
        if unit is None or unit.region_code != code:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Birlik bu hududga tegishli emas")

    if user.role == Role.MEMBER:
        row = hr_service.create_request(db, access, actor, "appoint", user, None, reason or "Tuzilma bo'yicha tayinlash", slot)
        return {"mode": "request", "request_id": row.id, "stage": row.stage, "done": row.stage == "done"}

    if user.role not in hr_service.STAFF_ROLES or user.is_frozen:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat a'zo yoki faol koordinator tayinlanadi")
    hr_service.ensure_sees(access, user)
    if user.district != code:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Xodim boshqa hududda — avval hududini o'zgartiring")
    if slot["role"] != user.role and not access.can_act:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Rolni o'zgartirish — respublika HR vakolati")
    hr_service._apply_slot(db, user, slot, actor)  # noqa: SLF001 — umumiy tayinlash mantig'i
    db.commit()
    from app.services import card_service
    from app.services.logging_service import log_action, notify

    db.refresh(user)
    card_service.ensure_card(db, user)
    notify(db, user.user_id, "Lavozimingiz o'zgardi", f"Yangi lavozim: {hr_service.position_title(user)}", "info", "/cabinet")
    log_action(db, actor.user_id, "hr_structure_move", f"{user.user_id} → {slot.get('position')}")
    return {"mode": "moved", "done": True}
