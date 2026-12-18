"""Sektorlar: A — oliy ta'lim muassasalari (OTM), B — tumanlar (shaharlar).

Har bir viloyatda OTMlar va tumanlar ro'yxati yuritiladi. Har bir birlikka
(OTM yoki tuman) bitta sektor koordinatori biriktiriladi:

  • Sektor A koordinatori — OTM bo'yicha
  • Sektor B koordinatori — tuman bo'yicha

Viloyat darajasida har sektorning muvofiqlashtiruvchisi, respublika
darajasida esa har sektorning rahbari bo'ladi. Sektor xodimlarining
ism-familiyasi saytda ko'rsatilmaydi — faqat birlik nomi va statistika.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class SectorKind:
    OTM = "otm"            # Sektor A
    DISTRICT = "district"  # Sektor B
    ALL = (OTM, DISTRICT)

    #: Sektor harfi → birlik turi
    BY_SECTOR = {"A": OTM, "B": DISTRICT}


class SectorUnit(Base):
    """OTM yoki tuman (shahar)."""

    __tablename__ = "sector_units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)
    region_code: Mapped[str] = mapped_column(String(8), index=True)
    name_uz: Mapped[str] = mapped_column(String(255))
    name_ru: Mapped[str | None] = mapped_column(String(255))
    name_en: Mapped[str | None] = mapped_column(String(255))
    #: Qisqa nomi (masalan, «TATU»)
    short_name: Mapped[str | None] = mapped_column(String(64))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
