"""Interaktiv kurslarning boshlang'ich kontentini bazaga yozish.

Faqat bazada yo'q kurslar (slug bo'yicha) qo'shiladi — matbuot xizmati
tahrirlagan yoki o'chirgan kurslarga tegilmaydi.
"""
from __future__ import annotations

import json
import logging
import re

from sqlalchemy.orm import Session

import random

from app.models import CertificateTemplate, LearnCourse, LearnLesson, QuizQuestion
from app.services import learn_grade, learn_service

log = logging.getLogger("learn_seed")

#: Matn qiymatlari (regex emas) — apostroflar o'zbek imlosiga keltiriladi
_SKIP_KEYS = {"id", "type", "patterns"}


def uz(text: str) -> str:
    """o' → oʻ, g' → gʻ, qolgan ' → ’ (tutuq belgisi)."""
    text = re.sub(r"([oOgG])'", lambda m: m.group(1) + "ʻ", text)
    return text.replace("'", "’")


def _convert(value, key: str | None = None):
    if key in _SKIP_KEYS:
        return value
    if isinstance(value, str):
        return uz(value)
    if isinstance(value, list):
        return [_convert(item, key) for item in value]
    if isinstance(value, dict):
        return {k: _convert(v, k) for k, v in value.items()}
    return value


def prepared_courses() -> list[dict]:
    from app.data.learn_content import COURSES

    courses = []
    for course in COURSES:
        data = _convert(course)
        for li, lesson in enumerate(data["lessons"], start=1):
            for ei, ex in enumerate(lesson["exercises"], start=1):
                ex.setdefault("id", f"{course['slug']}-{li}-{ei}")
        courses.append(data)
    return courses


def validate_all(courses: list[dict]) -> list[str]:
    errors: list[str] = []
    for course in courses:
        seen: set[str] = set()
        for lesson in course["lessons"]:
            for ex in lesson["exercises"]:
                errors += learn_grade.validate(ex, seen)
    return errors


def seed(db: Session) -> int:
    courses = prepared_courses()
    errors = validate_all(courses)
    if errors:
        log.error("Kurs kontentida xato: %s", errors[:5])
        return 0
    existing = {slug for (slug,) in db.query(LearnCourse.slug).all()}
    template = (
        db.query(CertificateTemplate).filter(CertificateTemplate.is_active.is_(True)).order_by(CertificateTemplate.id).first()
    )
    added = 0
    for order, data in enumerate(courses, start=1):
        if data["slug"] in existing:
            continue
        course = LearnCourse(
            slug=data["slug"], title=data["title"], subtitle=data.get("subtitle"),
            description=data.get("description"), color=data["color"], icon=data["icon"],
            sort_order=order, is_active=True, has_certificate=True,
            template_id=template.id if template else None, pass_percent=80, exam_size=learn_service.EXAM_QUESTIONS, points=5,
            created_by="system",
        )
        db.add(course)
        db.flush()
        for index, lesson in enumerate(data["lessons"], start=1):
            db.add(LearnLesson(
                course_id=course.id, sort_order=index, title=lesson["title"], summary=lesson.get("summary"),
                video_url=lesson.get("video_url"), guide=json.dumps(lesson.get("guide", []), ensure_ascii=False),
                exercises=json.dumps(lesson["exercises"], ensure_ascii=False), xp=10, is_active=True,
            ))
        learn_service.ensure_shadow_quiz(db, course)
        added += 1
    if added:
        db.commit()
        log.info("Interaktiv kurslar qo'shildi: %s ta", added)
    seed_exam_questions(db)
    return added


def arrange(slug: str, questions: list[tuple[str, str, str, str, str]]) -> list[dict]:
    """To'g'ri javobni A/B/C/D bo'ylab teng taqsimlab joylashtirish (har safar bir xil)."""
    letters = list("ABCD" * ((len(questions) + 3) // 4))[: len(questions)]
    random.Random(slug).shuffle(letters)
    rows = []
    for (text, correct, *wrong), letter in zip(questions, letters):
        options = list(wrong)
        options.insert("ABCD".index(letter), correct)
        rows.append({"question": uz(text), "options": [uz(o) for o in options], "correct": letter})
    return rows


def seed_exam_questions(db: Session) -> int:
    """Har bir kursning yakuniy testi (admin «Testlar» bo'limida). Savollar faqat test bo'sh bo'lsa yoziladi."""
    from app.data.learn_exam_questions import EXAM_QUESTIONS

    added = 0
    for course in db.query(LearnCourse).all():
        quiz = learn_service.ensure_course_quiz(db, course)
        data = EXAM_QUESTIONS.get(course.slug)
        if not data or db.query(QuizQuestion.id).filter(QuizQuestion.quiz_id == quiz.id).first():
            continue
        for order, row in enumerate(arrange(course.slug, data), start=1):
            a, b, c, d = row["options"]
            db.add(QuizQuestion(
                quiz_id=quiz.id, question_text=row["question"], option_a=a, option_b=b, option_c=c, option_d=d,
                correct_answer=row["correct"], topic=course.title, sort_order=order,
            ))
        added += 1
    db.commit()
    if added:
        log.info("Yakuniy testlarga savollar yozildi: %s ta kurs", added)
    return added
