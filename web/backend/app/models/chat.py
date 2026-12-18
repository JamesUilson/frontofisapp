"""Kabinet ichidagi chat: shaxsiy suhbatlar va guruhlar.

  • `direct` — ikki kishi o'rtasidagi suhbat (bir juftlik uchun bitta xona)
  • `group`  — rahbar ochgan guruh (a'zolarini o'zi tanlaydi)
  • `region` — hudud jamoasi guruhi: hududdagi xodimlar avtomatik qo'shiladi
  • `unit`   — OTM yoki tuman jamoasi guruhi (Sektor A/B): avtomatik
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ChatKind:
    DIRECT = "direct"
    GROUP = "group"
    REGION = "region"
    UNIT = "unit"
    AUTO = (REGION, UNIT)


class ChatRoom(Base):
    __tablename__ = "chat_rooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)
    title: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    #: Avtomatik guruhlar kaliti: "region:03", "unit:12"; shaxsiy: "dm:a|b"
    key: Mapped[str | None] = mapped_column(String(160), unique=True, index=True)
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)
    created_by: Mapped[str | None] = mapped_column(String(64))
    #: Faqat adminlar yoza oladi (e'lonlar kanali kabi)
    admins_only: Mapped[bool] = mapped_column(Boolean, default=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ChatMember(Base):
    __tablename__ = "chat_members"
    __table_args__ = (UniqueConstraint("room_id", "user_id", name="uq_chat_member"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    #: owner | admin | member
    role: Mapped[str] = mapped_column(String(16), default="member")
    #: Oxirgi o'qilgan xabar ID si — o'qilmaganlar soni shundan hisoblanadi
    last_read_id: Mapped[int] = mapped_column(Integer, default=0)
    muted: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Avtomatik guruhdan chiqib ketgan (hududi o'zgargan) — tarix saqlanadi
    left_at: Mapped[datetime | None] = mapped_column(DateTime)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(Integer, index=True)
    sender_id: Mapped[str] = mapped_column(String(64), index=True)
    body: Mapped[str | None] = mapped_column(Text)
    attachment: Mapped[str | None] = mapped_column(String(255))
    attachment_name: Mapped[str | None] = mapped_column(String(255))
    attachment_size: Mapped[int | None] = mapped_column(Integer)
    reply_to_id: Mapped[int | None] = mapped_column(Integer)
    #: system — «X guruhga qo'shildi» kabi xizmat xabarlari
    kind: Mapped[str] = mapped_column(String(16), default="text")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
