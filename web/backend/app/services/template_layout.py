"""Guvohnoma va sertifikat shablonlarining sozlanadigan ko'rinishi.

Har bir maydon (ism, tadbir nomi, sana, kod, QR) uchun joylashuv, o'lcham,
rang, shrift va matn admin paneldan o'zgartiriladi. Sozlama `site_settings`
jadvalida JSON ko'rinishida saqlanadi, shu sababli sayt ham, bot ham (ichki
API orqali) aynan bir xil ko'rinishdagi hujjat chizadi.

Koordinatalar **nisbiy**: 0 dan 1 gacha (rasm eni/balandligiga nisbatan).
Shu sababli shablon rasmi o'lchami o'zgarsa ham joylashuv buzilmaydi.
"""
from __future__ import annotations

import copy
import json
import logging
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import CertificateTemplate, SiteSetting

log = logging.getLogger("template_layout")

#: Sozlama kalitlari
CERTIFICATE_KEY = "certificate_layout"
CARD_KEY = "card_layout"

#: Sertifikat shablonining standart ko'rinishi.
#:
#: Qiymatlar botdagi asl chizuvchidan aynan olingan — shu sababli eski
#: sertifikatlar ham, yangilari ham shablondagi **o'z izlariga** tushadi:
#: ism chiziq ustida, sertifikat raqami o'ng ustunda, QR esa o'rtadagi
#: kvadrat izida. Bularni tahrirchidan istagancha o'zgartirish mumkin.
CERTIFICATE_DEFAULT: dict = {
    # Ism — o'rtadagi chiziq ustida
    "name": {
        "enabled": True, "x": 0.5005, "y": 0.496, "size": 0.105, "width": 0.79,
        "color": "#0E346E", "font": "bold", "font_file": "Lato-Bold.ttf",
        "align": "center", "shadow": True, "uppercase": False,
    },
    # Tadbir nomi — asl shablonda bunday yozuv yo'q, kerak bo'lsa yoqiladi
    "title": {
        "enabled": False, "x": 0.5, "y": 0.60, "size": 0.038, "width": 0.78,
        "color": "#5A6270", "font": "regular", "font_file": "Lato-Regular.ttf",
        "align": "center", "prefix": "",
    },
    "date": {
        "enabled": False, "x": 0.5, "y": 0.63, "size": 0.028, "width": 0.60,
        "color": "#5A6270", "font": "regular", "font_file": "Lato-Regular.ttf",
        "align": "center", "prefix": "",
    },
    # «Sertifikat raqami» yozuvi — o'ng ustundagi chiziq tepasida
    "note": {
        "enabled": True, "x": 0.705, "y": 0.752, "size": 0.027, "width": 0.28,
        "color": "#5A5A5A", "font": "regular", "font_file": "Lato-Regular.ttf",
        "align": "center", "text": "Sertifikat raqami",
    },
    # Raqamning o'zi — chiziq ustida
    "code": {
        "enabled": True, "x": 0.705, "y": 0.786, "size": 0.046, "width": 0.28,
        "color": "#0E346E", "font": "bold", "font_file": "Lato-Bold.ttf",
        "align": "center", "prefix": "",
    },
    # Chiziq ostidagi izoh
    "hint": {
        "enabled": True, "x": 0.705, "y": 0.822, "size": 0.023, "width": 0.30,
        "color": "#646464", "font": "regular", "font_file": "Lato-Regular.ttf",
        "align": "center", "text": "frontofis.uz orqali tekshiring",
    },
    # QR — shablondagi kvadrat izining aynan o'rtasida
    "qr": {
        "enabled": True, "x": 0.5055, "y": 0.778, "size": 0.147,
        "caption": "", "caption_size": 0.018, "caption_color": "#8A92A0",
    },
}

#: Guvohnoma matnlari (rasmdagi joylashuv shablonga qattiq bog'langan,
#: shu sababli bu yerda faqat rang va shrift o'lchami sozlanadi)
CARD_DEFAULT: dict = {
    "text_color": "#111111",
    "name_cap": 69,          # bosh harf balandligi (piksel, 600 dpi)
    "id_cap": 76,
    "position_cap": 62,
    "expire_date": "31.08.2027",
    "qr_target": "verify",   # verify | telegram
}


def _merge(default: dict, saved: dict | None) -> dict:
    """Standart sozlama ustiga saqlangan qiymatlarni qo'yadi."""
    result = copy.deepcopy(default)
    if not saved:
        return result
    for key, value in saved.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key].update(value)
        else:
            result[key] = value
    return result


def load(db: Session, key: str = CERTIFICATE_KEY) -> dict:
    """Saqlangan sozlama (bo'lmasa — standart)."""
    default = CARD_DEFAULT if key == CARD_KEY else CERTIFICATE_DEFAULT
    try:
        row = db.query(SiteSetting).filter(SiteSetting.key == key).first()
        if row and row.value:
            return _merge(default, json.loads(row.value))
    except Exception as exc:  # pragma: no cover
        log.warning("Shablon sozlamasi o'qilmadi (%s): %s", key, exc)
    return copy.deepcopy(default)


def save(db: Session, data: dict, key: str = CERTIFICATE_KEY) -> dict:
    """Sozlamani saqlaydi va yakuniy ko'rinishini qaytaradi."""
    default = CARD_DEFAULT if key == CARD_KEY else CERTIFICATE_DEFAULT
    merged = _merge(default, data)
    row = db.query(SiteSetting).filter(SiteSetting.key == key).first()
    if not row:
        row = SiteSetting(key=key, group="templates")
        db.add(row)
    row.value = json.dumps(merged, ensure_ascii=False)
    db.commit()
    return merged


