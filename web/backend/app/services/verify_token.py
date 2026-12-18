"""Ochiq tekshiruv (/verify) uchun imzolangan kodlar.

Guvohnoma raqami (login) va volontyor bedjigi (VL-0001) ketma-ket raqamlar —
ularni terib chiqib, hammaning ma'lumotini yig'ib olish mumkin edi.
Shu sababli QR kodga raqam bilan birga **imzo** qo'yiladi:

    https://frontofis.uz/verify/1125.K7Q2M9XA4BCD

Imzo SECRET_KEY asosida hisoblanadi, uni taxmin qilib bo'lmaydi. Imzosiz
(faqat raqam) so'rovga qisqartirilgan javob beriladi: haqiqiyligi va
ismning bosh harflari — lavozim, hudud, seriya ko'rsatilmaydi.
"""
from __future__ import annotations

import base64
import hashlib
import hmac

from app.core.config import settings

SEPARATOR = "."
SIG_LENGTH = 12          # base32 → 60 bit


def _sig(kind: str, value: str) -> str:
    mac = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        f"verify:{kind}:{value.upper()}".encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b32encode(mac).decode("ascii")[:SIG_LENGTH]


def sign(kind: str, value: str) -> str:
    """«1125» → «1125.K7Q2M9XA4BCD»."""
    return f"{value}{SEPARATOR}{_sig(kind, value)}"


def split(code: str) -> tuple[str, str | None]:
    """Koddan qiymat va imzoni ajratadi (imzo bo'lmasa — None)."""
    value = (code or "").strip()
    if SEPARATOR in value:
        head, _, tail = value.rpartition(SEPARATOR)
        tail = tail.strip().upper()
        if head and len(tail) == SIG_LENGTH and tail.isalnum():
            return head.strip(), tail
    return value, None


def check(kind: str, value: str, signature: str | None) -> bool:
    if not signature or not value:
        return False
    return hmac.compare_digest(_sig(kind, value), signature.upper())


def mask_name(full_name: str | None) -> str | None:
    """«Eshquvvatova Iroda Anvarovna» → «Iroda E.»."""
    parts = [part for part in (full_name or "").split() if part]
    if not parts:
        return None
    if len(parts) == 1:
        return f"{parts[0][0]}."
    last, first = parts[0], parts[1]
    return f"{first} {last[0]}."
