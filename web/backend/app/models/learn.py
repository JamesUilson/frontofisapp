"""Interaktiv kurslar (Duolingo uslubida): yoshlar huquqlarini o'rganish.

Tuzilma:

    Kurs (LearnCourse) → Darslar (LearnLesson: video + qo'llanma + mashqlar)
                       → Yakuniy imtihon (LearnExam) → sertifikat

Mashqlar JSON ko'rinishida saqlanadi (`LearnLesson.exercises`), turlari:
mcq, tf, match, order, fill, input, spot — `services/learn_grade.py`.

Foydalanuvchi holati: `LearnProgress` (har bir dars bo'yicha yulduzlar) va
`LearnProfile` (XP, streak, kunlik maqsad, haftalik reyting).

Sertifikat saytning umumiy tizimi orqali beriladi: har bir kursga yashirin
«soya» test (`Quiz`, faol emas) bog'lanadi va imtihondan o'tganda
`QuizAttempt` yoziladi — QR tekshiruv, rasm va «Sertifikatlarim» shu
bilan avtomatik ishlaydi.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class LearnCourse(Base):
    __tablename__ = "learn_courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    subtitle: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    #: Bo'lim rangi (hex) va belgisi (emoji)
    color: Mapped[str] = mapped_column(String(16), default="#0a5aa8")
    icon: Mapped[str] = mapped_column(String(16), default="📘")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # --- yakuniy imtihon va sertifikat ---
    has_certificate: Mapped[bool] = mapped_column(Boolean, default=True)
    template_id: Mapped[int | None] = mapped_column(Integer)
    pass_percent: Mapped[int] = mapped_column(Integer, default=80)
    #: Imtihonda nechta mashq (darslardagi mashqlardan tasodifiy)
    exam_size: Mapped[int] = mapped_column(Integer, default=12)
    #: Imtihondan birinchi marta o'tganda reytingga beriladigan ball
    points: Mapped[int] = mapped_column(Integer, default=5)
    #: Sertifikat uchun yashirin test (quizzes.id)
    quiz_id: Mapped[int | None] = mapped_column(Integer)

    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class LearnLesson(Base):
    __tablename__ = "learn_lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(Integer, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(255))
    summary: Mapped[str | None] = mapped_column(Text)
    #: YouTube/Vimeo havolasi yoki yuklangan video (/static/uploads/...)
    video_url: Mapped[str | None] = mapped_column(String(500))
    #: Qo'llanma — darsdan oldin o'qiladigan qisqa bloklar (JSON: [{h, p}])
    guide: Mapped[str | None] = mapped_column(Text)
    #: Mashqlar (JSON ro'yxat)
    exercises: Mapped[str | None] = mapped_column(Text)
    xp: Mapped[int] = mapped_column(Integer, default=10)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class LearnProgress(Base):
    __tablename__ = "learn_progress"
    __table_args__ = (UniqueConstraint("user_id", "lesson_id", name="uq_learn_progress"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    lesson_id: Mapped[int] = mapped_column(Integer, index=True)
    course_id: Mapped[int] = mapped_column(Integer, index=True)
    stars: Mapped[int] = mapped_column(Integer, default=0)
    best_accuracy: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    xp_earned: Mapped[int] = mapped_column(Integer, default=0)
    video_done: Mapped[bool] = mapped_column(Boolean, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class LearnProfile(Base):
    """O'yin holati: XP, streak, kunlik maqsad, haftalik XP."""

    __tablename__ = "learn_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    xp: Mapped[int] = mapped_column(Integer, default=0, index=True)
    streak: Mapped[int] = mapped_column(Integer, default=0)
    best_streak: Mapped[int] = mapped_column(Integer, default=0)
    #: Oxirgi faol kun (YYYY-MM-DD, Toshkent vaqti)
    last_day: Mapped[str | None] = mapped_column(String(10))
    daily_goal: Mapped[int] = mapped_column(Integer, default=30)
    daily_xp: Mapped[int] = mapped_column(Integer, default=0)
    daily_date: Mapped[str | None] = mapped_column(String(10))
    #: Haftalik reyting: «2026-W48»
    week_key: Mapped[str | None] = mapped_column(String(10), index=True)
    week_xp: Mapped[int] = mapped_column(Integer, default=0)
    lessons_done: Mapped[int] = mapped_column(Integer, default=0)
    perfect_lessons: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class LearnExam(Base):
    """Yakuniy imtihon urinishi (javoblar serverda tekshiriladi)."""

    __tablename__ = "learn_exams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    #: Imtihondagi mashqlar (JSON: [[lesson_id, exercise_id], ...])
    items: Mapped[str] = mapped_column(Text)
    #: Javoblar (JSON: {"<lesson_id>:<exercise_id>": true/false})
    answers: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    score: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    percent: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    cert_code: Mapped[str | None] = mapped_column(String(32))


class LearnAttempt(Base):
    """Har bir dars yakunlanishi (statistika uchun jurnal)."""

    __tablename__ = "learn_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    course_id: Mapped[int] = mapped_column(Integer, index=True)
    lesson_id: Mapped[int] = mapped_column(Integer, index=True)
    accuracy: Mapped[int] = mapped_column(Integer, default=0)
    mistakes: Mapped[int] = mapped_column(Integer, default=0)
    seconds: Mapped[int] = mapped_column(Integer, default=0)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    first_time: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class LearnExerciseStat(Base):
    """Mashq bo'yicha jamlanma: necha marta berildi va necha marta xato qilindi."""

    __tablename__ = "learn_exercise_stats"
    __table_args__ = (UniqueConstraint("lesson_id", "ex_id", name="uq_learn_ex_stat"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lesson_id: Mapped[int] = mapped_column(Integer, index=True)
    ex_id: Mapped[str] = mapped_column(String(80))
    shown: Mapped[int] = mapped_column(Integer, default=0)
    wrong: Mapped[int] = mapped_column(Integer, default=0)
