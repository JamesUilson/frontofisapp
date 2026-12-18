"""O'zbekiston hududlari ma'lumotnomasi (3 tilda)."""

REGIONS: list[dict] = [
    {"code": "01", "uz": "Toshkent shahri",           "ru": "город Ташкент",            "en": "Tashkent city"},
    {"code": "02", "uz": "Toshkent viloyati",         "ru": "Ташкентская область",      "en": "Tashkent region"},
    {"code": "03", "uz": "Andijon viloyati",          "ru": "Андижанская область",      "en": "Andijan region"},
    {"code": "04", "uz": "Fargʻona viloyati",         "ru": "Ферганская область",       "en": "Fergana region"},
    {"code": "05", "uz": "Namangan viloyati",         "ru": "Наманганская область",     "en": "Namangan region"},
    {"code": "06", "uz": "Samarqand viloyati",        "ru": "Самаркандская область",    "en": "Samarkand region"},
    {"code": "07", "uz": "Buxoro viloyati",           "ru": "Бухарская область",        "en": "Bukhara region"},
    {"code": "08", "uz": "Xorazm viloyati",           "ru": "Хорезмская область",       "en": "Khorezm region"},
    {"code": "09", "uz": "Surxondaryo viloyati",      "ru": "Сурхандарьинская область", "en": "Surkhandarya region"},
    {"code": "10", "uz": "Qashqadaryo viloyati",      "ru": "Кашкадарьинская область",  "en": "Kashkadarya region"},
    {"code": "11", "uz": "Jizzax viloyati",           "ru": "Джизакская область",       "en": "Jizzakh region"},
    {"code": "12", "uz": "Sirdaryo viloyati",         "ru": "Сырдарьинская область",    "en": "Syrdarya region"},
    {"code": "13", "uz": "Navoiy viloyati",           "ru": "Навоийская область",       "en": "Navoi region"},
    {"code": "14", "uz": "Qoraqalpogʻiston Respublikasi", "ru": "Республика Каракалпакстан", "en": "Republic of Karakalpakstan"},
]

#: Saytdagi ro'yxatlar tartibi: Toshkent shahri va viloyati, Farg'ona vodiysi,
#: so'ng markaziy va janubiy viloyatlar, oxirida Xorazm va Qoraqalpog'iston.
#: Kodlar o'zgarmaydi — faqat ko'rsatish tartibi.
DISPLAY_ORDER = ["01", "02", "03", "04", "05", "12", "11", "06", "10", "09", "07", "13", "08", "14"]

REGIONS.sort(key=lambda region: DISPLAY_ORDER.index(region["code"]))

REGION_BY_CODE = {r["code"]: r for r in REGIONS}


def region_order(code: str | None) -> int:
    """Hudud kodining ko'rsatish tartibidagi o'rni (noma'lum kod — oxirida)."""
    try:
        return DISPLAY_ORDER.index(str(code or "").zfill(2))
    except ValueError:
        return len(DISPLAY_ORDER)


def region_name(code: str | None, lang: str = "uz") -> str | None:
    if not code:
        return None
    region = REGION_BY_CODE.get(str(code).zfill(2))
    return region.get(lang, region["uz"]) if region else None


def _normalize_name(value: str) -> str:
    text = (value or "").strip().lower()
    for char in ("ʻ", "ʼ", "'", "`", "´", "‘", "’"):
        text = text.replace(char, "")
    text = " ".join(text.split())
    for suffix in (" viloyati", " respublikasi"):
        if text.endswith(suffix):
            text = text[: -len(suffix)]
    return text


#: Normallashtirilgan o'zbekcha nom → kod («toshkent shahri» → «01», «andijon» → «03»)
_CODE_BY_NAME = {_normalize_name(region["uz"]): region["code"] for region in REGIONS}


def code_by_name(value: str | None) -> str | None:
    """Botdagi kabi erkin yozilgan hudud nomidan kodni topadi.

    «Andijon», «Andijon viloyati», «Farg'ona», «Qoraqalpog'iston» yoki «03» —
    hammasi to'g'ri aniqlanadi. Topilmasa `None`.
    """
    if not value:
        return None
    raw = str(value).strip()
    if raw.isdigit() and raw.zfill(2) in REGION_BY_CODE:
        return raw.zfill(2)
    return _CODE_BY_NAME.get(_normalize_name(raw))
