"""Kabinet bosh sahifasi, reyting va profil sxemalari."""
from datetime import datetime

from pydantic import BaseModel, Field


class DashboardCounters(BaseModel):
    rating: float = 0
    rating_level: str = "low"
    rank: int = 0
    rank_total: int = 0
    reports_total: int = 0
    reports_pending: int = 0
    reports_approved: int = 0
    tasks_active: int = 0
    tasks_overdue: int = 0
    tasks_completed: int = 0
    unread_notifications: int = 0
    #: «Oy faoli» nishonlari soni va oxirgi oy g'olibi (toj)
    award_count: int = 0
    crowned: bool = False


class TrendPoint(BaseModel):
    label: str
    value: float


class ActivityItem(BaseModel):
    type: str            # report / task / rating
    title: str
    subtitle: str | None = None
    status: str | None = None
    date: datetime


class DeadlineItem(BaseModel):
    task_id: str
    title: str
    deadline: str
    days_left: int
    priority: str


class DashboardOut(BaseModel):
    counters: DashboardCounters
    rating_trend: list[TrendPoint]
    reports_trend: list[TrendPoint]
    recent_activity: list[ActivityItem]
    upcoming_deadlines: list[DeadlineItem]


class RatingHistoryItem(BaseModel):
    old_rating: float
    new_rating: float
    change: float
    points: float
    source_type: str
    reason: str | None = None
    created_at: datetime
    #: Ball qaysi oyga tegishli («2026-09»)
    period: str | None = None


class LeaderboardItem(BaseModel):
    rank: int
    user_id: str
    full_name: str | None = None
    district: str | None = None
    rating: float = 0
    tasks_completed: int = 0
    reports_submitted: int = 0
    is_me: bool = False
    award_count: int = 0
    crowned: bool = False


class RatingOverview(BaseModel):
    rating: float
    level: str
    rank: int
    rank_total: int
    district_rank: int
    district_total: int
    next_level_at: float | None = None
    progress_percent: float
    history: list[RatingHistoryItem]
    trend: list[TrendPoint]
    leaderboard: list[LeaderboardItem]
    breakdown: dict[str, float]
    #: Hozirgi yuqori chegara (hisobot va topshiriqlar bilan ochiladi)
    cap: float = 20.0
    cap_hint: str | None = None
    cap_report_bonus: float = 0.0
    cap_task_bonus: float = 0.0


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=3, max_length=255)
    phone: str | None = Field(None, max_length=32)
    email: str | None = Field(None, max_length=255)
    age: int | None = Field(None, ge=14, le=100)
    position: str | None = Field(None, max_length=255)
    organization: str | None = Field(None, max_length=255)
    telegram: str | None = Field(None, max_length=128)
    avatar: str | None = None


class NotificationOut(BaseModel):
    id: int
    title: str
    body: str | None = None
    type: str
    link: str | None = None
    is_read: bool
    created_at: datetime
