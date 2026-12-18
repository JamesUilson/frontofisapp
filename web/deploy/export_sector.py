"""Sektor xodimlari ro'yxatini bazadan Excel jadvalga chiqarish (faqat o'qiydi).

Har bir viloyat — alohida varaq: OTM/tuman bo'yicha guruhlangan
F.I.SH, lavozim, login (ID) va telefon. Bosh koordinatorlar sariq.
Parollar bazada faqat xesh ko'rinishida — jadvalga chiqmaydi.

Serverda (konteynerni qayta yig'ish shart emas):

    docker compose exec -T backend python - A < deploy/export_sector.py
    docker compose cp backend:/tmp/Sektor_A_royxat.xlsx ~/Sektor_A_royxat.xlsx

Birinchi argument — sektor (A yoki B), ikkinchisi (ixtiyoriy) — fayl yo'li.
"""
from __future__ import annotations

import sys
from collections import Counter, OrderedDict, defaultdict
from datetime import datetime

sys.path.insert(0, "/app")

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import Role, SectorKind, SectorUnit, User  # noqa: E402
from app.utils.regions import REGIONS, region_name  # noqa: E402

args = [a for a in sys.argv[1:] if a != "-"]
SECTOR = (args[0] if args else "A").upper()
if SECTOR not in ("A", "B"):
    raise SystemExit("Sektor A yoki B bo'lishi kerak")
OUT = args[1] if len(args) > 1 else f"/tmp/Sektor_{SECTOR}_royxat.xlsx"
UNIT_WORD = "OTM" if SECTOR == "A" else "Tuman"

FONT = "Times New Roman"
thin = Side(style="thin", color="000000")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
NONE = Border()
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
HEAD_FILL = PatternFill("solid", fgColor="DDE7F5")
UNIT_FILL = PatternFill("solid", fgColor="F2F2F2")
CHIEF_FILL = PatternFill("solid", fgColor="FFF4CC")
LEAD_FILL = PatternFill("solid", fgColor="E3F4E5")
EMPTY_FILL = PatternFill("solid", fgColor="FDE2E1")
ROLE_LABEL = {
    Role.REPUBLIC: "Bosh muvofiqlashtiruvchi (respublika)",
    Role.SECTOR_HEAD: "Bosh muvofiqlashtiruvchi (respublika)",
    Role.SECTOR_LEAD: "Viloyat muvofiqlashtiruvchisi",
    Role.SECTOR_CHIEF: "Bosh koordinator",
    Role.SECTOR_COORD: "Koordinator",
}


def put(ws, row, col, value, *, bold=False, size=11, align=LEFT, fill=None, border=BORDER, italic=False, mono=False):
    cell = ws.cell(row, col, value)
    cell.font = Font(name="Consolas" if mono else FONT, size=size, bold=bold, italic=italic)
    cell.alignment = align
    cell.border = border
    cell.number_format = "@"
    if fill:
        cell.fill = fill
    return cell


def clean(text):
    return " ".join(str(text or "").split())


