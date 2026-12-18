"""Sertifikatni shablon ustiga chizish — sayt va bot uchun yagona chizuvchi.

Shablon rasm (PNG/JPG) ustiga qatnashchining ismi, tadbir nomi, sana, kod va
tekshirish QR kodi tushadi. Har bir maydonning joyi, o'lchami, rangi va
shrifti admin paneldan sozlanadi (`template_layout`), shuning uchun bot
yuboradigan sertifikat ham saytdagi bilan bir xil bo'ladi.
"""
from __future__ import annotations

import io
import logging
from pathlib import Path

from app.core.config import settings
from app.services import template_layout
from app.services.membership_card import FONT_BOLD, FONT_REGULAR, norm_text

log = logging.getLogger("event_certificate")


def template_dir() -> Path:
    path = settings.UPLOAD_DIR / "certificates"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _font(path: Path, size: int):
    from PIL import ImageFont

    try:
        return ImageFont.truetype(str(path), max(8, int(size)))
    except Exception:  # pragma: no cover
        return ImageFont.load_default()


def _fit(draw, text: str, path: Path, max_width: int, start: int):
    """Matn belgilangan enga sig'adigan eng katta shrift."""
    size = max(12, int(start))
    while size > 12:
        font = _font(path, size)
        box = draw.textbbox((0, 0), norm_text(text), font=font)
        if (box[2] - box[0]) <= max_width:
            return font
        size -= 2
    return _font(path, 12)


def _gradient(size: tuple[int, int], stops: list[str], vertical: bool = False):
    """Ko'p rangli chiziqli gradient (chapdan o'ngga yoki tepadan pastga)."""
    from PIL import Image

    width, height = size
    colors = [template_layout.rgb(c) for c in stops if c] or [(255, 255, 255)]
    if len(colors) == 1:
        return Image.new("RGB", size, colors[0])
    length = height if vertical else width
    line = Image.new("RGB", (max(1, length), 1))
    pixels = line.load()
    segments = len(colors) - 1
    for i in range(max(1, length)):
        t = i / max(1, length - 1) * segments
        k = min(int(t), segments - 1)
        f = t - k
        a, b = colors[k], colors[k + 1]
        pixels[i, 0] = tuple(int(a[j] + (b[j] - a[j]) * f) for j in range(3))
    if vertical:
        return line.transpose(Image.Transpose.ROTATE_270).resize((width, height))
    return line.resize((width, height))


def _draw_field(image, draw, text: str, field: dict, width: int, height: int) -> None:
    """Bitta matn maydonini sozlamaga qarab chizadi.

    Qo'shimcha imkoniyatlar (ixtiyoriy):
      • `gradient` — ranglar ro'yxati (masalan oltin rang: to'q → och → to'q)
      • `shadow_blur` — yumshoq soya (0 bo'lsa oddiy soya)
      • `fallback_font_file` — asosiy shriftda yo'q harflar (kirill) uchun
    """
    if not field.get("enabled", True):
        return
    value = norm_text(f"{field.get('prefix', '')}{text or ''}{field.get('suffix', '')}")
    if not value:
        return
    if field.get("uppercase"):
        value = value.upper()

    default_font = FONT_BOLD if field.get("font", "regular") == "bold" else FONT_REGULAR
    path = template_layout.font_path(field, default_font)
    if not template_layout.font_supports(path.name, value):
        path = template_layout.font_path({"font_file": field.get("fallback_font_file")}, default_font)
    max_width = int(width * float(field.get("width", 0.8)))
    font = _fit(draw, value, path, max_width, height * float(field.get("size", 0.03)))

    x = int(width * float(field.get("x", 0.5)))
    y = int(height * float(field.get("y", 0.5)))
    align = field.get("align", "center")
    anchor = {"center": "ms", "left": "ls", "right": "rs"}.get(align, "ms")
    color = template_layout.rgb(field.get("color"))
    gradient = [c for c in (field.get("gradient") or []) if c]
    blur = float(field.get("shadow_blur") or 0)

    if not gradient and not (field.get("shadow") and blur):
        if field.get("shadow"):
            draw.text((x + 2, y + 2), value, font=font, fill=(0, 0, 0), anchor=anchor)
        draw.text((x, y), value, font=font, fill=color, anchor=anchor)
        return

    from PIL import Image, ImageDraw, ImageFilter

    left, top, right, bottom = draw.textbbox((x, y), value, font=font, anchor=anchor)
    pad = int(font.size * 0.5) + int(blur * 3)
    ox, oy = left - pad, top - pad
    size = (right - left + 2 * pad, bottom - top + 2 * pad)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).text((x - ox, y - oy), value, font=font, fill=255, anchor=anchor)

    if field.get("shadow"):
        offset = max(1, int(font.size * float(field.get("shadow_offset", 0.05))))
        opacity = float(field.get("shadow_opacity", 0.55))
        shadow = mask.filter(ImageFilter.GaussianBlur(blur)) if blur else mask
        shadow = shadow.point(lambda v: int(v * opacity))
        shade = Image.new("RGB", size, template_layout.rgb(field.get("shadow_color"), (0, 0, 0)))
        image.paste(shade, (ox + offset, oy + offset), shadow)

    if gradient:
        fill = Image.new("RGB", size, template_layout.rgb(gradient[0]))
        body = _gradient((max(1, right - left), max(1, bottom - top)), gradient, field.get("gradient_dir") == "v")
        fill.paste(body, (pad, pad))
    else:
        fill = Image.new("RGB", size, color)
    image.paste(fill, (ox, oy), mask)


