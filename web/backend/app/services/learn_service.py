"""Interaktiv kurslar: progress, XP, streak, imtihon va sertifikat."""
from __future__ import annotations

import json
import random
import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import (
    LearnAttempt,
    LearnCourse,
    LearnExam,
    LearnExerciseStat,
    LearnLesson,
    LearnProfile,
    LearnProgress,
    Quiz,
    QuizAttempt,
    QuizDirection,
    QuizQuestion,
    Role,
    User,
)
from app.services import learn_grade

#: Mukammal dars (xatosiz) uchun qo'shimcha XP
PERFECT_BONUS = 5
#: Takrorlangan dars uchun XP
REPEAT_XP = 5
#: Imtihondan o'tganda XP
EXAM_XP = 30
#: Darsni tekshirmasdan ochib ko'ra oladiganlar (kontent tekshiruvi uchun)
PREVIEW_ROLES = (Role.SUPERADMIN, Role.CONTENT)
SHADOW_PREFIX = "learn-course:"


# ------------------------------------------------------------------ vaqt
def local_now() -> datetime:
    """Toshkent vaqti (UTC+5) — kunlik maqsad va streak shu bo'yicha."""
    return datetime.utcnow() + timedelta(hours=5)


def today() -> str:
    return local_now().strftime("%Y-%m-%d")


def week_key(moment: datetime | None = None) -> str:
    year, week, _ = (moment or local_now()).isocalendar()
    return f"{year}-W{week:02d}"


# ------------------------------------------------------------------ JSON
def exercises_of(lesson: LearnLesson) -> list[dict]:
    try:
        data = json.loads(lesson.exercises or "[]")
        return data if isinstance(data, list) else []
    except ValueError:
        return []


def guide_of(lesson: LearnLesson) -> list[dict]:
    try:
        data = json.loads(lesson.guide or "[]")
        return data if isinstance(data, list) else []
    except ValueError:
        return []


# ------------------------------------------------------------------ profil
def profile(db: Session, user_id: str, create: bool = True) -> LearnProfile | None:
    row = db.query(LearnProfile).filter(LearnProfile.user_id == user_id).first()
    if row is None and create:
        row = LearnProfile(user_id=user_id, xp=0, streak=0, best_streak=0, daily_goal=30, daily_xp=0,
                           week_xp=0, lessons_done=0, perfect_lessons=0)
        db.add(row)
        db.flush()
    return row


def live_streak(row: LearnProfile | None) -> int:
    """Kecha yoki bugun faol bo'lmagan bo'lsa streak uzilgan."""
    if row is None or not row.last_day:
        return 0
    yesterday = (local_now() - timedelta(days=1)).strftime("%Y-%m-%d")
    return row.streak if row.last_day in (today(), yesterday) else 0


def profile_out(row: LearnProfile | None) -> dict:
    day = today()
    week = week_key()
    if row is None:
        return {"xp": 0, "streak": 0, "best_streak": 0, "daily_goal": 30, "daily_xp": 0, "week_xp": 0,
                "lessons_done": 0, "perfect_lessons": 0, "active_today": False}
    return {
        "xp": row.xp,
        "streak": live_streak(row),
        "best_streak": row.best_streak,
        "daily_goal": row.daily_goal,
        "daily_xp": row.daily_xp if row.daily_date == day else 0,
        "week_xp": row.week_xp if row.week_key == week else 0,
        "lessons_done": row.lessons_done,
        "perfect_lessons": row.perfect_lessons,
        "active_today": row.last_day == day,
    }


def add_xp(db: Session, user_id: str, amount: int) -> dict:
    """XP qo'shish va kunlik/haftalik hisob, streak yangilanishi."""
    row = profile(db, user_id)
    day = today()
    week = week_key()
    before_goal = row.daily_xp >= row.daily_goal if row.daily_date == day else False
    if row.daily_date != day:
        row.daily_date = day
        row.daily_xp = 0
    if row.week_key != week:
        row.week_key = week
        row.week_xp = 0
    row.xp += amount
    row.daily_xp += amount
    row.week_xp += amount

    extended = False
    if row.last_day != day:
        yesterday = (local_now() - timedelta(days=1)).strftime("%Y-%m-%d")
        row.streak = (row.streak + 1) if row.last_day == yesterday else 1
        row.last_day = day
        extended = True
    row.best_streak = max(row.best_streak or 0, row.streak)
    row.updated_at = datetime.utcnow()
    return {
        "streak": row.streak,
        "streak_extended": extended,
        "daily_xp": row.daily_xp,
        "daily_goal": row.daily_goal,
        "goal_reached": not before_goal and row.daily_xp >= row.daily_goal,
        "total_xp": row.xp,
    }


