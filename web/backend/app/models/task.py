"""Topshiriq modellari."""
from datetime import datetime

from sqlalchemy import Date, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class TaskStatus:
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    ALL = (PENDING, IN_PROGRESS, COMPLETED, CANCELLED)


class TaskPriority:
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"
    ALL = (LOW, MEDIUM, HIGH, URGENT)


class UserTask(Base):
    __tablename__ = "user_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    assigned_to: Mapped[str | None] = mapped_column(String(64), index=True)   # user_id | "all" | "district:NOM"
    assigned_by: Mapped[str | None] = mapped_column(String(64))
    deadline: Mapped[str | None] = mapped_column(Date)
    points: Mapped[int] = mapped_column(Integer, default=5)
    task_type: Mapped[str] = mapped_column(String(32), default="regular")
    priority: Mapped[str] = mapped_column(String(16), default=TaskPriority.MEDIUM, index=True)
    status: Mapped[str] = mapped_column(String(32), default=TaskStatus.PENDING, index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    completed_by: Mapped[str | None] = mapped_column(String(64))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    feedback: Mapped[str | None] = mapped_column(Text)
    rating_given: Mapped[int | None] = mapped_column(Integer)
    attachment: Mapped[str | None] = mapped_column(Text)

    # --- test sharti: topshirishdan oldin testni o'tish kerak ---
    #: Biriktirilgan test (quizzes.id)
    quiz_id: Mapped[int | None] = mapped_column(Integer, index=True)
    #: Kerakli minimal foiz (bo'sh bo'lsa testning o'z foizi olinadi)
    quiz_min_percent: Mapped[int | None] = mapped_column(Integer)
    #: Mavzu bo'yicha toifa (app/services/task_categories.py)
    category: Mapped[str | None] = mapped_column(String(32), index=True, default="other")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class TaskSubmission(Base):
    """Foydalanuvchi topshiriq bo'yicha yuborgan javob/fayl."""
    __tablename__ = "task_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(String(64), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    comment: Mapped[str | None] = mapped_column(Text)
    file_path: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="submitted")
    score: Mapped[int | None] = mapped_column(Integer)

    # --- baho mezonlari (hisobotlardagi bilan bir xil, har biri 0–5) ---
    faollik: Mapped[int] = mapped_column(Integer, default=0)
    tashabbus: Mapped[int] = mapped_column(Integer, default=0)
    intizom: Mapped[int] = mapped_column(Integer, default=0)
    tasir: Mapped[int] = mapped_column(Integer, default=0)

    reviewer_comment: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
