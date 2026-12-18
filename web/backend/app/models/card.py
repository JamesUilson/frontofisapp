"""A'zolik guvohnomasi — sayt va bot uchun yagona manba.

Ilgari guvohnoma faqat botda berilardi: ro'yxatga qo'shish, telefon
tasdiqlash, alohida raqam kiritish. Endi tartib sodda:

    saytda koordinator bo'lsa → guvohnoma avtomatik rasmiylashtiriladi

Rasm (3×4) yuklangach guvohnomaning old tomoni to'liq chiziladi. Botdagi
eski guvohnomalar (`bot.membership_cards`) o'z raqami bilan saqlanib qoladi
va tekshiruvda topilaveradi.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class MemberCard(Base):
    __tablename__ = "member_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    #: Egasi — sayt hisobi (users.user_id)
    user_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)

    #: Guvohnoma raqami: hudud kodi (2) + 4 xonali raqam, masalan «030147»
    card_id: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    #: Seriya — raqamning oxirgi 4 xonasi (botdagi tartib saqlanadi)
    serial: Mapped[str | None] = mapped_column(String(16))

    last_name: Mapped[str | None] = mapped_column(String(128))
    first_name: Mapped[str | None] = mapped_column(String(128))
    middle_name: Mapped[str | None] = mapped_column(String(128))

    region_code: Mapped[str | None] = mapped_column(String(8), index=True)
    region: Mapped[str | None] = mapped_column(String(128))
    position: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(32))

    issued_date: Mapped[str | None] = mapped_column(String(16))     # dd.mm.yyyy
    expires_date: Mapped[str | None] = mapped_column(String(16))

    #: Rotatsiyada tushirilganda guvohnoma muzlatiladi (o'chirilmaydi)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    revoked_reason: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
