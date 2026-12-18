"""Administrator paneli sxemalari."""
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.services.task_categories import PATTERN as TASK_CATEGORY_PATTERN


# ------------------------------- foydalanuvchilar -------------------------------
class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    full_name: str | None = None
    district: str | None = None
    district_name: str | None = None
    role: str
    rating: float = 0
    phone: str | None = None
    email: str | None = None
    position: str | None = None
    age: int | None = None
    is_active: bool = True
    last_login: datetime | None = None
    joined_date: str | None = None
    reports_count: int = 0
    tasks_completed: int = 0
    supervised_regions: str | None = None
    supervised_names: list[str] = []
    #: Saytdagi ro'yxatda ko'rinish tartibi
    sort_order: int = 0
    #: Profil rasmi (saytdagi kartochkada ko'rinadi)
    avatar: str | None = None
    #: Sektor xodimlari uchun: «A» yoki «B», biriktirilgan OTM/tuman
    sector: str | None = None
    #: Respublika yo'nalishi darajasi: head | deputy
    sector_level: str | None = None
    unit_id: int | None = None
    unit_name: str | None = None
    #: Ro'yxatda bo'lmagani uchun qo'lda yozilgan OTM/tuman nomi
    unit_note: str | None = None
    is_frozen: bool = False
    #: Saytda yashirilgan (hisob ishlaydi)
    is_hidden: bool = False


class UserCreate(BaseModel):
    user_id: str = Field(min_length=3, max_length=64)
    full_name: str = Field(min_length=3, max_length=255)
    district: str | None = None
    role: str = "user"   # user | admin | republic | content | debugger
    supervised_regions: str | None = None   # respublika koordinatori uchun: "03,05"
    password: str | None = Field(None, min_length=6, max_length=128)
    phone: str | None = None
    email: str | None = None
    age: int | None = Field(None, ge=14, le=100)
    position: str | None = None
    organization: str | None = None
    sort_order: int | None = None
    avatar: str | None = None
    sector: str | None = Field(None, pattern="^[ABab]?$")
    #: «deputy» — loyiha rahbari o'rinbosari (respublika koordinatori + yo'nalish)
    sector_level: str | None = Field(None, pattern="^(head|deputy)?$")
    unit_id: int | None = None


class UserUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=3, max_length=255)
    district: str | None = None
    role: str | None = None
    supervised_regions: str | None = None
    phone: str | None = None
    email: str | None = None
    age: int | None = Field(None, ge=14, le=100)
    position: str | None = None
    organization: str | None = None
    is_active: bool | None = None
    sort_order: int | None = None
    avatar: str | None = None
    #: A'zoga tushirilganda foydalanuvchiga yuboriladigan sabab
    reason: str | None = Field(None, max_length=1000)
    sector: str | None = Field(None, pattern="^[ABab]?$")
    #: «deputy» — loyiha rahbari o'rinbosari (respublika koordinatori + yo'nalish)
    sector_level: str | None = Field(None, pattern="^(head|deputy)?$")
    unit_id: int | None = None


class PasswordResetOut(BaseModel):
    user_id: str
    password: str
    detail: str


# ---------------------------------- hisobotlar ----------------------------------
class AdminReportOut(BaseModel):
    id: int
    user_id: str
    full_name: str | None = None
    district: str | None = None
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
    rating_total: int | None = None
    rating_detail: dict[str, int] | None = None


class ReportReview(BaseModel):
    """4 mezon bo'yicha baholash (har biri 0–5)."""
    faollik: int = Field(ge=0, le=5)
    tashabbus: int = Field(ge=0, le=5)
    intizom: int = Field(ge=0, le=5)
    tasir: int = Field(ge=0, le=5)
    comment: str | None = Field(None, max_length=2000)


class ReportDecision(BaseModel):
    status: str = Field(pattern="^(approved|rejected|revision)$")
    comment: str | None = Field(None, max_length=2000)


