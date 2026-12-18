"""Analitika sxemalari."""
from pydantic import BaseModel


class Kpi(BaseModel):
    key: str
    label: str
    value: float
    previous: float = 0
    change_percent: float = 0
    unit: str | None = None
    trend: list[float] = []


class Point(BaseModel):
    label: str
    value: float


class SeriesPoint(BaseModel):
    label: str
    reports: float = 0
    submissions: float = 0
    logins: float = 0
    new_users: float = 0


class HeatCell(BaseModel):
    day: int          # 0 = dushanba
    hour: int
    value: int


class PerformerRow(BaseModel):
    user_id: str
    full_name: str | None = None
    district: str | None = None
    rating: float = 0
    reports: int = 0
    tasks: int = 0
    overdue: int = 0
    last_login: str | None = None
    reason: str | None = None
    #: Topshirilmagan oylar — admin ular uchun hisobot yuklay oladi
    missed_months: list[str] = []


class DistrictRow(BaseModel):
    code: str
    name: str
    users: int = 0
    active_users: int = 0
    avg_rating: float = 0
    reports_total: int = 0
    reports_approved: int = 0
    approval_rate: float = 0
    tasks_completed: int = 0
    submissions_pending: int = 0
    activity_index: float = 0
    rank: int = 0


class RadarAxis(BaseModel):
    label: str
    current: float = 0
    previous: float = 0


class ActivityEvent(BaseModel):
    action: str
    details: str | None = None
    user: str | None = None
    timestamp: str


class AnalyticsOverview(BaseModel):
    scope: str                       # "district" | "global"
    scope_label: str
    kpis: list[Kpi]
    series: list[SeriesPoint]
    report_status: list[Point]
    task_status: list[Point]
    rating_distribution: list[Point]
    funnel: list[Point]
    heatmap: list[HeatCell]
    top_performers: list[PerformerRow]
    needs_attention: list[PerformerRow]
    districts: list[DistrictRow] = []
    composite_index: float = 0
    composite_change: float = 0
    radar: list[RadarAxis] = []
    activity: list[ActivityEvent] = []


class UserAnalytics(BaseModel):
    user_id: str
    full_name: str | None = None
    district: str | None = None
    rating: float = 0
    rank: int = 0
    rank_total: int = 0
    reports_total: int = 0
    reports_approved: int = 0
    average_score: float = 0
    tasks_total: int = 0
    tasks_approved: int = 0
    overdue: int = 0
    on_time_rate: float = 0
    last_login: str | None = None
    rating_trend: list[Point]
    activity_trend: list[Point]
    score_breakdown: list[Point]
    recent: list[dict]
