"""A'zolik guvohnomasini chizish — botdagi bilan bir xil ko'rinishda.

Koordinatalar, shrift o'lchamlari va QR kod joylashuvi Telegram botdagi
`generate_membership_card()` funksiyasidan aynan olingan, shu sababli saytda
yuklab olingan guvohnoma botdagisidan farq qilmaydi.

Karta o'lchami — ID-1 standarti (85.6 × 54 mm, 600 dpi).
"""
from __future__ import annotations

import io
import logging
import re
from functools import lru_cache
from pathlib import Path

from app.core.config import settings

log = logging.getLogger("membership_card")

CARDS_DIR = settings.STATIC_DIR / "cards"
FRONT_TEMPLATE = CARDS_DIR / "guvohnoma_old.png"
BACK_TEMPLATE = CARDS_DIR / "guvohnoma_orqa.png"
FONT_BOLD = CARDS_DIR / "fonts" / "Lato-Bold.ttf"
FONT_REGULAR = CARDS_DIR / "fonts" / "Lato-Regular.ttf"

INK = (17, 17, 17)
PHOTO_BOX = (102, 364, 590, 946)          # x1, y1, x2, y2
# Shablondan o'lchangan (px): yorliqlar chap cheti ≈ 667–674, chiziqlar y = 513 / 722 / 930.
# Matn chiziqdan 12 px yuqorida, siyoh chap cheti bitta vertikal chiziqda turadi.
NAME_LEFT = 670                           # «Familiyasi / Ismi / Otasining ismi» ustuni
DATE_LEFT = 1466                          # «Berilgan sanasi / Amal qilish muddati» ustuni
F_LAST_NAME = (NAME_LEFT, 1433, 501)      # x1 (siyoh chap cheti), x2, tayanch chiziq y
F_FIRST_NAME = (NAME_LEFT, 1433, 710)
F_MIDDLE_NAME = (NAME_LEFT, 1420, 918)
F_DATE = (DATE_LEFT, 1915, 501)           # berilgan sana — familiya bilan bir qatorda
F_EXPIRE = (DATE_LEFT, 1865, 710)         # amal qilish muddati — ism bilan bir qatorda
F_ID = (145, 574, 1149)

#: Bosh harf balandligi (px): ism-familiya va ikkala sana bir xil o'lchamda
CAP_NAME = 54
CAP_DATE = 54
CAP_ID = 62
CAP_POSITION = 54
CAP_SERIAL = 64
B_QR = (266, 379, 405)                    # x, y, tomon
B_POSITION = (808, 1709, 500)
B_SERIAL = (1443, 1893, 1197)

#: Guvohnoma amal qilish muddati (botdagi GUV_EXPIRE_DATE bilan bir xil)
EXPIRE_DATE = "31.08.2027"

REGIONS = {
    "01": "Toshkent shahri", "02": "Toshkent viloyati", "03": "Andijon",
    "04": "Farg'ona", "05": "Namangan", "06": "Samarqand", "07": "Buxoro",
    "08": "Xorazm", "09": "Surxondaryo", "10": "Qashqadaryo", "11": "Jizzax",
    "12": "Sirdaryo", "13": "Navoiy", "14": "Qoraqalpog'iston Respublikasi",
}


def card_number(card: dict) -> str:
    """Guvohnomadagi ID: hudud kodi + login raqami (masalan, Toshkent shahri: 01 + 1212 → 011212).

    Botdagi eski kartalarda raqam allaqachon hudud kodi bilan boshlanadi (6 raqam) —
    ularga kod ikkinchi marta qo'shilmaydi.
    """
    number = str(card.get("card_id") or "")
    code = str(card.get("region_code") or "").strip()
    code = code.zfill(2) if code.isdigit() else ""
    # Hudud kodi faqat 01–14 va faqat raqamli ID uchun (respublika «00», «DEBUG001»
    # kabi harfli loginlar va Loyiha rahbariga qo'shilmaydi)
    if not number or not number.isdigit() or not code or code == "00":
        return number
    # Loyiha rahbari (bosh administrator) guvohnomasida hudud kodi yozilmaydi
    if card.get("role") in ("debugger", "superadmin"):
        return number
    if len(number) == 6 and number.isdigit() and number.startswith(code):
        return number
    return code + number


