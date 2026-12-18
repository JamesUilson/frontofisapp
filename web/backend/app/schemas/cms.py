"""Sayt kontenti sxemalari — public javoblar tanlangan tilda qaytadi."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ---------- Public (lokalizatsiya qilingan) ----------
class NewsListItem(BaseModel):
    id: int
    slug: str
    category: str
    title: str | None = None
    excerpt: str | None = None
    cover_image: str | None = None
    published_at: datetime
    views: int = 0
    likes: int = 0
    is_featured: bool = False
    has_file: bool = False


class NewsDetail(NewsListItem):
    body: str | None = None
    gallery: list[str] = []
    video_url: str | None = None
    tags: list[str] = []
    file_path: str | None = None
    file_name: str | None = None


class SlideOut(BaseModel):
    id: int
    title: str | None = None
    subtitle: str | None = None
    image: str | None = None
    link: str | None = None
    button_text: str | None = None


class AnnouncementOut(BaseModel):
    id: int
    title: str | None = None
    body: str | None = None
    type: str
    file_path: str | None = None
    created_at: datetime


class MenuOut(BaseModel):
    id: int
    title: str | None = None
    url: str
    icon: str | None = None
    open_in_new_tab: bool = False
    children: list["MenuOut"] = []


class StatOut(BaseModel):
    key: str
    label: str | None = None
    value: str
    suffix: str | None = None
    icon: str | None = None


class LinkOut(BaseModel):
    id: int
    title: str
    url: str
    image: str | None = None


class OfficeOut(BaseModel):
    id: int
    name: str | None = None
    region_code: str
    region_name: str | None = None
    district: str | None = None
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    head_name: str | None = None
    lat: float | None = None
    lng: float | None = None


class PageOut(BaseModel):
    slug: str
    title: str | None = None
    body: str | None = None
    cover_image: str | None = None
    updated_at: datetime


class LandingResponse(BaseModel):
    """Bosh sahifa uchun barcha ma'lumot — bitta so'rovda."""
    settings: dict[str, str | None]
    menu: list[MenuOut]
    slides: list[SlideOut]
    featured_news: list[NewsListItem]
    latest_news: list[NewsListItem]
    events: list[NewsListItem]
    announcements: list[AnnouncementOut]
    stats: list[StatOut]
    links: list[LinkOut]
    offices_count: int
    leadership: list[dict] = []
    articles: list[dict] = []
    upcoming_events: list[dict] = []
    region_map: list[dict] = []
    members_count: int = 0


# ---------- Admin (barcha tillar) ----------
class NewsUpsert(BaseModel):
    slug: str | None = None
    category: str = "news"
    title_uz: str = Field(min_length=3, max_length=500)
    title_ru: str | None = None
    title_en: str | None = None
    excerpt_uz: str | None = None
    excerpt_ru: str | None = None
    excerpt_en: str | None = None
    body_uz: str | None = None
    body_ru: str | None = None
    body_en: str | None = None
    cover_image: str | None = None
    gallery: list[str] = []
    video_url: str | None = None
    tags: list[str] = []
    file_path: str | None = None
    file_name: str | None = None
    region_code: str | None = None
    is_published: bool = True
    is_featured: bool = False
    published_at: datetime | None = None


class NewsAdminOut(NewsUpsert):
    model_config = ConfigDict(from_attributes=True)
    id: int
    views: int = 0
    created_at: datetime


class SlideUpsert(BaseModel):
    title_uz: str
    title_ru: str | None = None
    title_en: str | None = None
    subtitle_uz: str | None = None
    subtitle_ru: str | None = None
    subtitle_en: str | None = None
    image: str | None = None
    link: str | None = None
    button_text_uz: str | None = None
    button_text_ru: str | None = None
    button_text_en: str | None = None
    sort_order: int = 0
    is_active: bool = True


class AnnouncementUpsert(BaseModel):
    title_uz: str
    title_ru: str | None = None
    title_en: str | None = None
    body_uz: str | None = None
    body_ru: str | None = None
    body_en: str | None = None
    type: str = "info"
    audience: str = "public"
    file_path: str | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    is_active: bool = True


class ContactCreate(BaseModel):
    full_name: str = Field(min_length=3, max_length=255)
    member_id: int | None = Field(None, description="Murojaat qilinayotgan koordinator (ixtiyoriy)")
    phone: str | None = Field(None, max_length=64)
    email: str | None = None
    region_code: str | None = None
    subject: str = Field(min_length=3, max_length=500)
    message: str = Field(min_length=10)


class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ticket: str
    member_id: int | None = None
    member_name: str | None = None
    #: Murojaat biriktirilgan koordinator (login va ismi)
    assigned_to: str | None = None
    assigned_name: str | None = None
    #: Javobni kim yozgan
    answered_by: str | None = None
    answered_name: str | None = None
    due_at: datetime | None = None
    days_left: int | None = None
    is_overdue: bool = False
    answered_at: datetime | None = None
    full_name: str
    phone: str | None = None
    email: str | None = None
    region_code: str | None = None
    subject: str
    message: str
    status: str
    answer: str | None = None
    created_at: datetime


MenuOut.model_rebuild()
