"""Testlar boshqaruvi (administrator).

  • yo'nalishlar: qo'shish, tahrirlash, o'chirish
  • testlar: sozlamalari (vaqt, savollar soni, o'tish foizi, sertifikat)
  • savollar: qo'lda qo'shish, tahrirlash, o'chirish, Excel'dan yuklash
  • botdagi testlardan savollarni ko'chirish (bitta savollar bazasi)
  • natijalar: kim topshirdi, qancha foiz, sertifikat kodi
"""
from __future__ import annotations

import io
from datetime import datetime

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import AnyStaffUser, DbSession, client_ip
from app.models import Quiz, QuizAttempt, QuizDirection, QuizQuestion, Role, User
from app.schemas.common import Message, Page as PageSchema
from app.services import bot_data, learn_service
from app.services.logging_service import log_action

router = APIRouter(prefix="/admin/quizzes", tags=["admin:quizzes"])

ANSWERS = ("A", "B", "C", "D")


def _ensure_manager(admin: User) -> None:
    """Testlarni faqat bosh administrator va matbuot koordinatori boshqaradi."""
    if admin.role not in (Role.SUPERADMIN, Role.CONTENT):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Testlarni faqat bosh administrator va matbuot koordinatori boshqaradi",
        )


# --------------------------------------------------------------------- sxemalar
class DirectionIn(BaseModel):
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    title: str = Field(min_length=2, max_length=255)
    description: str | None = Field(None, max_length=2000)
    color: str | None = Field(None, max_length=32)
    icon: str | None = Field(None, max_length=64)
    sort_order: int = 0
    is_active: bool = True


class DirectionRow(DirectionIn):
    id: int
    quiz_count: int = 0


class QuizIn(BaseModel):
    direction_id: int | None = None
    title: str = Field(min_length=3, max_length=255)
    description: str | None = Field(None, max_length=3000)
    time_limit: int = Field(30, ge=1, le=600)
    question_count: int = Field(10, ge=1, le=200)
    pass_percent: int = Field(86, ge=1, le=100)
    max_attempts: int = Field(0, ge=0, le=50)
    has_certificate: bool = True
    template_id: int | None = None
    points: int = Field(5, ge=0, le=20)
    is_active: bool = True


class QuizRow(QuizIn):
    id: int
    direction_title: str | None = None
    questions_total: int = 0
    attempts_total: int = 0
    passed_total: int = 0
    bot_test_id: int | None = None
    created_at: datetime


class QuestionIn(BaseModel):
    question_text: str = Field(min_length=3)
    option_a: str = Field(min_length=1)
    option_b: str = Field(min_length=1)
    option_c: str = Field(min_length=1)
    option_d: str = Field(min_length=1)
    correct_answer: str = Field(pattern="^[ABCDabcd]$")
    topic: str | None = Field(None, max_length=128)


class QuestionRow(QuestionIn):
    id: int


class AttemptRow(BaseModel):
    id: int
    user_id: str
    full_name: str | None = None
    quiz_title: str | None = None
    score: int
    total: int
    percent: int
    passed: bool
    cert_code: str | None = None
    finished_at: datetime | None = None


# ------------------------------------------------------------------ yo'nalishlar
@router.get("/directions", response_model=list[DirectionRow])
def list_directions(admin: AnyStaffUser, db: DbSession):
    counts = dict(
        db.query(Quiz.direction_id, func.count(Quiz.id)).group_by(Quiz.direction_id).all()
    )
    rows = db.query(QuizDirection).order_by(QuizDirection.sort_order, QuizDirection.id).all()
    return [
        DirectionRow(
            id=row.id,
            slug=row.slug,
            title=row.title,
            description=row.description,
            color=row.color,
            icon=row.icon,
            sort_order=row.sort_order or 0,
            is_active=bool(row.is_active),
            quiz_count=int(counts.get(row.id, 0) or 0),
        )
        for row in rows
    ]


