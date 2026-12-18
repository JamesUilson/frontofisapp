"""Yo'nalishlar bo'yicha testlar: ro'yxat, ishlash va sertifikat.

Oqim:

  1. `/directions` — yo'nalishlar (kiberjinoyatchilik, narkotika, …)
  2. `/quizzes` — yo'nalish ichidagi testlar
  3. `POST /quizzes/{id}/start` — urinish boshlanadi, savollar beriladi
     (to'g'ri javoblar **berilmaydi**)
  4. `POST /attempts/{id}/finish` — javoblar yuboriladi, natija hisoblanadi
  5. Foiz testning `pass_percent` idan yuqori bo'lsa — sertifikat kodi
     beriladi va u saytdagi umumiy sertifikat tizimida ko'rinadi.
"""
from __future__ import annotations

import json
import random
import secrets
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession, OptionalUser, client_ip
from app.core.config import settings
from app.models import Quiz, QuizAttempt, QuizDirection, QuizQuestion
from app.services import rating_service, learn_service
from app.services.logging_service import log_action

#: Vaqt tugagach javoblarni yuborish uchun beriladigan qo'shimcha muhlat (soniya)
STALE_GRACE_SECONDS = 120

router = APIRouter(tags=["quizzes"])


# --------------------------------------------------------------------- sxemalar
class DirectionOut(BaseModel):
    id: int
    slug: str
    title: str
    description: str | None = None
    color: str | None = None
    icon: str | None = None
    quiz_count: int = 0


class QuizOut(BaseModel):
    id: int
    direction_id: int | None = None
    direction_title: str | None = None
    title: str
    description: str | None = None
    time_limit: int
    question_count: int
    pass_percent: int
    max_attempts: int = 0
    has_certificate: bool = True
    points: int = 5
    questions_total: int = 0
    #: Foydalanuvchining eng yaxshi natijasi (kirgan bo'lsa)
    my_best_percent: int | None = None
    my_passed: bool = False
    my_attempts: int = 0
    my_cert_code: str | None = None


class QuestionOut(BaseModel):
    """Savol — to'g'ri javobsiz (foydalanuvchiga beriladigan ko'rinish)."""

    id: int
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    topic: str | None = None


class AttemptOut(BaseModel):
    attempt_id: int
    quiz_id: int
    title: str
    time_limit: int
    pass_percent: int
    started_at: datetime
    #: Necha soniya qoldi (sahifa yangilansa ham davom etadi)
    seconds_left: int
    questions: list[QuestionOut]


class FinishIn(BaseModel):
    #: {"12": "A", "13": "C"} — savol raqami va tanlangan variant
    answers: dict[str, str] = Field(default_factory=dict)


class ResultOut(BaseModel):
    attempt_id: int
    score: int
    total: int
    percent: int
    passed: bool
    pass_percent: int
    cert_code: str | None = None
    image_url: str | None = None
    verify_url: str | None = None
    detail: str = ""


# ------------------------------------------------------------------ yordamchi
def _quiz_out(db, quiz: Quiz, directions: dict[int, str], user=None) -> QuizOut:
    total = db.query(func.count(QuizQuestion.id)).filter(QuizQuestion.quiz_id == quiz.id).scalar() or 0

    best: QuizAttempt | None = None
    attempts = 0
    if user is not None:
        rows = (
            db.query(QuizAttempt)
            .filter(
                QuizAttempt.quiz_id == quiz.id,
                QuizAttempt.user_id == user.user_id,
                QuizAttempt.finished_at.isnot(None),
            )
            .all()
        )
        attempts = len(rows)
        best = max(rows, key=lambda row: row.percent, default=None)

    return QuizOut(
        id=quiz.id,
        direction_id=quiz.direction_id,
        direction_title=directions.get(quiz.direction_id or 0),
        title=quiz.title,
        description=quiz.description,
        time_limit=quiz.time_limit or 30,
        question_count=quiz.question_count or 10,
        pass_percent=quiz.pass_percent or 86,
        max_attempts=quiz.max_attempts or 0,
        has_certificate=bool(quiz.has_certificate),
        points=quiz.points or 0,
        questions_total=int(total),
        my_best_percent=best.percent if best else None,
        my_passed=bool(best and best.passed),
        my_attempts=attempts,
        my_cert_code=next((row.cert_code for row in (rows if user is not None else []) if row.cert_code), None)
        if user is not None
        else None,
    )


def _directions_map(db) -> dict[int, str]:
    return {row.id: row.title for row in db.query(QuizDirection).all()}


# ---------------------------------------------------------------------- ro'yxat
@router.get("/directions", response_model=list[DirectionOut])
def directions(db: DbSession):
    """Yo'nalishlar ro'yxati (ochiq)."""
    rows = (
        db.query(QuizDirection)
        .filter(QuizDirection.is_active.is_(True))
        .order_by(QuizDirection.sort_order, QuizDirection.id)
        .all()
    )
    hidden = learn_service.learn_quiz_ids(db)
    counts = dict(
        db.query(Quiz.direction_id, func.count(Quiz.id))
        .filter(Quiz.is_active.is_(True), ~Quiz.id.in_(list(hidden) or [0]))
        .group_by(Quiz.direction_id)
        .all()
    )
    return [
        DirectionOut(
            id=row.id,
            slug=row.slug,
            title=row.title,
            description=row.description,
            color=row.color,
            icon=row.icon,
            quiz_count=int(counts.get(row.id, 0) or 0),
        )
        for row in rows
    ]