# ------------------------------------------------------------------ kurslar
def course_lessons(db: Session, course_id: int) -> list[LearnLesson]:
    return (
        db.query(LearnLesson)
        .filter(LearnLesson.course_id == course_id, LearnLesson.is_active.is_(True))
        .order_by(LearnLesson.sort_order, LearnLesson.id)
        .all()
    )


def progress_map(db: Session, user_id: str | None) -> dict[int, LearnProgress]:
    if not user_id:
        return {}
    return {row.lesson_id: row for row in db.query(LearnProgress).filter(LearnProgress.user_id == user_id).all()}


def can_open(db: Session, user: User, lesson: LearnLesson) -> bool:
    """Darslar ketma-ket ochiladi: oldingisi tugallangan bo'lishi kerak."""
    if user.role in PREVIEW_ROLES:
        return True
    lessons = course_lessons(db, lesson.course_id)
    ids = [row.id for row in lessons]
    if lesson.id not in ids:
        return False
    index = ids.index(lesson.id)
    if index == 0:
        return True
    done = progress_map(db, user.user_id)
    previous = done.get(ids[index - 1])
    return bool(previous and previous.completed_at)


def stars_for(mistakes: int) -> int:
    if mistakes == 0:
        return 3
    if mistakes <= 2:
        return 2
    return 1


def complete_lesson(db: Session, user: User, lesson: LearnLesson, answers: dict, mistakes: list[str],
                    seconds: int) -> dict:
    exercises = exercises_of(lesson)
    if not exercises:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Darsda mashq yo'q")
    ids = [str(ex["id"]) for ex in exercises]
    # Har bir mashqning yakuniy javobi serverda qayta tekshiriladi
    wrong_final = [ex_id for ex_id, ex in zip(ids, exercises) if not learn_grade.grade(ex, answers.get(ex_id))]
    missed = set(str(m) for m in mistakes if str(m) in ids) | set(wrong_final)
    accuracy = round(100 * (len(ids) - len(missed)) / len(ids))
    stars = stars_for(len(missed)) if not wrong_final else 1

    row = (
        db.query(LearnProgress)
        .filter(LearnProgress.user_id == user.user_id, LearnProgress.lesson_id == lesson.id)
        .first()
    )
    first_time = row is None or row.completed_at is None
    if row is None:
        row = LearnProgress(user_id=user.user_id, lesson_id=lesson.id, course_id=lesson.course_id,
                            stars=0, best_accuracy=0, attempts=0, xp_earned=0)
        db.add(row)
    xp = (lesson.xp or 10) + (PERFECT_BONUS if not missed else 0) if first_time else REPEAT_XP
    row.attempts = (row.attempts or 0) + 1
    row.stars = max(row.stars or 0, stars)
    row.best_accuracy = max(row.best_accuracy or 0, accuracy)
    row.xp_earned = (row.xp_earned or 0) + xp
    row.completed_at = row.completed_at or datetime.utcnow()
    row.updated_at = datetime.utcnow()

    prof = profile(db, user.user_id)
    if first_time:
        prof.lessons_done = (prof.lessons_done or 0) + 1
    if not missed:
        prof.perfect_lessons = (prof.perfect_lessons or 0) + 1
    game = add_xp(db, user.user_id, xp)
    _log_attempt(db, user, lesson, ids, missed, accuracy, seconds, xp, first_time)
    db.commit()

    lessons = course_lessons(db, lesson.course_id)
    done = progress_map(db, user.user_id)
    course_done = all(done.get(item.id) and done[item.id].completed_at for item in lessons)
    return {
        "stars": stars,
        "accuracy": accuracy,
        "xp": xp,
        "seconds": max(0, int(seconds or 0)),
        "perfect": not missed,
        "course_done": course_done,
        **game,
    }


def _log_attempt(db: Session, user: User, lesson: LearnLesson, ids: list[str], missed: set[str],
                 accuracy: int, seconds: int, xp: int, first_time: bool) -> None:
    """Statistika: urinish jurnali va mashqlar bo'yicha xatolar jamlanmasi."""
    db.add(LearnAttempt(
        user_id=user.user_id, course_id=lesson.course_id, lesson_id=lesson.id, accuracy=accuracy,
        mistakes=len(missed), seconds=max(0, min(int(seconds or 0), 6 * 3600)), xp=xp, first_time=first_time,
    ))
    stats = {row.ex_id: row for row in db.query(LearnExerciseStat).filter(LearnExerciseStat.lesson_id == lesson.id)}
    for ex_id in ids:
        row = stats.get(ex_id)
        if row is None:
            row = LearnExerciseStat(lesson_id=lesson.id, ex_id=ex_id[:80], shown=0, wrong=0)
            db.add(row)
            stats[ex_id] = row
        row.shown = (row.shown or 0) + 1
        if ex_id in missed:
            row.wrong = (row.wrong or 0) + 1