def position_text(value: str | None) -> str:
    """Lavozim matnini tekislaydi.

    • «1-oʻrinbosari» → «birinchi oʻrinbosari»
    • «Toshkent shahri koordinatori» → «Toshkent shahar koordinatori» — qaratqich
      qurilmada «shahar» yoziladi; «Buxoro shahri — koordinator» kabi tire bilan
      ajratilgan holat o'zgarmaydi.
    """
    text = value or ""
    text = re.sub(r"\b1\s*-\s*(o[ʻʼ'`’‘]?rinbosar)", r"birinchi \1", text, flags=re.IGNORECASE)
    return re.sub(r"\b([Ss])hahri(?=\s+[^\s—–-])", r"\1hahar", text)


@lru_cache(maxsize=1)
def render_version() -> str:
    """Chizish usulining izi: shu fayl (koordinatalar, shriftlar) yoki shablon
    rasmlari o'zgarsa — diskdagi tayyor guvohnomalar avtomatik qayta chiziladi."""
    import hashlib

    digest = hashlib.sha1(Path(__file__).read_bytes())
    for path in (FRONT_TEMPLATE, BACK_TEMPLATE, FONT_BOLD):
        try:
            digest.update(path.read_bytes())
        except OSError:  # pragma: no cover
            digest.update(str(path).encode())
    return digest.hexdigest()[:10]


def templates_ready() -> bool:
    return FRONT_TEMPLATE.exists() and BACK_TEMPLATE.exists()


def norm_text(value: str | None) -> str:
    """Turli apostroflarni bitta ko'rinishga keltiradi."""
    text = (value or "").strip()
    for char in ("ʻ", "ʼ", "`", "´", "'", "’"):
        text = text.replace(char, "‘")
    return re.sub(r"\s+", " ", text)


@lru_cache(maxsize=64)
def _font(path: str, size: int):
    from PIL import ImageFont

    try:
        return ImageFont.truetype(path, size)
    except Exception:  # pragma: no cover
        return ImageFont.load_default()


def _fit_font(draw, text: str, path: Path, max_width: int, cap_px: int):
    """Bosh harf balandligi `cap_px` bo'lgan shrift; kerak bo'lsa kichraytiradi."""
    low, high = 8, 400
    for _ in range(24):
        middle = (low + high) // 2
        font = _font(str(path), middle)
        box = font.getbbox("H")
        if (box[3] - box[1]) < cap_px:
            low = middle
        else:
            high = middle

    size = max(low, 10)
    while size > 12:
        font = _font(str(path), size)
        box = draw.textbbox((0, 0), text, font=font)
        if (box[2] - box[0]) <= max_width:
            return font
        size -= 2
    return _font(str(path), 12)


def _ink_offset(text: str, font) -> int:
    """Matn boshlanish nuqtasidan birinchi ko'rinadigan piksel (siyoh)gacha masofa."""
    from PIL import Image, ImageDraw

    probe = Image.new("L", (font.getbbox(text)[2] + 200, int(font.size * 2)), 0)
    ImageDraw.Draw(probe).text((100, font.size), text, font=font, fill=255, anchor="ls")
    columns = (probe.point(lambda v: 255 if v > 145 else 0)).getbbox()
    return (columns[0] - 100) if columns else 0


