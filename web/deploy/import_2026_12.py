"""2026-yil dekabr: «Ish papka» ro'yxatlari — Sektor A (OTM) va Sektor B (tuman).

Ma'lumot: `deploy/data/sector_ab_import_2026_12.json` (1198 kishi). Parollar
faylda faqat xesh ko'rinishida; ochiq parollar foydalanuvchiga berilgan Excel faylda.
Avvalgi importlarda (2026-11, 2026-11b) qo'shilganlar va ro'yxat ichidagi
takrorlar bu faylga kiritilmagan.

Serverda:

    # 1) Tekshirish — bazaga hech narsa yozilmaydi
    docker compose exec -T backend python - < deploy/import_2026_12.py

    # 2) Yozish + yakuniy Excel hisobot (~/frontofis/data/chat_files/import_2026_12_natija.xlsx)
    docker compose exec -T backend python - --apply < deploy/import_2026_12.py

Qoidalar:
  • har bir odam ro'yxatdagi OTM/tumanga va lavozimiga qat'iy biriktiriladi;
    «Bosh koordinator» — sektor bosh koordinatori, qolganlar — koordinator
  • odam bazada bor bo'lsa (telefon + ism, yoki to'liq F.I.SH bo'yicha) va u
    a'zo yoki sektor xodimi bo'lsa — mavjud hisobi ro'yxat bo'yicha ko'chiriladi,
    login va PAROLIGA TEGILMAYDI
  • asosiy tarkib koordinatori (user) bo'lsa — tegilmaydi va ro'yxatda ko'rsatiladi
    (`--include-coordinators` bilan ular ham ko'chiriladi); admin, respublika va
    boshqa rahbar rollariga hech qachon tegilmaydi
  • OTM bazada topilmasa — yaratiladi; nomi o'xshash OTM bo'lsa to'xtaydi
    (takror OTM ochilmasligi uchun)
  • login band va boshqa odamniki bo'lsa — to'xtaydi
  • qayta ishga tushirilsa — bajarilganlar o'tkazib yuboriladi
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

for _candidate in ("/app", str(Path.cwd()), str(Path.cwd() / "backend")):
    if (Path(_candidate) / "app" / "__init__.py").exists():
        sys.path.insert(0, _candidate)
        break

from fastapi import HTTPException  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import Role, SectorKind, SectorUnit, User  # noqa: E402
from app.services import card_service, sector_service  # noqa: E402

DATA_NAME = "sector_ab_import_2026_12.json"
DATA_CANDIDATES = (
    Path("/app/deploy/data") / DATA_NAME,
    Path.cwd() / "deploy" / "data" / DATA_NAME,
    Path.cwd().parent / "deploy" / "data" / DATA_NAME,
)
APPROVER = "import-2026-12"
REPORT_CANDIDATES = (Path("/app/chat_files"), Path.cwd() / "data" / "chat_files", Path("/tmp"))
MOVABLE = (Role.MEMBER, Role.SECTOR_COORD, Role.SECTOR_CHIEF)
LABEL = {"create": "yangi hisob", "update": "mavjud hisob ko'chiriladi", "done": "allaqachon joyida",
         "skip": "tegilmaydi"}


def norm(text: str | None) -> str:
    text = (text or "").lower()
    text = re.sub(r"[ʻʼ'`’‘]", "", text)
    text = text.replace("shahar", "shahri")
    return re.sub(r"[^a-z0-9]", "", text)


def canon(name: str | None) -> list[str]:
    """Ismni solishtirish uchun: x/h, ye/e, apostroflar farqi hisobga olinmaydi."""
    words = []
    for word in re.split(r"\s+", (name or "").lower().strip()):
        word = re.sub(r"[ʻʼ'`’‘]", "", word)
        word = word.replace("x", "h").replace("ye", "e").replace("iy", "i").replace("yo", "e")
        word = re.sub(r"(.)\1+", r"\1", re.sub(r"[^a-z]", "", word))
        if word and word not in ("ogli", "ugli", "qizi", "kizi"):
            words.append(word)
    return words


def same_person(a: str | None, b: str | None) -> bool:
    x, y = canon(a), canon(b)
    if len(x) < 2 or len(y) < 2:
        return False
    if x[:2] == y[:2]:
        return True
    return difflib.SequenceMatcher(None, " ".join(x[:3]), " ".join(y[:3])).ratio() >= 0.85


def last9(phone: str | None) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-9:] if len(digits) >= 9 else ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("data", nargs="?")
    parser.add_argument("--apply", action="store_true", help="bazaga yozish (busiz faqat tekshiriladi)")
    parser.add_argument("--include-coordinators", action="store_true",
                        help="asosiy tarkib koordinatorlarini (user) ham ko'chirish")
    args = parser.parse_args([a for a in sys.argv[1:] if a != "-"])

    path = Path(args.data) if args.data else next((p for p in DATA_CANDIDATES if p.exists()), None)
    if path is None or not path.exists():
        print(f"❌ Ma'lumot fayli topilmadi: deploy/data/{DATA_NAME}")
        return 1
    entries = json.loads(path.read_text(encoding="utf-8"))
    db = SessionLocal()
    problems: list[str] = []
    notes: list[str] = []

    # ------------------------------------------------------------ odamlar
    users = db.query(User).all()
    by_login = {u.user_id: u for u in users}
    by_phone: dict[str, list[User]] = defaultdict(list)
    by_name: dict[str, list[User]] = defaultdict(list)
    for u in users:
        if last9(u.phone):
            by_phone[last9(u.phone)].append(u)
        words = canon(u.full_name)
        if len(words) >= 3:
            by_name[" ".join(words[:3])].append(u)

    matched: list[tuple[str, dict, User | None, str]] = []
    for entry in entries:
        user = by_login.get(entry["user_id"])
        if user is not None:
            if same_person(user.full_name, entry["full_name"]):
                matched.append(("match", entry, user, "oldingi ishga tushirishda yozilgan"))
            else:
                problems.append(f"Login band: {entry['user_id']} — bazada «{user.full_name}», "
                                f"ro'yxatda «{entry['full_name']}»")
            continue
        phone_hits = by_phone.get(last9(entry.get("phone")), [])
        found = next((u for u in phone_hits if same_person(u.full_name, entry["full_name"])), None)
        how = "telefon va ism"
        if found is None:
            words = canon(entry["full_name"])
            namesakes = by_name.get(" ".join(words[:3]), []) if len(words) >= 3 else []
            if len(namesakes) == 1:
                found, how = namesakes[0], "to'liq F.I.SH"
        if found is None:
            if phone_hits:
                other = phone_hits[0]
                notes.append(f"{entry['full_name']}: telefoni bazada {other.user_id} «{other.full_name}» "
                             f"({other.role}) hisobida — boshqa odam, yangi hisob ochiladi")
            matched.append(("create", entry, None, ""))
            continue
        where = f"{found.user_id} «{found.full_name}» ({found.role}{', ' + found.sector if found.sector else ''})"
        if found.role in MOVABLE or (found.role == Role.USER and args.include_coordinators):
            matched.append(("match", entry, found, f"{how} bo'yicha: {where}"))
        else:
            reason = "asosiy tarkib koordinatori" if found.role == Role.USER else "rahbar/admin roli"
            matched.append(("skip", entry, found, f"{reason}: {where}"))

    # ------------------------------------------------------------ birliklar
    all_units = db.query(SectorUnit).all()
    unit_by_id = {u.id: u for u in all_units}
    resolved: dict[tuple, SectorUnit | None] = {}
    to_create: dict[tuple, dict] = {}
    renames: dict[int, str] = {}
    for entry in entries:
        key = (entry["sector"], entry["unit_name"])
        if key in resolved or key in to_create:
            continue
        kind = SectorKind.BY_SECTOR[entry["sector"]]
        wanted = {norm(entry["unit_name"]), *(norm(a) for a in entry.get("unit_aliases") or [])}
        wanted.discard("")
        same_kind = [u for u in all_units if u.kind == kind]
        hits = [u for u in same_kind if norm(u.name_uz) in wanted or (u.short_name and norm(u.short_name) in wanted)]
        # Ro'yxatdagi odamlar bazada qaysi OTM/tumanda turibdi
        current = Counter(
            found.unit_id for action, e, found, _ in matched
            if found is not None and action == "match" and (e["sector"], e["unit_name"]) == key
            and found.unit_id in unit_by_id and unit_by_id[found.unit_id].kind == kind
        )
        majority = unit_by_id[current.most_common(1)[0][0]] if current else None
        if majority is not None and (not hits or majority in hits):
            unit = majority
            if not hits:
                notes.append(f"«{entry['unit_name']}»: ro'yxatdagi {current[majority.id]} kishi bazada "
                             f"#{unit.id} «{unit.name_uz}» ({unit.region_code}) da turibdi — shu OTM/tuman olinadi")
                if difflib.SequenceMatcher(None, norm(unit.name_uz), norm(entry["unit_name"])).ratio() >= 0.8:
                    renames[unit.id] = entry["unit_name"]
                    notes.append(f"#{unit.id} nomi tuzatiladi: «{unit.name_uz}» → «{entry['unit_name']}»")
            elif len(hits) > 1:
                notes.append(f"«{entry['unit_name']}»: bazada {len(hits)} ta mos yozuv — odamlar turgan "
                             f"#{unit.id} ({unit.region_code}) olinadi")
            resolved[key] = unit
            continue
        if hits:
            hits.sort(key=lambda u: (u.region_code != entry["region_code"], not u.is_active, u.id))
            unit = hits[0]
            if len(hits) > 1:
                notes.append(f"«{entry['unit_name']}»: bazada {len(hits)} ta mos yozuv — "
                             f"#{unit.id} «{unit.name_uz}» ({unit.region_code}) tanlandi")
            if unit.region_code != entry["region_code"]:
                notes.append(f"«{entry['unit_name']}»: bazada {unit.region_code}-hududda turibdi — shu hudud olinadi")
            if not unit.is_active:
                notes.append(f"«{unit.name_uz}» nofaol edi — faollashtiriladi")
            resolved[key] = unit
            continue
        target = norm(entry["unit_name"])
        similar = [
            u for u in same_kind
            if difflib.SequenceMatcher(None, norm(u.name_uz), target).ratio() >= 0.9
            or (len(norm(u.name_uz)) >= 8 and (norm(u.name_uz) in target or target in norm(u.name_uz)))
        ]
        if similar and not entry.get("new_unit"):
            same_region = [u for u in similar if u.region_code == entry["region_code"]]
            if len(same_region) == 1 and difflib.SequenceMatcher(None, norm(same_region[0].name_uz), target).ratio() >= 0.9:
                unit = same_region[0]
                notes.append(f"«{entry['unit_name']}» → bazadagi #{unit.id} «{unit.name_uz}» olindi (nomi juda o'xshash)")
                resolved[key] = unit
                continue
            listed = "; ".join(f"#{u.id} «{u.name_uz}» ({u.region_code})" for u in similar[:4])
            problems.append(f"«{entry['unit_name']}» aniq topilmadi, lekin o'xshashi bor: {listed}")
            resolved[key] = None
            continue
        to_create[key] = entry
        region_units = [u.name_uz for u in same_kind if u.region_code == entry["region_code"]]
        notes.append(
            f"{'OTM' if kind == SectorKind.OTM else 'Tuman'} bazada yo'q — yaratiladi: «{entry['unit_name']}» "
            f"({entry['region_code']}). Shu hududdagi mavjudlari: {', '.join(region_units) or '—'}"
        )

    plan: list[tuple[str, dict, User | None, str]] = []
    for action, entry, found, why in matched:
        key = (entry["sector"], entry["unit_name"])
        if key in resolved and resolved[key] is None:
            continue
        if action == "match":
            unit = resolved.get(key)
            in_place = (
                unit is not None and found.unit_id == unit.id and found.sector == entry["sector"]
                and (found.position or "") == entry["position"] and found.role in Role.SECTOR_UNIT_ROLES
            )
            action = "done" if in_place else "update"
        plan.append((action, entry, found, why))

    stats = Counter(action for action, *_ in plan)
    print(f"Ro'yxatda: {len(entries)} kishi "
          f"(Sektor A: {sum(1 for e in entries if e['sector'] == 'A')}, "
          f"Sektor B: {sum(1 for e in entries if e['sector'] == 'B')})")
    for action in ("create", "update", "done", "skip"):
        print(f"  {LABEL[action]:<30} {stats[action]}")
    print(f"  yangi OTM/tuman                 {len(to_create)}")
    for action, entry, user, why in plan:
        if user is not None:
            mark = {"update": "↻", "skip": "⏭", "done": "✓"}[action]
            print(f"  {mark} {entry['full_name']} ({entry['unit_name']}) — {why}")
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

    # ------------------------------------------------------------ yozish
    for (sector, name), entry in to_create.items():
        aliases = [a for a in entry.get("unit_aliases") or [] if a.isupper() and len(a) <= 10]
        unit = SectorUnit(kind=SectorKind.BY_SECTOR[sector], region_code=entry["region_code"], name_uz=name,
                          short_name=aliases[0] if aliases else None, sort_order=0, is_active=True,
                          created_at=datetime.utcnow())
        db.add(unit)
        db.commit()
        resolved[(sector, name)] = unit
    for unit in {u for u in resolved.values() if u is not None and not u.is_active}:
        unit.is_active = True
    for unit_id, name in renames.items():
        unit_by_id[unit_id].name_uz = name
    db.commit()

    done: Counter = Counter()
    changed: list[str] = []
    results: dict[str, tuple[str, str]] = {}
    for action, entry, user, _ in plan:
        if action == "done":
            results[entry["user_id"]] = ("Allaqachon joyida (oldin qo'shilgan)", user.user_id)
            continue
        if action == "skip":
            results[entry["user_id"]] = (f"Qo'shilmadi: {_}", user.user_id if user else "")
            continue
        unit = resolved[(entry["sector"], entry["unit_name"])]
        role = entry["role"]
        chief = sector_service.unit_chief(db, unit.id)
        if role == Role.SECTOR_CHIEF and chief is not None and (user is None or chief.id != user.id):
            role = Role.SECTOR_COORD
            changed.append(f"{unit.name_uz}: bosh koordinator allaqachon bor ({chief.user_id} {chief.full_name}) — "
                           f"{entry['full_name']} koordinator sifatida yozildi")
        try:
            if action == "create":
                user = User(
                    user_id=entry["user_id"], full_name=entry["full_name"], password=entry["password_hash"],
                    phone=entry.get("phone"), telegram=entry.get("telegram"), is_active=True,
                    must_change_password=True, joined_date=datetime.utcnow().strftime("%Y-%m-%d"),
                    approval_status="approved", approved_by=APPROVER, approved_at=datetime.utcnow(),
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
            user.sector = entry["sector"]
            user.unit_id = unit.id
            user.district = unit.region_code
            user.region_code = unit.region_code
            user.position = entry["position"]
            user.updated_at = datetime.utcnow()
            sector_service.normalize(db, user, exclude_id=user.id)
            db.commit()
            card_service.ensure_card(db, user)
            done[action] += 1
            results[entry["user_id"]] = (
                "Yangi hisob ochildi" if action == "create" else "Mavjud hisobi ko'chirildi (eski login va paroli)",
                user.user_id,
            )
        except HTTPException as error:
            db.rollback()
            print(f"  ⚠ {entry['user_id']} {entry['full_name']}: {error.detail}")
            done["error"] += 1
            results[entry["user_id"]] = (f"Qo'shilmadi: {error.detail}", "")
        except Exception as error:  # noqa: BLE001
            db.rollback()
            print(f"  ⚠ {entry['user_id']} {entry['full_name']}: {error}")
            done["error"] += 1
            results[entry["user_id"]] = (f"Qo'shilmadi: {error}", "")

    write_report(plan, results, resolved)
    print("\n✅ Yozildi:")
    print(f"  yangi hisob:                 {done['create']}")
    print(f"  mavjud hisob ko'chirildi:    {done['update']}  (paroliga tegilmadi)")
    print(f"  yangi OTM/tuman:             {len(to_create)}")
    if done["error"]:
        print(f"  xato:                        {done['error']}")
    for line in changed:
        print("  ℹ", line)
    db.close()
    return 0 if not done["error"] else 2


def write_report(plan, results, resolved) -> None:
    """Yakuniy holat — Excel (konteynerda /app/chat_files, serverda ~/frontofis/data/chat_files)."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill

        from app.utils.regions import region_name
    except Exception as error:  # noqa: BLE001
        print("  ⚠ Excel yozilmadi:", error)
        return
    wb = Workbook()
    ws = wb.active
    ws.title = "Natija"
    head = ["№", "Viloyat", "Sektor", "OTM / tuman", "F.I.SH", "Lavozim", "Holat", "Login"]
    ws.append(head)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    colors = {"Yangi": "E2EFDA", "Mavjud": "DDEBF7", "Allaqachon": "F2F2F2", "Qo'shilmadi": "FCE4D6"}
    for i, (action, entry, user, why) in enumerate(plan, start=1):
        status, login = results.get(entry["user_id"], ("Qo'shilmadi: OTM/tuman aniqlanmadi", ""))
        ws.append([i, region_name(entry["region_code"]), entry["sector"], entry["unit_name"], entry["full_name"],
                   entry["position"], status, login])
        fill = next((c for k, c in colors.items() if status.startswith(k)), None)
        if fill:
            for cell in ws[ws.max_row]:
                cell.fill = PatternFill("solid", fgColor=fill)
    for col, width in zip("ABCDEFGH", (6, 18, 8, 40, 38, 34, 46, 14)):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    folder = next((p for p in REPORT_CANDIDATES if p.exists()), Path("/tmp"))
    path = folder / "import_2026_12_natija.xlsx"
    wb.save(path)
    print(f"  📄 Yakuniy hisobot: {path}")


if __name__ == "__main__":
    raise SystemExit(main())
