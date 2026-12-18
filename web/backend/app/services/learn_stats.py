"""Interaktiv kurslar statistikasi (admin paneli va Excel hisobot uchun)."""
from __future__ import annotations

import io
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.models import (
    LearnAttempt,
    LearnCourse,
    LearnExam,
    LearnExerciseStat,
    LearnLesson,
    LearnProfile,
    LearnProgress,
    QuizQuestion,
    User,
)
from app.services import learn_service
from app.utils.regions import REGIONS, region_name, region_order

TZ = timedelta(hours=5)  # Toshkent vaqti


def _local_day(value: datetime | None) -> date | None:
    return (value + TZ).date() if value else None


def _pct(part: int, whole: int) -> int:
    return round(100 * part / whole) if whole else 0


def _people(db: Session, ids: set[str]) -> dict[str, User]:
    if not ids:
        return {}
    out: dict[str, User] = {}
    items = list(ids)
    for i in range(0, len(items), 500):
        for person in db.query(User).filter(User.user_id.in_(items[i:i + 500])).all():
            out[person.user_id] = person
    return out


def _region_code(person: User | None) -> str | None:
    if not person or not person.district:
        return None
    return str(person.district).zfill(2)


def build_stats(db: Session, days: int = 30, course_id: int | None = None) -> dict:
    days = max(7, min(int(days or 30), 365))
    now = datetime.utcnow()
    today = _local_day(now)
    since_day = today - timedelta(days=days - 1)
    since = datetime.combine(since_day, datetime.min.time()) - TZ

    courses = db.query(LearnCourse).order_by(LearnCourse.sort_order, LearnCourse.id).all()
    if course_id:
        courses = [c for c in courses if c.id == course_id]
    course_ids = {c.id for c in courses}
    lessons = (
        db.query(LearnLesson)
        .filter(LearnLesson.course_id.in_(course_ids or {0}))
        .order_by(LearnLesson.course_id, LearnLesson.sort_order, LearnLesson.id)
        .all()
    )
    lesson_by_id = {lesson.id: lesson for lesson in lessons}
    active_lessons = defaultdict(list)
    for lesson in lessons:
        if lesson.is_active:
            active_lessons[lesson.course_id].append(lesson)

    progress = db.query(LearnProgress).filter(LearnProgress.course_id.in_(course_ids or {0})).all()
    exams = (
        db.query(LearnExam)
        .filter(LearnExam.course_id.in_(course_ids or {0}), LearnExam.finished_at.isnot(None))
        .all()
    )
    attempts = (
        db.query(LearnAttempt)
        .filter(LearnAttempt.course_id.in_(course_ids or {0}), LearnAttempt.created_at >= since)
        .all()
    )

    learner_ids = {p.user_id for p in progress} | {e.user_id for e in exams}
    people = _people(db, learner_ids)
    profiles = {
        p.user_id: p for p in db.query(LearnProfile).filter(LearnProfile.user_id.in_(list(learner_ids) or [""])).all()
    }

    # --- faollik
    last_seen: dict[str, datetime] = {}
    first_seen: dict[str, datetime] = {}
    for p in progress:
        stamp = p.updated_at or p.completed_at
        if stamp:
            last_seen[p.user_id] = max(last_seen.get(p.user_id, stamp), stamp)
        if p.completed_at:
            first_seen[p.user_id] = min(first_seen.get(p.user_id, p.completed_at), p.completed_at)
    for e in exams:
        last_seen[e.user_id] = max(last_seen.get(e.user_id, e.finished_at), e.finished_at)

    def active_since(delta_days: int) -> int:
        border = datetime.combine(today - timedelta(days=delta_days - 1), datetime.min.time()) - TZ
        return sum(1 for stamp in last_seen.values() if stamp >= border)

    completed = [p for p in progress if p.completed_at]
    passed_exams = [e for e in exams if e.passed]
    certified = {(e.user_id, e.course_id) for e in passed_exams}

    totals = {
        "learners": len(learner_ids),
        "active_today": active_since(1),
        "active_7d": active_since(7),
        "active_period": active_since(days),
        "new_period": sum(1 for stamp in first_seen.values() if stamp >= since),
        "lessons_completed": len(completed),
        "lesson_attempts": sum(p.attempts or 0 for p in progress),
        "avg_accuracy": round(sum(p.best_accuracy or 0 for p in completed) / len(completed)) if completed else 0,
        "perfect": sum(1 for p in completed if (p.stars or 0) >= 3),
        "exams": len(exams),
        "exams_passed": len(passed_exams),
        "pass_rate": _pct(len(passed_exams), len(exams)),
        "certificates": len(certified),
        "total_xp": sum((profiles[u].xp or 0) for u in learner_ids if u in profiles) if not course_id
        else sum(p.xp_earned or 0 for p in progress),
        "avg_minutes": round(sum(a.seconds for a in attempts) / len(attempts) / 60, 1) if attempts else 0,
        "streaking": sum(1 for prof in profiles.values() if learn_service.live_streak(prof) > 0),
        "best_streak": max((prof.best_streak or 0 for prof in profiles.values()), default=0),
    }

    # --- kunlik dinamika
    daily_map = {since_day + timedelta(days=i): {"lessons": 0, "users": set(), "exams": 0, "passed": 0} for i in range(days)}
    for a in attempts:
        day = daily_map.get(_local_day(a.created_at))
        if day:
            day["lessons"] += 1
            day["users"].add(a.user_id)
    for e in exams:
        day = daily_map.get(_local_day(e.finished_at))
        if day:
            day["exams"] += 1
            day["passed"] += 1 if e.passed else 0
            day["users"].add(e.user_id)
    daily = [
        {"date": d.isoformat(), "lessons": v["lessons"], "learners": len(v["users"]), "exams": v["exams"], "passed": v["passed"]}
        for d, v in sorted(daily_map.items())
    ]

    # --- kurslar va darslar
    done_by_user_course: dict[tuple[str, int], set[int]] = defaultdict(set)
    lesson_rows: dict[int, list[LearnProgress]] = defaultdict(list)
    for p in completed:
        done_by_user_course[(p.user_id, p.course_id)].add(p.lesson_id)
        lesson_rows[p.lesson_id].append(p)
    course_rows = []
    for course in courses:
        ids = {lesson.id for lesson in active_lessons[course.id]}
        users = {u for (u, c) in done_by_user_course if c == course.id} | {e.user_id for e in exams if e.course_id == course.id}
        finished = sum(1 for (u, c), done in done_by_user_course.items() if c == course.id and ids and ids <= done)
        c_exams = [e for e in exams if e.course_id == course.id]
        c_passed = [e for e in c_exams if e.passed]
        course_rows.append(
            {
                "id": course.id,
                "title": course.title,
                "color": course.color,
                "icon": course.icon,
                "is_active": course.is_active,
                "learners": len(users),
                "finished": finished,
                "completion": _pct(finished, len(users)),
                "exams": len(c_exams),
                "exam_takers": len({e.user_id for e in c_exams}),
                "passed": len({e.user_id for e in c_passed}),
                "pass_rate": _pct(len(c_passed), len(c_exams)),
                "avg_percent": round(sum(e.percent for e in c_exams) / len(c_exams)) if c_exams else 0,
                "lessons": [
                    {
                        "id": lesson.id,
                        "title": lesson.title,
                        "completed": len(lesson_rows[lesson.id]),
                        "attempts": sum(p.attempts or 0 for p in lesson_rows[lesson.id]),
                        "avg_accuracy": round(sum(p.best_accuracy or 0 for p in lesson_rows[lesson.id]) / len(lesson_rows[lesson.id]))
                        if lesson_rows[lesson.id] else 0,
                        "avg_stars": round(sum(p.stars or 0 for p in lesson_rows[lesson.id]) / len(lesson_rows[lesson.id]), 1)
                        if lesson_rows[lesson.id] else 0,
                    }
                    for lesson in active_lessons[course.id]
                ],
            }
        )

    # --- eng qiyin savollar (darslardagi xatolar + imtihon javoblari)
    shown: Counter = Counter()
    wrong: Counter = Counter()
    for row in db.query(LearnExerciseStat).filter(LearnExerciseStat.lesson_id.in_(list(lesson_by_id) or [0])).all():
        shown[(row.lesson_id, row.ex_id)] += row.shown or 0
        wrong[(row.lesson_id, row.ex_id)] += row.wrong or 0
    test_shown: Counter = Counter()
    test_wrong: Counter = Counter()
    for e in exams:
        try:
            answers = json.loads(e.answers or "{}")
        except ValueError:
            continue
        for key, ok in answers.items():
            lesson_id, _, ex_id = str(key).partition(":")
            if lesson_id == "q" and ex_id.isdigit():
                # Yakuniy test savoli (admin «Testlar» bo'limidagi)
                test_shown[(e.course_id, int(ex_id))] += 1
                test_wrong[(e.course_id, int(ex_id))] += 0 if ok else 1
                continue
            if not lesson_id.isdigit():
                continue
            shown[(int(lesson_id), ex_id)] += 1
            wrong[(int(lesson_id), ex_id)] += 0 if ok else 1
    ex_index = {}
    for lesson in lessons:
        for ex in learn_service.exercises_of(lesson):
            ex_index[(lesson.id, str(ex.get("id")))] = ex
    course_title = {c.id: c.title for c in courses}
    hardest = []
    for key, count in shown.items():
        if count < 3 or key not in ex_index:
            continue
        lesson = lesson_by_id[key[0]]
        ex = ex_index[key]
        hardest.append(
            {
                "lesson_id": lesson.id,
                "lesson": lesson.title,
                "course": course_title.get(lesson.course_id, ""),
                "ex_id": key[1],
                "type": ex.get("type"),
                "prompt": str(ex.get("prompt") or "")[:200],
                "shown": count,
                "wrong": wrong[key],
                "rate": _pct(wrong[key], count),
            }
        )
    if test_shown:
        questions = {
            q.id: q for q in db.query(QuizQuestion).filter(QuizQuestion.id.in_([qid for _, qid in test_shown])).all()
        }
        for (cid, qid), count in test_shown.items():
            if count < 3 or qid not in questions:
                continue
            hardest.append(
                {
                    "lesson_id": 0,
                    "lesson": "Yakuniy test",
                    "course": course_title.get(cid, ""),
                    "ex_id": f"q{qid}",
                    "type": "mcq",
                    "prompt": questions[qid].question_text[:200],
                    "shown": count,
                    "wrong": test_wrong[(cid, qid)],
                    "rate": _pct(test_wrong[(cid, qid)], count),
                }
            )
    hardest.sort(key=lambda row: (-row["rate"], -row["shown"]))

    # --- hududlar
    region_stats: dict[str | None, dict] = defaultdict(lambda: {"learners": 0, "lessons": 0, "certificates": 0})
    lessons_per_user = Counter(p.user_id for p in completed)
    certs_per_user = Counter(u for (u, _) in certified)
    for uid in learner_ids:
        code = _region_code(people.get(uid))
        region_stats[code]["learners"] += 1
        region_stats[code]["lessons"] += lessons_per_user[uid]
        region_stats[code]["certificates"] += certs_per_user[uid]
    regions = []
    for region in REGIONS:
        data = region_stats.get(region["code"], {"learners": 0, "lessons": 0, "certificates": 0})
        regions.append({"code": region["code"], "name": region["uz"], **data})
    if None in region_stats:
        regions.append({"code": None, "name": None, **region_stats[None]})

    # --- rollar
    roles = Counter((people[u].role if u in people else "unknown") for u in learner_ids)

    # --- eng faol o'quvchilar
    def person_row(uid: str) -> dict:
        person = people.get(uid)
        prof = profiles.get(uid)
        return {
            "user_id": uid,
            "name": (person.full_name if person else None) or uid,
            "role": person.role if person else None,
            "region": region_name(_region_code(person)),
            "xp": (prof.xp or 0) if prof else 0,
            "streak": learn_service.live_streak(prof) if prof else 0,
            "lessons": lessons_per_user[uid],
            "certificates": certs_per_user[uid],
            "last_active": (last_seen[uid] + TZ).isoformat(timespec="minutes") if uid in last_seen else None,
        }

    top = sorted((person_row(u) for u in learner_ids), key=lambda r: (-r["xp"], -r["lessons"]))[:15]

    # --- so'nggi faollik
    recent_attempts = (
        db.query(LearnAttempt)
        .filter(LearnAttempt.course_id.in_(course_ids or {0}))
        .order_by(LearnAttempt.created_at.desc())
        .limit(15)
        .all()
    )
    recent_exams = sorted(exams, key=lambda e: e.finished_at, reverse=True)[:15]
    extra = _people(db, {a.user_id for a in recent_attempts} - set(people))
    people.update(extra)
    recent = [
        {
            "kind": "lesson",
            "name": (people[a.user_id].full_name if a.user_id in people else None) or a.user_id,
            "title": lesson_by_id[a.lesson_id].title if a.lesson_id in lesson_by_id else "—",
            "value": a.accuracy,
            "passed": None,
            "first": a.first_time,
            "at": (a.created_at + TZ).isoformat(timespec="minutes"),
        }
        for a in recent_attempts
    ] + [
        {
            "kind": "exam",
            "name": (people[e.user_id].full_name if e.user_id in people else None) or e.user_id,
            "title": course_title.get(e.course_id, "—"),
            "value": e.percent,
            "passed": e.passed,
            "first": None,
            "at": (e.finished_at + TZ).isoformat(timespec="minutes"),
        }
        for e in recent_exams
    ]
    recent.sort(key=lambda r: r["at"], reverse=True)

    return {
        "days": days,
        "course_id": course_id,
        "totals": totals,
        "daily": daily,
        "courses": course_rows,
        "hardest": hardest[:12],
        "regions": sorted(regions, key=lambda r: (r["code"] is None, region_order(r["code"]))),
        "roles": [{"role": role, "count": count} for role, count in roles.most_common()],
        "top": top,
        "recent": recent[:20],
        "_learners": [person_row(u) for u in learner_ids],
    }


