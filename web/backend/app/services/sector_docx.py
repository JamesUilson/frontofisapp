"""Sektor hisobotidan rasmiy Word (.docx) hujjat yasash.

Koordinator faqat shablonni to'ldiradi (KPI bo'yicha son, rasm va izoh) —
hujjatning rasmiy ko'rinishi shu yerda avtomatik shakllanadi:

  • sarlavha: loyiha logotipi, sektor, oy
  • muallif rekvizitlari (F.I.Sh., lavozim, OTM/tuman, viloyat)
  • KPI jadvali: reja / bajarildi / ijro foizi
  • har bir ko'rsatkich bo'yicha izoh va rasmlar (ikki ustunda, tagida izoh)
  • xulosa, muammolar, takliflar
  • sektor bosh koordinatori uchun — jamoa hisobotlari jadvali
  • ko'rib chiqish tarixi (kim, qachon, baho)
"""
from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

from app.core.config import settings
from app.services.sector_report_service import kpi_percent, month_title

BRAND = RGBColor(0x00, 0x43, 0x87)
MUTED = RGBColor(0x5B, 0x67, 0x7A)
FONT = "Times New Roman"

ACTION_TITLES = {
    "submit": "Topshirildi",
    "resubmit": "Qayta topshirildi",
    "rate": "Baholandi",
    "approve": "Tasdiqlandi",
    "return": "Qayta ishlashga qaytarildi",
    "reject": "Rad etildi",
}

STATUS_TITLES = {
    "pending": "Ko'rib chiqilmoqda",
    "revision": "Qayta ishlashda",
    "approved": "Tasdiqlangan",
    "rejected": "Rad etilgan",
}


@lru_cache(maxsize=1)
def _logo_png() -> bytes | None:
    path = settings.STATIC_DIR / "images" / "logo.png"
    if not path.exists():
        return None
    image = Image.open(path).convert("RGBA")
    image.thumbnail((240, 240))
    buffer = BytesIO()
    image.save(buffer, "PNG", optimize=True)
    return buffer.getvalue()


def _photo_path(url: str | None) -> Path | None:
    """`/static/uploads/x.jpg` → diskdagi fayl (faqat yuklamalar papkasidan)."""
    if not url or not url.startswith("/static/uploads/"):
        return None
    path = settings.UPLOAD_DIR / Path(url).name
    return path if path.is_file() else None


def _photo_stream(path: Path) -> BytesIO | None:
    """Word ichiga joylash uchun rasmni kichraytiradi (hujjat yengil bo'lsin)."""
    try:
        image = Image.open(path)
        image = image.convert("RGB")
        image.thumbnail((1200, 1200))
        buffer = BytesIO()
        image.save(buffer, "JPEG", quality=80, optimize=True)
        buffer.seek(0)
        return buffer
    except Exception:  # noqa: BLE001 — buzilgan rasm hujjatni to'xtatmasin
        return None


# ---------------------------------------------------------------- formatlash
def _set_cell_bg(cell, hex_color: str) -> None:
    props = cell._tc.get_or_add_tcPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:val"), "clear")
    shade.set(qn("w:color"), "auto")
    shade.set(qn("w:fill"), hex_color)
    props.append(shade)


def _no_borders(table) -> None:
    props = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "nil")
        borders.append(element)
    props.append(borders)


def _run(paragraph, text: str, *, bold=False, italic=False, size=12, color: RGBColor | None = None):
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    run.font.name = FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    if color is not None:
        run.font.color.rgb = color
    return run


def _para(doc_or_cell, text: str = "", *, bold=False, italic=False, size=12, align=None,
          color: RGBColor | None = None, space_after=4, space_before=0):
    paragraph = doc_or_cell.add_paragraph()
    if text:
        _run(paragraph, text, bold=bold, italic=italic, size=size, color=color)
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.space_before = Pt(space_before)
    if align is not None:
        paragraph.alignment = align
    return paragraph


def _heading(doc, text: str) -> None:
    paragraph = _para(doc, text.upper(), bold=True, size=12, color=BRAND, space_before=12, space_after=6)
    border = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "004387")
    border.append(bottom)
    paragraph._p.get_or_add_pPr().append(border)


def _cell_text(cell, text: str, *, bold=False, size=11, align=None, color=None) -> None:
    cell.text = ""
    paragraph = cell.paragraphs[0]
    _run(paragraph, text, bold=bold, size=size, color=color)
    paragraph.paragraph_format.space_after = Pt(0)
    if align is not None:
        paragraph.alignment = align


