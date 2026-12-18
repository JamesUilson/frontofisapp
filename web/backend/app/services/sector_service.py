"""Sektor A (OTMlar) va Sektor B (tumanlar) bo'yicha umumiy mantiq.

Tuzilma («Yoshlar Front Ofisi» tashkiliy tuzilmasi, 5-bob va 10-ilova):

  • Respublika   — sektor bosh muvofiqlashtiruvchisi. Bu alohida rol emas:
                   respublika tarkibidagi xodimga (`republic`) «yo'nalish»
                   sifatida beriladi (`User.sector` = A/B). U respublika
                   koordinatorining barcha vazifalarini saqlaydi va ularga
                   sektor paneli qo'shiladi. Biriktirilgan viloyatlari
                   (`supervised_regions`) bo'yicha ishlaydi, viloyat
                   biriktirilmagan bo'lsa — sektorning hamma viloyatiga.
                   Bitta viloyat ikki bosh muvofiqlashtiruvchiga berilmaydi.
                   (Eski `sector_head` roli avtomatik shu ko'rinishga o'tkaziladi.)
  • Viloyat      — `sector_lead`  — sektor muvofiqlashtiruvchisi (viloyatda bitta)
  • OTM / tuman  — `sector_chief` — sektor bosh koordinatori: OTM guruhi
                   sardori yoki tuman (shahar) koordinatori (birlikda bitta)
  • OTM / tuman  — `sector_coord` — koordinator (soni cheklanmaydi)

Rol — tizimdagi huquqlar darajasi. «Lavozim» (`User.position`) esa
erkin matn: masalan, «TTJ mas'uli» roli bo'yicha oddiy koordinator.
Lavozimni foydalanuvchining o'zi emas, faqat rahbar o'zgartiradi va u
guvohnomada ko'rinadi.

Sektor xodimlarining ism-familiyasi saytda ko'rsatilmaydi.
"""
from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import REPUBLIC_CODE, Role, SectorKind, SectorUnit, User
from app.utils.regions import REGIONS, region_name

SECTORS = ("A", "B")

SECTOR_TITLES = {
    "A": "Sektor A (OTMlar)",
    "B": "Sektor B (tumanlar)",
}

ALL_CODES = tuple(region["code"] for region in REGIONS)

#: Rol → topshiriq auditoriyasidagi daraja
LEVEL_BY_ROLE = {
    Role.SECTOR_HEAD: "head",
    Role.SECTOR_LEAD: "lead",
    Role.SECTOR_CHIEF: "chief",
    Role.SECTOR_COORD: "coord",
}
ROLE_BY_LEVEL = {value: key for key, value in LEVEL_BY_ROLE.items()}

#: Daraja tartibi: kichik raqam — yuqoriroq
RANK = {Role.SECTOR_HEAD: 0, Role.SECTOR_LEAD: 1, Role.SECTOR_CHIEF: 2, Role.SECTOR_COORD: 3}

LEVEL_LABELS = {
    "head": "bosh muvofiqlashtiruvchilari",
    "lead": "muvofiqlashtiruvchilari",
    "chief": "bosh koordinatorlari",
    "coord": "koordinatorlari",
}

#: Lavozimlar ro'yxati — tashkiliy tuzilmaning 9-ilovasidan. Panelda tanlash
#: uchun taklif qilinadi, kerak bo'lsa qo'lda boshqa nom yoziladi.
POSITION_PRESETS: dict[str, dict[str, list[str]]] = {
    "A": {
        "head": ["Sektor A bosh muvofiqlashtiruvchisi"],
        "lead": ["Sektor A muvofiqlashtiruvchisi"],
        "chief": ["OTM guruhi sardori"],
        "coord": [
            "O'rinbosar",
            "Monitoring va hisobot mas'uli",
            "Fakultetlar mas'uli",
            "Talabalar turar joyi (TTJ) mas'uli",
            "Targ'ibot va media mas'uli",
            "Fakultet koordinatori",
        ],
    },
    "B": {
        "head": ["Sektor B bosh muvofiqlashtiruvchisi"],
        "lead": ["Sektor B muvofiqlashtiruvchisi"],
        "chief": ["Tuman (shahar) koordinatori"],
        "coord": [
            "O'rinbosar",
            "Monitoring va hisobot mas'uli",
            "Ta'lim muassasalaridagi targ'ibot mas'uli",
            "«Qizil hudud» va profilaktika mas'uli",
            "Targ'ibot va media mas'uli",
            "Koordinator",
        ],
    },
}