def _field(draw, text: str, box, path: Path, cap_px: int, align: str = "left", pad: int = 8):
    """Matnni yozadi. `align="ink"` — harfning o'zi (siyoh) aynan x1 dan boshlanadi."""
    text = norm_text(text)
    if not text:
        return
    x1, x2, y = box
    if align == "ink":
        font = _fit_font(draw, text, path, x2 - x1, cap_px)
        draw.text((x1 - _ink_offset(text, font), y), text, font=font, fill=INK, anchor="ls")
    elif align == "center":
        font = _fit_font(draw, text, path, (x2 - x1) - 2 * pad, cap_px)
        draw.text(((x1 + x2) // 2, y), text, font=font, fill=INK, anchor="ms")
    else:
        font = _fit_font(draw, text, path, (x2 - x1) - 2 * pad, cap_px)
        draw.text((x1 + pad, y), text, font=font, fill=INK, anchor="ls")


def _fit_photo(image, width: int, height: int):
    """3×4 rasmni ramkaga to'ldirib kesadi (yuz qismi saqlanadi)."""
    from PIL import Image

    scale = max(width / image.width, height / image.height)
    image = image.resize(
        (max(1, int(image.width * scale)), max(1, int(image.height * scale))), Image.LANCZOS
    )
    left = max(0, (image.width - width) // 2)
    top = max(0, int((image.height - height) * 0.30))
    return image.crop((left, top, left + width, top + height))


def render(card: dict, photo_bytes: bytes | None = None, verify_url: str | None = None):
    """Guvohnomaning old va orqa tomonini PNG bytes ko'rinishida qaytaradi."""
    if not templates_ready():
        log.error("Guvohnoma shabloni topilmadi: %s", CARDS_DIR)
        return None, None

    from PIL import Image, ImageDraw
    import qrcode

    # ---------------------------------------------------------- old tomon
    front = Image.open(FRONT_TEMPLATE).convert("RGB")
    x1, y1, x2, y2 = PHOTO_BOX
    if photo_bytes:
        try:
            photo = Image.open(io.BytesIO(photo_bytes)).convert("RGB")
            front.paste(_fit_photo(photo, x2 - x1, y2 - y1), (x1, y1))
        except Exception as exc:  # pragma: no cover
            log.warning("Rasm joylashtirilmadi: %s", exc)

    draw = ImageDraw.Draw(front)
    draw.rectangle([x1, y1, x2 - 1, y2 - 1], outline=(206, 211, 220), width=3)

    _field(draw, card.get("last_name", ""), F_LAST_NAME, FONT_BOLD, CAP_NAME, align="ink")
    _field(draw, card.get("first_name", ""), F_FIRST_NAME, FONT_BOLD, CAP_NAME, align="ink")
    _field(draw, card.get("middle_name", ""), F_MIDDLE_NAME, FONT_BOLD, CAP_NAME, align="ink")
    _field(draw, card.get("issued_date", ""), F_DATE, FONT_BOLD, CAP_DATE, align="ink")
    _field(draw, card.get("expires_date") or EXPIRE_DATE, F_EXPIRE, FONT_BOLD, CAP_DATE, align="ink")
    _field(draw, card_number(card), F_ID, FONT_BOLD, CAP_ID, align="center")

    # --------------------------------------------------------- orqa tomon
    back = Image.open(BACK_TEMPLATE).convert("RGB")
    qx, qy, qs = B_QR
    url = verify_url or f"https://frontofis.uz/verify/{card.get('card_id', '')}"
    code = qrcode.QRCode(version=None, box_size=10, border=0,
                         error_correction=qrcode.constants.ERROR_CORRECT_Q)
    code.add_data(url)
    code.make(fit=True)
    qr_image = code.make_image(fill_color=INK, back_color="white").convert("RGB")
    back.paste(qr_image.resize((qs, qs), Image.NEAREST), (qx, qy))

    draw_back = ImageDraw.Draw(back)
    _field(draw_back, position_text(card.get("position", "")), B_POSITION, FONT_BOLD, CAP_POSITION)
    _field(draw_back, card.get("serial", ""), B_SERIAL, FONT_BOLD, CAP_SERIAL, align="center")

    result = []
    for image in (front, back):
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", dpi=(600, 600))
        result.append(buffer.getvalue())
    return result[0], result[1]


def local_photo(card_id: str) -> bytes | None:
    """Guvohnoma uchun saqlangan 3×4 rasm (bo'lsa)."""
    for suffix in (".jpg", ".jpeg", ".png"):
        path = settings.UPLOAD_DIR / "cards" / f"{card_id}{suffix}"
        if path.exists():
            return path.read_bytes()
    return None
