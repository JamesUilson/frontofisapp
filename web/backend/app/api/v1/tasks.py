"""Foydalanuvchi topshiriqlari.

Muhim: topshiriq "all" yoki "district:NOM" ga biriktirilgan bo'lishi mumkin.
Shuning uchun bajarilish holati har bir foydalanuvchi uchun alohida
`task_submissions` jadvalida saqlanadi — bir kishi bajarsa, boshqalarniki
yopilib qolmaydi (eski tizimdagi xato).

Ball faqat administrator baholaganidan keyin qo'shiladi.
"""
from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import or_

from app.api.deps import CurrentUser, DbSession, client_ip
from app.models import Quiz, QuizAttempt, TaskStatus, TaskSubmission, User, UserTask
from app.schemas.common import Message
from app.schemas.task import TaskOut, TaskProgressUpdate, TaskStats, TaskSubmit
from app.services import sector_service, task_reminders
from app.services.logging_service import log_action, notify

router = APIRouter(prefix="/tasks", tags=["tasks"])

OPEN_STATUSES = ("pending", "in_progress", "rejected")


def _visible_filter(user: User):
    """Foydalanuvchiga ko'rinadigan topshiriqlar sharti."""
    conditions = [
        UserTask.assigned_to == user.user_id,
        UserTask.assigned_to == "all",
        # Rolga biriktirilgan topshiriq — faqat shu roldagilarga ko'rinadi
        UserTask.assigned_to == f"role:{user.role}",
    ]
    if user.district:
        conditions.append(UserTask.assigned_to == f"district:{user.district}")
    # Sektor bo'yicha topshiriqlar: «sector:A», «sector:A:coord» …
    for key in sector_service.audience_keys(user):
        conditions.append(UserTask.assigned_to == key)
    return or_(*conditions)


def _parse_deadline(value) -> date | None:
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _quiz_state(db, task: UserTask, user: User) -> dict:
    """Topshiriqqa test biriktirilgan bo'lsa — foydalanuvchi uni o'tganmi."""
    if not task.quiz_id:
        return {"quiz_passed": True}

    quiz = db.query(Quiz).filter(Quiz.id == task.quiz_id).first()
    needed = task.quiz_min_percent or (quiz.pass_percent if quiz else 86)
    best = (
        db.query(QuizAttempt)
        .filter(
            QuizAttempt.quiz_id == task.quiz_id,
            QuizAttempt.user_id == user.user_id,
            QuizAttempt.finished_at.isnot(None),
        )
        .order_by(QuizAttempt.percent.desc())
        .first()
    )
    return {
        "quiz_id": task.quiz_id,
        "quiz_title": quiz.title if quiz else None,
        "quiz_min_percent": needed,
        "quiz_best_percent": best.percent if best else None,
        "quiz_passed": bool(best and best.percent >= needed),
    }


def is_closed(task: UserTask, today: date | None = None) -> bool:
    """Muddat kuni tugagach topshiriq yopiladi — o'sha kun oxirigacha qabul qilinadi."""
    deadline = _parse_deadline(task.deadline)
    return bool(deadline and deadline < (today or date.today()))


def _ensure_open(task: UserTask) -> None:
    if is_closed(task):
        deadline = _parse_deadline(task.deadline)
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Topshiriq muddati tugagan ({deadline:%d.%m.%Y}) — javob endi qabul qilinmaydi",
        )


def _to_out(
    task: UserTask,
    submission: TaskSubmission | None,
    author: str | None,
    quiz_state: dict | None = None,
) -> TaskOut:
    deadline = _parse_deadline(task.deadline)
    days_left = (deadline - date.today()).days if deadline else None
    my_status = submission.status if submission else TaskStatus.PENDING

    return TaskOut(
        task_id=task.task_id,
        title=task.title,
        description=task.description,
        assigned_by=task.assigned_by,
        assigned_by_name=author,
        deadline=deadline,
        points=task.points or 0,
        task_type=task.task_type or "regular",
        priority=task.priority or "medium",
        attachment=task.attachment,
        created_at=task.created_at,
        my_status=my_status,
        my_progress=100 if my_status in ("submitted", "approved") else (task.progress or 0),
        my_score=submission.score if submission else None,
        my_score_detail=(
            {
                "faollik": submission.faollik or 0,
                "tashabbus": submission.tashabbus or 0,
                "intizom": submission.intizom or 0,
                "tasir": submission.tasir or 0,
            }
            if submission and submission.score is not None
            else None
        ),
        my_comment=submission.comment if submission else None,
        my_file=submission.file_path if submission else None,
        reviewer_comment=submission.reviewer_comment if submission else None,
        submitted_at=submission.created_at if submission and submission.status != "in_progress" else None,
        is_overdue=bool(deadline and days_left is not None and days_left < 0 and my_status in OPEN_STATUSES),
        days_left=days_left,
        is_closed=bool(deadline and days_left is not None and days_left < 0),
        category=task.category or "other",
        **(quiz_state or {"quiz_passed": True}),
    )