@router.post("/directions", response_model=DirectionRow, status_code=status.HTTP_201_CREATED)
def create_direction(payload: DirectionIn, admin: AnyStaffUser, db: DbSession, request: Request):
    _ensure_manager(admin)
    if db.query(QuizDirection).filter(QuizDirection.slug == payload.slug).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Bunday kod band")

    row = QuizDirection(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    log_action(db, admin.user_id, "quiz_direction_created", row.title, client_ip(request))
    return DirectionRow(**payload.model_dump(), id=row.id, quiz_count=0)


@router.put("/directions/{direction_id}", response_model=DirectionRow)
def update_direction(direction_id: int, payload: DirectionIn, admin: AnyStaffUser, db: DbSession):
    _ensure_manager(admin)
    row = db.query(QuizDirection).filter(QuizDirection.id == direction_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Yo'nalish topilmadi")

    taken = (
        db.query(QuizDirection)
        .filter(QuizDirection.slug == payload.slug, QuizDirection.id != direction_id)
        .first()
    )
    if taken:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bunday kod band")

    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    db.commit()
    count = db.query(func.count(Quiz.id)).filter(Quiz.direction_id == direction_id).scalar() or 0
    return DirectionRow(**payload.model_dump(), id=row.id, quiz_count=int(count))


@router.delete("/directions/{direction_id}", response_model=Message)
def delete_direction(direction_id: int, admin: AnyStaffUser, db: DbSession):
    _ensure_manager(admin)
    row = db.query(QuizDirection).filter(QuizDirection.id == direction_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Yo'nalish topilmadi")
    used = db.query(func.count(Quiz.id)).filter(Quiz.direction_id == direction_id).scalar() or 0
    if used:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Yo'nalishda {used} ta test bor — avval ularni ko'chiring yoki o'chiring",
        )
    db.delete(row)
    db.commit()
    return Message(detail="Yo'nalish o'chirildi")


# ----------------------------------------------------------------------- testlar
def _quiz_row(db, quiz: Quiz, titles: dict[int, str]) -> QuizRow:
    questions = db.query(func.count(QuizQuestion.id)).filter(QuizQuestion.quiz_id == quiz.id).scalar() or 0
    attempts = (
        db.query(func.count(QuizAttempt.id))
        .filter(QuizAttempt.quiz_id == quiz.id, QuizAttempt.finished_at.isnot(None))
        .scalar()
        or 0
    )
    passed = (
        db.query(func.count(QuizAttempt.id))
        .filter(QuizAttempt.quiz_id == quiz.id, QuizAttempt.passed.is_(True))
        .scalar()
        or 0
    )
    return QuizRow(
        id=quiz.id,
        direction_id=quiz.direction_id,
        direction_title=titles.get(quiz.direction_id or 0),
        title=quiz.title,
        description=quiz.description,
        time_limit=quiz.time_limit or 30,
        question_count=quiz.question_count or 10,
        pass_percent=quiz.pass_percent or 86,
        max_attempts=quiz.max_attempts or 0,
        has_certificate=bool(quiz.has_certificate),
        template_id=quiz.template_id,
        points=quiz.points or 0,
        is_active=bool(quiz.is_active),
        questions_total=int(questions),
        attempts_total=int(attempts),
        passed_total=int(passed),
        bot_test_id=quiz.bot_test_id,
        created_at=quiz.created_at,
    )


@router.get("", response_model=list[QuizRow])
def list_quizzes(admin: AnyStaffUser, db: DbSession, direction_id: int | None = None):
    # Interaktiv kurslarning yakuniy testlari ham shu ro'yxatda («Interaktiv kurslar» yo'nalishi)
    query = db.query(Quiz)
    if direction_id:
        query = query.filter(Quiz.direction_id == direction_id)
    titles = {row.id: row.title for row in db.query(QuizDirection).all()}
    return [_quiz_row(db, row, titles) for row in query.order_by(Quiz.id.desc()).all()]


def _check_template(db, payload: QuizIn) -> None:
    """Sertifikat beriladigan bo'lsa — qaysi shablon ekani aniq bo'lishi shart."""
    from app.models import CertificateTemplate

    if not payload.has_certificate:
        return
    if not payload.template_id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Sertifikat beriladigan bo'lsa, sertifikat shablonini tanlang",
        )
    row = (
        db.query(CertificateTemplate)
        .filter(
            CertificateTemplate.id == payload.template_id,
            CertificateTemplate.is_active.is_(True),
        )
        .first()
    )
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sertifikat shabloni topilmadi")


@router.post("", response_model=QuizRow, status_code=status.HTTP_201_CREATED)
def create_quiz(payload: QuizIn, admin: AnyStaffUser, db: DbSession, request: Request):
    _ensure_manager(admin)
    _check_template(db, payload)
    quiz = Quiz(**payload.model_dump(), created_by=admin.user_id, created_at=datetime.utcnow())
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    log_action(db, admin.user_id, "quiz_created", quiz.title, client_ip(request))
    titles = {row.id: row.title for row in db.query(QuizDirection).all()}
    return _quiz_row(db, quiz, titles)


@router.put("/{quiz_id}", response_model=QuizRow)
def update_quiz(quiz_id: int, payload: QuizIn, admin: AnyStaffUser, db: DbSession):
    _ensure_manager(admin)
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if not quiz:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test topilmadi")
    _check_template(db, payload)
    for key, value in payload.model_dump().items():
        setattr(quiz, key, value)
    # Interaktiv kurs testi bo'lsa — sozlamalar kursga ham ko'chadi
    course = learn_service.quiz_course(db, quiz.id)
    if course is not None:
        course.pass_percent = quiz.pass_percent or course.pass_percent
        course.exam_size = quiz.question_count or course.exam_size
        course.template_id = quiz.template_id
        course.has_certificate = bool(quiz.has_certificate)
    db.commit()
    titles = {row.id: row.title for row in db.query(QuizDirection).all()}
    return _quiz_row(db, quiz, titles)


@router.delete("/{quiz_id}", response_model=Message)
def delete_quiz(quiz_id: int, admin: AnyStaffUser, db: DbSession):
    _ensure_manager(admin)
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if not quiz:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test topilmadi")
    if learn_service.quiz_course(db, quiz.id) or learn_service.is_final_quiz(db, quiz.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Bu interaktiv kursning yakuniy testi — o'chirib bo'lmaydi. Savollarini tahrirlang yoki kursni yashiring",
        )
    db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz_id).delete()
    db.delete(quiz)
    db.commit()
    return Message(detail="Test va uning savollari o'chirildi")


