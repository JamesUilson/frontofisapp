"""Topshiriqlarni boshqarish va javoblarni baholash (administrator)."""
from __future__ import annotations

from datetime import datetime
from secrets import token_hex

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import func, or_

from app.api.deps import AdminUser, DbSession, client_ip
from app.api.scope import in_scope, is_global, scope_column, scoped_codes, visible_user_ids
from app.models import Quiz, TaskSubmission, User, UserTask
from app.schemas.admin import (
    AdminTaskOut,
    SubmissionOut,
    SubmissionReview,
    TaskCreate,
    TaskUpdate,
)
from app.schemas.common import Message, Page as PageSchema
from app.services import rating_service, sector_service
from app.services.task_categories import PATTERN as TASK_CATEGORY_PATTERN
from app.services.logging_service import log_action, notify
from app.utils.regions import region_name

router = APIRouter(prefix="/admin/tasks", tags=["admin:tasks"])


def _new_task_id() -> str:
    return f"TASK-{datetime.now():%Y%m%d}-{token_hex(2).upper()}"


#: Topshiriq biriktirilishi mumkin bo'lgan rollar
TASK_ROLES = ("user", "admin", "republic", "content", "member", "hr_head", "hr", "curator")


def _target_users(db, assigned_to: str, admin: User) -> list[str]:
    """Topshiriq kimlarga tegishli ekanini aniqlaydi.

    Biriktirish turlari:
      • `all`             — doiradagi barcha koordinatorlar
      • `district:14`     — bitta hudud
      • `role:content`    — faqat shu roldagilar (masalan, matbuot xizmati)
      • `sector:A`        — Sektor A xodimlari (`sector:A:coord|lead|head` — daraja bo'yicha)
      • `1234`            — aniq foydalanuvchi
    """
    if assigned_to.startswith("sector:"):
        query = sector_service.target_query(db, assigned_to)
        if query is None:
            return []
        return [row[0] for row in scope_column(query, User.district, admin).all()]

    if assigned_to.startswith("role:"):
        role = assigned_to.split(":", 1)[1]
        query = db.query(User.user_id).filter(User.role == role, User.is_active.is_(True))
        # Respublika darajasidagi rollar hududga bog'lanmagan
        if role not in ("republic", "content", "hr_head"):
            query = scope_column(query, User.district, admin)
        return [row[0] for row in query.all()]

    query = db.query(User.user_id).filter(User.role == "user", User.is_active.is_(True))
    if assigned_to == "all":
        query = scope_column(query, User.district, admin)
    elif assigned_to.startswith("district:"):
        query = query.filter(User.district == assigned_to.split(":", 1)[1])
    else:
        return [assigned_to]
    return [row[0] for row in query.all()]


def _label(db, assigned_to: str | None) -> str:
    if not assigned_to:
        return "—"
    if assigned_to == "all":
        return "Barcha xodimlar"
    if assigned_to.startswith("role:"):
        labels = {
            "user": "Barcha koordinatorlar",
            "admin": "Hudud administratorlari",
            "republic": "Respublika koordinatorlari",
            "content": "Matbuot xizmati",
            "member": "A'zolar",
            "hr_head": "Respublika HR",
            "hr": "Viloyat HR'lari",
            "curator": "Mas'ul xodimlar (kuratorlar)",
        }
        role = assigned_to.split(":", 1)[1]
        return labels.get(role, role)
    if assigned_to.startswith("district:"):
        code = assigned_to.split(":", 1)[1]
        return region_name(code) or code
    if assigned_to.startswith("sector:"):
        return sector_service.target_label(assigned_to) or assigned_to
    user = db.query(User.full_name).filter(User.user_id == assigned_to).scalar()
    return user or assigned_to


def _to_out(db, task: UserTask, admin: User) -> AdminTaskOut:
    submissions = db.query(TaskSubmission).filter(TaskSubmission.task_id == task.task_id).all()
    return AdminTaskOut(
        task_id=task.task_id,
        title=task.title,
        description=task.description,
        assigned_to=task.assigned_to,
        assigned_to_label=_label(db, task.assigned_to),
        assigned_by=task.assigned_by,
        deadline=task.deadline if isinstance(task.deadline, (str, type(None))) is False else task.deadline,
        points=task.points or 0,
        priority=task.priority or "medium",
        status=task.status or "pending",
        attachment=task.attachment,
        task_type=task.task_type or "regular",
        category=task.category or "other",
        is_closed=_closed(task),
        quiz_id=task.quiz_id,
        quiz_title=(
            db.query(Quiz.title).filter(Quiz.id == task.quiz_id).scalar() if task.quiz_id else None
        ),
        quiz_min_percent=task.quiz_min_percent,
        created_at=task.created_at,
        submissions_total=len(submissions),
        submissions_pending=sum(1 for s in submissions if s.status == "submitted"),
        submissions_approved=sum(1 for s in submissions if s.status == "approved"),
        target_count=len(_target_users(db, task.assigned_to or "", admin)),
    )


