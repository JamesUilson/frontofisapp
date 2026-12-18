"""Interaktiv kurslar (o'quvchi tomoni).

  GET  /learn/courses                       — kurslar, darslar va mening holatim
  GET  /learn/me                            — XP, streak, kunlik maqsad
  GET  /learn/leaderboard?scope=week|all    — reyting
  GET  /learn/lessons/{id}                  — dars: video, qo'llanma, mashqlar
  POST /learn/lessons/{id}/video            — videoni ko'rdim
  POST /learn/lessons/{id}/complete         — dars yakuni (server qayta tekshiradi)
  POST /learn/courses/{id}/exam             — yakuniy imtihonni boshlash (javoblar yashirin)
  POST /learn/exams/{id}/check              — bitta savolni tekshirish
  POST /learn/exams/{id}/finish             — natija va sertifikat (yakuniy testda javoblar shu yerda)
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession, OptionalUser, client_ip
from app.core.config import settings
from app.models import LearnCourse, LearnExam, LearnLesson, LearnProfile, LearnProgress, QuizAttempt, User
from app.services import learn_service
from app.services.logging_service import log_action
from app.utils.regions import region_name

router = APIRouter(prefix="/learn", tags=["learn"])


def _course_out(db, course: LearnCourse, progress: dict, user: User | None) -> dict:
    lessons = learn_service.course_lessons(db, course.id)
    rows = []
    for lesson in lessons:
        p = progress.get(lesson.id)
        rows.append(
            {
                "id": lesson.id,
                "title": lesson.title,
                "summary": lesson.summary,
                "has_video": bool(lesson.video_url),
                "exercises": len(learn_service.exercises_of(lesson)),
                "xp": lesson.xp,
                "stars": p.stars if p else 0,
                "done": bool(p and p.completed_at),
            }
        )
    cert = None
    if user is not None and course.quiz_id:
        attempt = (
            db.query(QuizAttempt)
            .filter(QuizAttempt.quiz_id == course.quiz_id, QuizAttempt.user_id == user.user_id,
                    QuizAttempt.cert_code.isnot(None))
            .first()
        )
        cert = attempt.cert_code if attempt else None
    best = None
    if user is not None:
        exam = (
            db.query(LearnExam)
            .filter(LearnExam.course_id == course.id, LearnExam.user_id == user.user_id, LearnExam.finished_at.isnot(None))
            .order_by(LearnExam.percent.desc())
            .first()
        )
        best = exam.percent if exam else None
    return {
        "id": course.id,
        "slug": course.slug,
        "title": course.title,
        "subtitle": course.subtitle,
        "description": course.description,
        "color": course.color,
        "icon": course.icon,
        "has_certificate": course.has_certificate,
        "pass_percent": course.pass_percent,
        "exam_size": course.exam_size,
        "lessons": rows,
        "done": bool(rows) and all(r["done"] for r in rows),
        "cert_code": cert,
        "exam_best": best,
        "exam": learn_service.exam_info(db, course),
    }


@router.get("/courses")
def courses(db: DbSession, user: OptionalUser):
    rows = (
        db.query(LearnCourse)
        .filter(LearnCourse.is_active.is_(True))
        .order_by(LearnCourse.sort_order, LearnCourse.id)
        .all()
    )
    progress = learn_service.progress_map(db, user.user_id if user else None)
    return [_course_out(db, course, progress, user) for course in rows]


@router.get("/me")
def me(user: CurrentUser, db: DbSession):
    row = learn_service.profile(db, user.user_id, create=False)
    data = learn_service.profile_out(row)
    certs = (
        db.query(QuizAttempt)
        .join(LearnCourse, LearnCourse.quiz_id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == user.user_id, QuizAttempt.cert_code.isnot(None))
        .count()
    )
    from app.services import learn_certificates

    data["graduation_code"] = learn_certificates.graduation_code(db, user.user_id)
    data["certificates"] = certs + (1 if data["graduation_code"] else 0)
    return data


@router.get("/leaderboard")
def leaderboard(db: DbSession, user: OptionalUser, scope: str = Query("week", pattern="^(week|all)$")):
    query = db.query(LearnProfile)
    if scope == "week":
        query = query.filter(LearnProfile.week_key == learn_service.week_key(), LearnProfile.week_xp > 0)
        query = query.order_by(LearnProfile.week_xp.desc())
    else:
        query = query.filter(LearnProfile.xp > 0).order_by(LearnProfile.xp.desc())
    rows = query.limit(20).all()
    users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_([r.user_id for r in rows] or [""])).all()}
    out = []
    for index, row in enumerate(rows, start=1):
        person = users.get(row.user_id)
        out.append(
            {
                "rank": index,
                "user_id": row.user_id if user else None,
                "me": bool(user and user.user_id == row.user_id),
                "name": (person.full_name if person else None) or "—",
                "avatar": person.avatar if person else None,
                "region": region_name(person.district) if person and person.district else None,
                "xp": row.week_xp if scope == "week" else row.xp,
                "streak": learn_service.live_streak(row),
            }
        )
    return out


def _lesson(db, lesson_id: int) -> LearnLesson:
    lesson = db.get(LearnLesson, lesson_id)
    if lesson is None or not lesson.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dars topilmadi")
    course = db.get(LearnCourse, lesson.course_id)
    if course is None or not course.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kurs topilmadi")
    return lesson


@router.get("/lessons/{lesson_id}")
def lesson_detail(lesson_id: int, user: CurrentUser, db: DbSession):
    lesson = _lesson(db, lesson_id)
    if not learn_service.can_open(db, user, lesson):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Avval oldingi darsni tugating")
    course = db.get(LearnCourse, lesson.course_id)
    lessons = learn_service.course_lessons(db, course.id)
    progress = (
        db.query(LearnProgress)
        .filter(LearnProgress.user_id == user.user_id, LearnProgress.lesson_id == lesson.id)
        .first()
    )
    return {
        "id": lesson.id,
        "title": lesson.title,
        "summary": lesson.summary,
        "video_url": lesson.video_url,
        "guide": learn_service.guide_of(lesson),
        "exercises": learn_service.exercises_of(lesson),
        "xp": lesson.xp,
        "index": [row.id for row in lessons].index(lesson.id) + 1 if lesson in lessons else 1,
        "count": len(lessons),
        "course": {"id": course.id, "title": course.title, "color": course.color, "icon": course.icon},
        "video_done": bool(progress and progress.video_done),
        "done": bool(progress and progress.completed_at),
        "stars": progress.stars if progress else 0,
    }


@router.post("/lessons/{lesson_id}/video")
def video_done(lesson_id: int, user: CurrentUser, db: DbSession):
    lesson = _lesson(db, lesson_id)
    row = (
        db.query(LearnProgress)
        .filter(LearnProgress.user_id == user.user_id, LearnProgress.lesson_id == lesson.id)
        .first()
    )
    if row is None:
        row = LearnProgress(user_id=user.user_id, lesson_id=lesson.id, course_id=lesson.course_id,
                            stars=0, best_accuracy=0, attempts=0, xp_earned=0)
        db.add(row)
    row.video_done = True
    row.updated_at = datetime.utcnow()
    db.commit()
    return {"ok": True}


class CompleteIn(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    mistakes: list[str] = Field(default_factory=list, max_length=200)
    seconds: int = Field(default=0, ge=0, le=86400)


@router.post("/lessons/{lesson_id}/complete")
def complete(lesson_id: int, payload: CompleteIn, user: CurrentUser, db: DbSession, request: Request):
    lesson = _lesson(db, lesson_id)
    if not learn_service.can_open(db, user, lesson):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Avval oldingi darsni tugating")
    result = learn_service.complete_lesson(db, user, lesson, payload.answers, payload.mistakes, payload.seconds)
    log_action(db, user.user_id, "learn_lesson", f"#{lesson.id} {result['accuracy']}%", client_ip(request))
    return result


# ------------------------------------------------------------------ imtihon
def _course(db, course_id: int) -> LearnCourse:
    course = db.get(LearnCourse, course_id)
    if course is None or not course.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kurs topilmadi")
    return course


@router.post("/courses/{course_id}/exam")
def exam_start(course_id: int, user: CurrentUser, db: DbSession):
    course = _course(db, course_id)
    exam, items, meta = learn_service.start_exam(db, user, course)
    return {
        "exam_id": exam.id,
        "course": {"id": course.id, "title": course.title, "color": course.color, "icon": course.icon},
        "pass_percent": meta["pass_percent"],
        "mode": meta["mode"],
        "time_limit": meta["time_limit"],
        "items": items,
    }


@router.get("/final")
def final_info(db: DbSession, user: OptionalUser):
    """Yo'l oxiridagi yakuniy test: ochiqmi, qaysi kurslar tugagan, sertifikat."""
    from app.services import learn_final

    return learn_final.status_for(db, user)


