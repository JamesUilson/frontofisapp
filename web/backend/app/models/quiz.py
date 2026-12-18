"""Yo'nalishlar bo'yicha testlar va sertifikat.

Tuzilma:

    Yo'nalish (QuizDirection)  →  Test (Quiz)  →  Savollar (QuizQuestion)
                                        ↓
                                  Urinish (QuizAttempt) → sertifikat kodi

Har bir testning o'z sozlamalari bor: vaqt chegarasi, ko'rsatiladigan
savollar soni, o'tish foizi (odatda 86%) va sertifikat shabloni. Test
o'tilsa — sertifikat saytdagi umumiy sertifikat tizimi orqali beriladi
(QR kod tekshiruv sahifasiga olib boradi).

Savollar botdagi testlardan ham ko'chirilishi mumkin — shunda bitta
savollar bazasi ikkala joyda ishlatiladi.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class QuizDirection(Base):
    """Yo'nalish: kiberjinoyatchilik, firibgarlik, narkotika va hokazo."""

    __tablename__ = "quiz_directions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    #: Qisqa lotin kodi (havolalarda ishlatiladi): "kiber", "narkotika"
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    #: Kartochka rangi (frontendda gradient uchun)
    color: Mapped[str | None] = mapped_column(String(32))
    icon: Mapped[str | None] = mapped_column(String(64))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Quiz(Base):
    """Test — yo'nalish ichida. Sozlamalari administrator tomonidan o'zgartiriladi."""

    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    direction_id: Mapped[int | None] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)

    # --- sozlamalar ---
    #: Test uchun vaqt (daqiqa)
    time_limit: Mapped[int] = mapped_column(Integer, default=30)
    #: Nechta savol ko'rsatiladi (bazadagilardan tasodifiy tanlanadi)
    question_count: Mapped[int] = mapped_column(Integer, default=10)
    #: Sertifikat uchun kerakli foiz
    pass_percent: Mapped[int] = mapped_column(Integer, default=86)
    #: Necha marta urinish mumkin (0 — cheksiz)
    max_attempts: Mapped[int] = mapped_column(Integer, default=0)
    #: Sertifikat beriladimi
    has_certificate: Mapped[bool] = mapped_column(Boolean, default=True)
    #: Sertifikat shabloni (certificate_templates.id)
    template_id: Mapped[int | None] = mapped_column(Integer)
    #: O'tgan foydalanuvchiga beriladigan ball (reytingga)
    points: Mapped[int] = mapped_column(Integer, default=5)

    #: Botdagi test bilan bog'lanish (savollar ko'chirilgan bo'lsa)
    bot_test_id: Mapped[int | None] = mapped_column(Integer, index=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class QuizQuestion(Base):
    """Savol va to'rtta javob varianti."""

    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    quiz_id: Mapped[int] = mapped_column(Integer, index=True)
    question_text: Mapped[str] = mapped_column(Text)
    option_a: Mapped[str] = mapped_column(Text)
    option_b: Mapped[str] = mapped_column(Text)
    option_c: Mapped[str] = mapped_column(Text)
    option_d: Mapped[str] = mapped_column(Text)
    #: A | B | C | D
    correct_answer: Mapped[str] = mapped_column(String(1))
    #: Mavzu yorlig'i (masalan «Matematika») — ixtiyoriy
    topic: Mapped[str | None] = mapped_column(String(128))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class QuizAttempt(Base):
    """Foydalanuvchining bitta urinishi."""

    __tablename__ = "quiz_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    quiz_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)

    #: Shu urinishda ko'rsatilgan savollar (JSON ro'yxati: id lar)
    question_ids: Mapped[str | None] = mapped_column(Text)
    #: Berilgan javoblar (JSON: {"12": "A"})
    answers: Mapped[str | None] = mapped_column(Text)

    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    score: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    percent: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    #: Sertifikat kodi (o'tgan bo'lsa)
    cert_code: Mapped[str | None] = mapped_column(String(32), index=True)
    cert_issued_at: Mapped[datetime | None] = mapped_column(DateTime)
