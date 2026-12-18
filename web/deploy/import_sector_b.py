"""Sektor B (tumanlar) xodimlarini ro'yxatdan bazaga qo'shish.

Ma'lumot: `deploy/data/sector_b_import_2026_11.json` — tumanlarning yangi
tuzilmadagi («Bosh koordinator», «Qizil hudud» va profilaktika ...) ro'yxatlari.
Parollar faylda faqat xesh ko'rinishida; ochiq parollar foydalanuvchiga
berilgan Excel faylda.

Ishga tushirish (serverda):

    # 1) Avval tekshirish — bazaga hech narsa yozilmaydi
    docker compose exec backend python deploy/import_sector_b.py

    # 2) Hammasi joyida bo'lsa — yozish
    docker compose exec backend python deploy/import_sector_b.py --apply

Qoidalar:
  • login band bo'lsa va u boshqa odamniki bo'lsa — to'xtaydi (hech narsa yozilmaydi)
  • avval berilgan loginlar (Buxoro shahar/tumani) bazada bo'lsa — paroli
    o'zgartirilmaydi, faqat Sektor B ga (rol, tuman, lavozim) o'tkaziladi
  • "action": "merge" — odam bazada oddiy a'zo (yoki Sektor B xodimi) sifatida
    bor: yangi hisob ochilmaydi, mavjud hisobi ro'yxat bo'yicha Sektor B ga
    o'tkaziladi (login va parol o'zgarmaydi)
  • "action": "skip" — oldin koordinator bo'lgan: hech narsa qilinmaydi
  • yangi ochiladigan odamning telefoni bazada boshqa hisobda bo'lsa va bu
    oldindan tekshirilmagan bo'lsa ("phone_ok") — to'xtaydi
  • tuman bazada bo'lmasa — Sektor B ro'yxatiga qo'shiladi
  • tumanda boshqa bosh koordinator bo'lsa — yangi odam koordinator bo'ladi
    (lavozimi «Bosh koordinator»), bu haqda xabar chiqadi
  • qayta ishga tushirilsa — allaqachon qo'shilganlar o'tkazib yuboriladi
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

# Konteynerda: /app/deploy/… → /app/app; lokal: loyiha/deploy/… → loyiha/backend/app
_ROOT = Path(__file__).resolve().parents[1]
for _candidate in (_ROOT / "backend", _ROOT):
    if (_candidate / "app" / "__init__.py").exists():
        sys.path.insert(0, str(_candidate))
        break

from fastapi import HTTPException  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import Role, SectorKind, SectorUnit, User  # noqa: E402
from app.services import card_service, sector_service  # noqa: E402

DEFAULT_DATA = Path(__file__).resolve().parent / "data" / "sector_b_import_2026_11.json"
#: Avval berilgan hisoblar Sektor B ga o'tkazilishi mumkin bo'lgan rollar
CONVERTIBLE = (Role.USER, Role.MEMBER, Role.SECTOR_COORD, Role.SECTOR_CHIEF)
#: "merge": faqat oddiy a'zo yoki Sektor B xodimi yangilanadi
MERGEABLE = (Role.MEMBER, Role.SECTOR_COORD, Role.SECTOR_CHIEF)
APPROVER = "import-2026-11"


def norm(text: str | None) -> str:
    text = (text or "").lower()
    text = re.sub(r"[ʻʼ'`’‘]", "", text)
    text = text.replace("shahar", "shahri")
    return re.sub(r"[^a-z0-9]", "", text)


def digits(phone: str | None) -> str:
    return re.sub(r"\D", "", phone or "")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data", nargs="?", default=str(DEFAULT_DATA))
    parser.add_argument("--apply", action="store_true", help="bazaga yozish (busiz faqat tekshiriladi)")
    args = parser.parse_args()

    entries = json.loads(Path(args.data).read_text(encoding="utf-8"))
    db = SessionLocal()
    stats: Counter = Counter()
    problems: list[str] = []
    notes: list[str] = []

    # ---------------------------------------------------- tumanlar
    units: dict[tuple[str, str], SectorUnit] = {}
    for unit in db.query(SectorUnit).filter(SectorUnit.kind == SectorKind.DISTRICT).all():
        units[(unit.region_code, norm(unit.name_uz))] = unit
    missing_units = sorted({(e["region_code"], e["unit_name"]) for e in entries if (e["region_code"], norm(e["unit_name"])) not in units})
    for code, name in missing_units:
        notes.append(f"Tuman bazada yo'q — Sektor B ro'yxatiga qo'shiladi: {name} ({code})")

    # ---------------------------------------------------- tekshiruv
    plan: list[tuple[str, dict, User | None]] = []
    phones = {digits(u.phone): u for u in db.query(User).filter(User.phone.isnot(None)).all() if len(digits(u.phone)) >= 9}
    skipped: list[str] = []
    for entry in entries:
        action = entry.get("action", "create")
        user = db.query(User).filter(User.user_id == entry["user_id"]).first()
        if action == "skip":
            who = f"«{user.full_name}» ({user.role})" if user else "bazada topilmadi"
            skipped.append(f"{entry['full_name']} — oldin koordinator: {entry['user_id']} {who}")
            continue
        if action == "merge":
            if user is None:
                problems.append(f"{entry['full_name']}: birlashtiriladigan hisob {entry['user_id']} bazada yo'q")
            elif digits(user.phone)[-9:] != digits(entry.get("phone"))[-9:]:
                problems.append(f"{entry['full_name']}: {entry['user_id']} hisobining telefoni ro'yxatdagidan farq qiladi")
            elif user.role not in MERGEABLE or (user.role != Role.MEMBER and user.sector not in (None, "", "B")):
                problems.append(f"{entry['full_name']}: {entry['user_id']} roli «{user.role}» "
                                f"{user.sector or ''} — oddiy a'zo emas, yangilanmaydi")
            elif user.role in Role.SECTOR_UNIT_ROLES and user.sector == "B" and user.unit_id:
                plan.append(("skip", entry, user))
            else:
                plan.append(("merge", entry, user))
            continue
        if user is None:
            plan.append(("create", entry, None))
            same = phones.get(digits(entry.get("phone")))
            if same is not None and entry.get("phone_ok") != same.user_id:
                problems.append(
                    f"{entry['user_id']} {entry['full_name']}: shu telefon bazada bor — "
                    f"{same.user_id} {same.full_name} ({same.role}). Ro'yxatni yangilash kerak"
                )
            elif same is not None:
                notes.append(f"{entry['user_id']} {entry['full_name']}: telefon {same.user_id} «{same.full_name}» bilan bir xil "
                             f"(boshqa odam) — yangi hisob ochiladi")
            continue
        if entry.get("existing"):
            if user.role in CONVERTIBLE:
                if user.role in Role.SECTOR_UNIT_ROLES and user.sector == "B" and user.unit_id:
                    plan.append(("skip", entry, user))
                else:
                    plan.append(("convert", entry, user))
            else:
                problems.append(f"{entry['user_id']} ({user.full_name}) — roli «{user.role}», Sektor B ga o'tkazilmaydi")
            continue
        if norm(user.full_name) == norm(entry["full_name"]):
            plan.append(("skip", entry, user))      # oldingi ishga tushirishda qo'shilgan
        else:
            problems.append(f"Login band: {entry['user_id']} — bazada «{user.full_name}», ro'yxatda «{entry['full_name']}»")

    for action, _, _ in plan:
        stats[action] += 1
    print(f"Ro'yxatda: {len(entries)} kishi")
    print(f"  yangi hisob ochiladi:        {stats['create']}")
    print(f"  avvalgi hisob Sektor B ga:   {stats['convert']}")
    print(f"  a'zo hisobi yangilanadi:     {stats['merge']}")
    print(f"  allaqachon qo'shilgan:       {stats['skip']}")
    print(f"  tegilmaydi (oldin koord.):   {len(skipped)}")
    for line in skipped:
        print("  ⏭", line)
    for line in notes:
        print("  ℹ", line)
    if problems:
        print("\n❌ To'xtatildi — quyidagilarni hal qiling:")
        for line in problems:
            print("  -", line)
        return 1
    if not args.apply:
        print("\nTekshiruv tugadi. Yozish uchun:  --apply")
        return 0

    # ---------------------------------------------------- yozish
    for code, name in missing_units:
        unit = SectorUnit(kind=SectorKind.DISTRICT, region_code=code, name_uz=name, sort_order=0,
                          is_active=True, created_at=datetime.utcnow())
        db.add(unit)
        db.commit()
        units[(code, norm(name))] = unit

    done = Counter()
    for action, entry, user in plan:
        if action == "skip":
            continue
        unit = units[(entry["region_code"], norm(entry["unit_name"]))]
        role = entry["role"]
        position = entry["position"]
        chief = sector_service.unit_chief(db, unit.id)
        if role == Role.SECTOR_CHIEF and chief is not None and (user is None or chief.id != user.id):
            role = Role.SECTOR_COORD
            notes.append(f"{unit.name_uz}: bosh koordinator allaqachon bor ({chief.full_name}) — "
                         f"{entry['full_name']} koordinator sifatida qo'shildi")
        try:
            if action == "create":
                user = User(
                    user_id=entry["user_id"],
                    full_name=entry["full_name"],
                    password=entry["password_hash"],
                    phone=entry.get("phone"),
                    telegram=entry.get("telegram"),
                    is_active=True,
                    must_change_password=True,
                    joined_date=datetime.utcnow().strftime("%Y-%m-%d"),
                    approval_status="approved",
                    approved_by=APPROVER,
                    approved_at=datetime.utcnow(),
                )
                db.add(user)
            else:
                if user.is_frozen:
                    from app.services import rotation_service

                    rotation_service.unfreeze(db, user)
                user.phone = user.phone or entry.get("phone")
                user.telegram = user.telegram or entry.get("telegram")
                user.is_active = True
                if (user.approval_status or "approved") != "approved":
                    user.approval_status = "approved"
                    user.approved_by = APPROVER
                    user.approved_at = datetime.utcnow()
            user.role = role
            user.sector = "B"
            user.unit_id = unit.id
            user.district = unit.region_code
            user.region_code = unit.region_code
            user.position = position
            user.updated_at = datetime.utcnow()
            sector_service.normalize(db, user, exclude_id=user.id)
            db.commit()
            card_service.ensure_card(db, user)
            done[action] += 1
        except HTTPException as error:
            db.rollback()
            print(f"  ⚠ {entry['user_id']} {entry['full_name']}: {error.detail}")
            done["error"] += 1
        except Exception as error:  # noqa: BLE001
            db.rollback()
            print(f"  ⚠ {entry['user_id']} {entry['full_name']}: {error}")
            done["error"] += 1

    print("\n✅ Yozildi:")
    print(f"  yangi hisob:                 {done['create']}")
    print(f"  Sektor B ga o'tkazildi:      {done['convert']}")
    print(f"  a'zo hisobi yangilandi:      {done['merge']}")
    if done["error"]:
        print(f"  xato:                        {done['error']}")
    for line in notes:
        if "koordinator sifatida" in line:
            print("  ℹ", line)
    db.close()
    return 0 if not done["error"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
