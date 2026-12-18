"""Tumanlar xaritasi: SVG shakllarni bazadagi Sektor B tumanlariga bog'lash.

Shakllar `app/data/district_shapes.json` da (har viloyat o'z koordinatalarida:
`viewBox` + tumanlar `[{name, d}]`). Bazadagi tuman nomlari boshqaruv panelidan
o'zgartirilishi mumkin, shuning uchun bog'lash nom bo'yicha — yozilishdagi
farqlarga chidamli (x/h, apostroflar, «Qaraoʻzak»/«Qoraoʻzak» kabi) va
tuman/shahar turini hisobga oladi.
"""
from __future__ import annotations

import difflib
import json
import re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "district_shapes.json"

#: Eski yoki boshqacha nomlar → bazadagi nom kaliti (canon)
ALIASES: dict[str, dict[str, str]] = {
    "03": {"boz": "boston"},  # Boʻz tumani → Boʻston tumani (2016-yilda qayta nomlangan)
}
THRESHOLD = 0.72


@lru_cache(maxsize=1)
def shapes() -> dict[str, dict]:
    if not DATA.exists():
        return {}
    return json.loads(DATA.read_text(encoding="utf-8"))


def canon(name: str | None) -> tuple[str, str]:
    """(tur, kalit): tur — «tumani» yoki «shahri»; kalit — solishtirish uchun."""
    text = (name or "").lower().strip()
    text = re.sub(r"[ʻʼ'`’‘]", "", text)
    words = text.split()
    kind = "shahri" if words and words[-1] in ("shahri", "shahar", "sh.", "sh") else "tumani"
    if words and words[-1] in ("tumani", "tuman", "shahri", "shahar", "sh.", "sh", "t.", "t"):
        words = words[:-1]
    key = "".join(words)
    key = key.replace("x", "h").replace("ye", "e")
    key = re.sub(r"[^a-z]", "", key)
    key = re.sub(r"(.)\1+", r"\1", key)
    return kind, key


def match(code: str, units: list) -> list[tuple[dict, object | None]]:
    """Viloyat shakllarini birliklarga bog'laydi: [(shakl, birlik | None)].

    Har bir birlik ko'pi bilan bitta shaklga beriladi; avval aniq mosliklar,
    so'ng eng o'xshashlari (≥ THRESHOLD).
    """
    region = shapes().get(code)
    if not region:
        return []
    aliases = ALIASES.get(code, {})
    unit_keys = [(unit, canon(unit.name_uz)) for unit in units]
    pairs: list[tuple[float, int, int]] = []
    for index, shape in enumerate(region["districts"]):
        kind, key = canon(shape["name"])
        key = aliases.get(key, key)
        for position, (unit, (unit_kind, unit_key)) in enumerate(unit_keys):
            if unit_kind != kind:
                continue
            score = 1.0 if key == unit_key else difflib.SequenceMatcher(None, key, unit_key).ratio()
            if score >= THRESHOLD:
                pairs.append((score, index, position))
    pairs.sort(reverse=True)
    taken_shapes: dict[int, int] = {}
    taken_units: set[int] = set()
    for score, index, position in pairs:
        if index in taken_shapes or position in taken_units:
            continue
        taken_shapes[index] = position
        taken_units.add(position)
    return [
        (shape, units[taken_shapes[index]] if index in taken_shapes else None)
        for index, shape in enumerate(region["districts"])
    ]
