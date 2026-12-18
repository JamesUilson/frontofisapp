"""Tadbirlarga ro'yxatdan o'tish (volontyorlar) va bedjiklar.

• `EventForm`        — tadbirning ro'yxatdan o'tish sozlamalari: ochiq/yopiq,
                       muddat, joylar soni va (ixtiyoriy) savollar — Google
                       Forms kabi. Savollar bo'lmasa — to'g'ridan-to'g'ri ariza.
• `EventApplication` — ariza. Saytga kirmagan odam ham topshira oladi;
                       ariza raqami va telefon orqali holatini tekshiradi.
                       Tasdiqlangach bedjik raqami (VL-0001) beriladi.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class EventForm(Base):
    __tablename__ = "event_forms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    is_open: Mapped[bool] = mapped_column(Boolean, default=False)
    #: direct — faqat shaxsiy ma'lumotlar; form — qo'shimcha savollar bilan
    mode: Mapped[str] = mapped_column(String(16), default="direct")
    intro: Mapped[str | None] = mapped_column(Text)
    #: Ariza qabul qilishning oxirgi muddati
    deadline: Mapped[datetime | None] = mapped_column(DateTime)
    #: Joylar soni (tasdiqlanganlar bo'yicha); bo'sh — cheklanmagan
    capacity: Mapped[int | None] = mapped_column(Integer)
    #: Arizalar avtomatik tasdiqlansinmi
    auto_approve: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Tasdiqlanganlarga bedjik beriladimi
    badge_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    #: Bedjikdagi sana matni (bo'sh — tadbir sanasidan avtomatik)
    badge_date: Mapped[str | None] = mapped_column(String(64))
    #: Bedjik shabloni: fold — buklama (yo'riqnoma bilan), sheet — old va orqa
    #: bitta varaqda (yo'riqnomasiz), duplex — ikki tomonlama chop etish
    badge_layout: Mapped[str | None] = mapped_column(String(16), default="fold")
    #: Savollar (JSON ro'yxat)
    questions: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_by: Mapped[str | None] = mapped_column(String(64))


class EventApplication(Base):
    __tablename__ = "event_applications"
    __table_args__ = (UniqueConstraint("event_id", "phone_key", name="uq_event_application_phone"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(Integer, index=True)
    #: Ariza raqami — holatni tekshirish uchun (masalan, «A7K3M9»)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    #: Familiya bo'lmasligi mumkin — unda bedjikda «Ism Otasining ismi» yoziladi
    last_name: Mapped[str | None] = mapped_column(String(120))
    first_name: Mapped[str] = mapped_column(String(120))
    middle_name: Mapped[str | None] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(32))
    #: Faqat raqamlar (oxirgi 9 ta) — takroriy arizani aniqlash uchun
    phone_key: Mapped[str] = mapped_column(String(16), index=True)
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)
    #: Savollarga javoblar (JSON: {savol_id: javob})
    answers: Mapped[str | None] = mapped_column(Text)
    #: pending | approved | rejected
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    reject_reason: Mapped[str | None] = mapped_column(String(500))
    #: Tasdiqlangach beriladigan tartib raqami → «VL-0001»
    badge_no: Mapped[int | None] = mapped_column(Integer, unique=True, index=True)
    #: Saytga kirgan holda topshirilgan bo'lsa
    user_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(64))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    ip: Mapped[str | None] = mapped_column(String(64))
