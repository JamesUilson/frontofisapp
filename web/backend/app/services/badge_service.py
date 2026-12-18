"""Volontyor bedjigi — PDF yaratish (uch xil shablon).

Shablonlar (`LAYOUTS`):
  • `fold`   — A4 buklama: yuqorida orqa va old tomon, pastda buklash
               yo'riqnomasi. Bedjik idishi (cho'ntak) uchun.
  • `sheet`  — yo'riqnomasiz: old va orqa yonma-yon, bitta A4 varaqda 2 ta
               bedjik. Qirqib olinadi va o'rtasidan orqaga buklanadi.
  • `duplex` — ikki tomonlama chop etish: toq varaqda 4 tagacha old tomon,
               juft varaqda ularning orqa tomoni (uzun tomon bo'yicha
               aylantirishga moslab ko'zgu tartibida). Bitta qog'ozning bir
               yuzida old, ikkinchi yuzida orqa tomon chiqadi.

Shablon: `static/badges/`
  • `template.pdf`  — asl A4 varaq: pastki yarmidagi buklash yo'riqnomasi
                       (3–4-qismlar) vektor holida, o'zgarishsiz saqlanadi.
                       Yuqoridagi ikki rasm (orqa va old tomon) bo'sh joy
                       egallovchi kichik rasmlar bilan almashtirilgan.
  • `front_bg.jpg`  — old tomon foni (ism, ID, QR va sana o'chirilgan)
  • `back_bg.jpg`   — orqa tomon foni (sana o'chirilgan)

Har bir volontyor uchun old/orqa rasmlar chiziladi va shablondagi rasm
obyektlari ular bilan almashtiriladi — yo'riqnoma, joylashuv va qatlamlar
tartibi asl fayldagidek qoladi (yo'riqnomadagi kichik namunalar ham shu
volontyorning bedjigini ko'rsatadi).
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, NumberObject, StreamObject

from app.core.config import settings

BADGE_DIR = Path(settings.STATIC_DIR) / "badges"
FONT_DIR = Path(settings.STATIC_DIR) / "cards" / "fonts"

TEMPLATE = BADGE_DIR / "template.pdf"
FRONT_BG = BADGE_DIR / "front_bg.jpg"
BACK_BG = BADGE_DIR / "back_bg.jpg"

#: Shablondagi rasm obyektlari nomlari (asl PDF'dan)
BACK_XOBJECT = "/FormXob.af098716cb367706d63c57cd4dd2d8ee"
FRONT_XOBJECT = "/FormXob.f63064503cc74820f7cca4fd60fa96fc"

# Old tomondagi joylar (rasm piksellarida, 1440 × 2048)
PILL = (130, 1155, 1289, 1290)
NAME_MAX_WIDTH = 1040
NAME_COLOR = (0, 31, 93)
QR_BOX = (281, 1480, 556, 1763)
ID_LEFT = 606
ID_BASELINE = 1673
ID_CAP_HEIGHT = 88
ID_MAX_WIDTH = 760
DATE_CENTER = 749
DATE_BASELINE = 1922
DATE_DIGIT_HEIGHT = 36
#: Namunadagi «05.11.2026» kengligi — harflar orasidagi masofa shunga moslanadi
DATE_SAMPLE_WIDTH = 264


@dataclass
class BadgeData:
    full_name: str
    badge_id: str
    date_text: str
    verify_url: str


@lru_cache(maxsize=None)
def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def _has_non_latin(text: str) -> bool:
    return any(ord(char) > 0x24F and char not in "ʻʼ‘’" for char in text)


def _cap_size(font_name: str, sample: str, target: int) -> int:
    """Bosh harflar balandligi `target` px bo'ladigan shrift o'lchami."""
    probe = _font(font_name, 100)
    box = probe.getbbox(sample)
    return max(10, round(100 * target / (box[3] - box[1])))


def _tracked_width(font: ImageFont.FreeTypeFont, text: str, tracking: float) -> float:
    return sum(font.getlength(char) for char in text) + tracking * max(0, len(text) - 1)


def _draw_tracked(draw: ImageDraw.ImageDraw, text: str, center_x: float, baseline: float,
                  font: ImageFont.FreeTypeFont, tracking: float, fill) -> None:
    x = center_x - _tracked_width(font, text, tracking) / 2
    for char in text:
        draw.text((x, baseline), char, font=font, fill=fill, anchor="ls")
        x += font.getlength(char) + tracking


def render_front(data: BadgeData) -> Image.Image:
    image = Image.open(FRONT_BG).convert("RGB")
    draw = ImageDraw.Draw(image)

    # ---- ism (oq tasma ichida, katta harflarda)
    name = " ".join(data.full_name.split()).upper()
    font_name = "DejaVuSans-Bold.ttf" if _has_non_latin(name) else "Poppins-Bold.ttf"
    size = _cap_size(font_name, "BAHODIROV", 54)
    font = _font(font_name, size)
    while size > 34 and font.getlength(name) > NAME_MAX_WIDTH:
        size -= 2
        font = _font(font_name, size)
    cx = (PILL[0] + PILL[2]) / 2
    cy = (PILL[1] + PILL[3]) / 2
    box = font.getbbox("H")
    cap = box[3] - box[1]
    draw.text((cx, cy + cap / 2), name, font=font, fill=NAME_COLOR, anchor="ms")

    # ---- QR (tekshirish sahifasiga)
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0, box_size=10)
    qr.add_data(data.verify_url)
    qr.make(fit=True)
    qr_image = qr.make_image(fill_color=(0, 0, 0), back_color=(255, 255, 255)).convert("RGB")
    inner = (QR_BOX[2] - QR_BOX[0]) - 2 * 22
    qr_image = qr_image.resize((inner, inner), Image.NEAREST)
    image.paste(qr_image, (QR_BOX[0] + 22, QR_BOX[1] + ((QR_BOX[3] - QR_BOX[1]) - inner) // 2))

    # ---- ID raqami
    id_size = _cap_size("Poppins-BoldItalic.ttf", "VL", ID_CAP_HEIGHT)
    id_font = _font("Poppins-BoldItalic.ttf", id_size)
    while id_size > 50 and id_font.getlength(data.badge_id) > ID_MAX_WIDTH:
        id_size -= 2
        id_font = _font("Poppins-BoldItalic.ttf", id_size)
    draw.text((ID_LEFT, ID_BASELINE), data.badge_id, font=id_font, fill="white", anchor="ls")

    _draw_date(draw, data.date_text)
    return image


def render_back(data: BadgeData) -> Image.Image:
    image = Image.open(BACK_BG).convert("RGB")
    _draw_date(ImageDraw.Draw(image), data.date_text)
    return image


def _draw_date(draw: ImageDraw.ImageDraw, text: str) -> None:
    size = _cap_size("Poppins-Regular.ttf", "0123", DATE_DIGIT_HEIGHT)
    font = _font("Poppins-Regular.ttf", size)
    # Namunadagidek keng harf oralig'i
    sample = "05.11.2026"
    tracking = (DATE_SAMPLE_WIDTH - sum(font.getlength(char) for char in sample)) / (len(sample) - 1)
    max_width = 1100
    while size > 20 and _tracked_width(font, text, tracking) > max_width:
        size -= 2
        font = _font("Poppins-Regular.ttf", size)
    _draw_tracked(draw, text, DATE_CENTER, DATE_BASELINE, font, tracking, "white")


def _jpeg(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=92, subsampling=0, optimize=True)
    return buffer.getvalue()


def _set_image(page, name: str, image: Image.Image) -> None:
    stream = page["/Resources"]["/XObject"][name].get_object()
    stream._data = _jpeg(image)  # noqa: SLF001 — pypdf'da tayyor JPEG oqimini yozish usuli
    stream[NameObject("/Filter")] = NameObject("/DCTDecode")
    stream[NameObject("/Width")] = NumberObject(image.width)
    stream[NameObject("/Height")] = NumberObject(image.height)
    stream[NameObject("/ColorSpace")] = NameObject("/DeviceRGB")
    stream[NameObject("/BitsPerComponent")] = NumberObject(8)
    if "/DecodeParms" in stream:
        del stream["/DecodeParms"]


LAYOUTS = ("fold", "sheet", "duplex")

#: A4 va bitta bedjik tomoni (A6) — punktlarda
PAGE_W, PAGE_H = 595.2756, 841.8898
PANEL_W, PANEL_H = PAGE_W / 2, PAGE_H / 2


def _image_object(writer: PdfWriter, image: Image.Image):
    stream = StreamObject()
    stream._data = _jpeg(image)  # noqa: SLF001
    stream.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Image"),
            NameObject("/Width"): NumberObject(image.width),
            NameObject("/Height"): NumberObject(image.height),
            NameObject("/ColorSpace"): NameObject("/DeviceRGB"),
            NameObject("/BitsPerComponent"): NumberObject(8),
            NameObject("/Filter"): NameObject("/DCTDecode"),
        }
    )
    return writer._add_object(stream)  # noqa: SLF001


def _compose_page(writer: PdfWriter, placements: list[tuple[Image.Image, float, float]], guides: str = "") -> None:
    """Bo'sh A4 varaqqa rasmlarni (x, y — chap pastki burchak, pt) joylaydi."""
    page = writer.add_blank_page(PAGE_W, PAGE_H)
    xobjects = DictionaryObject()
    commands = []
    for index, (image, x, y) in enumerate(placements):
        name = f"/Im{index}"
        xobjects[NameObject(name)] = _image_object(writer, image)
        commands.append(f"q {PANEL_W:.4f} 0 0 {PANEL_H:.4f} {x:.4f} {y:.4f} cm {name} Do Q")
    if guides:
        commands.append(guides)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/XObject"): xobjects})
    content = DecodedStreamObject()
    content.set_data("\n".join(commands).encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(content)  # noqa: SLF001


def _dashed(x1: float, y1: float, x2: float, y2: float, gray: float = 0.55) -> str:
    """Qirqish/buklash chizig'i (ingichka, uzuq-uzuq)."""
    return f"q {gray} G 0.6 w [4 3] 0 d {x1:.3f} {y1:.3f} m {x2:.3f} {y2:.3f} l S Q"


def _build_fold(writer: PdfWriter, items: list[BadgeData]) -> None:
    template = TEMPLATE.read_bytes()
    for data in items:
        reader = PdfReader(io.BytesIO(template))
        writer.add_page(reader.pages[0])
        page = writer.pages[-1]
        _set_image(page, FRONT_XOBJECT, render_front(data))
        _set_image(page, BACK_XOBJECT, render_back(data))


def _build_sheet(writer: PdfWriter, items: list[BadgeData]) -> None:
    """Yo'riqnomasiz: har varaqda 2 ta bedjik, har biri — chapda orqa, o'ngda old.
    O'rtadagi chiziq bo'ylab orqaga buklansa, ikki tomonlama bedjik bo'ladi."""
    for start in range(0, len(items), 2):
        chunk = items[start:start + 2]
        placements = []
        guides = []
        for slot, data in enumerate(chunk):
            y = PANEL_H if slot == 0 else 0
            placements += [(render_back(data), 0, y), (render_front(data), PANEL_W, y)]
            # Buklash chizig'i — o'rtada, faqat chekkalarida qisqa belgi
            guides += [_dashed(PANEL_W, y + PANEL_H - 14, PANEL_W, y + PANEL_H, 1),
                       _dashed(PANEL_W, y, PANEL_W, y + 14, 1)]
        if len(chunk) == 2:
            guides.append(_dashed(0, PANEL_H, PAGE_W, PANEL_H))
        _compose_page(writer, placements, "\n".join(guides))


def _build_duplex(writer: PdfWriter, items: list[BadgeData]) -> None:
    """Ikki tomonlama: toq varaq — old tomonlar, juft varaq — orqa tomonlar.

    Varaq uzun tomoni bo'yicha aylantirilganda chap va o'ng o'rin almashadi,
    shuning uchun orqa tomonlar ko'zgu tartibida joylanadi.
    """
    slots = [(0, PANEL_H), (PANEL_W, PANEL_H), (0, 0), (PANEL_W, 0)]
    for start in range(0, len(items), 4):
        chunk = items[start:start + 4]
        fronts, backs = [], []
        for slot, data in enumerate(chunk):
            x, y = slots[slot]
            fronts.append((render_front(data), x, y))
            backs.append((render_back(data), PAGE_W - PANEL_W - x, y))
        guides = "\n".join(
            [_dashed(PANEL_W, 0, PANEL_W, PAGE_H, 1)] + ([_dashed(0, PANEL_H, PAGE_W, PANEL_H, 1)] if len(chunk) > 2 else [])
        )
        _compose_page(writer, fronts, guides)
        _compose_page(writer, backs, guides)


def build_pdf(items: list[BadgeData], layout: str = "fold") -> bytes:
    """Bedjiklarni tanlangan shablon bo'yicha bitta PDF'ga yig'adi."""
    writer = PdfWriter()
    if layout == "sheet":
        _build_sheet(writer, items)
    elif layout == "duplex":
        _build_duplex(writer, items)
    else:
        _build_fold(writer, items)
    writer.add_metadata(
        {"/Title": "Volontyor bedjigi", "/Author": "Yoshlar Front Ofisi", "/Creator": "frontofis.uz"}
    )
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def preview_png(data: BadgeData, width: int = 720) -> bytes:
    """Old tomonning kichik ko'rinishi (kabinet va admin panel uchun)."""
    image = render_front(data)
    image.thumbnail((width, width * 2))
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    return buffer.getvalue()