def export_xlsx(db: Session, days: int = 30, course_id: int | None = None) -> bytes:
    """Statistikani Excel faylga: umumiy, kurslar, darslar, hududlar, o'quvchilar, qiyin savollar."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    data = build_stats(db, days, course_id)
    wb = Workbook()
    head_fill = PatternFill("solid", fgColor="004387")
    head_font = Font(bold=True, color="FFFFFF")

    def sheet(title: str, headers: list[str], rows: list[list], widths: list[int] | None = None, first: bool = False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.append(headers)
        for cell in ws[1]:
            cell.fill = head_fill
            cell.font = head_font
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        for row in rows:
            ws.append(row)
        for i, width in enumerate(widths or [], start=1):
            ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = width
        ws.freeze_panes = "A2"
        return ws

    t = data["totals"]
    sheet(
        "Umumiy",
        ["Ko'rsatkich", "Qiymat"],
        [
            ["Davr (kun)", data["days"]],
            ["Jami o'quvchilar", t["learners"]],
            ["Bugun faol", t["active_today"]],
            ["7 kunda faol", t["active_7d"]],
            ["Davrda faol", t["active_period"]],
            ["Davrda yangi o'quvchilar", t["new_period"]],
            ["Tugatilgan darslar", t["lessons_completed"]],
            ["Dars urinishlari", t["lesson_attempts"]],
            ["O'rtacha aniqlik, %", t["avg_accuracy"]],
            ["Mukammal (3 yulduz) darslar", t["perfect"]],
            ["Imtihonlar", t["exams"]],
            ["Imtihondan o'tganlar", t["exams_passed"]],
            ["O'tish ulushi, %", t["pass_rate"]],
            ["Berilgan sertifikatlar", t["certificates"]],
            ["Jami XP", t["total_xp"]],
            ["Darsga o'rtacha vaqt, daqiqa", t["avg_minutes"]],
            ["Ketma-ket kunlari faol", t["streaking"]],
        ],
        [36, 14],
        first=True,
    )
    sheet(
        "Kurslar",
        ["Kurs", "O'quvchilar", "Barcha darsni tugatgan", "Tugatish, %", "Imtihonlar", "Sertifikat olgan", "O'tish, %", "O'rtacha ball, %"],
        [[c["title"], c["learners"], c["finished"], c["completion"], c["exams"], c["passed"], c["pass_rate"], c["avg_percent"]] for c in data["courses"]],
        [38, 12, 14, 12, 12, 14, 10, 14],
    )
    sheet(
        "Darslar",
        ["Kurs", "Dars", "Tugatganlar", "Urinishlar", "O'rtacha aniqlik, %", "O'rtacha yulduz"],
        [[c["title"], lesson["title"], lesson["completed"], lesson["attempts"], lesson["avg_accuracy"], lesson["avg_stars"]]
         for c in data["courses"] for lesson in c["lessons"]],
        [34, 40, 12, 12, 16, 14],
    )
    sheet(
        "Hududlar",
        ["Hudud", "O'quvchilar", "Tugatilgan darslar", "Sertifikatlar"],
        [[r["name"] or "Ko'rsatilmagan", r["learners"], r["lessons"], r["certificates"]] for r in data["regions"]],
        [32, 12, 18, 14],
    )
    learners = sorted(data["_learners"], key=lambda r: (-r["xp"], r["name"]))
    sheet(
        "O'quvchilar",
        ["F.I.Sh.", "Login", "Rol", "Hudud", "XP", "Darslar", "Sertifikatlar", "Ketma-ket kun", "Oxirgi faollik"],
        [[r["name"], r["user_id"], r["role"] or "", r["region"] or "", r["xp"], r["lessons"], r["certificates"], r["streak"],
          (r["last_active"] or "").replace("T", " ")] for r in learners],
        [34, 14, 14, 24, 8, 9, 12, 13, 18],
    )
    sheet(
        "Qiyin savollar",
        ["Kurs", "Dars", "Savol", "Berildi", "Xato", "Xato, %"],
        [[h["course"], h["lesson"], h["prompt"], h["shown"], h["wrong"], h["rate"]] for h in data["hardest"]],
        [28, 30, 60, 10, 10, 10],
    )
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