def _task_period(task: UserTask | None, submission) -> str:
    """Topshiriq bali qaysi oyga tegishli: muddat oyi, bo'lmasa javob topshirilgan oy."""
    from app.api.v1.tasks import _parse_deadline

    deadline = _parse_deadline(task.deadline) if task else None
    if deadline:
        return deadline.strftime("%Y-%m")
    created = getattr(submission, "created_at", None)
    return (created or datetime.utcnow()).strftime("%Y-%m")


def _closed(task: UserTask) -> bool:
    from app.api.v1.tasks import is_closed

    return is_closed(task)


def _scoped_tasks(db, admin: User):
    query = db.query(UserTask)
    if is_global(admin):
        return query
    allowed = visible_user_ids(db, admin) or [""]
    return query.filter(
        or_(
            UserTask.assigned_to.in_(allowed),
            UserTask.assigned_to == "all",
            UserTask.assigned_to.in_(
                [f"district:{code}" for code in (scoped_codes(admin) or [])] or [""]
            ),
            # O'z rolidagilarga berilgan topshiriq ham ko'rinadi
            UserTask.assigned_to == f"role:{admin.role}",
            UserTask.assigned_by == admin.user_id,
        )
    )


@router.get("", response_model=PageSchema[AdminTaskOut])
def list_tasks(
    admin: AdminUser,
    db: DbSession,
    q: str | None = None,
    priority: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    category: str | None = Query(None, pattern=TASK_CATEGORY_PATTERN),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    query = _scoped_tasks(db, admin)
    if category == "other":
        query = query.filter(or_(UserTask.category == "other", UserTask.category.is_(None)))
    elif category:
        query = query.filter(UserTask.category == category)
    if q:
        query = query.filter(UserTask.title.ilike(f"%{q.strip()}%"))
    if priority:
        query = query.filter(UserTask.priority == priority)
    if status_filter:
        query = query.filter(UserTask.status == status_filter)

    total = query.count()
    rows = (
        query.order_by(UserTask.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    )
    return PageSchema[AdminTaskOut](
        items=[_to_out(db, row, admin) for row in rows],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


@router.post("", response_model=AdminTaskOut, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, admin: AdminUser, db: DbSession, request: Request):
    assigned_to = payload.assigned_to.strip()

    if assigned_to.startswith("role:"):
        role = assigned_to.split(":", 1)[1]
        if role not in TASK_ROLES:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noto'g'ri rol tanlandi")
        if role in ("republic", "content", "admin", "hr_head", "hr", "curator") and not is_global(admin):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Bu roldagi xodimlarga topshiriqni faqat bosh administrator beradi",
            )
    elif assigned_to.startswith("sector:"):
        parsed = sector_service.parse_target(assigned_to)
        if parsed is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noto'g'ri sektor tanlandi")
        if parsed[1] == "head" and not is_global(admin):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Sektor rahbariga topshiriqni faqat bosh administrator beradi",
            )
    elif assigned_to not in ("all",) and not assigned_to.startswith("district:"):
        target = db.query(User).filter(User.user_id == assigned_to).first()
        if not target:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Tanlangan foydalanuvchi topilmadi")
        if not in_scope(admin, target.district):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Boshqa hudud koordinatoriga topshiriq berib bo'lmaydi"
            )
    if assigned_to.startswith("district:") and not in_scope(admin, assigned_to.split(":", 1)[1]):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Faqat o'zingizga biriktirilgan hududga topshiriq bera olasiz"
        )

    task = UserTask(
        task_id=_new_task_id(),
        title=payload.title.strip(),
        description=payload.description,
        assigned_to=assigned_to,
        assigned_by=admin.user_id,
        deadline=payload.deadline,
        points=payload.points,
        priority=payload.priority,
        task_type=payload.task_type,
        category=payload.category,
        status="pending",
        progress=0,
        attachment=payload.attachment,
        quiz_id=payload.quiz_id,
        quiz_min_percent=payload.quiz_min_percent,
        created_at=datetime.utcnow(),
    )
    db.add(task)
    db.commit()

    targets = _target_users(db, assigned_to, admin)
    for user_id in targets:
        notify(
            db,
            user_id,
            "Yangi oylik hisobot topshirig'i"
            if task.task_type == "report"
            else "Yangi topshiriq",
            f"«{task.title}» · {task.points} ball"
            + (f" · muddat {payload.deadline}" if payload.deadline else "")
            + (" · javob hisobotlar bo'limida ham saqlanadi" if task.task_type == "report" else ""),
            "info",
            "/cabinet/tasks",
        )

    log_action(db, admin.user_id, "task_created", f"{task.task_id} → {assigned_to}", client_ip(request))
    return _to_out(db, task, admin)