@router.get("/quizzes", response_model=list[QuizOut])
def quizzes(
    db: DbSession,
    user: OptionalUser = None,
    direction: str | None = Query(None, description="Yo'nalish slug yoki id"),
    q: str | None = None,
):
    """Testlar ro'yxati. Kirgan foydalanuvchiga o'z natijasi ham ko'rsatiladi."""
    # Interaktiv kurslarning yakuniy testlari kurs sahifasida topshiriladi — umumiy ro'yxatda ko'rinmaydi
    hidden = learn_service.learn_quiz_ids(db)
    query = db.query(Quiz).filter(Quiz.is_active.is_(True), ~Quiz.id.in_(list(hidden) or [0]))

    if direction:
        row = (
            db.query(QuizDirection)
            .filter(
                (QuizDirection.slug == direction)
                | (QuizDirection.id == (int(direction) if direction.isdigit() else -1))
            )
            .first()
        )
        query = query.filter(Quiz.direction_id == (row.id if row else -1))
    if q:
        query = query.filter(Quiz.title.ilike(f"%{q.strip()}%"))

    rows = query.order_by(Quiz.id.desc()).all()
    directions_map = _directions_map(db)
    return [_quiz_out(db, row, directions_map, user) for row in rows]


@router.get("/quizzes/{quiz_id}", response_model=QuizOut)
def quiz_detail(quiz_id: int, db: DbSession, user: OptionalUser = None):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.is_active.is_(True)).first()
    if not quiz:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test topilmadi")
    return _quiz_out(db, quiz, _directions_map(db), user)


# ----------------------------------------------------------------- test ishlash
@router.post("/quizzes/{quiz_id}/start", response_model=AttemptOut)
def start_quiz(quiz_id: int, user: CurrentUser, db: DbSession):
    """Testni boshlash. Tugallanmagan urinish bo'lsa — o'sha davom etadi."""
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.is_active.is_(True)).first()
    if not quiz:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test topilmadi")
    if learn_service.quiz_course(db, quiz.id) or learn_service.is_final_quiz(db, quiz.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Bu «Huquqingni bil» interaktiv kursining yakuniy testi — uni kurs sahifasida (/learn) darslarni tugatgach topshiring",
        )

    pool = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz_id).all()
    if not pool:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu testga hali savol qo'shilmagan")

    # Tugallanmagan urinish — davom ettiramiz (sahifa yopilib qolgan bo'lsa)
    open_attempt = (
        db.query(QuizAttempt)
        .filter(
            QuizAttempt.quiz_id == quiz_id,
            QuizAttempt.user_id == user.user_id,
            QuizAttempt.finished_at.is_(None),
        )
        .order_by(QuizAttempt.id.desc())
        .first()
    )

    # Vaqti o'tib ketgan, javobi yuborilmagan urinish — hisobga olinmaydi va
    # o'chiriladi (aks holda sahifa qayta ochilganda 0% bilan yakunlanib qolardi)
    if open_attempt is not None:
        spent = (datetime.utcnow() - open_attempt.started_at).total_seconds()
        if spent > (quiz.time_limit or 30) * 60 + STALE_GRACE_SECONDS:
            db.delete(open_attempt)
            db.commit()
            open_attempt = None

    if open_attempt is None:
        done = (
            db.query(func.count(QuizAttempt.id))
            .filter(
                QuizAttempt.quiz_id == quiz_id,
                QuizAttempt.user_id == user.user_id,
                QuizAttempt.finished_at.isnot(None),
            )
            .scalar()
            or 0
        )
        if quiz.max_attempts and done >= quiz.max_attempts:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Urinishlar soni tugadi ({quiz.max_attempts} marta)",
            )

        count = min(quiz.question_count or 10, len(pool))
        chosen = random.sample(pool, count)
        open_attempt = QuizAttempt(
            quiz_id=quiz_id,
            user_id=user.user_id,
            question_ids=json.dumps([row.id for row in chosen]),
            started_at=datetime.utcnow(),
            total=count,
        )
        db.add(open_attempt)
        db.commit()
        db.refresh(open_attempt)

    ids = json.loads(open_attempt.question_ids or "[]")
    by_id = {row.id: row for row in pool}
    questions = [by_id[qid] for qid in ids if qid in by_id]

    spent = (datetime.utcnow() - open_attempt.started_at).total_seconds()
    seconds_left = max(0, int((quiz.time_limit or 30) * 60 - spent))

    return AttemptOut(
        attempt_id=open_attempt.id,
        quiz_id=quiz.id,
        title=quiz.title,
        time_limit=quiz.time_limit or 30,
        pass_percent=quiz.pass_percent or 86,
        started_at=open_attempt.started_at,
        seconds_left=seconds_left,
        questions=[
            QuestionOut(
                id=row.id,
                question_text=row.question_text,
                option_a=row.option_a,
                option_b=row.option_b,
                option_c=row.option_c,
                option_d=row.option_d,
                topic=row.topic,
            )
            for row in questions
        ],
    )