# --------------------------------------------------------- bosh muvofiq. (yo'nalish)
#: Sektor bosh muvofiqlashtiruvchisi bo'la oladigan rollar (eski rol — moslik uchun)
HEAD_ROLES = (Role.REPUBLIC, Role.SECTOR_HEAD)


#: Yo'nalish darajasi: loyiha rahbari o'rinbosari (shu sektor bosh
#: muvofiqlashtiruvchisini nazorat qiladi). A — birinchi o'rinbosar, B — o'rinbosar.
DEPUTY = "deputy"

DEPUTY_TITLES = {
    "A": "Loyiha rahbarining birinchi o'rinbosari",
    "B": "Loyiha rahbarining o'rinbosari",
}


def is_sector_deputy(user: User | None) -> bool:
    """Respublika koordinatoriga «loyiha rahbari o'rinbosari» yo'nalishi berilganmi.

    O'rinbosar sektor panelini bosh muvofiqlashtiruvchi bilan bir xil to'liq
    ko'radi va undan bir pog'ona yuqorida turadi: bosh muvofiqlashtiruvchining
    ishi, topshiriqlari va hisobotlari uning nazoratida.
    """
    return (
        user is not None
        and user.role in HEAD_ROLES
        and (user.sector or "").upper() in SECTORS
        and (getattr(user, "sector_level", None) or "") == DEPUTY
    )


def is_sector_head(user: User | None) -> bool:
    """Respublika koordinatoriga «Sektor A/B bosh muvofiqlashtiruvchisi» yo'nalishi berilganmi."""
    return (
        user is not None
        and user.role in HEAD_ROLES
        and (user.sector or "").upper() in SECTORS
    )


def panel_role(user: User | None) -> str | None:
    """Sektor panelidagi daraja: sector_head | sector_lead | sector_chief | None."""
    if user is None:
        return None
    if is_sector_head(user):
        return Role.SECTOR_HEAD
    if user.role in (Role.SECTOR_LEAD, Role.SECTOR_CHIEF) and user.sector:
        return user.role
    return None


def rank_of(user: User | None) -> int:
    """Sektor ierarxiyasidagi daraja (kichigi — yuqoriroq)."""
    if is_sector_deputy(user):
        return -1
    if is_sector_head(user):
        return 0
    return RANK.get(user.role if user else "", 9)


# ----------------------------------------------------------------- birliklar
def unit_kind(sector: str | None) -> str | None:
    return SectorKind.BY_SECTOR.get((sector or "").upper())


def sector_of_kind(kind: str | None) -> str | None:
    """«otm» → «A», «district» → «B»."""
    for sector, value in SectorKind.BY_SECTOR.items():
        if value == kind:
            return sector
    return None


def unit_name(unit: SectorUnit | None, lang: str = "uz") -> str | None:
    if unit is None:
        return None
    return getattr(unit, f"name_{lang}", None) or unit.name_uz


def load_unit(db: Session, unit_id: int | None) -> SectorUnit | None:
    if not unit_id:
        return None
    return db.query(SectorUnit).filter(SectorUnit.id == unit_id).first()


def unit_chief(db: Session, unit_id: int | None) -> User | None:
    """OTM/tumanning faol sektor bosh koordinatori."""
    if not unit_id:
        return None
    return (
        db.query(User)
        .filter(
            User.role == Role.SECTOR_CHIEF,
            User.unit_id == unit_id,
            User.is_active.is_(True),
            User.is_frozen.isnot(True),
        )
        .first()
    )


