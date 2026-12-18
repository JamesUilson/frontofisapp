"""Topshiriqlarning mavzu bo'yicha toifalari.

Nomlar interfeysda uch tilda ko'rsatiladi (`taskCategories.*` kalitlari),
bu yerda faqat kalitlar va o'zbekcha nomi — loglar va xabarlar uchun.
"""
from __future__ import annotations

CATEGORIES: dict[str, str] = {
    "narkotika": "Giyohvandlikka qarshi kurash",
    "qurol": "O'qotar qurollar xavfi",
    "kiber": "Kiberxavfsizlik",
    "firibgarlik": "Firibgarlik profilaktikasi",
    "huquqbuzarlik": "Huquqbuzarliklar profilaktikasi",
    "odam_savdosi": "Odam savdosiga qarshi",
    "tadbir": "Tadbir va uchrashuvlar",
    "targibot": "Targ'ibot va media",
    "talim": "O'quv va trening",
    "volontyor": "Volontyorlik va ijtimoiy yordam",
    "hisobot": "Hisobot va hujjatlar",
    "other": "Boshqa",
}

#: Pydantic sxemalari uchun tekshiruv qolipi
PATTERN = "^(" + "|".join(CATEGORIES) + ")$"


def label(key: str | None) -> str:
    return CATEGORIES.get(key or "other", CATEGORIES["other"])
