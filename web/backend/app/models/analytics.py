"""Sayt tashriflari va foydalanuvchi reaksiyalari."""
from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class PageView(Base):
    """Har bir sahifa ochilishi — kunlik tashriflar statistikasi uchun."""
    __tablename__ = "analytics_views"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    path: Mapped[str] = mapped_column(String(255), index=True)
    title: Mapped[str | None] = mapped_column(String(255))

    content_type: Mapped[str | None] = mapped_column(String(32), index=True)  # news | article | media | page
    content_id: Mapped[int | None] = mapped_column(Integer, index=True)

    visitor_id: Mapped[str] = mapped_column(String(64), index=True)
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    referrer: Mapped[str | None] = mapped_column(String(255))
    device: Mapped[str | None] = mapped_column(String(32))     # mobile | tablet | desktop
    lang: Mapped[str | None] = mapped_column(String(8))

    day: Mapped[str] = mapped_column(String(10), index=True)   # YYYY-MM-DD (tez guruhlash uchun)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class ContentLike(Base):
    """Yoqtirish — bir mehmon bitta materialga bir marta ovoz beradi."""
    __tablename__ = "analytics_likes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    content_type: Mapped[str] = mapped_column(String(32), index=True)
    content_id: Mapped[int] = mapped_column(Integer, index=True)
    visitor_id: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