# ------------------------------------------------------------- hudud doirasi
def clean_codes(raw) -> list[str]:
    """«3, 05» yoki ["03", "5"] → ["03", "05"] (faqat mavjud viloyatlar)."""
    if raw is None:
        return []
    parts = raw if isinstance(raw, (list, tuple)) else str(raw).replace(";", ",").split(",")
    codes = []
    for part in parts:
        code = str(part).strip().zfill(2)
        if code in ALL_CODES and code not in codes:
            codes.append(code)
    return codes


def head_codes(user: User) -> list[str] | None:
    """Bosh muvofiqlashtiruvchining sektor doirasi. `None` — butun respublika.

    Respublika tarkibidagi bosh muvofiqlashtiruvchi (va o'rinbosar) o'z
    sektori bo'yicha **butun respublika** uchun mas'ul. Unga biriktirilgan
    viloyatlar (`supervised_regions`) faqat respublika koordinatori sifatidagi
    oddiy vazifalari (admin panel) uchun ishlatiladi va sektor panelini
    cheklamaydi.
    """
    return None


def scope_codes(actor: User) -> list[str] | None:
    """Sektor rahbari ko'radigan viloyatlar (`None` — hammasi)."""
    if actor.role == Role.SUPERADMIN or actor.role == Role.AGENCY:
        return None
    if is_sector_head(actor):
        return head_codes(actor)
    if actor.role in (Role.ADMIN, Role.REPUBLIC):
        from app.api.scope import scoped_codes

        return scoped_codes(actor)
    return [actor.district] if actor.district else []


def in_region_scope(actor: User, code: str | None) -> bool:
    codes = scope_codes(actor)
    if codes is None:
        return bool(code) and code != REPUBLIC_CODE
    return bool(code) and code in codes


def head_for(db: Session, sector: str | None, code: str | None) -> list[User]:
    """Shu viloyatga mas'ul bosh muvofiqlashtiruvchi(lar)."""
    if not sector:
        return []
    rows = (
        db.query(User)
        .filter(
            User.role.in_(HEAD_ROLES),
            User.sector == sector,
            User.is_active.is_(True),
            User.is_frozen.isnot(True),
        )
        .all()
    )
    return [row for row in rows if head_codes(row) is None or (code and code in head_codes(row))]


def lead_for(db: Session, sector: str | None, code: str | None) -> User | None:
    if not sector or not code:
        return None
    return (
        db.query(User)
        .filter(
            User.role == Role.SECTOR_LEAD,
            User.sector == sector,
            User.district == code,
            User.is_active.is_(True),
            User.is_frozen.isnot(True),
        )
        .first()
    )