# ---------------------------------------------------------------------- savollar
@router.get("/{quiz_id}/questions", response_model=list[QuestionRow])
def list_questions(quiz_id: int, admin: AnyStaffUser, db: DbSession):
    rows = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.quiz_id == quiz_id)
        .order_by(QuizQuestion.sort_order, QuizQuestion.id)
        .all()
    )
    return [
        QuestionRow(
            id=row.id,
            question_text=row.question_text,
            option_a=row.option_a,
            option_b=row.option_b,
            option_c=row.option_c,
            option_d=row.option_d,
            correct_answer=row.correct_answer,
            topic=row.topic,
        )
        for row in rows
    ]


@router.post("/{quiz_id}/questions", response_model=QuestionRow, status_code=status.HTTP_201_CREATED)
def create_question(quiz_id: int, payload: QuestionIn, admin: AnyStaffUser, db: DbSession):
    _ensure_manager(admin)
    if not db.query(Quiz).filter(Quiz.id == quiz_id).first():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test topilmadi")

    data = payload.model_dump()
    data["correct_answer"] = data["correct_answer"].upper()
    row = QuizQuestion(quiz_id=quiz_id, **data)
    db.add(row)
    db.commit()
    db.refresh(row)
    return QuestionRow(id=row.id, **data)


@router.put("/questions/{question_id}", response_model=QuestionRow)
def update_question(question_id: int, payload: QuestionIn, admin: AnyStaffUser, db: DbSession):
    _ensure_manager(admin)
    row = db.query(QuizQuestion).filter(QuizQuestion.id == question_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Savol topilmadi")
    data = payload.model_dump()
    data["correct_answer"] = data["correct_answer"].upper()
    for key, value in data.items():
        setattr(row, key, value)
    db.commit()
    return QuestionRow(id=row.id, **data)


@router.delete("/questions/{question_id}", response_model=Message)
def delete_question(question_id: int, admin: AnyStaffUser, db: DbSession):
    _ensure_manager(admin)
    row = db.query(QuizQuestion).filter(QuizQuestion.id == question_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Savol topilmadi")
    db.delete(row)
    db.commit()
    return Message(detail="Savol o'chirildi")


@router.post("/{quiz_id}/questions/excel", response_model=dict)
async def upload_questions_excel(
    quiz_id: int, admin: AnyStaffUser, db: DbSession, file: UploadFile = File(...)
):
    """Excel orqali savollar: Savol | A | B | C | D | To'g'ri javob."""
    _ensure_manager(admin)
    if not db.query(Quiz).filter(Quiz.id == quiz_id).first():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test topilmadi")

    content = await file.read()
    try:
        import openpyxl

        book = openpyxl.load_workbook(io.BytesIO(content))
        sheet = book.active
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Fayl .xlsx formatida bo'lishi kerak")

    added, skipped = 0, 0
    for row in sheet.iter_rows(min_row=2, values_only=True):
        if not row or not row[0]:
            continue
        try:
            text, a, b, c, d, correct = row[0], row[1], row[2], row[3], row[4], row[5]
            correct = str(correct).strip().upper()
            if correct not in ANSWERS or not all([text, a, b, c, d]):
                skipped += 1
                continue
            db.add(
                QuizQuestion(
                    quiz_id=quiz_id,
                    question_text=str(text),
                    option_a=str(a),
                    option_b=str(b),
                    option_c=str(c),
                    option_d=str(d),
                    correct_answer=correct,
                )
            )
            added += 1
        except Exception:
            skipped += 1
    db.commit()
    return {"added": added, "skipped": skipped, "detail": f"{added} ta savol qo'shildi"}


# ------------------------------------------------------- botdagi testlar (import)
@router.get("/bot-tests", response_model=list[dict])
def bot_tests(admin: AnyStaffUser, db: DbSession):
    """Botdagi testlar ro'yxati — savollarini saytga ko'chirish uchun."""
    rows = bot_data.tests(db)
    imported = {
        row.bot_test_id: row.id for row in db.query(Quiz).filter(Quiz.bot_test_id.isnot(None)).all()
    }
    return [
        {
            "id": row.get("id"),
            "title": row.get("title"),
            "description": row.get("description"),
            "time_limit": row.get("time_limit"),
            "question_count": row.get("question_count"),
            "questions_total": row.get("questions_total"),
            "imported_quiz_id": imported.get(row.get("id")),
        }
        for row in rows
    ]


@router.post("/import-bot/{bot_test_id}", response_model=QuizRow)
def import_bot_test(
    bot_test_id: int,
    admin: AnyStaffUser,
    db: DbSession,
    request: Request,
    direction_id: int | None = Query(None),
):
    """Botdagi testning savollarini saytga ko'chiradi (yangi test yaratiladi)."""
    _ensure_manager(admin)
    info = bot_data.test_by_id(db, bot_test_id)
    if not info:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Botda bunday test topilmadi")

    questions = bot_data.test_questions(db, bot_test_id)
    if not questions:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu testda savol yo'q")

    quiz = db.query(Quiz).filter(Quiz.bot_test_id == bot_test_id).first()
    if quiz is None:
        quiz = Quiz(bot_test_id=bot_test_id, created_by=admin.user_id, created_at=datetime.utcnow())
        db.add(quiz)

    quiz.title = info.get("title") or f"Bot testi #{bot_test_id}"
    quiz.description = info.get("description")
    quiz.time_limit = int(info.get("time_limit") or 30)
    quiz.question_count = int(info.get("question_count") or len(questions))
    if direction_id:
        quiz.direction_id = direction_id
    quiz.is_active = True
    db.commit()
    db.refresh(quiz)

    # Savollarni qaytadan yozamiz — botdagi nusxa asosiy hisoblanadi
    db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz.id).delete()
    for item in questions:
        correct = str(item.get("correct_answer") or "").strip().upper()
        if correct not in ANSWERS:
            continue
        db.add(
            QuizQuestion(
                quiz_id=quiz.id,
                question_text=str(item.get("question_text") or ""),
                option_a=str(item.get("option_a") or ""),
                option_b=str(item.get("option_b") or ""),
                option_c=str(item.get("option_c") or ""),
                option_d=str(item.get("option_d") or ""),
                correct_answer=correct,
            )
        )
    db.commit()

    log_action(db, admin.user_id, "quiz_imported_from_bot", quiz.title, client_ip(request))
    titles = {row.id: row.title for row in db.query(QuizDirection).all()}
    return _quiz_row(db, quiz, titles)


# ---------------------------------------------------------------------- natijalar
@router.get("/attempts", response_model=PageSchema[AttemptRow])
def list_attempts(
    admin: AnyStaffUser,
    db: DbSession,
    quiz_id: int | None = None,
    passed: bool | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    query = db.query(QuizAttempt).filter(QuizAttempt.finished_at.isnot(None))
    if quiz_id:
        query = query.filter(QuizAttempt.quiz_id == quiz_id)
    if passed is not None:
        query = query.filter(QuizAttempt.passed.is_(passed))

    total = query.count()
    rows = (
        query.order_by(QuizAttempt.finished_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    names = {
        row.user_id: row.full_name
        for row in db.query(User.user_id, User.full_name)
        .filter(User.user_id.in_([item.user_id for item in rows] or [""]))
        .all()
    }
    titles = {row.id: row.title for row in db.query(Quiz).all()}

    return PageSchema[AttemptRow](
        items=[
            AttemptRow(
                id=row.id,
                user_id=row.user_id,
                full_name=names.get(row.user_id),
                quiz_title=titles.get(row.quiz_id),
                score=row.score,
                total=row.total,
                percent=row.percent,
                passed=bool(row.passed),
                cert_code=row.cert_code,
                finished_at=row.finished_at,
            )
            for row in rows
        ],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )
