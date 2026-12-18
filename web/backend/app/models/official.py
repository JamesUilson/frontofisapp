"""Rasmiy hujjatlar: arizalar va hisobot blankalari.

Har bir tasdiqlangan hujjatga ijro.gov.uz tartibidagi rekvizitlar beriladi:

  • hujjat raqami — «4-10-21-6941» ko'rinishida
  • tasdiq kodi — «VD22456641»; QR kod shu kod bo'yicha tekshiriladi
  • imzolagan rahbar va imzo sanasi

Hujjat `/verify/{kod}` manzilida har kim tomonidan tekshirilishi mumkin.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class OfficialDocument(Base):
    """Koordinator yuborgan ariza yoki rasmiylashtirilgan hisobot."""

    __tablename__ = "official_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    #: ariza | hisobot | taqdimnoma | boshqa
    kind: Mapped[str] = mapped_column(String(32), default="ariza", index=True)
    #: Hujjatni yuborgan foydalanuvchi
    user_id: Mapped[str] = mapped_column(String(64), index=True)

    subject: Mapped[str] = mapped_column(String(500))
    body: Mapped[str | None] = mapped_column(Text)
    #: Kimga yo'llangani («Yoshlar ishlari agentligi», «Bosh koordinator»…)
    recipient: Mapped[str | None] = mapped_column(String(255))
    #: Biriktirilgan fayl
    file_path: Mapped[str | None] = mapped_column(String(500))
    #: Hisobot blankasi bo'lsa — qaysi hisobotga tegishli
    report_id: Mapped[int | None] = mapped_column(Integer, index=True)

    #: pending — ko'rib chiqilmoqda, approved — tasdiqlangan, rejected — rad etilgan
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    decision_note: Mapped[str | None] = mapped_column(Text)

    #: Tasdiqlangandan keyin beriladigan rekvizitlar
    doc_number: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    verify_code: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    signed_by: Mapped[str | None] = mapped_column(String(64))
    signed_name: Mapped[str | None] = mapped_column(String(255))
    signed_position: Mapped[str | None] = mapped_column(String(255))
    signed_phone: Mapped[str | None] = mapped_column(String(64))
    signed_at: Mapped[datetime | None] = mapped_column(DateTime)

    #: Ijrochi (hujjat pastida ko'rsatiladi)
    executor_name: Mapped[str | None] = mapped_column(String(255))
    executor_phone: Mapped[str | None] = mapped_column(String(64))

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class AgencyReport(Base):
    """Bosh administrator nazorat organiga topshiradigan oylik hisobot.

    Hisobot tizimdagi ko'rsatkichlar bilan birga yuboriladi (`snapshot`),
    shuning uchun agentlik keyinchalik ham o'sha oydagi holatni ko'ra oladi.
    Nazorat organi hisobotni qabul qiladi yoki izoh bilan qaytaradi.
    """

    __tablename__ = "agency_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    #: «2026-09» ko'rinishida
    month: Mapped[str] = mapped_column(String(7), index=True)
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str | None] = mapped_column(Text)
    file_path: Mapped[str | None] = mapped_column(String(500))

    #: Yuborilgan paytdagi ko'rsatkichlar (JSON matn)
    snapshot: Mapped[str | None] = mapped_column(Text)

    #: sent — yuborildi, accepted — qabul qilindi, returned — qaytarildi
    status: Mapped[str] = mapped_column(String(16), default="sent", index=True)
    agency_note: Mapped[str | None] = mapped_column(Text)

    sent_by: Mapped[str] = mapped_column(String(64), index=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reviewed_by: Mapped[str | None] = mapped_column(String(64))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)


class PublicReport(Base):
    """Saytdagi «Hisobotlar» bo'limida e'lon qilinadigan davriy hisobot.

    Ikki manbadan keladi:
      • manual — matbuot xizmati yoki bosh administrator o'zi joylaydi
      • agency — nazorat organi qabul qilgan oylik hisobot avtomatik e'lon qilinadi
    """

    __tablename__ = "public_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title_uz: Mapped[str] = mapped_column(String(500))
    title_ru: Mapped[str | None] = mapped_column(String(500))
    title_en: Mapped[str | None] = mapped_column(String(500))
    #: Davr: «2026-09» yoki erkin matn («2026-yil III chorak»)
    period: Mapped[str | None] = mapped_column(String(64), index=True)
    summary_uz: Mapped[str | None] = mapped_column(Text)
    summary_ru: Mapped[str | None] = mapped_column(Text)
    summary_en: Mapped[str | None] = mapped_column(Text)
    file_path: Mapped[str | None] = mapped_column(String(500))
    #: Asosiy ko'rsatkichlar (JSON matn)
    stats: Mapped[str | None] = mapped_column(Text)

    source: Mapped[str] = mapped_column(String(16), default="manual", index=True)
    agency_report_id: Mapped[int | None] = mapped_column(Integer, index=True)

    is_published: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TopAward(Base):
    """«Oyning eng faol koordinatori» sertifikati.

    Matbuot xizmati e'lonni tasdiqlaganda (`/admin/top-coordinators/announce`)
    ro'yxatdagi har bir koordinatorga beriladi. Koordinator kabinetga kirganda
    sertifikat animatsiya bilan ko'rsatiladi; kodi bo'yicha `/verify` da
    tekshiriladi.
    """

    __tablename__ = "top_awards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    month: Mapped[str] = mapped_column(String(7), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    rank: Mapped[int] = mapped_column(Integer, default=1)
    #: Tekshiruv kodi: «FK» + 8 raqam
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    #: E'lon paytidagi ma'lumot (keyin ism yoki hudud o'zgarsa ham sertifikat o'zgarmaydi)
    full_name: Mapped[str | None] = mapped_column(String(255))
    region: Mapped[str | None] = mapped_column(String(128))
    announced_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    #: Koordinator sertifikatni kabinetda ko'rgan vaqt
    seen_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: E'lon paytidagi sertifikat matnlari (JSON) — shablon keyin o'zgarsa ham saqlanadi
    template: Mapped[str | None] = mapped_column(Text)
