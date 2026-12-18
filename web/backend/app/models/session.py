"""Kirish seanslari — «Faol seanslar» bo'limi uchun.

Har bir kirish (parol yoki Telegram orqali) alohida seans yaratadi. Access
va refresh tokenlar seans ID'sini (`sid`) olib yuradi: seans yakunlansa,
o'sha qurilmadagi tokenlar darhol yaroqsiz bo'ladi.
"""
from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    #: Tokenga yoziladigan tasodifiy identifikator
    sid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    #: Refresh token muddati — har yangilanishda uzayadi
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(512))
    #: password | telegram
    method: Mapped[str | None] = mapped_column(String(16))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    #: logout | revoked | password | admin | reuse
    revoked_reason: Mapped[str | None] = mapped_column(String(32))
    #: Hozir amal qilayotgan refresh tokenning identifikatori (jti). Token har
    #: yangilanishda almashadi; eskisi qayta kelsa — o'g'irlangan deb seans yopiladi
    refresh_jti: Mapped[str | None] = mapped_column(String(64))