@router.get("/submissions", response_model=PageSchema[SubmissionOut])
def list_submissions(
    admin: AdminUser,
    db: DbSession,
    status_filter: str = Query("submitted", alias="status"),
    task_id: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    """Baholash kutayotgan javoblar."""
    query = db.query(TaskSubmission)
    if status_filter != "all":
        query = query.filter(TaskSubmission.status == status_filter)
    if task_id:
        query = query.filter(TaskSubmission.task_id == task_id)

    allowed = visible_user_ids(db, admin)
    if allowed is not None:
        query = query.filter(TaskSubmission.user_id.in_(allowed or [""]))

    total = query.count()
    rows = (
        query.order_by(TaskSubmission.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    users = {
        row.user_id: row
        for row in db.query(User).filter(User.user_id.in_([r.user_id for r in rows] or [""])).all()
    }
    titles = {
        row.task_id: row.title
        for row in db.query(UserTask.task_id, UserTask.title)
        .filter(UserTask.task_id.in_([r.task_id for r in rows] or [""]))
        .all()
    }

    return PageSchema[SubmissionOut](
        items=[
            SubmissionOut(
                id=row.id,
                task_id=row.task_id,
                task_title=titles.get(row.task_id),
                user_id=row.user_id,
                full_name=users[row.user_id].full_name if row.user_id in users else None,
                district=region_name(users[row.user_id].district) if row.user_id in users else None,
                comment=row.comment,
                file_path=row.file_path,
                status=row.status,
                score=row.score,
                faollik=row.faollik or 0,
                tashabbus=row.tashabbus or 0,
                intizom=row.intizom or 0,
                tasir=row.tasir or 0,
                reviewer_comment=row.reviewer_comment,
                created_at=row.created_at,
            )
            for row in rows
        ],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


@router.post("/submissions/{submission_id}/review", response_model=Message)
def review_submission(
    submission_id: int, payload: SubmissionReview, admin: AdminUser, db: DbSession, request: Request
):
    """Javobni baholash. Tasdiqlansa — ball reytingga qo'shiladi."""
    submission = db.query(TaskSubmission).filter(TaskSubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Javob topilmadi")

    target = db.query(User).filter(User.user_id == submission.user_id).first()
    if target and not in_scope(admin, target.district):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Boshqa hudud koordinatorining javobini baholab bo'lmaydi"
        )
    regrading = review_core(db, submission, payload, admin, can_regrade=is_global(admin))
    log_action(
        db,
        admin.user_id,
        "submission_regraded" if regrading else "submission_reviewed",
        f"#{submission_id} → {submission.status}",
        client_ip(request),
    )
    rating_service.recalc_republics_for_region(db, target.district if target else None)
    return Message(detail="Baho saqlandi")


def review_core(db, submission: TaskSubmission, payload: SubmissionReview, admin: User, *, can_regrade: bool) -> bool:
    """Javobni baholashning umumiy qismi (admin va sektor paneli uchun).

    Qaytaradi: qayta baholash bo'ldimi.
    """
    # Qayta baholash — faqat bosh administrator uchun: avvalgi ball
    # reytingdan olib tashlanadi, so'ng yangisi qo'yiladi
    regrading = False
    if submission.status == "approved":
        if not can_regrade:
            raise HTTPException(status.HTTP_409_CONFLICT, "Bu javob allaqachon baholangan")
        regrading = True
        rating_service.revoke(
            db,
            submission.user_id,
            source_type="task",
            source_id=submission.task_id,
            changed_by=admin.user_id,
            reason=f"«{submission.task_id}» topshirig'i qayta baholanmoqda",
        )

    task = db.query(UserTask).filter(UserTask.task_id == submission.task_id).first()

    # Baho hisobotdagi kabi 4 mezon bo'yicha (0–5 dan) yig'iladi: jami 0–20.
    # Reytingga esa topshiriqning o'z balidan oshmagan qiymat qo'shiladi.
    total = payload.total
    max_score = task.points if task and task.points else 5
    awarded = min(total, max_score)

    submission.faollik = payload.faollik
    submission.tashabbus = payload.tashabbus
    submission.intizom = payload.intizom
    submission.tasir = payload.tasir
    submission.score = total
    submission.reviewer_comment = payload.comment
    submission.reviewed_by = admin.user_id
    submission.status = "approved" if payload.approved else "rejected"
    db.commit()

    if payload.approved:
        change = rating_service.award(
            db,
            submission.user_id,
            points=awarded,
            source_type="task",
            source_id=submission.task_id,
            reason=f"«{task.title if task else submission.task_id}» topshirig'i baholandi",
            changed_by=admin.user_id,
            # Topshiriq muddati qaysi oyda bo'lsa — ball o'sha oyga
            period=_task_period(task, submission),
        )
        if task and task.assigned_to == submission.user_id:
            task.status = "completed"
            task.completed_by = submission.user_id
            task.completed_at = datetime.utcnow()
            db.commit()

        notify(
            db,
            submission.user_id,
            "Topshiriq qayta baholandi" if regrading else "Topshiriq baholandi",
            f"{total}/20 ball · reytingga +{awarded}"
            + (f" · Reyting: {change.old_rating} → {change.new_rating}" if change else "")
            + (f" · {payload.comment}" if payload.comment else ""),
            "success",
            "/cabinet/tasks",
        )
    else:
        # Qayta baholashda tasdiq olib tashlansa — topshiriq ham ochiq holatga qaytadi
        if regrading and task and task.completed_by == submission.user_id:
            task.status = "pending"
            task.completed_by = None
            task.completed_at = None
            db.commit()

        notify(
            db,
            submission.user_id,
            "Topshiriq qayta ishlashga qaytarildi",
            payload.comment or "Javobingiz qabul qilinmadi",
            "warning",
            "/cabinet/tasks",
        )
    return regrading


@router.get("/{task_id}", response_model=AdminTaskOut)
def task_detail(task_id: str, admin: AdminUser, db: DbSession):
    task = _scoped_tasks(db, admin).filter(UserTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topshiriq topilmadi")
    return _to_out(db, task, admin)


@router.put("/{task_id}", response_model=AdminTaskOut)
def update_task(task_id: str, payload: TaskUpdate, admin: AdminUser, db: DbSession, request: Request):
    task = _scoped_tasks(db, admin).filter(UserTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topshiriq topilmadi")

    data = payload.model_dump(exclude_unset=True)
    # Majburiy maydonlarni bo'shatib bo'lmaydi; qolganlari `null` bilan tozalanadi
    for key in ("title", "points", "priority", "status", "task_type"):
        if key in data and data[key] is None:
            data.pop(key)
    if "title" in data:
        data["title"] = data["title"].strip()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "O'zgartirish uchun maydon yuborilmadi")

    important = any(
        key in data and data[key] != getattr(task, key)
        for key in ("title", "description", "deadline", "points", "attachment")
    )
    for key, value in data.items():
        setattr(task, key, value)
    db.commit()

    # Muhim o'zgarish bo'lsa — ijrochilar xabardor qilinadi
    if important:
        for user_id in _target_users(db, task.assigned_to or "", admin):
            notify(
                db,
                user_id,
                "Topshiriq yangilandi",
                f"«{task.title}» · {task.points} ball"
                + (f" · muddat {task.deadline}" if task.deadline else ""),
                "info",
                "/cabinet/tasks",
            )

    log_action(db, admin.user_id, "task_updated", task_id, client_ip(request))
    return _to_out(db, task, admin)


@router.delete("/{task_id}", response_model=Message)
def delete_task(task_id: str, admin: AdminUser, db: DbSession, request: Request):
    task = _scoped_tasks(db, admin).filter(UserTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topshiriq topilmadi")

    approved = (
        db.query(func.count(TaskSubmission.id))
        .filter(TaskSubmission.task_id == task_id, TaskSubmission.status == "approved")
        .scalar()
        or 0
    )
    if approved:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Topshiriq bo'yicha {approved} ta baholangan javob bor — o'chirib bo'lmaydi",
        )

    db.query(TaskSubmission).filter(TaskSubmission.task_id == task_id).delete()
    db.delete(task)
    db.commit()
    log_action(db, admin.user_id, "task_deleted", task_id, client_ip(request))
    return Message(detail="Topshiriq o'chirildi")
