"""Umumiy sxemalar."""
from typing import Generic, Sequence, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Message(BaseModel):
    detail: str


class Page(BaseModel, Generic[T]):
    items: Sequence[T]
    total: int
    page: int = 1
    per_page: int = 12
    pages: int = 1


class PaginationParams(BaseModel):
    page: int = Field(1, ge=1)
    per_page: int = Field(12, ge=1, le=100)


class RegionOut(BaseModel):
    code: str
    name: str


class CoordinatorOut(BaseModel):
    """Ochiq reyting jadvali uchun koordinator ma'lumoti (shaxsiy aloqa yo'q)."""

    rank: int
    user_id: str
    full_name: str
    position: str | None = None
    avatar: str | None = None
    region_code: str | None = None
    region_name: str | None = None
    rating: float = 0
    level: str = "low"
    reports_count: int = 0
    tasks_completed: int = 0
    #: «Oy faoli» nishonlari soni va oxirgi oy g'olibi (toj)
    award_count: int = 0
    crowned: bool = False
