"""Parol hashlash va JWT tokenlar.

Eski Flask ilovasidagi parollar Werkzeug formatida saqlangan
(pbkdf2:sha256$..., scrypt:...). Shuning uchun tekshirish ham,
yangi hash yaratish ham Werkzeug orqali amalga oshiriladi —
mavjud foydalanuvchilar eski parollari bilan kira oladi.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from jose import JWTError, jwt
from werkzeug.security import check_password_hash, generate_password_hash

from app.core.config import settings

TokenType = Literal["access", "refresh"]


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)


def verify_password(plain: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    try:
        return check_password_hash(hashed, plain)
    except Exception:
        # Baza ichida hashlanmagan (ochiq) parol qolgan bo'lsa
        return hashed == plain


def _create_token(subject: str, token_type: TokenType, expires: timedelta, extra: dict | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires).timestamp()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


#: Bosh administrator boshqa foydalanuvchi nomidan kirgandagi sessiya muddati
IMPERSONATION_MINUTES = 120


def create_access_token(
    subject: str, role: str, impersonator: str | None = None, sid: str | None = None
) -> str:
    """`sid` — kirish seansi (user_sessions.sid); seans yakunlansa token ham yaroqsiz."""
    extra: dict[str, Any] = {"role": role}
    minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
    if impersonator:
        extra["imp"] = impersonator
        minutes = min(minutes, IMPERSONATION_MINUTES)
    if sid:
        extra["sid"] = sid
    return _create_token(subject, "access", timedelta(minutes=minutes), extra)


def create_refresh_token(
    subject: str, impersonator: str | None = None, sid: str | None = None, jti: str | None = None
) -> str:
    """Refresh token. `jti` — bir martalik identifikator: token ishlatilgach
    yangisi beriladi, eskisi qayta qabul qilinmaydi (seansda saqlanadi)."""
    if impersonator:
        # Kuzatuv sessiyasi qisqa — muddat tugagach administrator o'z hisobiga qaytadi
        return _create_token(
            subject, "refresh", timedelta(minutes=IMPERSONATION_MINUTES), {"imp": impersonator}
        )
    return _create_token(
        subject,
        "refresh",
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        {key: value for key, value in (("sid", sid), ("jti", jti)) if value} or None,
    )


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


def generate_password(length: int = 10) -> str:
    """Admin foydalanuvchi yaratganda beriladigan tasodifiy parol."""
    import secrets
    import string

    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))
