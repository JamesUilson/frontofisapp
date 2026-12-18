"""Sayt kontenti sxemalari (hujjatlar, media, FAQ, a'zolar, tadbirlar)."""
from datetime import datetime

from pydantic import BaseModel, Field


# ---------------------------------------------------------------- public
class DocumentOut(BaseModel):
    id: int
    doc_type: str
    number: str | None = None
    adopted_date: str | None = None
    title: str | None = None
    description: str | None = None
    file_path: str | None = None
    external_url: str | None = None
    #: Flayer muqovasi (yoki faylning o'zi rasm bo'lsa — o'sha)
    cover_image: str | None = None


class MediaOut(BaseModel):
    id: int
    kind: str
    title: str | None = None
    cover: str | None = None
    images: list[str] = []
    video_url: str | None = None
    published_at: datetime
    views: int = 0


class FaqOut(BaseModel):
    id: int
    category: str
    question: str | None = None
    answer: str | None = None


class MemberOut(BaseModel):
    id: int
    full_name: str
    photo: str | None = None
    position: str | None = None
    bio: str | None = None
    region_code: str | None = None
    region_name: str | None = None
    committee: str | None = None
    faction: str | None = None
    group_type: str = "member"
    email: str | None = None
    phone: str | None = None
    telegram: str | None = None
    reception_hours: str | None = None
    #: Telefon faqat mas'ul koordinatorlarga ko'rsatiladi
    phone_visible: bool = False
    #: Raqam saytda hammaga ochiqmi (rahbariyat)
    phone_public: bool = False
    articles_count: int = 0
    #: Respublika koordinatori mas'ul bo'lgan hududlar nomlari
    supervised: list[str] = []


class EventOut(BaseModel):
    id: int
    title: str | None = None
    description: str | None = None
    location: str | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    cover: str | None = None
    region_code: str | None = None
    event_type: str = "event"
    #: Volontyor sifatida ro'yxatdan o'tish ochiqmi
    registration_open: bool = False


class ArticleOut(BaseModel):
    id: int
    slug: str
    title: str | None = None
    excerpt: str | None = None
    cover_image: str | None = None
    published_at: datetime
    views: int = 0
    likes: int = 0
    has_file: bool = False
    author_name: str | None = None
    author_photo: str | None = None
    author_position: str | None = None


class RegionMapItem(BaseModel):
    code: str
    name: str
    members: int = 0
    offices: int = 0
    employees: int = 0


# ---------------------------------------------------------------- admin
class DocumentUpsert(BaseModel):
    doc_type: str = "qaror"
    number: str | None = None
    adopted_date: str | None = None
    title_uz: str = Field(min_length=3, max_length=500)
    title_ru: str | None = None
    title_en: str | None = None
    description_uz: str | None = None
    description_ru: str | None = None
    description_en: str | None = None
    file_path: str | None = None
    external_url: str | None = None
    sort_order: int = 0
    is_published: bool = True


class MediaUpsert(BaseModel):
    kind: str = Field("photo", pattern="^(photo|video)$")
    title_uz: str = Field(min_length=3, max_length=500)
    title_ru: str | None = None
    title_en: str | None = None
    cover: str | None = None
    images: list[str] = []
    video_url: str | None = None
    region_code: str | None = None
    is_published: bool = True


class FaqUpsert(BaseModel):
    category: str = "general"
    question_uz: str = Field(min_length=5, max_length=500)
    question_ru: str | None = None
    question_en: str | None = None
    answer_uz: str | None = None
    answer_ru: str | None = None
    answer_en: str | None = None
    sort_order: int = 0
    is_published: bool = True


class MemberUpsert(BaseModel):
    full_name: str = Field(min_length=3, max_length=255)
    photo: str | None = None
    position_uz: str | None = None
    position_ru: str | None = None
    position_en: str | None = None
    bio_uz: str | None = None
    bio_ru: str | None = None
    bio_en: str | None = None
    region_code: str | None = None
    committee: str | None = None
    faction: str | None = None
    group_type: str = Field("member", pattern="^(leadership|member|staff)$")
    email: str | None = None
    phone: str | None = None
    telegram: str | None = None
    reception_hours_uz: str | None = None
    sort_order: int = 0
    is_active: bool = True


class EventUpsert(BaseModel):
    title_uz: str = Field(min_length=3, max_length=500)
    title_ru: str | None = None
    title_en: str | None = None
    description_uz: str | None = None
    description_ru: str | None = None
    description_en: str | None = None
    location_uz: str | None = None
    location_ru: str | None = None
    location_en: str | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    cover: str | None = None
    region_code: str | None = None
    event_type: str = "event"
    is_published: bool = True


class PageUpsert(BaseModel):
    slug: str = Field(min_length=2, max_length=255)
    title_uz: str = Field(min_length=2, max_length=500)
    title_ru: str | None = None
    title_en: str | None = None
    body_uz: str | None = None
    body_ru: str | None = None
    body_en: str | None = None
    cover_image: str | None = None
    is_published: bool = True


class PromoOut(BaseModel):
    id: int
    title: str | None = None
    body: str | None = None
    image: str | None = None
    button_text: str | None = None
    button_url: str | None = None
    frequency_days: int = 7
    delay_seconds: int = 2


class PromoUpsert(BaseModel):
    title_uz: str = Field(min_length=3, max_length=255)
    title_ru: str | None = None
    title_en: str | None = None
    body_uz: str | None = None
    body_ru: str | None = None
    body_en: str | None = None
    image: str | None = None
    button_text_uz: str | None = None
    button_text_ru: str | None = None
    button_text_en: str | None = None
    button_url: str | None = None
    frequency_days: int = Field(7, ge=0, le=365)
    delay_seconds: int = Field(2, ge=0, le=60)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    sort_order: int = 0
    is_active: bool = True


class LinkUpsert(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    url: str = Field(min_length=4, max_length=500)
    image: str | None = None
    sort_order: int = 0
    is_active: bool = True