def _load(db, user: User, task_id: str) -> tuple[UserTask, TaskSubmission | None]:
    task = db.query(UserTask).filter(UserTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topshiriq topilmadi")

    allowed = (
        task.assigned_to in (user.user_id, "all", f"role:{user.role}")
        or (user.district and task.assigned_to == f"district:{user.district}")
        or task.assigned_to in sector_service.audience_keys(user)
    )
    if not allowed and not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu topshiriq sizga biriktirilmagan")

    submission = (
        db.query(TaskSubmission)
        .filter(TaskSubmission.task_id == task_id, TaskSubmission.user_id == user.user_id)
        .first()
    )
    return task, submission


@router.get("", response_model=list[TaskOut])
def my_tasks(
    user: CurrentUser,
    db: DbSession,
    status_filter: str | None = Query(None, alias="status"),
    priority: str | None = None,
    q: str | None = None,
    category: str | None = None,
):
    # Muddatga 3 va 1 kun qolgan topshiriqlar bo'yicha eslatma (bir martadan)
    task_reminders.check_for_user(db, user)

    tasks = db.query(UserTask).filter(_visible_filter(user)).all()

    submissions = {
        row.task_id: row
        for row in db.query(TaskSubmission).filter(TaskSubmission.user_id == user.user_id).all()
    }
    authors = {
        row.user_id: row.full_name
        for row in db.query(User.user_id, User.full_name).all()
    }

    items = [
        _to_out(
            task,
            submissions.get(task.task_id),
            authors.get(task.assigned_by or ""),
            _quiz_state(db, task, user),
        )
        for task in tasks
    ]

    if status_filter == "overdue":
        items = [item for item in items if item.is_overdue]
    elif status_filter == "closed":
        items = [item for item in items if item.is_closed]
    elif status_filter:
        items = [item for item in items if item.my_status == status_filter]
    if priority:
        items = [item for item in items if item.priority == priority]
    if category:
        items = [item for item in items if item.category == category]
    if q:
        needle = q.lower().strip()
        items = [item for item in items if needle in item.title.lower() or needle in (item.description or "").lower()]

    priority_order = {"urgent": 0, "high": 1, "medium": 2, "low": 3}
    items.sort(
        key=lambda item: (
            item.my_status in ("approved", "submitted"),
            priority_order.get(item.priority, 9),
            item.days_left if item.days_left is not None else 9999,
        )
    )
    return items


@router.get("/stats", response_model=TaskStats)
def my_task_stats(user: CurrentUser, db: DbSession):
    items = my_tasks(user=user, db=db, status_filter=None, priority=None, q=None, category=None)
    return TaskStats(
        total=len(items),
        pending=sum(1 for i in items if i.my_status == "pending"),
        in_progress=sum(1 for i in items if i.my_status == "in_progress"),
        submitted=sum(1 for i in items if i.my_status == "submitted"),
        approved=sum(1 for i in items if i.my_status == "approved"),
        overdue=sum(1 for i in items if i.is_overdue),
        points_earned=sum(i.my_score or 0 for i in items if i.my_status == "approved"),
    )


@router.get("/{task_id}", response_model=TaskOut)
def task_detail(task_id: str, user: CurrentUser, db: DbSession):
    task, submission = _load(db, user, task_id)
    author = db.query(User.full_name).filter(User.user_id == task.assigned_by).scalar()
    return _to_out(task, submission, author, _quiz_state(db, task, user))


@router.post("/{task_id}/start", response_model=TaskOut)
def start_task(task_id: str, user: CurrentUser, db: DbSession):
    task, submission = _load(db, user, task_id)
    if submission and submission.status in ("submitted", "approved"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Topshiriq allaqachon yakunlangan")
    _ensure_open(task)

    if not submission:
        submission = TaskSubmission(task_id=task_id, user_id=user.user_id, status="in_progress")
        db.add(submission)
    else:
        submission.status = "in_progress"
    db.commit()
    db.refresh(submission)

    author = db.query(User.full_name).filter(User.user_id == task.assigned_by).scalar()
    return _to_out(task, submission, author, _quiz_state(db, task, user))


@router.put("/{task_id}/progress", response_model=TaskOut)
def update_progress(task_id: str, payload: TaskProgressUpdate, user: CurrentUser, db: DbSession):
    task, submission = _load(db, user, task_id)
    if not submission:
        submission = TaskSubmission(task_id=task_id, user_id=user.user_id, status="in_progress")
        db.add(submission)
    if submission.status in ("submitted", "approved"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Yakunlangan topshiriqni o'zgartirib bo'lmaydi")
    _ensure_open(task)

    task.progress = payload.progress
    db.commit()

    author = db.query(User.full_name).filter(User.user_id == task.assigned_by).scalar()
    return _to_out(task, submission, author, _quiz_state(db, task, user))


def _report_month(task: UserTask) -> str:
    """Topshiriq qaysi oy hisoboti uchun ekani — muddati bo'yicha aniqlanadi."""
    deadline = _parse_deadline(task.deadline)
    base = deadline or date.today()
    return base.strftime("%Y-%m")


def _sync_report(db, user: User, task: UserTask, submission: TaskSubmission) -> None:
    """Topshiriq javobini «Hisobotlar» bo'limiga ko'chiradi.

    Shu oy uchun hisobot bo'lmasa — yaratiladi; ko'rib chiqilmagan hisobot
    bo'lsa — fayl va izoh yangilanadi. Baholangan hisobotga tegilmaydi.
    """
    from app.api.v1.reports import _notify_supervisors
    from app.models import Report, ReportStatus

    month = _report_month(task)
    report = (
        db.query(Report)
        .filter(
            Report.user_id == user.user_id,
            Report.month_year == month,
            Report.status != ReportStatus.REJECTED,
        )
        .first()
    )

    if report and report.status not in (ReportStatus.PENDING, ReportStatus.REVISION):
        return  # allaqachon baholangan — qayta yozmaymiz

    is_new = report is None
    if is_new:
        report = Report(user_id=user.user_id, month_year=month)
        db.add(report)

    report.file_path = submission.file_path or report.file_path
    report.description = submission.comment or report.description or task.title
    report.status = ReportStatus.PENDING
    report.submitted_date = datetime.utcnow()
    db.commit()

    if is_new:
        _notify_supervisors(db, user, month)


@router.post("/{task_id}/submit", response_model=TaskOut)
def submit_task(task_id: str, payload: TaskSubmit, user: CurrentUser, db: DbSession, request: Request):
    """Topshiriqni bajarilgan deb belgilash. Ball administrator baholaganidan keyin qo'shiladi."""
    task, submission = _load(db, user, task_id)

    if submission and submission.status in ("submitted", "approved"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu topshiriq allaqachon topshirilgan")
    _ensure_open(task)

    # Topshiriqqa test biriktirilgan bo'lsa — avval uni o'tish kerak
    state = _quiz_state(db, task, user)
    if not state.get("quiz_passed"):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Avval «{state.get('quiz_title') or 'test'}» testini kamida "
            f"{state.get('quiz_min_percent')}% ga topshiring "
            f"(hozirgi natijangiz: {state.get('quiz_best_percent') or 0}%)",
        )

    if not submission:
        submission = TaskSubmission(task_id=task_id, user_id=user.user_id)
        db.add(submission)

    submission.comment = payload.comment
    submission.file_path = payload.file_path
    submission.status = "submitted"
    submission.created_at = datetime.utcnow()

    # Shaxsiy topshiriq bo'lsa — umumiy holatni ham yangilaymiz
    if task.assigned_to == user.user_id:
        task.status = TaskStatus.COMPLETED
        task.completed_by = user.user_id
        task.completed_at = datetime.utcnow()
        task.progress = 100

    db.commit()
    db.refresh(submission)

    # «Oylik hisobot» turidagi topshiriq — yuklangan fayl hisobotlar
    # bo'limida ham paydo bo'ladi (bitta yozuv, ikki joyda ko'rinadi)
    if (task.task_type or "regular") == "report":
        _sync_report(db, user, task, submission)

    log_action(db, user.user_id, "task_submitted", f"{task_id} — {task.title}", client_ip(request))
    if task.assigned_by:
        notify(
            db,
            task.assigned_by,
            "Topshiriq bajarildi",
            f"{user.full_name or user.user_id}: «{task.title}»",
            "success",
            # Javoblar ro'yxati shu topshiriq bo'yicha ochiladi
            f"/admin/tasks?task={task_id}",
        )

    author = db.query(User.full_name).filter(User.user_id == task.assigned_by).scalar()
    return _to_out(task, submission, author, _quiz_state(db, task, user))


@router.post("/{task_id}/cancel", response_model=Message)
def cancel_submission(task_id: str, user: CurrentUser, db: DbSession):
    """Baholanmagan topshiriqni qaytarib olish (xato yuborilgan bo'lsa)."""
    task, submission = _load(db, user, task_id)
    if not submission or submission.status != "submitted":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Qaytarib olish uchun topshirilgan javob yo'q")
    # Muddat tugagach qaytarib olinsa, qayta topshirib bo'lmaydi — shuning uchun taqiqlanadi
    _ensure_open(task)

    submission.status = "in_progress"
    db.commit()
    return Message(detail="Javob qaytarib olindi, tahrirlashingiz mumkin")
