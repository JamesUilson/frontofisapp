"""«Huquqingni bil» — yo'l oxiridagi yakuniy (final) test.

  • Yo'ldagi har bir faol kursning yakuniy imtihonidan o'tilgach ochiladi —
    qaysi tartibda o'tilganidan qat'i nazar, bittasi qolsa ham yopiq.
  • 30 savol: har bir kursning yakuniy testidan teng miqdorda tasodifiy
    tanlanadi. Admin «Testlar» bo'limida final testning o'ziga savol qo'shsa —
    faqat o'sha savollar ishlatiladi. Vaqt, savollar soni, o'tish foizi va
    sertifikat shabloni ham o'sha yerda sozlanadi.
  • O'tganlarga umumiy sertifikat (9-shablon), XP va reyting bali (bir marta).

Urinishlar `learn_exams` jadvalida `course_id = 0` bilan saqlanadi — mavjud
«imtihon» API'si (`/learn/exams/{id}/finish`) va o'yinchi o'zgarmay ishlaydi.
"""
from __future__ import annotations

import json
import random
import secrets
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import LearnCourse, LearnExam, Quiz, QuizAttempt, QuizQuestion, User
from app.services import learn_certificates, learn_service

#: learn_exams.course_id — yakuniy test
FINAL_ID = 0
FINAL_XP = 100
FINAL_COLOR = "#c8a45c"


def courses(db: Session) -> list[LearnCourse]:
    """Yo'ldagi barcha faol kurslar — yakuniy test ularning hammasi tugagach ochiladi."""
    return (
        db.query(LearnCourse)
        .filter(LearnCourse.is_active.is_(True))
        .order_by(LearnCourse.sort_order, LearnCourse.id)
        .all()
    )


def _completed(db: Session, user_id: str, rows: list[LearnCourse]) -> set[int]:
    """Yakuniy imtihonidan o'tilgan (yoki sertifikati olingan) kurslar.

    Har bir kurs alohida tekshiriladi: oxirgi bo'limni tugatish oldingilarini
    tugatgan degani emas.
    """
    ids = [c.id for c in rows]
    if not ids:
        return set()
    done = {
        cid for (cid,) in db.query(LearnExam.course_id)
        .filter(LearnExam.user_id == user_id, LearnExam.passed.is_(True), LearnExam.course_id.in_(ids))
        .distinct().all()
    }
    quiz_ids = {c.quiz_id: c.id for c in rows if c.quiz_id}
    if quiz_ids:
        done |= {
            quiz_ids[qid] for (qid,) in db.query(QuizAttempt.quiz_id)
            .filter(QuizAttempt.user_id == user_id, QuizAttempt.cert_code.isnot(None),
                    QuizAttempt.quiz_id.in_(list(quiz_ids)))
            .distinct().all()
        }
    return done


def _pool(db: Session, quiz: Quiz, rows: list[LearnCourse]) -> list[list[QuizQuestion]]:
    """Savollar guruhlari: final testning o'z savollari yoki har bir kursning savollari."""
    own = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz.id).all()
    if own:
        return [own]
    groups = []
    for course in rows:
        if course.quiz_id:
            items = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == course.quiz_id).all()
            if items:
                groups.append(items)
    return groups


def status_for(db: Session, user: User | None) -> dict:
    quiz = learn_certificates.graduation_quiz(db)
    db.commit()
    rows = courses(db)
    completed = _completed(db, user.user_id, rows) if user else set()
    pool = sum(len(group) for group in _pool(db, quiz, rows))
    best = None
    attempts = 0
    if user is not None:
        exams = (
            db.query(LearnExam)
            .filter(LearnExam.course_id == FINAL_ID, LearnExam.user_id == user.user_id, LearnExam.finished_at.isnot(None))
            .all()
        )
        attempts = len(exams)
        best = max((e.percent for e in exams), default=None)
    # Hamma uchun bir xil qoida (admin ham): yo'ldagi har bir kurs tugagan bo'lishi shart
    return {
        "title": quiz.title,
        "unlocked": bool(user) and len(rows) > 0 and all(c.id in completed for c in rows),
        "preview": False,
        "courses": [{"id": c.id, "title": c.title, "color": c.color, "icon": c.icon, "done": c.id in completed} for c in rows],
        "done": len(completed),
        "total": len(rows),
        "questions": min(quiz.question_count or learn_certificates.FINAL_QUESTIONS, pool) if pool else 0,
        "minutes": quiz.time_limit or 0,
        "pass_percent": quiz.pass_percent or learn_certificates.FINAL_PASS,
        "has_certificate": bool(quiz.has_certificate),
        "cert_code": learn_certificates.graduation_code(db, user.user_id) if user else None,
        "best": best,
        "attempts": attempts,
        "xp": FINAL_XP,
        "points": quiz.points or 0,
    }


