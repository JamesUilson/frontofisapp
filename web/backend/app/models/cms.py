"""Sayt (landing) kontenti — admin paneldan boshqariladi. Barcha matnlar 3 tilda."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class News(Base, TimestampMixin):
    """Yangiliklar / matbuot xizmati."""
    __tablename__ = "cms_news"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    category: Mapped[str] = mapped_column(String(64), default="news", index=True)
    # news | events | press | interview | photo | video

    title_uz: Mapped[str] = mapped_column(String(500))
    title_ru: Mapped[str | None] = mapped_column(String(500))
    title_en: Mapped[str | None] = mapped_column(String(500))

    excerpt_uz: Mapped[str | None] = mapped_column(Text)
    excerpt_ru: Mapped[str | None] = mapped_column(Text)
    excerpt_en: Mapped[str | None] = mapped_column(Text)

    body_uz: Mapped[str | None] = mapped_column(Text)
    body_ru: Mapped[str | None] = mapped_column(Text)
    body_en: Mapped[str | None] = mapped_column(Text)

    cover_image: Mapped[str | None] = mapped_column(String(500))
    gallery: Mapped[str | None] = mapped_column(Text)          # JSON massiv
    video_url: Mapped[str | None] = mapped_column(String(500))
    file_path: Mapped[str | None] = mapped_column(String(500))  # maqola fayli (PDF/DOCX)
    file_name: Mapped[str | None] = mapped_column(String(255))
    likes: Mapped[int] = mapped_column(Integer, default=0)
    tags: Mapped[str | None] = mapped_column(String(500))
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)

    is_published: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    views: Mapped[int] = mapped_column(Integer, default=0)
    published_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    author_id: Mapped[str | None] = mapped_column(String(64))
    author_member_id: Mapped[int | None] = mapped_column(Integer, index=True)
    #: Maqola muallifi — koordinator hisobi (users.user_id)
    author_user_id: Mapped[str | None] = mapped_column(String(64), index=True)  # a'zolar maqolalari uchun


class Slide(Base, TimestampMixin):
    """Bosh sahifadagi slayder."""
    __tablename__ = "cms_slides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title_uz: Mapped[str] = mapped_column(String(500))
    title_ru: Mapped[str | None] = mapped_column(String(500))
    title_en: Mapped[str | None] = mapped_column(String(500))
    subtitle_uz: Mapped[str | None] = mapped_column(Text)
    subtitle_ru: Mapped[str | None] = mapped_column(Text)
    subtitle_en: Mapped[str | None] = mapped_column(Text)
    image: Mapped[str | None] = mapped_column(String(500))
    link: Mapped[str | None] = mapped_column(String(500))
    button_text_uz: Mapped[str | None] = mapped_column(String(128))
    button_text_ru: Mapped[str | None] = mapped_column(String(128))
    button_text_en: Mapped[str | None] = mapped_column(String(128))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class Announcement(Base, TimestampMixin):
    """E'lonlar — saytda ham, tizim ichida ham ko'rinadi."""
    __tablename__ = "cms_announcements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title_uz: Mapped[str] = mapped_column(String(500))
    title_ru: Mapped[str | None] = mapped_column(String(500))
    title_en: Mapped[str | None] = mapped_column(String(500))
    body_uz: Mapped[str | None] = mapped_column(Text)
    body_ru: Mapped[str | None] = mapped_column(Text)
    body_en: Mapped[str | None] = mapped_column(Text)
    type: Mapped[str] = mapped_column(String(32), default="info")     # info/warning/urgent
    audience: Mapped[str] = mapped_column(String(64), default="public")  # public/users/admins
    file_path: Mapped[str | None] = mapped_column(String(500))
    starts_at: Mapped[datetime | None] = mapped_column(DateTime)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    author_id: Mapped[str | None] = mapped_column(String(64))


class Page(Base, TimestampMixin):
    """Statik sahifalar: Biz haqimizda, Faoliyat yo'nalishlari, Normativ hujjatlar..."""
    __tablename__ = "cms_pages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    title_uz: Mapped[str] = mapped_column(String(500))
    title_ru: Mapped[str | None] = mapped_column(String(500))
    title_en: Mapped[str | None] = mapped_column(String(500))
    body_uz: Mapped[str | None] = mapped_column(Text)
    body_ru: Mapped[str | None] = mapped_column(Text)
    body_en: Mapped[str | None] = mapped_column(Text)
    cover_image: Mapped[str | None] = mapped_column(String(500))
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class MenuItem(Base, TimestampMixin):
    """Ko'p darajali navigatsiya menyusi."""
    __tablename__ = "cms_menu"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    parent_id: Mapped[int | None] = mapped_column(Integer, index=True)
    title_uz: Mapped[str] = mapped_column(String(255))
    title_ru: Mapped[str | None] = mapped_column(String(255))
    title_en: Mapped[str | None] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(String(500), default="#")
    icon: Mapped[str | None] = mapped_column(String(64))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    open_in_new_tab: Mapped[bool] = mapped_column(Boolean, default=False)
    location: Mapped[str] = mapped_column(String(32), default="header")  # header/footer/quick


