"""Interaktiv kurs mashqlari: baholash, to'g'ri javob matni, tekshiruv va yashirish.

Mashq turlari (JSON):

  mcq    {id, type, prompt, options:[...], answer: <indeks>, explain}
  tf     {id, type, prompt, answer: true|false, explain}
  match  {id, type, prompt, pairs: [[chap, o'ng], ...], explain}
  order  {id, type, prompt, items: [to'g'ri tartibda], explain}
  fill   {id, type, prompt, text: "... ___ ...", options:[...], answer:[...], explain}
  input  {id, type, prompt, answers:[...], patterns?:[regex], placeholder?, hint?, explain}
  spot   {id, type, prompt, segments:[{t, flag?}], explain}
         — vaziyatdagi huquqbuzarlik belgilarini topish: `flag` qo'yilgan
           bo'laklarning hammasi (va faqat ular) belgilanishi kerak

Brauzer ham xuddi shu qoidalar bilan tekshiradi (`frontend/src/lib/learnGrade.ts`),
server esa natija, yulduz va sertifikatni o'zi qayta hisoblaydi.
"""
from __future__ import annotations

import random
import re
import unicodedata
from typing import Any

TYPES = ("mcq", "tf", "match", "order", "fill", "input", "spot")
APOSTROPHES = "‘’ʻʼ`´'"


def norm(value: Any) -> str:
    """Yozma javobni solishtirish uchun: kichik harf, apostroflar bir xil, bo'shliqlar bitta."""
    text = unicodedata.normalize("NFC", str(value or "")).strip().lower()
    for ch in APOSTROPHES:
        text = text.replace(ch, "'")
    text = re.sub(r"\s+", " ", text)
    return text.strip(" .!?,;:\"")


def _as_pairs(value: Any) -> dict[str, str] | None:
    if isinstance(value, dict):
        return {str(k): str(v) for k, v in value.items()}
    if isinstance(value, list):
        out: dict[str, str] = {}
        for item in value:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                return None
            out[str(item[0])] = str(item[1])
        return out
    return None


def grade(ex: dict, value: Any) -> bool:
    """Javob to'g'rimi. Noto'g'ri shakldagi javob — xato (istisno ko'tarmaydi)."""
    kind = ex.get("type")
    try:
        if kind == "mcq":
            return value is not None and value != "" and int(value) == int(ex["answer"])
        if kind == "tf":
            if isinstance(value, str):
                # Faqat aniq qiymatlar; boshqa matn — noto'g'ri javob
                value = {"true": True, "1": True, "ha": True, "false": False, "0": False, "yo'q": False}.get(value.strip().lower())
            return isinstance(value, bool) and value == bool(ex["answer"])
        if kind == "match":
            pairs = _as_pairs(value)
            if pairs is None:
                return False
            expected = {str(left): str(right) for left, right in ex["pairs"]}
            return pairs == expected
        if kind == "order":
            return isinstance(value, list) and [str(v) for v in value] == [str(v) for v in ex["items"]]
        if kind == "fill":
            if not isinstance(value, list) or len(value) != len(ex["answer"]):
                return False
            return all(norm(a) == norm(b) for a, b in zip(value, ex["answer"]))
        if kind == "input":
            given = norm(value)
            if not given:
                return False
            if any(given == norm(answer) for answer in ex.get("answers", [])):
                return True
            return any(re.fullmatch(pattern, given) for pattern in ex.get("patterns", []) or [])
        if kind == "spot":
            if not isinstance(value, list):
                return False
            chosen = {int(v) for v in value}
            flagged = {i for i, seg in enumerate(ex["segments"]) if seg.get("flag")}
            return chosen == flagged
    except (KeyError, TypeError, ValueError, re.error):
        return False
    return False


def correct_text(ex: dict) -> str:
    """Xato javobdan keyin ko'rsatiladigan to'g'ri javob."""
    kind = ex.get("type")
    if kind == "mcq":
        return str(ex["options"][int(ex["answer"])])
    if kind == "tf":
        return "To'g'ri" if ex["answer"] else "Noto'g'ri"
    if kind == "match":
        return "; ".join(f"{left} — {right}" for left, right in ex["pairs"])
    if kind == "order":
        return " → ".join(ex["items"])
    if kind == "fill":
        parts = ex["text"].split("___")
        out = parts[0]
        for index, word in enumerate(ex["answer"]):
            out += f"**{word}**" + (parts[index + 1] if index + 1 < len(parts) else "")
        return out
    if kind == "input":
        return str((ex.get("answers") or [""])[0])
    if kind == "spot":
        return "; ".join(f"«{seg['t'].strip()}» — {seg['flag']}" for seg in ex["segments"] if seg.get("flag"))
    return ""