# ------------------------------------------------------------------ imtihon
def exam_pool(db: Session, course: LearnCourse) -> list[tuple[int, dict]]:
    pool = []
    for lesson in course_lessons(db, course.id):
        for ex in exercises_of(lesson):
            pool.append((lesson.id, ex))
    return pool


# --- yakuniy test (saytning oddiy testlari kabi: Quiz + QuizQuestion, adminda ko'rinadi)
LEARN_DIRECTION_SLUG = "interaktiv-kurslar"
EXAM_QUESTIONS = 30
EXAM_MINUTES = 40


def learn_direction(db: Session) -> QuizDirection:
    """Admin «Testlar» bo'limidagi yo'nalish. Saytdagi ochiq ro'yxatda ko'rinmaydi."""
    row = db.query(QuizDirection).filter(QuizDirection.slug == LEARN_DIRECTION_SLUG).first()
    if row is None:
        row = QuizDirection(
            slug=LEARN_DIRECTION_SLUG,
            title="Interaktiv kurslar — yakuniy testlar",
            description="«Huquqingni bil» interaktiv kurslarining yakuniy testlari. "
            "Test kursning barcha darslari tugagach, kurs sahifasida topshiriladi.",
            color="#0a5aa8",
            icon="sparkles",
            sort_order=999,
            is_active=False,
        )
        db.add(row)
        db.flush()
    return row


def quiz_course(db: Session, quiz_id: int) -> LearnCourse | None:
    """Test qaysi kursning yakuniy testi ekani (bo'lmasa None)."""
    return db.query(LearnCourse).filter(LearnCourse.quiz_id == quiz_id).first()


def learn_quiz_ids(db: Session) -> set[int]:
    from app.services import learn_certificates

    ids = {qid for (qid,) in db.query(LearnCourse.quiz_id).filter(LearnCourse.quiz_id.isnot(None)).all()}
    final = learn_certificates.graduation_quiz_id(db)
    return ids | ({final} if final else set())


def is_final_quiz(db: Session, quiz_id: int) -> bool:
    """«Huquqingni bil» yakuniy (final) testimi."""
    from app.services import learn_certificates

    return learn_certificates.graduation_quiz_id(db) == quiz_id


def ensure_course_quiz(db: Session, course: LearnCourse, sync: bool = False) -> Quiz:
    """Kursning yakuniy testi. `sync` — kurs sozlamalarini testga ko'chirish (kurs saqlanganda)."""
    quiz = db.get(Quiz, course.quiz_id) if course.quiz_id else None
    created = quiz is None
    description = f"«{course.title}» interaktiv kursining yakuniy testi. Kursning barcha darslari tugagach topshiriladi."
    if created:
        quiz = Quiz(
            title=f"{course.title} — yakuniy test",
            description=description,
            direction_id=learn_direction(db).id,
            is_active=True,
            has_certificate=bool(course.has_certificate),
            template_id=course.template_id,
            question_count=course.exam_size or EXAM_QUESTIONS,
            pass_percent=course.pass_percent or 80,
            time_limit=EXAM_MINUTES,
            max_attempts=0,
            points=0,
            created_by="system",
        )
        db.add(quiz)
        db.flush()
        course.quiz_id = quiz.id
    elif (quiz.description or "").startswith(SHADOW_PREFIX):
        # Avvalgi yashirin «soya» test — admin ko'radigan oddiy testga aylantiriladi
        quiz.description = description
        quiz.title = f"{course.title} — yakuniy test"
        quiz.direction_id = learn_direction(db).id
        quiz.is_active = True
        quiz.time_limit = EXAM_MINUTES
        quiz.question_count = EXAM_QUESTIONS
        course.exam_size = EXAM_QUESTIONS
    if sync and not created:
        quiz.template_id = course.template_id
        quiz.has_certificate = bool(course.has_certificate)
        quiz.pass_percent = course.pass_percent or 80
        quiz.question_count = course.exam_size or EXAM_QUESTIONS
    return quiz


# Eski nom (admin va seed chaqiradi): kurs saqlanganda sozlamalar testga ko'chadi
def ensure_shadow_quiz(db: Session, course: LearnCourse) -> Quiz:
    return ensure_course_quiz(db, course, sync=True)


