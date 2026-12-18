"""Sektor A/B oylik hisobotlari va KPI'lar.

• `SectorKpi`    — oylik ko'rsatkichlar (KPI). Bosh muvofiqlashtiruvchi har
                   oy o'z sektori uchun kiritadi; kiritilmasa o'tgan oyniki
                   avtomatik ko'chadi. Har KPI kimga tegishli ekani
                   `audience` da: all | coord | chief | lead.
• `SectorReport` — shablon asosidagi hisobot: har KPI bo'yicha bajarilgan
                   son, rasmlar va izohlar. Tizim undan rasmiy Word hujjat
                   yasaydi. Hisobot zanjir bo'ylab ko'tariladi:

      koordinator → sektor bosh koordinatori (baholaydi)
      sektor bosh koordinatori → viloyat muvofiqlashtiruvchisi (baholaydi)
                                → bosh muvofiqlashtiruvchi (tasdiqlaydi)
      viloyat muvofiqlashtiruvchisi → bosh muvofiqlashtiruvchi (baholaydi)
      bosh muvofiqlashtiruvchi → bosh administrator (baholaydi)

  Tasdiqlangan hisobotni bosh administrator ko'radi, hudud administratori
  (viloyat bosh koordinatori) esa o'z hududidagilarini faqat ko'radi.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class SectorKpi(Base):
    __tablename__ = "sector_kpis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sector: Mapped[str] = mapped_column(String(1), index=True)
    month_year: Mapped[str] = mapped_column(String(7), index=True)
    #: all — hammaga; coord / chief / lead — faqat shu darajaga
    audience: Mapped[str] = mapped_column(String(16), default="all")
    title: Mapped[str] = mapped_column(String(255))
    #: Oylik reja (masalan, 4 ta tadbir)
    target: Mapped[int] = mapped_column(Integer, default=0)
    #: O'lchov birligi: «ta», «nafar», «%»
    unit_label: Mapped[str | None] = mapped_column(String(32))
    #: Qanday dalil kerakligi haqida qisqa yo'riqnoma
    hint: Mapped[str | None] = mapped_column(Text)
    #: Rasm talab qilinadimi (0/1)
    photo_required: Mapped[int] = mapped_column(Integer, default=1)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SectorReportStatus:
    PENDING = "pending"        # ko'rib chiqilmoqda (zanjirning qaysidir bosqichida)
    REVISION = "revision"      # muallifga qaytarildi
    APPROVED = "approved"      # zanjir yakunlandi
    REJECTED = "rejected"      # rad etildi — o'sha oy uchun qayta topshirish mumkin
    ALL = (PENDING, REVISION, APPROVED, REJECTED)


class SectorReport(Base):
    __tablename__ = "sector_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    sector: Mapped[str] = mapped_column(String(1), index=True)
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)
    unit_id: Mapped[int | None] = mapped_column(Integer, index=True)
    #: Topshirilgan paytdagi rol (keyin rol o'zgarsa ham zanjir buzilmaydi)
    author_role: Mapped[str] = mapped_column(String(32), index=True)
    #: Topshirilgan paytdagi lavozim
    author_position: Mapped[str | None] = mapped_column(String(255))
    month_year: Mapped[str] = mapped_column(String(7), index=True)

    #: KPI bo'yicha javoblar (JSON): [{kpi_id, title, target, unit_label,
    #: fact, note, photos: [{url, caption}]}]
    items: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    challenges: Mapped[str | None] = mapped_column(Text)
    suggestions: Mapped[str | None] = mapped_column(Text)
    #: Muallif o'zi yuklagan Word/PDF (ixtiyoriy)
    attachment: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str] = mapped_column(String(16), default=SectorReportStatus.PENDING, index=True)
    #: Hozir kim harakat qilishi kerak: chief | lead | head | admin | done
    stage: Mapped[str] = mapped_column(String(16), default="lead", index=True)
    #: Zanjir bosqichlari (JSON ro'yxat), masalan ["lead", "head"]
    chain: Mapped[str | None] = mapped_column(Text)
    #: Harakatlar tarixi (JSON): [{at, by, name, role, action, comment, score}]
    history: Mapped[str | None] = mapped_column(Text)

    #: Baho (4 mezon, har biri 0–5) — zanjirning birinchi bosqichida qo'yiladi
    faollik: Mapped[int | None] = mapped_column(Integer)
    tashabbus: Mapped[int | None] = mapped_column(Integer)
    intizom: Mapped[int | None] = mapped_column(Integer)
    tasir: Mapped[int | None] = mapped_column(Integer)
    score: Mapped[int | None] = mapped_column(Integer)
    rated_by: Mapped[str | None] = mapped_column(String(64))
    #: Oxirgi izoh (qaytarish/tasdiqlash sababi)
    review_comment: Mapped[str | None] = mapped_column(Text)

    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