def validate(ex: Any, seen: set[str] | None = None) -> list[str]:
    """Kontent tekshiruvi (admin saqlashda va boshlang'ich kontentda)."""
    errors: list[str] = []
    if not isinstance(ex, dict):
        return ["Mashq obyekt bo'lishi kerak"]
    ident = str(ex.get("id") or "").strip()
    label = ident or "?"
    if not ident:
        errors.append("Mashq «id» si yo'q")
    elif seen is not None:
        if ident in seen:
            errors.append(f"{label}: «id» takrorlangan")
        seen.add(ident)
    kind = ex.get("type")
    if kind not in TYPES:
        return errors + [f"{label}: noma'lum tur «{kind}»"]
    if not str(ex.get("prompt") or "").strip():
        errors.append(f"{label}: savol matni (prompt) bo'sh")
    if not str(ex.get("explain") or "").strip():
        errors.append(f"{label}: tushuntirish (explain) yozilmagan")

    def need(cond: bool, message: str) -> None:
        if not cond:
            errors.append(f"{label}: {message}")

    if kind == "mcq":
        options = ex.get("options")
        need(isinstance(options, list) and 2 <= len(options) <= 6, "2–6 ta variant bo'lishi kerak")
        need(isinstance(ex.get("answer"), int) and isinstance(options, list) and 0 <= ex["answer"] < len(options),
             "to'g'ri javob indeksi noto'g'ri")
    elif kind == "tf":
        need(isinstance(ex.get("answer"), bool), "answer true yoki false bo'lishi kerak")
    elif kind == "match":
        pairs = ex.get("pairs")
        need(isinstance(pairs, list) and 3 <= len(pairs) <= 6 and all(isinstance(p, list) and len(p) == 2 for p in pairs),
             "3–6 juft kerak")
        if isinstance(pairs, list):
            lefts = [str(p[0]) for p in pairs if isinstance(p, list) and p]
            rights = [str(p[1]) for p in pairs if isinstance(p, list) and len(p) == 2]
            need(len(set(lefts)) == len(lefts) and len(set(rights)) == len(rights), "juftlar takrorlanmasin")
    elif kind == "order":
        items = ex.get("items")
        need(isinstance(items, list) and 3 <= len(items) <= 7 and len(set(map(str, items))) == len(items),
             "3–7 ta takrorlanmas element kerak")
    elif kind == "fill":
        text = str(ex.get("text") or "")
        answer = ex.get("answer")
        options = ex.get("options")
        need(text.count("___") >= 1, "matnda kamida bitta «___» bo'lishi kerak")
        need(isinstance(answer, list) and len(answer) == text.count("___"), "har bir «___» uchun javob kerak")
        need(isinstance(options, list) and isinstance(answer, list) and all(a in options for a in answer),
             "javoblar variantlar ichida bo'lishi kerak")
    elif kind == "input":
        need(isinstance(ex.get("answers"), list) and len(ex["answers"]) >= 1, "kamida bitta qabul qilinadigan javob kerak")
        for pattern in ex.get("patterns") or []:
            try:
                re.compile(pattern)
            except re.error:
                errors.append(f"{label}: regex xato: {pattern}")
    elif kind == "spot":
        segments = ex.get("segments")
        need(isinstance(segments, list) and len(segments) >= 3, "kamida 3 bo'lak kerak")
        if isinstance(segments, list):
            flags = [s for s in segments if isinstance(s, dict) and s.get("flag")]
            need(1 <= len(flags) <= 5, "1–5 ta belgilanadigan bo'lak (flag) kerak")
            need(all(isinstance(s, dict) and str(s.get("t") or "") for s in segments), "bo'lak matni bo'sh")
    return errors


def public(ex: dict, rng: random.Random | None = None) -> dict:
    """Imtihon uchun: to'g'ri javoblar olib tashlanadi, tartib aralashtiriladi."""
    rng = rng or random.Random()
    kind = ex.get("type")
    out = {key: ex[key] for key in ("id", "type", "prompt", "placeholder", "hint") if key in ex}
    if kind == "mcq":
        out["options"] = list(ex["options"])
    elif kind == "match":
        lefts = [p[0] for p in ex["pairs"]]
        rights = [p[1] for p in ex["pairs"]]
        rng.shuffle(lefts)
        rng.shuffle(rights)
        out["left"] = lefts
        out["right"] = rights
    elif kind == "order":
        items = list(ex["items"])
        while len(items) > 1 and items == ex["items"]:
            rng.shuffle(items)
        out["items"] = items
    elif kind == "fill":
        out["text"] = ex["text"]
        options = list(ex["options"])
        rng.shuffle(options)
        out["options"] = options
    elif kind == "spot":
        out["segments"] = [{"t": seg["t"]} for seg in ex["segments"]]
        out["flags"] = sum(1 for seg in ex["segments"] if seg.get("flag"))
    return out