def _quiz_pool(db: Session, quiz: Quiz) -> list[QuizQuestion]:
    return db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz.id).order_by(QuizQuestion.id).all()


def exam_info(db: Session, course: LearnCourse) -> dict:
    """Kurs sahifasi uchun: yakuniy test necha savol, necha daqiqa."""
    quiz = db.get(Quiz, course.quiz_id) if course.quiz_id else None
    pool = db.query(QuizQuestion.id).filter(QuizQuestion.quiz_id == quiz.id).count() if quiz else 0
    if quiz and pool:
        return {"mode": "test", "questions": min(quiz.question_count or EXAM_QUESTIONS, pool),
                "minutes": quiz.time_limit or 0, "pass_percent": quiz.pass_percent or 80}
    return {"mode": "practice", "questions": min(course.exam_size or 12, len(exam_pool(db, course))),
            "minutes": 0, "pass_percent": course.pass_percent or 80}


def start_exam(db: Session, user: User, course: LearnCourse) -> tuple[LearnExam, list[dict], dict]:
    lessons = course_lessons(db, course.id)
    done = progress_map(db, user.user_id)
    if user.role not in PREVIEW_ROLES and not all(done.get(item.id) and done[item.id].completed_at for item in lessons):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Yakuniy test barcha darslar tugagach ochiladi")
    rng = random.Random()

    # 1) Asosiy yo'l: admin «Testlar» bo'limidagi yakuniy test savollari (A–D), javoblar oxirida tekshiriladi
    quiz = ensure_course_quiz(db, course)
    pool = _quiz_pool(db, quiz)
    if pool:
        count = max(1, min(quiz.question_count or EXAM_QUESTIONS, len(pool)))
        chosen = rng.sample(pool, count)
        exam = LearnExam(
            course_id=course.id, user_id=user.user_id,
            items=json.dumps([["q", q.id] for q in chosen]), answers="{}", total=count,
        )
        db.add(exam)
        db.commit()
        db.refresh(exam)
        items = [
            {
                "id": f"q{q.id}",
                "key": f"q:{q.id}",
                "type": "mcq",
                "prompt": q.question_text,
                "options": [q.option_a, q.option_b, q.option_c, q.option_d],
            }
            for q in chosen
        ]
        meta = {"mode": "test", "time_limit": quiz.time_limit or 0, "pass_percent": quiz.pass_percent or 80, "quiz_id": quiz.id}
        return exam, items, meta

    # 2) Zaxira: testga savol qo'shilmagan bo'lsa — darslardagi mashqlardan imtihon
    pool_ex = exam_pool(db, course)
    if not pool_ex:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Yakuniy testga hali savol qo'shilmagan")
    by_lesson: dict[int, list[dict]] = {}
    for lesson_id, ex in pool_ex:
        by_lesson.setdefault(lesson_id, []).append(ex)
    size = max(1, min(course.exam_size or 12, len(pool_ex)))
    chosen_ex: list[tuple[int, dict]] = []
    buckets = {key: rng.sample(items, len(items)) for key, items in by_lesson.items()}
    while len(chosen_ex) < size and any(buckets.values()):
        for key in list(buckets):
            if buckets[key] and len(chosen_ex) < size:
                chosen_ex.append((key, buckets[key].pop()))
    rng.shuffle(chosen_ex)
    exam = LearnExam(
        course_id=course.id,
        user_id=user.user_id,
        items=json.dumps([[lesson_id, str(ex["id"])] for lesson_id, ex in chosen_ex]),
        answers="{}",
        total=len(chosen_ex),
    )
    db.add(exam)
    db.commit()
    db.refresh(exam)
    items = [{**learn_grade.public(ex, rng), "key": f"{lesson_id}:{ex['id']}"} for lesson_id, ex in chosen_ex]
    return exam, items, {"mode": "practice", "time_limit": 0, "pass_percent": course.pass_percent or 80, "quiz_id": None}


def is_test_exam(exam: LearnExam) -> bool:
    items = json.loads(exam.items or "[]")
    return bool(items) and items[0][0] == "q"


def _exam_exercise(db: Session, exam: LearnExam, key: str) -> dict:
    items = {f"{lesson_id}:{ex_id}" for lesson_id, ex_id in json.loads(exam.items)}
    if key not in items:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bu savol imtihonda yo'q")
    lesson_id, ex_id = key.split(":", 1)
    lesson = db.get(LearnLesson, int(lesson_id))
    for ex in exercises_of(lesson) if lesson else []:
        if str(ex["id"]) == ex_id:
            return ex
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Savol topilmadi")