# --------------------------------- topshiriqlar ---------------------------------
class TaskCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str | None = Field(None, max_length=5000)
    assigned_to: str = Field(description="user_id | 'all' | 'district:KOD'")
    deadline: date | None = None
    points: int = Field(5, ge=0, le=20)
    priority: str = Field("medium", pattern="^(low|medium|high|urgent)$")
    #: regular — oddiy topshiriq, report — oylik hisobot (hisobotlar bo'limi bilan bog'lanadi)
    task_type: str = Field("regular", pattern="^(regular|report)$")
    #: Mavzu bo'yicha toifa
    category: str = Field("other", pattern=TASK_CATEGORY_PATTERN)
    attachment: str | None = None
    #: Topshirishdan oldin o'tilishi shart bo'lgan test
    quiz_id: int | None = None
    #: Kerakli foiz (bo'sh bo'lsa testning o'z foizi)
    quiz_min_percent: int | None = Field(None, ge=1, le=100)


class TaskUpdate(BaseModel):
    """Topshiriqni tahrirlash. `description`, `deadline`, `attachment` va
    `quiz_id` ga `null` yuborilsa — qiymat tozalanadi."""

    title: str | None = Field(None, min_length=3, max_length=255)
    description: str | None = Field(None, max_length=5000)
    deadline: date | None = None
    points: int | None = Field(None, ge=0, le=20)
    priority: str | None = Field(None, pattern="^(low|medium|high|urgent)$")
    status: str | None = Field(None, pattern="^(pending|in_progress|completed|cancelled)$")
    attachment: str | None = None
    task_type: str | None = Field(None, pattern="^(regular|report)$")
    category: str | None = Field(None, pattern=TASK_CATEGORY_PATTERN)
    quiz_id: int | None = None
    quiz_min_percent: int | None = Field(None, ge=1, le=100)


class AdminTaskOut(BaseModel):
    task_id: str
    title: str
    description: str | None = None
    assigned_to: str | None = None
    assigned_to_label: str | None = None
    assigned_by: str | None = None
    deadline: date | None = None
    points: int = 5
    priority: str = "medium"
    status: str = "pending"
    attachment: str | None = None
    task_type: str = "regular"
    category: str = "other"
    #: Muddati tugagan — javob qabul qilinmaydi
    is_closed: bool = False
    quiz_id: int | None = None
    quiz_title: str | None = None
    quiz_min_percent: int | None = None
    created_at: datetime
    submissions_total: int = 0
    submissions_pending: int = 0
    submissions_approved: int = 0
    target_count: int = 0


class SubmissionOut(BaseModel):
    id: int
    task_id: str
    task_title: str | None = None
    user_id: str
    full_name: str | None = None
    district: str | None = None
    comment: str | None = None
    file_path: str | None = None
    status: str
    score: int | None = None
    #: Baho mezonlari bo'yicha tafsilot (hisobotdagidek)
    faollik: int = 0
    tashabbus: int = 0
    intizom: int = 0
    tasir: int = 0
    reviewer_comment: str | None = None
    created_at: datetime


class SubmissionReview(BaseModel):
    """Topshiriq javobining bahosi.

    Hisobotlar bilan bir xil mezonlar ishlatiladi (har biri 0–5).
    Eski mijozlar faqat `score` yuborsa, u ham qabul qilinadi.
    """

    faollik: int = Field(0, ge=0, le=5)
    tashabbus: int = Field(0, ge=0, le=5)
    intizom: int = Field(0, ge=0, le=5)
    tasir: int = Field(0, ge=0, le=5)
    score: int | None = Field(None, ge=0, le=20, description="Yig'indi (bo'sh bo'lsa mezonlardan hisoblanadi)")
    comment: str | None = Field(None, max_length=2000)
    approved: bool = True

    @property
    def total(self) -> int:
        criteria = self.faollik + self.tashabbus + self.intizom + self.tasir
        return criteria if criteria else int(self.score or 0)


# ----------------------------------- statistika -----------------------------------
class AdminCounters(BaseModel):
    users_total: int = 0
    users_active: int = 0
    reports_total: int = 0
    reports_pending: int = 0
    tasks_total: int = 0
    submissions_pending: int = 0
    average_rating: float = 0
    messages_new: int = 0


class NamedValue(BaseModel):
    label: str
    value: float


class AdminDashboardOut(BaseModel):
    counters: AdminCounters
    reports_by_month: list[NamedValue]
    users_by_district: list[NamedValue]
    rating_distribution: list[NamedValue]
    top_users: list[dict]
    recent_logs: list[dict]


class LogOut(BaseModel):
    id: int
    user_id: str | None = None
    full_name: str | None = None
    action: str | None = None
    details: str | None = None
    ip_address: str | None = None
    timestamp: datetime