@router.post("/final/exam")
def final_start(user: CurrentUser, db: DbSession):
    from app.services import learn_final

    exam, items, meta = learn_final.start(db, user)
    return {
        "exam_id": exam.id,
        "course": {"id": 0, "title": "Yakuniy test", "color": learn_final.FINAL_COLOR, "icon": "trophy"},
        "pass_percent": meta["pass_percent"],
        "mode": meta["mode"],
        "time_limit": meta["time_limit"],
        "items": items,
    }


def _exam(db, exam_id: int, user: User) -> LearnExam:
    exam = db.get(LearnExam, exam_id)
    if exam is None or exam.user_id != user.user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Imtihon topilmadi")
    return exam


class CheckIn(BaseModel):
    key: str = Field(max_length=120)
    value: Any = None


@router.post("/exams/{exam_id}/check")
def exam_check(exam_id: int, payload: CheckIn, user: CurrentUser, db: DbSession):
    exam = _exam(db, exam_id, user)
    return learn_service.check_exam(db, exam, payload.key, payload.value)


class FinishIn(BaseModel):
    #: Yakuniy test javoblari: {"q:12": 0..3}
    answers: dict[str, Any] = Field(default_factory=dict)


@router.post("/exams/{exam_id}/finish")
def exam_finish(exam_id: int, user: CurrentUser, db: DbSession, request: Request, payload: FinishIn | None = None):
    exam = _exam(db, exam_id, user)
    result = learn_service.finish_exam(db, user, exam, (payload.answers if payload else None) or {})
    code = result.get("cert_code")
    result["image_url"] = f"{settings.API_V1_PREFIX}/certificates/{code}.png" if code else None
    result["verify_url"] = f"{settings.public_url}/verify/{code}" if code else None
    where = "yakuniy test" if exam.course_id == 0 else f"kurs #{exam.course_id}"
    log_action(db, user.user_id, "learn_exam", f"{where}: {result['percent']}%", client_ip(request))
    return result