def main() -> int:
    db = SessionLocal()
    units = (
        db.query(SectorUnit)
        .filter(SectorUnit.kind == SectorKind.BY_SECTOR[SECTOR], SectorUnit.is_active.is_(True))
        .all()
    )
    unit_by_id = {u.id: u for u in units}
    people = (
        db.query(User)
        .filter(User.sector == SECTOR, User.is_active.is_(True), User.is_frozen.isnot(True))
        .all()
    )
    members = Counter()
    heads, leads, crew = [], defaultdict(list), defaultdict(list)
    loose = defaultdict(list)
    for user in people:
        if user.role == Role.MEMBER:
            unit = unit_by_id.get(user.unit_id)
            members[unit.id if unit else ("r", user.region_code or user.district)] += 1
        elif user.role in (Role.REPUBLIC, Role.SECTOR_HEAD):
            heads.append(user)
        elif user.role == Role.SECTOR_LEAD:
            leads[user.region_code or user.district].append(user)
        elif user.role in Role.SECTOR_UNIT_ROLES:
            if user.unit_id in unit_by_id:
                crew[user.unit_id].append(user)
            else:
                loose[user.region_code or user.district].append(user)

    def sort_people(rows):
        return sorted(rows, key=lambda u: (u.role != Role.SECTOR_CHIEF, clean(u.full_name).lower()))

    wb = Workbook()
    wb.remove(wb.active)
    widths = {"A": 3, "B": 5, "C": 40, "D": 36, "E": 14, "F": 18}

    def new_sheet(title, heading):
        ws = wb.create_sheet(title[:31])
        for col, width in widths.items():
            ws.column_dimensions[col].width = width
        ws.merge_cells("B1:F1")
        put(ws, 1, 2, heading, bold=True, size=13, border=NONE)
        ws.row_dimensions[1].height = 24
        for col, head in enumerate(["№", "F.I.SH", "Lavozim", "ID (login)", "Telefon"], start=2):
            put(ws, 3, col, head, bold=True, align=CENTER, fill=HEAD_FILL)
        ws.freeze_panes = "B4"
        ws.print_title_rows = "3:3"
        ws.page_setup.orientation = "portrait"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        return ws

    def group(ws, row, title, rows, fill_for):
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
        put(ws, row, 2, title, bold=True, align=CENTER, fill=UNIT_FILL)
        for col in range(3, 7):
            ws.cell(row, col).border = BORDER
        row += 1
        for i, user in enumerate(rows, start=1):
            fill = fill_for(user)
            put(ws, row, 2, i, align=CENTER, fill=fill)
            put(ws, row, 3, clean(user.full_name), fill=fill)
            put(ws, row, 4, clean(user.position) or ROLE_LABEL.get(user.role, user.role), fill=fill,
                italic=not clean(user.position))
            put(ws, row, 5, user.user_id, align=CENTER, fill=fill)
            put(ws, row, 6, clean(user.phone), fill=fill)
            row += 1
        return row

    unit_fill = lambda u: CHIEF_FILL if u.role == Role.SECTOR_CHIEF else None  # noqa: E731
    summary = []

    if heads:
        ws = new_sheet("Respublika", f"Sektor {SECTOR} — respublika bosh muvofiqlashtiruvchilari")
        group(ws, 4, f"Respublika ({len(heads)} kishi)", sort_people(heads), lambda u: None)

    for region in REGIONS:
        code = region["code"]
        region_units = sorted(
            (u for u in units if u.region_code == code),
            key=lambda u: (u.sort_order or 0, clean(u.name_uz).lower()),
        )
        has_any = leads.get(code) or loose.get(code) or any(crew.get(u.id) for u in region_units)
        if not has_any:
            for unit in region_units:
                summary.append((region["uz"], unit, None, 0, members.get(unit.id, 0)))
            continue
        ws = new_sheet(region["uz"].replace(" viloyati", "").replace(" Respublikasi", ""),
                       f"{region['uz']} — «Yoshlar front ofisi» (Sektor {SECTOR}) koordinatorlari")
        row = 4
        if leads.get(code):
            row = group(ws, row, f"Viloyat muvofiqlashtiruvchisi ({len(leads[code])} kishi)",
                        sort_people(leads[code]), lambda u: LEAD_FILL)
        for unit in region_units:
            rows = sort_people(crew.get(unit.id, []))
            chief = next((u for u in rows if u.role == Role.SECTOR_CHIEF), None)
            summary.append((region["uz"], unit, chief, len(rows), members.get(unit.id, 0)))
            if rows:
                row = group(ws, row, f"{clean(unit.name_uz)} ({len(rows)} kishi)", rows, unit_fill)
        if loose.get(code):
            row = group(ws, row, f"{UNIT_WORD} biriktirilmagan ({len(loose[code])} kishi)",
                        sort_people(loose[code]), unit_fill)
        row += 1
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
        put(ws, row, 2, "Sariq — bosh koordinator; yashil — viloyat muvofiqlashtiruvchisi. "
            "Lavozim kursivda — lavozim kiritilmagan, o'rniga rol yozilgan.",
            italic=True, size=10, border=NONE)
        ws.row_dimensions[row].height = 30

    for code, rows in loose.items():
        if code not in {r["code"] for r in REGIONS}:
            ws = new_sheet("Hududsiz", f"Sektor {SECTOR} — hududi ko'rsatilmaganlar")
            group(ws, 4, f"Hududsiz ({len(rows)} kishi)", sort_people(rows), unit_fill)

    # ---------------------------------------------------------- Hisobot
    ws = wb.create_sheet("Hisobot")
    heads_row = ["Viloyat", UNIT_WORD, "Bosh koordinator", "Koordinatorlar (jami)", "A'zolar"]
    for col, (head, width) in enumerate(zip(heads_row, [24, 52, 36, 14, 10]), start=1):
        put(ws, 1, col, head, bold=True, align=CENTER, fill=HEAD_FILL)
        ws.column_dimensions[get_column_letter(col)].width = width
    for i, (region, unit, chief, count, member_count) in enumerate(summary, start=2):
        fill = EMPTY_FILL if count == 0 else None
        put(ws, i, 1, region, fill=fill)
        put(ws, i, 2, clean(unit.name_uz), fill=fill)
        put(ws, i, 3, clean(chief.full_name) if chief else "—", fill=fill)
        put(ws, i, 4, count, align=CENTER, fill=fill)
        put(ws, i, 5, member_count or "", align=CENTER, fill=fill)
    last = len(summary) + 1
    put(ws, last + 2, 1, "Jami:", bold=True, border=NONE)
    total = sum(s[3] for s in summary) + sum(len(v) for v in loose.values())
    put(ws, last + 2, 2, f"{len(units)} ta {UNIT_WORD}; {sum(1 for s in summary if s[3])} tasida koordinator bor; "
        f"{total} koordinator, {sum(len(v) for v in leads.values())} viloyat muvofiqlashtiruvchisi, "
        f"{len(heads)} respublika; {sum(members.values())} a'zo", border=NONE)
    put(ws, last + 3, 2, "Qizil — koordinatori yo'q. Bazadan olingan: "
        + datetime.now().strftime("%d.%m.%Y %H:%M"), italic=True, size=10, border=NONE)
    ws.freeze_panes = "A2"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.auto_filter.ref = f"A1:E{last}"
    wb.move_sheet("Hisobot", offset=-(len(wb.sheetnames) - 1))

    wb.save(OUT)
    print(f"Sektor {SECTOR}: {total} koordinator, {sum(len(v) for v in leads.values())} viloyat muvofiq., "
          f"{len(heads)} respublika, {sum(members.values())} a'zo; {len(units)} {UNIT_WORD}")
    print("Fayl:", OUT)
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