def _issue_certificate(db, quiz: Quiz, attempt: QuizAttempt) -> None:
    """O'tgan urinishga sertifikat kodi beradi."""
    if not quiz.has_certificate or attempt.cert_code:
        return
    raw = secrets.token_hex(4).upper()
    attempt.cert_code = f"{raw[:4]}-{raw[4:]}"
    attempt.cert_issued_at = datetime.utcnow()


@router.post("/attempts/{attempt_id}/finish", response_model=ResultOut)
def finish_attempt(
    attempt_id: int, payload: FinishIn, user: CurrentUser, db: DbSession, request: Request
):
    """Javoblarni yuborish va natijani olish."""
    attempt = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.id == attempt_id, QuizAttempt.user_id == user.user_id)
        .first()
    )
    if not attempt:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Urinish topilmadi")
    if attempt.finished_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu urinish allaqachon yakunlangan")

    quiz = db.query(Quiz).filter(Quiz.id == attempt.quiz_id).first()
    if not quiz:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test topilmadi")

    spent = (datetime.utcnow() - attempt.started_at).total_seconds()
    if not payload.answers and spent > (quiz.time_limit or 30) * 60 + STALE_GRACE_SECONDS:
        db.delete(attempt)
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "Test vaqti allaqachon tugagan — testni qaytadan boshlang")

    ids = json.loads(attempt.question_ids or "[]")
    questions = db.query(QuizQuestion).filter(QuizQuestion.id.in_(ids or [0])).all()
    correct_by_id = {row.id: (row.correct_answer or "").upper() for row in questions}

    answers = {str(key): str(value).upper() for key, value in (payload.answers or {}).items()}
    score = sum(1 for qid in ids if answers.get(str(qid)) == correct_by_id.get(qid))
    total = len(ids) or (quiz.question_count or 1)
    percent = round(score / total * 100) if total else 0
    passed = percent >= (quiz.pass_percent or 86)

    attempt.answers = json.dumps(answers)
    attempt.finished_at = datetime.utcnow()
    attempt.score = score
    attempt.total = total
    attempt.percent = percent
    attempt.passed = passed

    if passed:
        _issue_certificate(db, quiz, attempt)
    db.commit()
    db.refresh(attempt)

    # Ball faqat birinchi marta o'tganda beriladi
    if passed and quiz.points:
        earlier = (
            db.query(func.count(QuizAttempt.id))
            .filter(
                QuizAttempt.quiz_id == quiz.id,
                QuizAttempt.user_id == user.user_id,
                QuizAttempt.passed.is_(True),
                QuizAttempt.id != attempt.id,
            )
            .scalar()
            or 0
        )
        if not earlier:
            rating_service.award(
                db,
                user.user_id,
                points=quiz.points,
                source_type="task",
                source_id=f"quiz-{quiz.id}",
                reason=f"«{quiz.title}» testi topshirildi",
            )

    log_action(db, user.user_id, "quiz_finished", f"{quiz.title}: {percent}%", client_ip(request))

    return ResultOut(
        attempt_id=attempt.id,
        score=score,
        total=total,
        percent=percent,
        passed=passed,
        pass_percent=quiz.pass_percent or 86,
        cert_code=attempt.cert_code,
        image_url=(
            f"{settings.API_V1_PREFIX}/certificates/{attempt.cert_code}.png"
            if attempt.cert_code
            else None
        ),
        verify_url=(
            f"{settings.public_url}/verify/{attempt.cert_code}" if attempt.cert_code else None
        ),
        detail=(
            "Tabriklaymiz! Test muvaffaqiyatli topshirildi."
            if passed
            else f"Sertifikat uchun kamida {quiz.pass_percent or 86}% kerak. Qayta urinib ko'ring."
        ),
    )


@router.get("/me/quiz-attempts", response_model=list[dict])
def my_attempts(user: CurrentUser, db: DbSession, limit: int = Query(50, ge=1, le=200)):
    """Mening test natijalarim."""
    rows = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.user_id, QuizAttempt.finished_at.isnot(None))
        .order_by(QuizAttempt.finished_at.desc())
        .limit(limit)
        .all()
    )
    titles = {row.id: row.title for row in db.query(Quiz).all()}
    return [
        {
            "attempt_id": row.id,
            "quiz_id": row.quiz_id,
            "title": titles.get(row.quiz_id),
            "score": row.score,
            "total": row.total,
            "percent": row.percent,
            "passed": bool(row.passed),
            "finished_at": row.finished_at,
            "cert_code": row.cert_code,
        }
        for row in rows
    ]
