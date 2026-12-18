"""Interaktiv kurslar boshqaruvi — matbuot xizmati (kontent) va bosh administrator.

  GET    /admin/learn/courses                 — kurslar + statistika
  POST   /admin/learn/courses                 — yangi kurs
  PUT    /admin/learn/courses/{id}
  DELETE /admin/learn/courses/{id}            — o'quvchi bo'lmasa o'chiriladi, aks holda yashiriladi
  GET    /admin/learn/courses/{id}/lessons    — darslar (mashqlari bilan)
  POST   /admin/learn/courses/{id}/lessons
  PUT    /admin/learn/lessons/{id}
  DELETE /admin/learn/lessons/{id}
  POST   /admin/learn/courses/{id}/reorder    — darslar tartibi
  POST   /admin/learn/validate                — mashqlarni tekshirish (saqlamasdan)
  POST   /admin/learn/video                   — dars videosini yuklash (mp4/webm, 95 MB gacha)
  GET    /admin/learn/stats                   — statistika (kim, qancha, qaysi hududdan, qiyin savollar)
  GET    /admin/learn/stats/export            — statistika Excel faylda
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Annotated, Any

import secrets

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import ContentUser, DbSession, client_ip, require_roles
from app.core.config import settings
from app.models import LearnCourse, LearnExam, LearnLesson, LearnProgress, Role, User
from app.services import learn_grade, learn_service, learn_stats
from app.services.logging_service import log_action

router = APIRouter(prefix="/admin/learn", tags=["admin:learn"])

COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class CourseIn(BaseModel):
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    title: str = Field(min_length=2, max_length=255)
    subtitle: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    color: str = Field(default="#0a5aa8", max_length=16)
    icon: str = Field(default="📘", max_length=16)
    sort_order: int = 0
    is_active: bool = True
    has_certificate: bool = True
    template_id: int | None = None
    pass_percent: int = Field(default=80, ge=10, le=100)
    exam_size: int = Field(default=12, ge=3, le=50)
    points: int = Field(default=5, ge=0, le=50)


class GuideBlock(BaseModel):
    h: str = Field(default="", max_length=255)
    p: str = Field(default="", max_length=4000)


class LessonIn(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    summary: str | None = Field(default=None, max_length=2000)
    video_url: str | None = Field(default=None, max_length=500)
    guide: list[GuideBlock] = Field(default_factory=list, max_length=20)
    exercises: list[dict[str, Any]] = Field(default_factory=list, max_length=40)
    xp: int = Field(default=10, ge=1, le=100)
    is_active: bool = True
    sort_order: int | None = None


def _course_row(db, course: LearnCourse) -> dict:
    lessons = db.query(LearnLesson).filter(LearnLesson.course_id == course.id).all()
    learners = (
        db.query(func.count(func.distinct(LearnProgress.user_id)))
        .filter(LearnProgress.course_id == course.id)
        .scalar()
        or 0
    )
    passed = (
        db.query(func.count(func.distinct(LearnExam.user_id)))
        .filter(LearnExam.course_id == course.id, LearnExam.passed.is_(True))
        .scalar()
        or 0
    )
    return {
        "id": course.id,
        "slug": course.slug,
        "title": course.title,
        "subtitle": course.subtitle,
        "description": course.description,
        "color": course.color,
        "icon": course.icon,
        "sort_order": course.sort_order,
        "is_active": course.is_active,
        "has_certificate": course.has_certificate,
        "template_id": course.template_id,
        "pass_percent": course.pass_percent,
        "exam_size": course.exam_size,
        "points": course.points,
        "lessons": len(lessons),
        "exercises": sum(len(learn_service.exercises_of(lesson)) for lesson in lessons),
        "videos": sum(1 for lesson in lessons if lesson.video_url),
        "learners": learners,
        "passed": passed,
    }


def _lesson_row(lesson: LearnLesson) -> dict:
    return {
        "id": lesson.id,
        "course_id": lesson.course_id,
        "sort_order": lesson.sort_order,
        "title": lesson.title,
        "summary": lesson.summary,
        "video_url": lesson.video_url,
        "guide": learn_service.guide_of(lesson),
        "exercises": learn_service.exercises_of(lesson),
        "xp": lesson.xp,
        "is_active": lesson.is_active,
    }


def _check_exercises(exercises: list[dict], lesson_id: int | None, db) -> None:
    seen: set[str] = set()
    errors: list[str] = []
    for ex in exercises:
        errors += learn_grade.validate(ex, seen)
    if errors:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mashqlarda xato: " + "; ".join(errors[:8]))


@router.get("/courses")
def list_courses(_: ContentUser, db: DbSession):
    rows = db.query(LearnCourse).order_by(LearnCourse.sort_order, LearnCourse.id).all()
    return [_course_row(db, row) for row in rows]


def _apply_course(course: LearnCourse, payload: CourseIn) -> None:
    if not COLOR_RE.match(payload.color):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rang #RRGGBB ko'rinishida bo'lsin")
    for key, value in payload.model_dump().items():
        setattr(course, key, value)
    course.updated_at = datetime.utcnow()


@router.post("/courses", status_code=status.HTTP_201_CREATED)
def create_course(payload: CourseIn, editor: ContentUser, db: DbSession, request: Request):
    if db.query(LearnCourse).filter(LearnCourse.slug == payload.slug).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu qisqa nom (slug) band")
    course = LearnCourse(created_by=editor.user_id)
    _apply_course(course, payload)
    db.add(course)
    db.commit()
    learn_service.ensure_shadow_quiz(db, course)
    db.commit()
    log_action(db, editor.user_id, "learn_course_created", course.title, client_ip(request))
    return _course_row(db, course)


@router.put("/courses/{course_id}")
def update_course(course_id: int, payload: CourseIn, editor: ContentUser, db: DbSession, request: Request):
    course = db.get(LearnCourse, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kurs topilmadi")
    other = db.query(LearnCourse).filter(LearnCourse.slug == payload.slug, LearnCourse.id != course.id).first()
    if other:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu qisqa nom (slug) band")
    _apply_course(course, payload)
    learn_service.ensure_shadow_quiz(db, course)
    db.commit()
    log_action(db, editor.user_id, "learn_course_updated", course.title, client_ip(request))
    return _course_row(db, course)


@router.delete("/courses/{course_id}")
def delete_course(course_id: int, editor: ContentUser, db: DbSession, request: Request):
    course = db.get(LearnCourse, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kurs topilmadi")
    used = db.query(LearnProgress).filter(LearnProgress.course_id == course.id).first()
    if used:
        course.is_active = False
        db.commit()
        log_action(db, editor.user_id, "learn_course_hidden", course.title, client_ip(request))
        return {"deleted": False, "hidden": True}
    db.query(LearnLesson).filter(LearnLesson.course_id == course.id).delete()
    db.delete(course)
    db.commit()
    log_action(db, editor.user_id, "learn_course_deleted", course.title, client_ip(request))
    return {"deleted": True, "hidden": False}


@router.get("/courses/{course_id}/lessons")
def list_lessons(course_id: int, _: ContentUser, db: DbSession):
    rows = (
        db.query(LearnLesson)
        .filter(LearnLesson.course_id == course_id)
        .order_by(LearnLesson.sort_order, LearnLesson.id)
        .all()
    )
    return [_lesson_row(row) for row in rows]


def _apply_lesson(lesson: LearnLesson, payload: LessonIn) -> None:
    lesson.title = payload.title.strip()
    lesson.summary = (payload.summary or "").strip() or None
    lesson.video_url = (payload.video_url or "").strip() or None
    lesson.guide = json.dumps([b.model_dump() for b in payload.guide if b.h.strip() or b.p.strip()], ensure_ascii=False)
    lesson.exercises = json.dumps(payload.exercises, ensure_ascii=False)
    lesson.xp = payload.xp
    lesson.is_active = payload.is_active
    lesson.updated_at = datetime.utcnow()


@router.post("/courses/{course_id}/lessons", status_code=status.HTTP_201_CREATED)
def create_lesson(course_id: int, payload: LessonIn, editor: ContentUser, db: DbSession, request: Request):
    if db.get(LearnCourse, course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kurs topilmadi")
    _check_exercises(payload.exercises, None, db)
    last = db.query(func.max(LearnLesson.sort_order)).filter(LearnLesson.course_id == course_id).scalar() or 0
    lesson = LearnLesson(course_id=course_id, sort_order=payload.sort_order if payload.sort_order is not None else last + 1)
    _apply_lesson(lesson, payload)
    db.add(lesson)
    db.commit()
    log_action(db, editor.user_id, "learn_lesson_created", lesson.title, client_ip(request))
    return _lesson_row(lesson)


@router.put("/lessons/{lesson_id}")
def update_lesson(lesson_id: int, payload: LessonIn, editor: ContentUser, db: DbSession, request: Request):
    lesson = db.get(LearnLesson, lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dars topilmadi")
    _check_exercises(payload.exercises, lesson.id, db)
    _apply_lesson(lesson, payload)
    if payload.sort_order is not None:
        lesson.sort_order = payload.sort_order
    db.commit()
    log_action(db, editor.user_id, "learn_lesson_updated", lesson.title, client_ip(request))
    return _lesson_row(lesson)


@router.delete("/lessons/{lesson_id}")
def delete_lesson(lesson_id: int, editor: ContentUser, db: DbSession, request: Request):
    lesson = db.get(LearnLesson, lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dars topilmadi")
    if db.query(LearnProgress).filter(LearnProgress.lesson_id == lesson.id).first():
        lesson.is_active = False
        db.commit()
        return {"deleted": False, "hidden": True}
    db.delete(lesson)
    db.commit()
    log_action(db, editor.user_id, "learn_lesson_deleted", lesson.title, client_ip(request))
    return {"deleted": True, "hidden": False}


class ReorderIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)


@router.post("/courses/{course_id}/reorder")
def reorder(course_id: int, payload: ReorderIn, _: ContentUser, db: DbSession):
    rows = {row.id: row for row in db.query(LearnLesson).filter(LearnLesson.course_id == course_id).all()}
    for index, lesson_id in enumerate(payload.ids, start=1):
        if lesson_id in rows:
            rows[lesson_id].sort_order = index
    db.commit()
    return {"ok": True}


class ValidateIn(BaseModel):
    exercises: list[Any] = Field(default_factory=list, max_length=100)


@router.post("/validate")
def validate(payload: ValidateIn, _: ContentUser):
    seen: set[str] = set()
    errors: list[str] = []
    for ex in payload.exercises:
        errors += learn_grade.validate(ex, seen)
    return {"ok": not errors, "errors": errors}


# Cloudflare bepul tarifi 100 MB dan katta so'rovni o'tkazmaydi
VIDEO_MAX_MB = 95
VIDEO_EXT = {"mp4", "webm"}


@router.post("/video", status_code=status.HTTP_201_CREATED)
async def upload_video(editor: ContentUser, file: UploadFile = File(...)):
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in VIDEO_EXT:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat MP4 yoki WEBM video yuklash mumkin")
    folder = settings.UPLOAD_DIR / "learn"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"dars-{datetime.utcnow():%Y%m%d%H%M%S}-{secrets.token_hex(4)}.{ext}"
    target = folder / name
    size = 0
    limit = VIDEO_MAX_MB * 1024 * 1024
    try:
        with target.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                if size == 0:
                    # Video konteyneri imzosi (mp4 — «ftyp», webm — EBML) tekshiriladi
                    from app.services import file_check

                    file_check.check(chunk, ext)
                size += len(chunk)
                if size > limit:
                    raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                                        f"Video hajmi {VIDEO_MAX_MB} MB dan oshmasligi kerak")
                out.write(chunk)
    except HTTPException:
        target.unlink(missing_ok=True)
        raise
    return {"url": f"/static/uploads/learn/{name}", "size": size, "filename": name}


# Statistikani kontent, respublika koordinatori va bosh administrator ko'radi
StatsUser = Annotated[User, Depends(require_roles(*Role.CONTENT_MANAGERS, Role.REPUBLIC))]


@router.get("/stats")
def stats(
    _: StatsUser,
    db: DbSession,
    days: int = Query(30, ge=7, le=365),
    course_id: int | None = Query(None),
):
    data = learn_stats.build_stats(db, days, course_id)
    data.pop("_learners", None)
    return data


@router.get("/stats/export")
def stats_export(
    _: StatsUser,
    db: DbSession,
    days: int = Query(30, ge=7, le=365),
    course_id: int | None = Query(None),
):
    content = learn_stats.export_xlsx(db, days, course_id)
    stamp = datetime.utcnow().strftime("%Y%m%d")
    return Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="interaktiv-kurslar-{stamp}.xlsx"'},
    )
