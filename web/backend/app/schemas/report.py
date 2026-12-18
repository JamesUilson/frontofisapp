"""Hisobot sxemalari."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReportCreate(BaseModel):
    month_year: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM")
    event_count: int = Field(0, ge=0, le=10000)
    material_count: int = Field(0, ge=0, le=10000)
    message_count: int = Field(0, ge=0, le=100000)
    safety_score: int = Field(5, ge=0, le=10)
    description: str | None = Field(None, max_length=5000)
    challenges: str | None = Field(None, max_length=5000)
    suggestions: str | None = Field(None, max_length=5000)
    file_path: str | None = None

    @field_validator("description", "challenges", "suggestions")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return value.strip() if value else value


class ReportRatingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    faollik: int = 0
    tashabbus: int = 0
    intizom: int = 0
    tasir: int = 0
    total: int = 0
    admin_comment: str | None = None
    rated_date: datetime | None = None


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: str
    month_year: str
    event_count: int = 0
    material_count: int = 0
    message_count: int = 0
    safety_score: int = 0
    description: str | None = None
    challenges: str | None = None
    suggestions: str | None = None
    file_path: str | None = None
    status: str
    admin_comment: str | None = None
    submitted_date: datetime
    reviewed_at: datetime | None = None
    rating: ReportRatingOut | None = None


class ReportStats(BaseModel):
    total: int = 0
    pending: int = 0
    approved: int = 0
    rejected: int = 0
    revision: int = 0
    total_events: int = 0
    total_materials: int = 0
    total_messages: int = 0
    average_score: float = 0
    #: Muddati o'tib ketgan, topshirilmagan oylar
    missed_months: list[str] = []
    #: Shu oy hisoboti uchun oxirgi muddat
    next_deadline: str | None = None