# --------------------------------------------------------------- tekshiruvlar
def normalize(db: Session, user: User, *, exclude_id: int | None = None) -> None:
    """Sektor xodimi ma'lumotlarini tekshiradi va to'g'rilaydi.

    Rol sektorga tegishli bo'lmasa — sektor va birlik tozalanadi.
    Xatolikda `HTTPException(400/409)` ko'tariladi.
    """
    if user.role == Role.MEMBER:
        # A'zo ro'yxatdan o'tishda tanlagan yo'nalishi saqlanadi
        sector = (user.sector or "").upper() or None
        user.sector = sector if sector in SECTORS else None
        unit = load_unit(db, user.unit_id)
        if unit is None or user.sector is None or unit.kind != unit_kind(user.sector):
            user.unit_id = None
        return
    if user.role == Role.SECTOR_HEAD:
        # Alohida rol emas — respublika koordinatoriga yo'nalish sifatida beriladi
        user.role = Role.REPUBLIC
        if not (user.sector or "").strip():
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Sektorni tanlang: A yoki B")
    if user.role == Role.REPUBLIC:
        user.unit_id = None
        sector = (user.sector or "").strip().upper() or None
        if sector is not None and sector not in SECTORS:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Yo'nalish noto'g'ri: Sektor A yoki B")
        user.sector = sector
        level = (getattr(user, "sector_level", None) or "").strip().lower()
        user.sector_level = DEPUTY if (sector and level == DEPUTY) else None
        if sector:
            user.district = REPUBLIC_CODE
            user.region_code = REPUBLIC_CODE
            codes = clean_codes(user.supervised_regions)
            user.supervised_regions = ",".join(codes) or None
            _ensure_unique(db, user, exclude_id)
        return
    user.sector_level = None
    if user.role not in Role.SECTOR_ROLES:
        user.sector = None
        user.unit_id = None
        return

    sector = (user.sector or "").upper()
    if sector not in SECTORS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Sektorni tanlang: A yoki B")
    user.sector = sector

    user.supervised_regions = None
    code = (user.district or "").zfill(2) if user.district else ""
    if not code or code == REPUBLIC_CODE or not region_name(code):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Sektor xodimi uchun viloyatni tanlang")
    user.district = code
    user.region_code = code

    if user.role == Role.SECTOR_LEAD:
        user.unit_id = None

    if user.role in Role.SECTOR_UNIT_ROLES:
        unit = load_unit(db, user.unit_id)
        if unit is None or not unit.is_active:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "OTM yoki tumanni tanlang" if sector == "A" else "Tumanni tanlang",
            )
        if unit.kind != unit_kind(sector):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Sektor A — OTMga, Sektor B — tumanga biriktiriladi",
            )
        if unit.region_code != user.district:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Tanlangan birlik boshqa viloyatga tegishli")

    _ensure_unique(db, user, exclude_id)


def _ensure_unique(db: Session, user: User, exclude_id: int | None) -> None:
    """Viloyatda bitta muvofiqlashtiruvchi, OTM/tumanda bitta bosh koordinator,
    bosh muvofiqlashtiruvchilarning viloyatlari kesishmaydi. Oddiy
    koordinatorlar soni cheklanmaydi."""
    if user.role == Role.SECTOR_COORD:
        return
    head = is_sector_head(user)
    query = db.query(User).filter(
        User.role.in_(HEAD_ROLES) if head else User.role == user.role,
        User.sector == user.sector,
        User.is_active.is_(True),
        User.is_frozen.isnot(True),
    )
    if exclude_id is not None:
        query = query.filter(User.id != exclude_id)
    if user.user_id:
        query = query.filter(User.user_id != user.user_id)

    if head:
        # Bosh muvofiqlashtiruvchi va o'rinbosar — sektor bo'yicha butun
        # respublikaga mas'ul. Bir sektorda bir nechta bo'lishi bosh
        # administrator qaroriga qoldiriladi (tuzilmada — bittadan).
        return

    if user.role == Role.SECTOR_LEAD:
        query = query.filter(User.district == user.district)
        message = "Bu viloyatda shu sektor muvofiqlashtiruvchisi allaqachon bor"
    else:
        query = query.filter(User.unit_id == user.unit_id)
        message = (
            "Bu OTMda guruh sardori (sektor bosh koordinatori) allaqachon bor"
            if user.sector == "A"
            else "Bu tumanda sektor bosh koordinatori allaqachon bor"
        )

    other = query.first()
    if other is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"{message}: {other.full_name or other.user_id}"
        )


# -------------------------------------------------------------- lavozim matni
def role_title(role: str, sector: str | None) -> str:
    sector = sector or ""
    return {
        Role.SECTOR_HEAD: f"Sektor {sector} bosh muvofiqlashtiruvchisi",
        Role.SECTOR_LEAD: f"Sektor {sector} muvofiqlashtiruvchisi",
        Role.SECTOR_CHIEF: f"Sektor {sector} bosh koordinatori",
        Role.SECTOR_COORD: f"Sektor {sector} koordinatori",
    }.get(role, "")