class UsefulLink(Base, TimestampMixin):
    """Foydali havolalar (banner-karusel)."""
    __tablename__ = "cms_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(String(500))
    image: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class SiteStat(Base, TimestampMixin):
    """Bosh sahifadagi raqamlar bloki (qo'lda yoki avtomatik)."""
    __tablename__ = "cms_stats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    label_uz: Mapped[str] = mapped_column(String(255))
    label_ru: Mapped[str | None] = mapped_column(String(255))
    label_en: Mapped[str | None] = mapped_column(String(255))
    value: Mapped[str] = mapped_column(String(64), default="0")
    suffix: Mapped[str | None] = mapped_column(String(32))
    icon: Mapped[str | None] = mapped_column(String(64))
    auto_source: Mapped[str | None] = mapped_column(String(64))   # users/reports/tasks/regions
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class SiteSetting(Base, TimestampMixin):
    """Kalit-qiymat sozlamalari (manzil, telefon, ijtimoiy tarmoqlar...)."""
    __tablename__ = "cms_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    value: Mapped[str | None] = mapped_column(Text)
    group: Mapped[str] = mapped_column(String(64), default="general")


class ContactMessage(Base, TimestampMixin):
    """Virtual qabulxona murojaatlari."""
    __tablename__ = "cms_contact_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(64))
    email: Mapped[str | None] = mapped_column(String(255))
    region_code: Mapped[str | None] = mapped_column(String(8))
    subject: Mapped[str] = mapped_column(String(500))
    message: Mapped[str] = mapped_column(Text)
    file_path: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(32), default="new", index=True)  # new/in_review/answered/closed
    answer: Mapped[str | None] = mapped_column(Text)
    answered_by: Mapped[str | None] = mapped_column(String(64))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime)

    # Nazorat uchun: javob berish muddati va mas'ul xodim
    due_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    assigned_to: Mapped[str | None] = mapped_column(String(64), index=True)
    member_id: Mapped[int | None] = mapped_column(Integer, index=True)   # murojaat qilingan koordinator
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime)


class FrontOffice(Base, TimestampMixin):
    """Front-ofislar reyestri (xaritada / ro'yxatda ko'rsatiladi)."""
    __tablename__ = "cms_front_offices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name_uz: Mapped[str] = mapped_column(String(255))
    name_ru: Mapped[str | None] = mapped_column(String(255))
    name_en: Mapped[str | None] = mapped_column(String(255))
    region_code: Mapped[str] = mapped_column(String(8), index=True)
    district: Mapped[str | None] = mapped_column(String(128))
    address: Mapped[str | None] = mapped_column(String(500))
    phone: Mapped[str | None] = mapped_column(String(64))
    email: Mapped[str | None] = mapped_column(String(255))
    head_name: Mapped[str | None] = mapped_column(String(255))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Document(Base, TimestampMixin):
    """Normativ hujjatlar: qonun, farmon, qaror, nizom."""
    __tablename__ = "cms_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    doc_type: Mapped[str] = mapped_column(String(64), default="qaror", index=True)
    number: Mapped[str | None] = mapped_column(String(64))
    adopted_date: Mapped[str | None] = mapped_column(String(32))

    title_uz: Mapped[str] = mapped_column(String(500))
    title_ru: Mapped[str | None] = mapped_column(String(500))
    title_en: Mapped[str | None] = mapped_column(String(500))
    description_uz: Mapped[str | None] = mapped_column(Text)
    description_ru: Mapped[str | None] = mapped_column(Text)
    description_en: Mapped[str | None] = mapped_column(Text)

    file_path: Mapped[str | None] = mapped_column(String(500))
    external_url: Mapped[str | None] = mapped_column(String(500))
    #: Muqova rasmi — tarqatma material (flayer) kartasida ko'rsatiladi
    cover_image: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class MediaItem(Base, TimestampMixin):
    """Foto galereya va videolar."""
    __tablename__ = "cms_media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(16), default="photo", index=True)   # photo | video

    title_uz: Mapped[str] = mapped_column(String(500))
    title_ru: Mapped[str | None] = mapped_column(String(500))
    title_en: Mapped[str | None] = mapped_column(String(500))

    cover: Mapped[str | None] = mapped_column(String(500))
    images: Mapped[str | None] = mapped_column(Text)          # JSON massiv (albom)
    video_url: Mapped[str | None] = mapped_column(String(500))
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)

    published_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    views: Mapped[int] = mapped_column(Integer, default=0)


