"""Hisobot va baholash modellari."""
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ReportStatus:
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVISION = "revision"
    RATED = "rated"          # eski tizimdan qolgan status (baholangan = tasdiqlangan)
    ALL = (PENDING, APPROVED, REJECTED, REVISION, RATED)
    DONE = (APPROVED, RATED)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    month_year: Mapped[str] = mapped_column(String(16), index=True)      # YYYY-MM
    event_count: Mapped[int] = mapped_column(Integer, default=0)
    material_count: Mapped[int] = mapped_column(Integer, default=0)
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    safety_score: Mapped[int] = mapped_column(Integer, default=5)
    file_path: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    challenges: Mapped[str | None] = mapped_column(Text)
    suggestions: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default=ReportStatus.PENDING, index=True)
    admin_comment: Mapped[str | None] = mapped_column(Text)
    submitted_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(64))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)


class Rating(Base):
    """Hisobotga qo'yilgan baho (4 mezon)."""
    __tablename__ = "ratings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(Integer, index=True)
    faollik: Mapped[int] = mapped_column(Integer, default=0)
    tashabbus: Mapped[int] = mapped_column(Integer, default=0)
    intizom: Mapped[int] = mapped_column(Integer, default=0)
    tasir: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    admin_comment: Mapped[str | None] = mapped_column(Text)
    rated_by: Mapped[str | None] = mapped_column(String(64))
    rated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class RatingHistory(Base):
    """Reyting o'zgarishlari tarixi."""
    __tablename__ = "rating_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    old_rating: Mapped[float] = mapped_column(Float, default=0)
    new_rating: Mapped[float] = mapped_column(Float, default=0)
    points: Mapped[float] = mapped_column(Float, default=0)
    source_type: Mapped[str] = mapped_column(String(32), default="task")   # task/report/manual
    source_id: Mapped[str | None] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(Text)
    changed_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    #: Ball qaysi oyga tegishli («2026-09»). Masalan, sentabr hisoboti oktabrda
    #: baholansa ham — sentabrga yoziladi; jarima ham aynan o'sha oyga
    period: Mapped[str | None] = mapped_column(String(7), index=True)


class UserRating(Base):
    """Foydalanuvchi bo'yicha jamlanma reyting ko'rsatkichlari."""
    __tablename__ = "user_ratings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    full_name: Mapped[str | None] = mapped_column(String(255))
    district: Mapped[str | None] = mapped_column(String(128))
    current_rating: Mapped[float] = mapped_column(Float, default=0)
    last_week_rating: Mapped[float] = mapped_column(Float, default=0)
    monthly_change: Mapped[float] = mapped_column(Float, default=0)
    total_points: Mapped[float] = mapped_column(Float, default=0)
    tasks_completed: Mapped[int] = mapped_column(Integer, default=0)
    reports_submitted: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