def position_of(db: Session, user: User) -> str:
    """Guvohnoma va kabinetdagi lavozim.

    Rahbar kiritgan lavozim bo'lsa — u OTM/tuman (yoki viloyat) nomi bilan
    birga yoziladi, aks holda roldan avtomatik tuziladi.
    """
    sector = user.sector or ""
    custom = (user.position or "").strip()
    if is_sector_deputy(user):
        return custom or DEPUTY_TITLES.get(sector, "")
    if is_sector_head(user):
        return custom or role_title(Role.SECTOR_HEAD, sector)
    region = region_name(user.district) or ""
    if user.role == Role.SECTOR_LEAD:
        return f"{region} — {custom}" if custom else f"{region} {role_title(user.role, sector)}".strip()
    unit = load_unit(db, user.unit_id)
    place = unit.name_uz if unit is not None else region
    title = custom or role_title(user.role, sector)
    return f"{place} — {title}" if place else title


# ------------------------------------------------------------ topshiriqlar
def audience_keys(user: User) -> list[str]:
    """Foydalanuvchiga tegishli `assigned_to` qiymatlari (sektor bo'yicha).

    Kalitlar: `sector:A`, `sector:A:coord`, `sector:A:*:r03`,
    `sector:A:coord:r03`, `sector:A:*:u12`, `sector:A:coord:u12`.
    """
    if is_sector_deputy(user):
        # O'rinbosar sektordan yuqorida turadi — sektor topshiriqlari unga kelmaydi
        return []
    role = panel_role(user) or user.role
    if role not in Role.SECTOR_ROLES or not user.sector:
        return []
    level = LEVEL_BY_ROLE[role]
    keys = [f"sector:{user.sector}", f"sector:{user.sector}:{level}"]
    if user.district and user.district != REPUBLIC_CODE:
        keys += [f"sector:{user.sector}:*:r{user.district}", f"sector:{user.sector}:{level}:r{user.district}"]
    if user.unit_id:
        keys += [f"sector:{user.sector}:*:u{user.unit_id}", f"sector:{user.sector}:{level}:u{user.unit_id}"]
    return keys


def parse_target(key: str) -> tuple[str, str | None, str | None, int | None] | None:
    """`sector:A` / `sector:B:coord` / `sector:A:*:r03` / `sector:A:coord:u12`
    → (sektor, daraja|None, viloyat|None, birlik|None)."""
    parts = key.split(":")
    if len(parts) not in (2, 3, 4) or parts[0] != "sector":
        return None
    sector = parts[1].upper()
    if sector not in SECTORS:
        return None
    level = parts[2] if len(parts) >= 3 else None
    if level == "*":
        level = None
    if level is not None and level not in ROLE_BY_LEVEL:
        return None
    region = unit = None
    if len(parts) == 4:
        tail = parts[3]
        if tail.startswith("r") and tail[1:] in ALL_CODES:
            region = tail[1:]
        elif tail.startswith("u") and tail[1:].isdigit():
            unit = int(tail[1:])
        else:
            return None
    elif len(parts) == 3 and parts[2] == "*":
        return None
    return sector, level, region, unit


def make_target(sector: str, level: str | None = None, region: str | None = None, unit: int | None = None) -> str:
    key = f"sector:{sector}"
    if region or unit:
        key += f":{level or '*'}:" + (f"u{unit}" if unit else f"r{region}")
    elif level:
        key += f":{level}"
    return key


