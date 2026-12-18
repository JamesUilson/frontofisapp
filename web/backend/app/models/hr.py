"""Kadrlar (HR) bo'limi: ogohlantirishlar, kadr so'rovlari va faollar peshtaxtasi.

Kadr so'rovi (`HrRequest`) — koordinatorni a'zolikka tushirish, almashtirish,
tiklash yoki tayinlash. Oqim:

  • taklif   — respublika koordinatori, hudud administratori yoki
               Yoshlar ishlari agentligi mas'ul xodimi yuboradi →
               `hr_review` (viloyat HR va respublika HR ko'radi)
  • viloyat HR o'zi boshlasa yoki taklifni ma'qullasa → `head_review`
               (respublika HR ruxsati kerak)
  • respublika HR (yoki bosh administrator) tasdiqlasa → amal bajariladi,
               holat `done`; rad etilsa — `rejected`

Respublika HR va bosh administrator amalni to'g'ridan-to'g'ri bajarishi
mumkin — tarix uchun u ham `done` holatidagi so'rov sifatida yoziladi.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class HrStage:
    HR_REVIEW = "hr_review"      # taklif: viloyat HR ko'rib chiqadi
    HEAD_REVIEW = "head_review"  # respublika HR ruxsatini kutmoqda
    DONE = "done"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    OPEN = (HR_REVIEW, HEAD_REVIEW)


class HrKind:
    DEMOTE = "demote"      # a'zolikka tushirish
    REPLACE = "replace"    # tushirib, o'rniga boshqa kishini tayinlash
    RESTORE = "restore"    # muzlatilgan hisobni avvalgi lavozimiga qaytarish
    APPOINT = "appoint"    # a'zoni bo'sh o'ringa tayinlash
    ALL = (DEMOTE, REPLACE, RESTORE, APPOINT)


class HrWarning(Base):
    """Koordinatorga berilgan ogohlantirish."""

    __tablename__ = "hr_warnings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)
    #: 1 — ogohlantirish, 2 — qattiq ogohlantirish, 3 — oxirgi ogohlantirish
    level: Mapped[int] = mapped_column(Integer, default=1)
    reason: Mapped[str] = mapped_column(Text)
    issued_by: Mapped[str] = mapped_column(String(64), index=True)
    issuer_role: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    #: Koordinator ko'rib chiqqani (kabinetda «Tanishdim»)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime)


class HrRequest(Base):
    """Kadr so'rovi (tushirish, almashtirish, tiklash, tayinlash)."""

    __tablename__ = "hr_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)
    stage: Mapped[str] = mapped_column(String(16), default=HrStage.HR_REVIEW, index=True)
    #: Kim haqida (tushiriladigan / tiklanadigan / tayinlanadigan)
    target_id: Mapped[str] = mapped_column(String(64), index=True)
    #: Almashtirishda o'ringa keladigan kishi
    candidate_id: Mapped[str | None] = mapped_column(String(64), index=True)
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)
    reason: Mapped[str] = mapped_column(Text)
    #: Tayinlashda yangi lavozim: {"role","sector","unit_id","district","position"}
    payload: Mapped[str | None] = mapped_column(Text)
    #: Bajarilganda tushirilgan kishining avvalgi holati (tiklash uchun)
    snapshot: Mapped[str | None] = mapped_column(Text)
    proposed_by: Mapped[str] = mapped_column(String(64), index=True)
    proposer_role: Mapped[str | None] = mapped_column(String(32))
    #: Viloyat HR ma'qullagan bo'lsa
    endorsed_by: Mapped[str | None] = mapped_column(String(64))
    endorsed_at: Mapped[datetime | None] = mapped_column(DateTime)
    decided_by: Mapped[str | None] = mapped_column(String(64))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    decision_comment: Mapped[str | None] = mapped_column(Text)
    #: Harakatlar tarixi (JSON): [{at, by, name, role, action, comment}]
    history: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class HrHonor(Base):
    """Faollar peshtaxtasi: e'lon qilingan eng faol koordinatorlar."""

    __tablename__ = "hr_honors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    #: Qaysi oy bo'yicha (YYYY-MM)
    month: Mapped[str] = mapped_column(String(7), index=True)
    #: Peshtaxta doirasi: hudud kodi yoki «00» — respublika
    scope_code: Mapped[str] = mapped_column(String(8), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    rank: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[float] = mapped_column(Float, default=0)
    note: Mapped[str | None] = mapped_column(String(255))
    announced_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class HrReport(Base):
    """HR'ning oylik kadrlar hisoboti: kim kimni almashtirgani va izohlar.

    Kadr o'zgarishlari va ko'rsatkichlar yuborilgan paytdagi holatda
    saqlanadi (`changes`, `stats` — JSON), shunda keyin ma'lumot o'zgarsa
    ham hisobot o'zgarmaydi.
    """

    __tablename__ = "hr_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    author_role: Mapped[str] = mapped_column(String(32))
    #: Hisobot doirasi: viloyat kodi yoki «00» — respublika
    scope_code: Mapped[str] = mapped_column(String(8), index=True)
    month: Mapped[str] = mapped_column(String(7), index=True)
    summary: Mapped[str | None] = mapped_column(Text)
    challenges: Mapped[str | None] = mapped_column(Text)
    suggestions: Mapped[str | None] = mapped_column(Text)
    attachment: Mapped[str | None] = mapped_column(String(500))
    changes: Mapped[str | None] = mapped_column(Text)
    stats: Mapped[str | None] = mapped_column(Text)
    #: submitted | accepted | returned
    status: Mapped[str] = mapped_column(String(16), default="submitted", index=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(64))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    review_comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class HrProposal(Base):
    """HR arizasi: koordinatorlarni a'zolikka tushirish va a'zolarni ko'tarish taklifi.

    Viloyat HR → respublika HR; respublika HR → loyiha rahbari (bosh administrator).
    Tasdiqlangach rasmiy hujjat (`OfficialDocument`, raqam + QR) yaratiladi.
    Mazmuni tuzilgan holda `content` (JSON) da saqlanadi va blankada chiziladi.
    """

    __tablename__ = "hr_proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    author_role: Mapped[str] = mapped_column(String(32))
    #: Ariza qamrab olgan hududlar (vergul bilan)
    scope_codes: Mapped[str | None] = mapped_column(String(255))
    month: Mapped[str] = mapped_column(String(7), index=True)
    content: Mapped[str] = mapped_column(Text)
    #: pending | approved | returned
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    #: Kim ko'rib chiqadi: hr_head yoki debugger
    reviewer_role: Mapped[str] = mapped_column(String(32), index=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(64))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    review_comment: Mapped[str | None] = mapped_column(Text)
    document_id: Mapped[int | None] = mapped_column(Integer, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