def _grid(doc, headers: list[str], rows: list[list[str]], widths: list[float]):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, title in enumerate(headers):
        cell = table.rows[0].cells[index]
        _cell_text(cell, title, bold=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER, color=RGBColor(0xFF, 0xFF, 0xFF))
        _set_cell_bg(cell, "004387")
    for values in rows:
        cells = table.add_row().cells
        for index, value in enumerate(values):
            align = WD_ALIGN_PARAGRAPH.LEFT if index == 1 else WD_ALIGN_PARAGRAPH.CENTER
            _cell_text(cells[index], value, size=10, align=align)
    _widths(table, widths)
    return table


def _widths(table, widths: list[float]) -> None:
    """Ustun kengliklari — Word ham, LibreOffice ham (tblGrid) hurmat qilishi uchun."""
    table.autofit = False
    for index, width in enumerate(widths):
        table.columns[index].width = Cm(width)
        for cell in table.columns[index].cells:
            cell.width = Cm(width)


def _fmt_percent(value: float | None) -> str:
    return "—" if value is None else f"{value:g}%"


# ------------------------------------------------------------------- asosiy
def build(report: dict, *, team: list[dict] | None = None) -> bytes:
    """`report` — API'dagi `SectorReportOut` lug'ati (items, history bilan)."""
    doc = Document()
    section = doc.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2)
    section.top_margin, section.bottom_margin = Cm(1.6), Cm(1.6)

    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    # --- sarlavha: logotip + loyiha nomi
    head = doc.add_table(rows=1, cols=2)
    _no_borders(head)
    _widths(head, [2.8, 14.2])
    logo = _logo_png()
    if logo:
        head.rows[0].cells[0].paragraphs[0].add_run().add_picture(BytesIO(logo), width=Cm(2.2))
    head.rows[0].cells[0].width = Cm(2.8)
    right = head.rows[0].cells[1]
    right.width = Cm(14.2)
    right.text = ""
    _run(right.paragraphs[0], "YOSHLAR ISHLARI AGENTLIGI", bold=True, size=10, color=MUTED)
    _para(right, "«YOSHLAR FRONT OFISI» LOYIHASI", bold=True, size=13, color=BRAND, space_after=0)
    sector_line = "Sektor A — oliy ta'lim muassasalari" if report["sector"] == "A" else "Sektor B — tumanlar (shaharlar)"
    _para(right, sector_line, size=11, color=MUTED, space_after=0)

    _para(doc, "", space_after=6)
    _para(doc, f"{month_title(report['month_year']).upper()} OYI BO'YICHA", bold=True, size=14,
          align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
    _para(doc, "FAOLIYAT HISOBOTI", bold=True, size=16, align=WD_ALIGN_PARAGRAPH.CENTER, color=BRAND, space_after=10)

    # --- muallif rekvizitlari
    info = [
        ("F.I.Sh.", report.get("full_name") or report["user_id"]),
        ("Lavozimi", report.get("position") or "—"),
        ("OTM / tuman" if report["sector"] == "A" else "Tuman (shahar)", report.get("unit_name") or "—"),
        ("Viloyat", report.get("region_name") or "—"),
        ("Topshirilgan sana", _date(report.get("submitted_at"))),
        ("Holati", STATUS_TITLES.get(report["status"], report["status"])),
    ]
    if report.get("score") is not None:
        info.append(("Baho", f"{report['score']} / 20"))
    table = doc.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for label, value in info:
        cells = table.add_row().cells
        _cell_text(cells[0], label, bold=True, size=11)
        _set_cell_bg(cells[0], "EEF3FA")
        _cell_text(cells[1], str(value), size=11)
    _widths(table, [5, 12])

    # --- KPI jadvali
    items: list[dict] = report.get("items") or []
    kpis = [item for item in items if item.get("kpi_id")]
    extra = [item for item in items if not item.get("kpi_id")]
    _heading(doc, "1. Asosiy ko'rsatkichlar (KPI) ijrosi")
    rows = []
    for index, item in enumerate(kpis, start=1):
        target = int(item.get("target") or 0)
        fact = int(item.get("fact") or 0)
        percent = round(min(1.0, fact / target) * 100) if target else None
        unit = item.get("unit_label") or ""
        rows.append([str(index), item["title"], f"{target} {unit}".strip(), f"{fact} {unit}".strip(), _fmt_percent(percent)])
    if rows:
        _grid(doc, ["№", "Ko'rsatkich", "Reja", "Bajarildi", "Ijro"], rows, [1, 8.4, 2.5, 2.6, 2.5])
        total = kpi_percent(items)
        _para(doc, f"Umumiy ijro: {_fmt_percent(total)}", bold=True, size=11, align=WD_ALIGN_PARAGRAPH.RIGHT,
              color=BRAND, space_before=4)
    else:
        _para(doc, "Bu oy uchun KPI belgilanmagan.", italic=True, size=11, color=MUTED)

    # --- har ko'rsatkich bo'yicha dalillar
    _heading(doc, "2. Bajarilgan ishlar va dalillar")
    number = 0
    for item in kpis + extra:
        has_content = item.get("note") or item.get("photos") or int(item.get("fact") or 0)
        if not has_content:
            continue
        number += 1
        unit = item.get("unit_label") or ""
        title = item["title"]
        if item.get("kpi_id"):
            title += f" — {int(item.get('fact') or 0)} {unit}".rstrip()
        _para(doc, f"2.{number}. {title}", bold=True, size=12, space_before=6)
        if item.get("note"):
            paragraph = _para(doc, item["note"], size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
            paragraph.paragraph_format.first_line_indent = Cm(1)
        _photos(doc, item.get("photos") or [])
    if number == 0:
        _para(doc, "Ma'lumot kiritilmagan.", italic=True, size=11, color=MUTED)

    # --- xulosa
    blocks = [
        ("Umumiy xulosa", report.get("summary")),
        ("Muammolar", report.get("challenges")),
        ("Takliflar", report.get("suggestions")),
    ]
    if any(text for _, text in blocks):
        _heading(doc, "3. Xulosa, muammolar va takliflar")
        for title, text in blocks:
            if not text:
                continue
            _para(doc, title, bold=True, size=12, space_before=4)
            paragraph = _para(doc, text, size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
            paragraph.paragraph_format.first_line_indent = Cm(1)

    # --- jamoa hisobotlari (sektor bosh koordinatori)
    if team is not None:
        _heading(doc, "4. Jamoa hisobotlari")
        if team:
            rows = [
                [
                    str(index),
                    row.get("full_name") or row["user_id"],
                    row.get("position") or "—",
                    _fmt_percent(row.get("kpi_percent")),
                    STATUS_TITLES.get(row.get("status") or "", "Topshirilmagan"),
                    f"{row['score']}/20" if row.get("score") is not None else "—",
                ]
                for index, row in enumerate(team, start=1)
            ]
            _grid(doc, ["№", "Koordinator", "Lavozim", "Ijro", "Holati", "Baho"], rows, [1, 5.2, 4.2, 1.9, 2.9, 1.8])
            done = sum(1 for row in team if row.get("status"))
            _para(doc, f"Jamoa ijrosi: {done} / {len(team)}", bold=True, size=11, align=WD_ALIGN_PARAGRAPH.RIGHT,
                  color=BRAND, space_before=4)
        else:
            _para(doc, "Jamoada koordinatorlar yo'q.", italic=True, size=11, color=MUTED)

    # --- ko'rib chiqish tarixi
    history = report.get("history") or []
    if history:
        _heading(doc, "Ko'rib chiqish tarixi")
        rows = [
            [
                str(index),
                ACTION_TITLES.get(entry.get("action"), entry.get("action") or ""),
                f"{entry.get('name') or entry.get('by')}\n{_role_title(entry.get('role'), report['sector'])}".strip(),
                _date(entry.get("at")),
                (f"{entry['score']}/20. " if entry.get("score") is not None else "") + (entry.get("comment") or ""),
            ]
            for index, entry in enumerate(history, start=1)
        ]
        _grid(doc, ["№", "Harakat", "Kim", "Sana", "Izoh"], rows, [1, 3.2, 5, 2.6, 5.2])

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(
        footer,
        f"Hujjat frontofis.uz tizimida avtomatik shakllantirildi · SR-{report['id']:06d} · "
        f"{datetime.now():%d.%m.%Y %H:%M}",
        size=8,
        color=MUTED,
    )

    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def _role_title(role: str | None, sector: str) -> str:
    from app.models import Role
    from app.services.sector_service import role_title

    if role in Role.SECTOR_ROLES:
        return role_title(role, sector)
    return {
        Role.SUPERADMIN: "Bosh administrator",
        Role.ADMIN: "Hudud administratori",
        Role.REPUBLIC: "Respublika koordinatori",
    }.get(role or "", "")


def _photos(doc, photos: list[dict]) -> None:
    valid = []
    for photo in photos:
        path = _photo_path(photo.get("url"))
        stream = _photo_stream(path) if path else None
        if stream is not None:
            valid.append((stream, (photo.get("caption") or "").strip()))
    if not valid:
        return
    table = doc.add_table(rows=0, cols=2)
    _no_borders(table)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for start in range(0, len(valid), 2):
        cells = table.add_row().cells
        for offset, (stream, caption) in enumerate(valid[start:start + 2]):
            cell = cells[offset]
            cell.width = Cm(8.5)
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.add_run().add_picture(stream, width=Cm(8))
            if caption:
                _para(cell, caption, italic=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER, color=MUTED, space_after=6)
    _widths(table, [8.5, 8.5])


def _date(value) -> str:
    if not value:
        return "—"
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", ""))
        except ValueError:
            return value
    # Bazada UTC saqlanadi — hujjatda Toshkent vaqti (UTC+5)
    return (value + timedelta(hours=5)).strftime("%d.%m.%Y")