def _draw_qr(image, draw, url: str, field: dict, width: int, height: int) -> None:
    """Tekshirish QR kodi va uning ostidagi izoh."""
    if not field.get("enabled", True) or not url:
        return
    import qrcode
    from PIL import Image

    side = max(48, int(min(width, height) * float(field.get("size", 0.16))))
    code = qrcode.QRCode(border=1, error_correction=qrcode.constants.ERROR_CORRECT_M)
    code.add_data(url)
    code.make(fit=True)
    qr_image = code.make_image(fill_color="black", back_color="white").convert("RGB")
    qr_image = qr_image.resize((side, side), Image.NEAREST)

    cx = int(width * float(field.get("x", 0.88)))
    cy = int(height * float(field.get("y", 0.84)))
    x, y = cx - side // 2, cy - side // 2

    # Oq ramka — QR har qanday fonda o'qiladi
    pad = max(4, side // 20)
    draw.rectangle([x - pad, y - pad, x + side + pad, y + side + pad], fill=(255, 255, 255))
    image.paste(qr_image, (x, y))

    caption = field.get("caption")
    if caption:
        font = _font(
            template_layout.font_path(
                {"font_file": field.get("caption_font_file")}, FONT_REGULAR
            ),
            height * float(field.get("caption_size", 0.018)),
        )
        draw.text(
            (cx, y + side + pad + int(height * 0.028)),
            norm_text(caption),
            font=font,
            fill=template_layout.rgb(field.get("caption_color"), (138, 146, 160)),
            anchor="ms",
        )


def render(
    template_path: str | Path,
    *,
    full_name: str,
    event_title: str,
    date_text: str,
    code: str,
    verify_url: str | None = None,
    layout: dict | None = None,
) -> bytes | None:
    """Sertifikatni PNG bytes ko'rinishida qaytaradi."""
    path = Path(template_path)
    if not path.exists():
        log.error("Sertifikat shabloni topilmadi: %s", path)
        return None

    from PIL import Image, ImageDraw

    conf = layout or template_layout.CERTIFICATE_DEFAULT
    image = Image.open(path).convert("RGB")
    width, height = image.size
    draw = ImageDraw.Draw(image)

    _draw_field(image, draw, full_name, conf.get("name", {}), width, height)
    _draw_field(image, draw, event_title, conf.get("title", {}), width, height)
    _draw_field(image, draw, date_text, conf.get("date", {}), width, height)
    _draw_field(image, draw, code, conf.get("code", {}), width, height)

    # Doimiy yozuvlar (matni sozlamada turadi): «Sertifikat raqami», izoh
    for key in ("note", "hint"):
        field = conf.get(key, {})
        _draw_field(image, draw, field.get("text", ""), field, width, height)
    _draw_qr(
        image,
        draw,
        verify_url or f"{settings.public_url}/verify/{code}",
        conf.get("qr", {}),
        width,
        height,
    )

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