def target_query(db: Session, key: str):
    """Topshiriq auditoriyasidagi foydalanuvchilar so'rovi."""
    parsed = parse_target(key)
    if parsed is None:
        return None
    sector, level, region, unit = parsed
    roles = (ROLE_BY_LEVEL[level],) if level else Role.SECTOR_ROLES
    if Role.SECTOR_HEAD in roles:
        # Bosh muvofiqlashtiruvchi — yo'nalishi berilgan respublika koordinatori
        roles = (*roles, Role.REPUBLIC)
    query = db.query(User.user_id).filter(
        User.role.in_(roles),
        User.sector == sector,
        User.is_active.is_(True),
        User.is_frozen.isnot(True),
    )
    if Role.REPUBLIC in roles:
        query = query.filter(or_(User.sector_level.is_(None), User.sector_level != DEPUTY))
    if region:
        query = query.filter(User.district == region)
    if unit:
        query = query.filter(User.unit_id == unit)
    return query


def target_label(key: str, db: Session | None = None) -> str | None:
    parsed = parse_target(key)
    if parsed is None:
        return None
    sector, level, region, unit = parsed
    if level is None:
        who = "barchasi"
    elif level == "coord":
        who = f"{'OTM' if sector == 'A' else 'tuman'} koordinatorlari"
    else:
        who = LEVEL_LABELS[level]
    place = ""
    if region:
        place = f" ({region_name(region) or region})"
    elif unit:
        row = load_unit(db, unit) if db is not None else None
        place = f" ({row.name_uz})" if row is not None else f" (#{unit})"
    return f"Sektor {sector}{place} — {who}"


# ------------------------------------------------------------ boshqaruv huquqi
def manageable_roles(actor: User) -> tuple[str, ...]:
    """Shu foydalanuvchi tayinlay oladigan sektor rollari."""
    if actor.role == Role.SUPERADMIN:
        return Role.SECTOR_ROLES
    if is_sector_head(actor):
        return (Role.SECTOR_LEAD, Role.SECTOR_CHIEF, Role.SECTOR_COORD)
    if actor.role in (Role.SECTOR_LEAD, Role.ADMIN, Role.REPUBLIC):
        return Role.SECTOR_UNIT_ROLES
    return ()


def can_manage(actor: User, target_role: str, target_sector: str | None, target_district: str | None) -> bool:
    """Sektor xodimini qo'shish/tahrirlash huquqi.

    • bosh administrator — hammasini
    • sektor bosh muvofiqlashtiruvchisi — o'z sektori va viloyatlaridagi
      muvofiqlashtiruvchi, bosh koordinator va koordinatorlarni
    • viloyat sektor muvofiqlashtiruvchisi — o'z viloyati va sektoridagi
      bosh koordinator va koordinatorlarni
    • hudud administratori / respublika koordinatori — o'z doirasidagi
      OTM va tuman xodimlarini
    """
    if actor.role == Role.SUPERADMIN:
        return True
    if target_role not in manageable_roles(actor):
        return False
    if is_sector_head(actor) and (target_sector or "").upper() == actor.sector and in_region_scope(actor, target_district):
        return True
    if actor.role in (Role.ADMIN, Role.REPUBLIC):
        if target_role not in Role.SECTOR_UNIT_ROLES:
            return False
        from app.api.scope import in_scope

        return in_scope(actor, target_district)
    if (target_sector or "").upper() != (actor.sector or ""):
        return False
    return in_region_scope(actor, target_district)


def can_manage_user(actor: User, target: User) -> bool:
    if target.user_id == actor.user_id:
        return False
    return target.role in Role.SECTOR_ROLES and can_manage(actor, target.role, target.sector, target.district)


def can_edit_position(actor: User, target: User) -> bool:
    """Lavozimni kim o'zgartiradi: bosh administrator, sektor bosh
    muvofiqlashtiruvchisi va viloyat muvofiqlashtiruvchisi (o'z doirasida).
    Foydalanuvchining o'zi va hudud administratori o'zgartira olmaydi."""
    if actor.role == Role.SUPERADMIN:
        return True
    if not is_sector_head(actor) and actor.role != Role.SECTOR_LEAD:
        return False
    if is_sector_head(actor) and (target.sector or "") != actor.sector:
        return False
    return can_manage_user(actor, target)
