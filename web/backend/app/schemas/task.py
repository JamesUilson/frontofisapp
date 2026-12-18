"""Topshiriq sxemalari."""
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: str
    title: str
    description: str | None = None
    assigned_by: str | None = None
    assigned_by_name: str | None = None
    deadline: date | None = None
    points: int = 5
    task_type: str = "regular"
    priority: str = "medium"
    attachment: str | None = None

    # --- test sharti ---
    quiz_id: int | None = None
    quiz_title: str | None = None
    quiz_min_percent: int | None = None
    #: Foydalanuvchi shu testni o'tganmi
    quiz_passed: bool = True
    quiz_best_percent: int | None = None

    created_at: datetime

    # Foydalanuvchiga tegishli holat (task_submissions asosida)
    my_status: str = "pending"          # pending / in_progress / submitted / approved / rejected
    my_progress: int = 0
    my_score: int | None = None
    #: Baho mezonlari (hisobotdagi kabi): faollik/tashabbus/intizom/tasir
    my_score_detail: dict[str, int] | None = None
    my_comment: str | None = None
    my_file: str | None = None
    reviewer_comment: str | None = None
    submitted_at: datetime | None = None

    is_overdue: bool = False
    days_left: int | None = None        # manfiy bo'lsa — muddat o'tgan
    #: Muddat tugagan — javob qabul qilinmaydi (topshiriq avtomatik yopiladi)
    is_closed: bool = False
    #: Mavzu bo'yicha toifa
    category: str = "other"


class TaskStats(BaseModel):
    total: int = 0
    pending: int = 0
    in_progress: int = 0
    submitted: int = 0
    approved: int = 0
    overdue: int = 0
    points_earned: int = 0


class TaskProgressUpdate(BaseModel):
    progress: int = Field(ge=0, le=100)


class TaskSubmit(BaseModel):
    comment: str | None = Field(None, max_length=3000)
    file_path: str | None = None