def reset(db: Session, key: str = CERTIFICATE_KEY) -> dict:
    """Standart ko'rinishga qaytaradi."""
    row = db.query(SiteSetting).filter(SiteSetting.key == key).first()
    if row:
        db.delete(row)
        db.commit()
    return copy.deepcopy(CARD_DEFAULT if key == CARD_KEY else CERTIFICATE_DEFAULT)


def rgb(color: str | None, fallback=(17, 24, 39)) -> tuple[int, int, int]:
    """«#0E346E» → (14, 52, 110)."""
    value = (color or "").strip().lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    if len(value) != 6:
        return fallback
    try:
        return tuple(int(value[i: i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return fallback


# ---------------------------------------------------------------- shriftlar
FONTS_DIR = settings.STATIC_DIR / "cards" / "fonts"

#: Shriftlarning ko'rinadigan nomlari va qaysi alifbolarni qo'llashi
FONT_LABELS: dict[str, tuple[str, bool]] = {
    # fayl nomi: (ko'rinadigan nom, kirill alifbosini qo'llaydimi)
    "Lato-Bold.ttf": ("Lato Qalin", True),
    "Lato-Semibold.ttf": ("Lato Yarim qalin", True),
    "Lato-Regular.ttf": ("Lato Oddiy", True),
    "Caladea-Bold.ttf": ("Caladea Qalin (serif)", True),
    "Caladea-Regular.ttf": ("Caladea Oddiy (serif)", True),
    "Carlito-Bold.ttf": ("Carlito Qalin", True),
    "Carlito-Regular.ttf": ("Carlito Oddiy", True),
    "LiberationSerif-Bold.ttf": ("Liberation Serif Qalin", True),
    "LiberationSerif-Regular.ttf": ("Liberation Serif Oddiy", True),
    "LiberationSans-Bold.ttf": ("Liberation Sans Qalin", True),
    "LiberationSans-Regular.ttf": ("Liberation Sans Oddiy", True),
    "Poppins-Bold.ttf": ("Poppins Qalin", False),
    "Poppins-Medium.ttf": ("Poppins O'rtacha", False),
    "Poppins-Regular.ttf": ("Poppins Oddiy", False),
    "Poppins-BoldItalic.ttf": ("Poppins Qalin kursiv", False),
    "Poppins-MediumItalic.ttf": ("Poppins O'rtacha kursiv", False),
    "Poppins-Italic.ttf": ("Poppins Kursiv", False),
    "Shrikhand-Regular.ttf": ("Shrikhand (qalin kursiv, dizayn)", False),
    "PlayfairDisplay-BlackItalic.ttf": ("Playfair Display Qalin kursiv", True),
    "DejaVuSans-Bold.ttf": ("DejaVu Qalin", True),
    "DejaVuSans.ttf": ("DejaVu Oddiy", True),
}


def font_supports(file_name: str, text: str) -> bool:
    """Shrift matndagi harflarni qo'llaydimi (lotin-only shriftlar kirillni chiza olmaydi)."""
    _, cyrillic = FONT_LABELS.get(file_name, ("", True))
    if cyrillic:
        return True
    return not any(0x24F < ord(ch) and ch not in "‘’“”–—…«»№" for ch in text)


def fonts() -> list[dict]:
    """Mavjud shriftlar ro'yxati (tahrirlash oynasi uchun)."""
    items: list[dict] = []
    for path in sorted(FONTS_DIR.glob("*.ttf")):
        label, cyrillic = FONT_LABELS.get(path.name, (path.stem.replace("-", " "), True))
        items.append(
            {
                "file": path.name,
                "label": label,
                "cyrillic": cyrillic,
                "url": f"/static/cards/fonts/{path.name}",
            }
        )
    return items


def font_path(field: dict, fallback: Path) -> Path:
    """Maydon uchun shrift fayli (xavfsiz: faqat shriftlar papkasidan)."""
    name = (field or {}).get("font_file") or ""
    if name:
        candidate = FONTS_DIR / Path(name).name
        if candidate.exists():
            return candidate
    return fallback


# --------------------------------------------- shablonga xos ko'rinish
def load_for_template(db: Session, template: CertificateTemplate | None) -> dict:
    """Shablonning o'z ko'rinishi (bo'lmasa — umumiy sozlama)."""
    base = load(db, CERTIFICATE_KEY)
    if template is None or not template.layout:
        return base
    try:
        return _merge(base, json.loads(template.layout))
    except Exception as exc:  # pragma: no cover
        log.warning("Shablon ko'rinishi o'qilmadi (#%s): %s", template.id, exc)
        return base


def save_for_template(db: Session, template: CertificateTemplate, data: dict) -> dict:
    """Shablon ko'rinishini saqlaydi."""
    merged = _merge(load(db, CERTIFICATE_KEY), data)
    template.layout = json.dumps(merged, ensure_ascii=False)
    db.commit()
    return merged


def reset_template(db: Session, template: CertificateTemplate) -> dict:
    """Shablon ko'rinishini boshlang'ich holatga qaytaradi.

    Kurs sertifikatlari — o'z dizaynidagi joylashuvga, qolganlari — umumiy sozlamaga.
    """
    from app.services import learn_certificates

    preset = learn_certificates.preset_for(template)
    template.layout = json.dumps(preset, ensure_ascii=False) if preset else None
    db.commit()
    return load_for_template(db, template)