class Faq(Base, TimestampMixin):
    """Ko'p so'raladigan savollar."""
    __tablename__ = "cms_faq"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(64), default="general", index=True)

    question_uz: Mapped[str] = mapped_column(String(500))
    question_ru: Mapped[str | None] = mapped_column(String(500))
    question_en: Mapped[str | None] = mapped_column(String(500))
    answer_uz: Mapped[str | None] = mapped_column(Text)
    answer_ru: Mapped[str | None] = mapped_column(Text)
    answer_en: Mapped[str | None] = mapped_column(Text)

    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class Member(Base, TimestampMixin):
    """A'zolar / rahbariyat — interaktiv xarita va ro'yxat uchun."""
    __tablename__ = "cms_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(255), index=True)
    photo: Mapped[str | None] = mapped_column(String(500))

    position_uz: Mapped[str | None] = mapped_column(String(500))
    position_ru: Mapped[str | None] = mapped_column(String(500))
    position_en: Mapped[str | None] = mapped_column(String(500))
    bio_uz: Mapped[str | None] = mapped_column(Text)
    bio_ru: Mapped[str | None] = mapped_column(Text)
    bio_en: Mapped[str | None] = mapped_column(Text)

    region_code: Mapped[str | None] = mapped_column(String(8), index=True)
    committee: Mapped[str | None] = mapped_column(String(255))
    faction: Mapped[str | None] = mapped_column(String(128))
    group_type: Mapped[str] = mapped_column(String(32), default="member", index=True)
    # leadership | member | staff

    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(64))
    #: Telefon raqami saytda hammaga ko'rinsinmi (rahbariyat uchun odatda — ha)
    phone_public: Mapped[bool] = mapped_column(Boolean, default=False)
    telegram: Mapped[str | None] = mapped_column(String(128))
    reception_hours_uz: Mapped[str | None] = mapped_column(String(255))

    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class Event(Base, TimestampMixin):
    """Tadbirlar — ro'yxat va kalendar uchun."""
    __tablename__ = "cms_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title_uz: Mapped[str] = mapped_column(String(500))
    title_ru: Mapped[str | None] = mapped_column(String(500))
    title_en: Mapped[str | None] = mapped_column(String(500))
    description_uz: Mapped[str | None] = mapped_column(Text)
    description_ru: Mapped[str | None] = mapped_column(Text)
    description_en: Mapped[str | None] = mapped_column(Text)

    location_uz: Mapped[str | None] = mapped_column(String(255))
    location_ru: Mapped[str | None] = mapped_column(String(255))
    location_en: Mapped[str | None] = mapped_column(String(255))

    starts_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime)
    cover: Mapped[str | None] = mapped_column(String(500))
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)
    event_type: Mapped[str] = mapped_column(String(64), default="event")
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class Promo(Base, TimestampMixin):
    """Saytga kirganda chiqadigan reklama/e'lon oynasi (admin paneldan boshqariladi)."""
    __tablename__ = "cms_promo"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    title_uz: Mapped[str] = mapped_column(String(255))
    title_ru: Mapped[str | None] = mapped_column(String(255))
    title_en: Mapped[str | None] = mapped_column(String(255))
    body_uz: Mapped[str | None] = mapped_column(Text)
    body_ru: Mapped[str | None] = mapped_column(Text)
    body_en: Mapped[str | None] = mapped_column(Text)

    image: Mapped[str | None] = mapped_column(String(500))
    button_text_uz: Mapped[str | None] = mapped_column(String(128))
    button_text_ru: Mapped[str | None] = mapped_column(String(128))
    button_text_en: Mapped[str | None] = mapped_column(String(128))
    button_url: Mapped[str | None] = mapped_column(String(500))

    # Ko'rsatish qoidalari
    frequency_days: Mapped[int] = mapped_column(Integer, default=7)   # necha kunda bir marta
    delay_seconds: Mapped[int] = mapped_column(Integer, default=2)    # sahifa ochilgach kechikish
    starts_at: Mapped[datetime | None] = mapped_column(DateTime)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
