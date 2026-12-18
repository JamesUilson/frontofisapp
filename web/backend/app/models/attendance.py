"""Tadbir davomati: QR kod orqali kelganini tasdiqlash.

Koordinator tadbir yaratadi va ekranda QR kod ko'rsatadi. QR kod har 30
soniyada yangilanadi — shu sababli uni suratga olib boshqa joyga yuborib
bo'lmaydi. A'zo kabinetidagi skaner orqali kodni o'qiydi va davomati
qayd etiladi.
"""
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class AttendanceEvent(Base):
    __tablename__ = "attendance_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    #: Qisqa, takrorlanmas kod — QR ichida shu ishlatiladi
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    #: QR tokenini hisoblash uchun maxfiy kalit (tashqariga chiqmaydi)
    secret: Mapped[str] = mapped_column(String(64))

    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(255))
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)

    created_by: Mapped[str] = mapped_column(String(64), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime)

    #: Kelgan a'zoga beriladigan ball
    points: Mapped[int] = mapped_column(Integer, default=2)
    #: Skaner ochiqmi (koordinator tadbirni yopishi mumkin)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    #: Tadbir turi: event | raid | meeting
    event_type: Mapped[str] = mapped_column(String(32), default="event", index=True)

    # --- sertifikat ---
    #: Tadbir qatnashchilariga sertifikat beriladimi
    has_certificate: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Sertifikat shabloni (rasm) — faqat bosh koordinator yuklay oladi
    certificate_template: Mapped[str | None] = mapped_column(String(500))
    #: Hudud koordinatoriga shablon yuklashga ruxsat berilganmi
    certificate_allowed: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)

    check_in_at: Mapped[datetime | None] = mapped_column(DateTime)
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime)

    #: qr — a'zo o'zi skaner qilgan, manual — koordinator belgilagan
    method: Mapped[str] = mapped_column(String(16), default="qr")
    #: present | late | absent | excused
    status: Mapped[str] = mapped_column(String(16), default="present", index=True)
    marked_by: Mapped[str | None] = mapped_column(String(64))
    points_awarded: Mapped[float] = mapped_column(Float, default=0)
    note: Mapped[str | None] = mapped_column(Text)

    #: Berilgan sertifikat kodi (tekshirish uchun)
    cert_code: Mapped[str | None] = mapped_column(String(32), index=True)
    cert_issued_at: Mapped[datetime | None] = mapped_column(DateTime)

    #: Saytda hisobi bo'lmagan ishtirokchi (botdan kelgan mehmon):
    #: sertifikatdagi ism shu maydondan olinadi
    guest_name: Mapped[str | None] = mapped_column(String(255))
    guest_telegram_id: Mapped[int | None] = mapped_column(BigInteger, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CertificateRequest(Base):
    """Hudud koordinatorining sertifikat shabloni uchun ruxsat so'rovi.

    Shablonni faqat bosh koordinator (debugger) yuklay oladi. Hududiy
    koordinator tadbiriga sertifikat kerak bo'lsa — shu yerga so'rov qoldiradi.
    """
    __tablename__ = "certificate_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(Integer, index=True)
    event_code: Mapped[str] = mapped_column(String(16), index=True)
    requested_by: Mapped[str] = mapped_column(String(64), index=True)
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)

    comment: Mapped[str | None] = mapped_column(Text)
    #: pending | approved | rejected
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    decided_by: Mapped[str | None] = mapped_column(String(64))
    decision_note: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    #: Tasdiqlashda tanlangan shablon (certificate_templates.id)
    template_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class CertificateTemplate(Base):
    """Sertifikat shabloni — bosh koordinator yuklaydigan kutubxona.

    Tadbirga ruxsat berilganda aynan shu shablonlardan biri tanlanadi,
    shu sababli kim qaysi sertifikatni olayotgani oldindan ko'rinadi.
    """
    __tablename__ = "certificate_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(500))
    #: event | volunteer | test | other
    kind: Mapped[str] = mapped_column(String(32), default="event", index=True)
    #: site — saytdan yuklangan, bot — Telegram botdan olingan
    source: Mapped[str] = mapped_column(String(16), default="site", index=True)
    #: Botdagi aniq test uchun shablon (bo'sh bo'lsa — umumiy shablon)
    bot_test_id: Mapped[int | None] = mapped_column(Integer, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    #: Shu shablonning o'z ko'rinishi (matn joylashuvi, rang, shrift) — JSON.
    #: Bo'sh bo'lsa umumiy sozlama ishlatiladi.
    layout: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
