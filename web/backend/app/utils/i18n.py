"""Ko'p tilli maydonlar bilan ishlash yordamchilari."""
from typing import Any

FALLBACK_ORDER = {"uz": ["uz", "ru", "en"], "ru": ["ru", "uz", "en"], "en": ["en", "uz", "ru"]}


def pick(obj: Any, field: str, lang: str = "uz") -> str | None:
    """News.title_ru bo'sh bo'lsa title_uz ni qaytaradi."""
    for code in FALLBACK_ORDER.get(lang, FALLBACK_ORDER["uz"]):
        value = getattr(obj, f"{field}_{code}", None)
        if value:
            return value
    return None


def localize(obj: Any, fields: list[str], lang: str = "uz") -> dict:
    return {field: pick(obj, field, lang) for field in fields}
