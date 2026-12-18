"""Ma'lumotlarni Excel va PDF ko'rinishida yuklab olish.

Nazorat organi va bosh administrator uchun: jadvallarni `.xlsx` qilib,
umumiy hisobotni esa `.pdf` qilib chiqaradi. Kirill va lotin harflari
to'g'ri chiqishi uchun PDF'da Unicode shrift ishlatiladi (topilmasa
matn xavfsiz tarzda soddalashtiriladi).
"""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.core.config import settings

#: Sarlavha katakchasining ko'rinishi
HEAD_FILL = PatternFill("solid", fgColor="004387")
HEAD_FONT = Font(bold=True, color="FFFFFF", size=11)


def sheet_from_rows(wb: Workbook, title: str, headers: list[str], rows: list[list]) -> None:
    """Workbook'ga bitta varaq qo'shadi va ustun kengligini moslaydi."""
    ws = wb.create_sheet(title=title[:31])
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"

    for row in rows:
        ws.append(row)

    for index, header in enumerate(headers, start=1):
        longest = len(str(header))
        for row in rows:
            value = row[index - 1] if index - 1 < len(row) else ""
            longest = max(longest, len(str(value if value is not None else "")))
        ws.column_dimensions[get_column_letter(index)].width = min(48, max(10, longest + 3))


def workbook_bytes(sheets: list[tuple[str, list[str], list[list]]]) -> bytes:
    """Bir nechta varaqdan iborat Excel faylini qaytaradi."""
    wb = Workbook()
    wb.remove(wb.active)
    for title, headers, rows in sheets:
        sheet_from_rows(wb, title, headers, rows)
    if not wb.sheetnames:                                     # pragma: no cover
        wb.create_sheet("Bo'sh")

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# ----------------------------------------------------------------------- PDF
def _font_file() -> Path | None:
    """Unicode shrift — o'zbek harflari to'g'ri chiqishi uchun."""
    candidates = [
        settings.STATIC_DIR / "fonts" / "DejaVuSans.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/Library/Fonts/Arial Unicode.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def _safe(text: str) -> str:
    """Shrift topilmasa — latin-1 ga sig'maydigan belgilarni almashtiradi."""
    replacements = {
        "‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "·": "-",
        "ʻ": "'", "ʼ": "'", "№": "No", "…": "...",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text.encode("latin-1", "replace").decode("latin-1")


def pdf_report(
    title: str,
    subtitle: str,
    sections: list[tuple[str, list[str], list[list]]],
    footer: str = "",
) -> bytes:
    """Jadvallardan iborat A4 PDF hisobot."""
    from fpdf import FPDF

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    font_path = _font_file()
    if font_path:
        pdf.add_font("doc", "", str(font_path))
        pdf.add_font("doc", "B", str(font_path))
        family = "doc"
        clean = lambda value: str(value if value is not None else "")   # noqa: E731
    else:
        family = "Helvetica"
        clean = lambda value: _safe(str(value if value is not None else ""))  # noqa: E731

    # --- sarlavha ---
    logo = settings.STATIC_DIR / "images" / "logo.png"
    if logo.exists():
        try:
            pdf.image(str(logo), x=15, y=12, w=16)
        except Exception:                                      # pragma: no cover
            pass

    pdf.set_font(family, "B", 14)
    pdf.set_xy(34, 13)
    pdf.cell(0, 6, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(family, "", 9)
    pdf.set_x(34)
    pdf.cell(0, 5, clean(subtitle), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_draw_color(0, 67, 135)
    pdf.set_line_width(0.6)
    pdf.line(15, pdf.get_y(), 195, pdf.get_y())
    pdf.ln(5)

    usable = 180
    for section_title, headers, rows in sections:
        if pdf.get_y() > 250:
            pdf.add_page()

        pdf.set_font(family, "B", 11)
        pdf.set_text_color(0, 67, 135)
        pdf.cell(0, 7, clean(section_title), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)

        if not rows:
            pdf.set_font(family, "", 9)
            pdf.cell(0, 6, clean("Ma'lumot yo'q"), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(3)
            continue

        width = usable / max(1, len(headers))
        pdf.set_font(family, "B", 8)
        pdf.set_fill_color(234, 240, 248)
        for header in headers:
            pdf.cell(width, 7, clean(header)[:28], border=1, align="C", fill=True)
        pdf.ln()

        pdf.set_font(family, "", 8)
        for row in rows:
            if pdf.get_y() > 275:
                pdf.add_page()
                pdf.set_font(family, "B", 8)
                for header in headers:
                    pdf.cell(width, 7, clean(header)[:28], border=1, align="C", fill=True)
                pdf.ln()
                pdf.set_font(family, "", 8)
            for index in range(len(headers)):
                value = row[index] if index < len(row) else ""
                pdf.cell(width, 6, clean(value)[:30], border=1)
            pdf.ln()
        pdf.ln(4)

    if footer:
        pdf.ln(2)
        pdf.set_font(family, "", 7.5)
        pdf.set_text_color(90, 90, 90)
        pdf.multi_cell(0, 4, clean(footer))

    output = pdf.output()
    return bytes(output)


def stamp() -> str:
    """Fayl nomi uchun sana."""
    return datetime.utcnow().strftime("%Y%m%d-%H%M")