def start(db: Session, user: User) -> tuple[LearnExam, list[dict], dict]:
    info = status_for(db, user)
    if not info["unlocked"]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"Yakuniy test barcha kurslar sertifikati olingach ochiladi ({info['done']}/{info['total']})")
    quiz = learn_certificates.graduation_quiz(db)
    groups = _pool(db, quiz, courses(db))
    size = info["questions"]
    if not size:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Yakuniy testga hali savol qo'shilmagan")
    rng = random.Random()
    buckets = [rng.sample(group, len(group)) for group in groups]
    chosen: list[QuizQuestion] = []
    # Har bir kursdan navbatma-navbat — mavzular teng taqsimlanadi
    while len(chosen) < size and any(buckets):
        for bucket in buckets:
            if bucket and len(chosen) < size:
                chosen.append(bucket.pop())
    rng.shuffle(chosen)
    exam = LearnExam(
        course_id=FINAL_ID, user_id=user.user_id,
        items=json.dumps([["q", q.id] for q in chosen]), answers="{}", total=len(chosen),
    )
    db.add(exam)
    db.commit()
    db.refresh(exam)
    items = [
        {"id": f"q{q.id}", "key": f"q:{q.id}", "type": "mcq", "prompt": q.question_text,
         "options": [q.option_a, q.option_b, q.option_c, q.option_d]}
        for q in chosen
    ]
    meta = {"mode": "test", "time_limit": quiz.time_limit or 0,
            "pass_percent": quiz.pass_percent or learn_certificates.FINAL_PASS, "quiz_id": quiz.id}
    return exam, items, meta


def finish(db: Session, user: User, exam: LearnExam, answers: dict) -> dict:
    from app.services import rating_service

    quiz = learn_certificates.graduation_quiz(db)
    letters = learn_service.grade_test(db, exam, answers or {})
    graded = json.loads(exam.answers or "{}")
    score = sum(1 for value in graded.values() if value)
    total = exam.total or len(json.loads(exam.items))
    percent = round(100 * score / total) if total else 0
    pass_percent = quiz.pass_percent or learn_certificates.FINAL_PASS
    passed = percent >= pass_percent
    exam.score, exam.total, exam.percent, exam.passed = score, total, percent, passed
    exam.finished_at = datetime.utcnow()

    previous = learn_certificates.graduation_code(db, user.user_id)
    first_pass = passed and previous is None and not (
        db.query(LearnExam)
        .filter(LearnExam.course_id == FINAL_ID, LearnExam.user_id == user.user_id,
                LearnExam.passed.is_(True), LearnExam.id != exam.id)
        .first()
    )
    new_code = None
    if passed and quiz.has_certificate and previous is None:
        raw = secrets.token_hex(4).upper()
        new_code = f"{raw[:4]}-{raw[4:]}"
    cert_code = previous if passed else None
    cert_code = new_code or cert_code
    # Admin «Testlar → Natijalar»da har bir urinish ko'rinadi
    db.add(QuizAttempt(
        quiz_id=quiz.id, user_id=user.user_id,
        question_ids=json.dumps([qid for _, qid in json.loads(exam.items)]), answers=json.dumps(letters),
        started_at=exam.started_at, finished_at=datetime.utcnow(), score=score, total=total,
        percent=percent, passed=passed, cert_code=new_code, cert_issued_at=datetime.utcnow() if new_code else None,
    ))
    exam.cert_code = cert_code
    xp = FINAL_XP if first_pass else (20 if passed else 5)
    game = learn_service.add_xp(db, user.user_id, xp)
    db.commit()

    if first_pass and quiz.points:
        rating_service.award(
            db, user.user_id, points=quiz.points, source_type="task",
            source_id="learn-final", reason="«Huquqingni bil» yakuniy testi topshirildi",
        )
    if new_code:
        try:
            from app.services.logging_service import notify

            notify(db, user.user_id, "Yakuniy test topshirildi! 🎓",
                   "Tabriklaymiz! Siz «Huquqingni bil» yakuniy testidan o'tdingiz — umumiy sertifikat berildi.",
                   "success", f"/certificates/{new_code}")
        except Exception:  # pragma: no cover — bildirishnoma natijaga xalaqit bermasin
            pass
    return {
        "score": score,
        "total": total,
        "percent": percent,
        "passed": passed,
        "pass_percent": pass_percent,
        "cert_code": cert_code,
        "final": True,
        "xp": xp,
        **game,
    }