def check_exam(db: Session, exam: LearnExam, key: str, value) -> dict:
    """Zaxira rejim: bitta savolni tekshirish. Birinchi javob hisoblanadi."""
    if exam.finished_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "Imtihon yakunlangan")
    if is_test_exam(exam):
        raise HTTPException(status.HTTP_409_CONFLICT, "Yakuniy testda javoblar oxirida tekshiriladi")
    ex = _exam_exercise(db, exam, key)
    answers = json.loads(exam.answers or "{}")
    if key not in answers:
        answers[key] = learn_grade.grade(ex, value)
        exam.answers = json.dumps(answers)
        db.commit()
    return {
        "correct": bool(answers[key]),
        "correct_text": learn_grade.correct_text(ex),
        "explain": ex.get("explain"),
    }


LETTERS = "ABCD"


def grade_test(db: Session, exam: LearnExam, answers: dict) -> dict[str, str]:
    """Yakuniy test javoblari: {"q:12": 0..3} → exam.answers {"q:12": true/false}; harflar qaytadi."""
    ids = [qid for _, qid in json.loads(exam.items)]
    rows = {q.id: q for q in db.query(QuizQuestion).filter(QuizQuestion.id.in_(ids or [0])).all()}
    result: dict[str, bool] = {}
    letters: dict[str, str] = {}
    for qid in ids:
        key = f"q:{qid}"
        value = answers.get(key)
        letter = LETTERS[value] if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 4 else ""
        letters[str(qid)] = letter
        question = rows.get(qid)
        result[key] = bool(question and letter and letter == (question.correct_answer or "").strip().upper())
    exam.answers = json.dumps(result)
    return letters


def finish_exam(db: Session, user: User, exam: LearnExam, answers: dict | None = None) -> dict:
    from app.services import rating_service

    if exam.finished_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "Imtihon allaqachon yakunlangan")
    if exam.course_id == 0:
        from app.services import learn_final

        return learn_final.finish(db, user, exam, answers or {})
    course = db.get(LearnCourse, exam.course_id)
    test_mode = is_test_exam(exam)
    quiz = ensure_course_quiz(db, course) if (test_mode or course.has_certificate) else None
    letters = grade_test(db, exam, answers or {}) if test_mode else {}
    graded = json.loads(exam.answers or "{}")
    score = sum(1 for value in graded.values() if value)
    total = exam.total or len(json.loads(exam.items))
    percent = round(100 * score / total) if total else 0
    pass_percent = (quiz.pass_percent if test_mode and quiz else course.pass_percent) or 80
    passed = percent >= pass_percent
    exam.score, exam.total, exam.percent, exam.passed = score, total, percent, passed
    exam.finished_at = datetime.utcnow()

    previous = None
    if quiz is not None:
        previous = (
            db.query(QuizAttempt)
            .filter(QuizAttempt.quiz_id == quiz.id, QuizAttempt.user_id == user.user_id, QuizAttempt.cert_code.isnot(None))
            .first()
        )
    first_pass = passed and not (
        db.query(LearnExam)
        .filter(LearnExam.course_id == course.id, LearnExam.user_id == user.user_id,
                LearnExam.passed.is_(True), LearnExam.id != exam.id)
        .first()
    )
    cert_code = None
    new_code = None
    if passed and course.has_certificate and quiz is not None:
        if previous is not None:
            cert_code = previous.cert_code
        else:
            raw = secrets.token_hex(4).upper()
            cert_code = new_code = f"{raw[:4]}-{raw[4:]}"
    # Natija admin «Testlar → Natijalar» bo'limida ham ko'rinadi (yakuniy testda har bir urinish)
    if quiz is not None and (test_mode or new_code):
        db.add(QuizAttempt(
            quiz_id=quiz.id, user_id=user.user_id,
            question_ids=json.dumps([qid for _, qid in json.loads(exam.items)]) if test_mode else "[]",
            answers=json.dumps(letters) if test_mode else "{}",
            started_at=exam.started_at, finished_at=datetime.utcnow(), score=score, total=total,
            percent=percent, passed=passed, cert_code=new_code,
            cert_issued_at=datetime.utcnow() if new_code else None,
        ))
    exam.cert_code = cert_code
    game = add_xp(db, user.user_id, EXAM_XP if passed else 5)
    db.commit()

    if passed and first_pass and course.points:
        rating_service.award(
            db, user.user_id, points=course.points, source_type="task",
            source_id=f"learn-{course.id}", reason=f"«{course.title}» kursi tugatildi",
        )
    return {
        "score": score,
        "total": total,
        "percent": percent,
        "passed": passed,
        "pass_percent": pass_percent,
        "cert_code": cert_code,
        "xp": EXAM_XP if passed else 5,
        **game,
    }
