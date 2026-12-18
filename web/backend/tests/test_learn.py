"""Interaktiv kurslar (Duolingo uslubi): kontent, darslar, XP/streak, imtihon, sertifikat.

  1. Boshlang'ich kontent: 8 kurs, xatosiz mashqlar, «soya» test ro'yxatlarda ko'rinmaydi
  2. Baholash: 7 xil mashq turi (to'g'ri / xato / noto'g'ri shakl)
  3. Darslar ketma-ket ochiladi, server javoblarni qayta tekshiradi, yulduz va XP
  4. Imtihon: javoblar yashirin, birinchi javob hisoblanadi, sertifikat beriladi
  5. Admin: matbuot xizmati kurs/dars qo'shadi, xato mashq saqlanmaydi

Ishga tushirish:  python backend/tests/test_learn.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-learn-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import LearnCourse, LearnLesson, Quiz, QuizQuestion, Role, User  # noqa: E402
from app.services import learn_grade, learn_seed  # noqa: E402
from collections import Counter  # noqa: E402

PASSWORD = "Test!12345"
ok = 0
fail: list[str] = []


def check(name: str, condition: bool, extra: str = "") -> None:
    global ok
    if condition:
        ok += 1
        print(f"  ✅ {name}")
    else:
        fail.append(f"{name} {extra}".strip())
        print(f"  ❌ {name} {extra}")


def solution(ex: dict):
    kind = ex["type"]
    if kind in ("mcq", "tf"):
        return ex["answer"]
    if kind == "match":
        return [[left, right] for left, right in ex["pairs"]]
    if kind == "order":
        return list(ex["items"])
    if kind == "fill":
        return list(ex["answer"])
    if kind == "input":
        return ex["answers"][0]
    if kind == "spot":
        return [i for i, seg in enumerate(ex["segments"]) if seg.get("flag")]
    return None


with TestClient(app) as client:
    init_db()
    db = SessionLocal()
    for uid, role in (("l-member", Role.MEMBER), ("l-content", Role.CONTENT)):
        row = db.query(User).filter(User.user_id == uid).first() or User(user_id=uid)
        row.full_name = f"Sinov {uid}"
        row.role = role
        row.district = "03"
        row.region_code = "03"
        row.password = hash_password(PASSWORD)
        row.is_active = True
        row.approval_status = "approved"
        row.must_change_password = False
        db.add(row)
    db.commit()

    def login(uid: str) -> dict[str, str]:
        r = client.post("/api/v1/auth/login", json={"user_id": uid, "password": PASSWORD})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    M = login("l-member")
    C = login("l-content")

    print("1. Kontent")
    courses = client.get("/api/v1/learn/courses").json()
    check("8 ta kurs bor (mehmon ham ko'radi)", len(courses) == 8, str(len(courses)))
    check("har kursda 3 ta dars", all(len(c["lessons"]) == 3 for c in courses))
    total = 0
    errors = []
    for lesson in db.query(LearnLesson).all():
        exs = json.loads(lesson.exercises)
        total += len(exs)
        seen: set[str] = set()
        for ex in exs:
            errors += learn_grade.validate(ex, seen)
    check("barcha mashqlar tekshiruvdan o'tadi", not errors and total >= 150, f"{errors[:3]} {total}")
    first = db.query(LearnLesson).filter(LearnLesson.course_id == courses[0]["id"]).order_by(LearnLesson.sort_order).first()
    check("o'zbek imlosi: oʻ/gʻ va tutuq", "Oʻzbekiston" in first.guide and "'" not in first.guide)
    course_quizzes = [db.get(Quiz, c.quiz_id) for c in db.query(LearnCourse).all()]
    check("har kursga yakuniy test (Quiz) ochilgan", len(course_quizzes) == 8 and all(q and q.is_active for q in course_quizzes))
    counts = [db.query(QuizQuestion).filter(QuizQuestion.quiz_id == q.id).count() for q in course_quizzes]
    check("har bir yakuniy testda 30 ta savol", counts == [30] * 8, str(counts))
    letters = Counter(q.correct_answer for q in db.query(QuizQuestion).filter(QuizQuestion.quiz_id.in_([q.id for q in course_quizzes])))
    check("to'g'ri javoblar A/B/C/D bo'ylab teng taqsimlangan", min(letters.values()) >= 55, str(letters))
    sample = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == course_quizzes[0].id).first()
    check("savollarda o'zbek imlosi", "'" not in (sample.question_text + sample.option_a + sample.option_b))
    admin_quizzes = client.get("/api/v1/admin/quizzes", headers=C).json()
    ids = {q.id for q in course_quizzes}
    check("yakuniy testlar admin «Testlar» ro'yxatida ko'rinadi", ids <= {q["id"] for q in admin_quizzes})
    check("ochiq testlar ro'yxatida ko'rinmaydi (kurs ichida topshiriladi)", not ids & {q["id"] for q in client.get("/api/v1/quizzes").json()})
    r = client.post(f"/api/v1/quizzes/{course_quizzes[0].id}/start", headers=M)
    check("oddiy test sahifasidan boshlab bo'lmaydi", r.status_code == 409, r.text[:120])
    r = client.delete(f"/api/v1/admin/quizzes/{course_quizzes[0].id}", headers=C)
    check("kurs testini o'chirib bo'lmaydi", r.status_code == 409)
    learn_seed.seed(db)
    check("qayta seed savollarni ikkilantirmaydi", db.query(QuizQuestion).filter(QuizQuestion.quiz_id == course_quizzes[0].id).count() == 30)

    print("2. Baholash")
    G = learn_grade.grade
    check("mcq", G({"type": "mcq", "answer": 2}, 2) and not G({"type": "mcq", "answer": 2}, 1) and not G({"type": "mcq", "answer": 0}, None))
    check("tf", G({"type": "tf", "answer": False}, False) and not G({"type": "tf", "answer": False}, True))
    check("match (tartib farqi yo'q)", G({"type": "match", "pairs": [["a", "1"], ["b", "2"]]}, [["b", "2"], ["a", "1"]]) and not G({"type": "match", "pairs": [["a", "1"], ["b", "2"]]}, [["a", "2"], ["b", "1"]]))
    check("order", G({"type": "order", "items": ["x", "y"]}, ["x", "y"]) and not G({"type": "order", "items": ["x", "y"]}, ["y", "x"]))
    check("fill (katta-kichik harf farqsiz)", G({"type": "fill", "answer": ["Yozma"]}, ["yozma"]))
    check("input: apostrof turlari bir xil", G({"type": "input", "answers": ["yoʻq"]}, "yo'q") and G({"type": "input", "answers": ["yoʻq"]}, "Yo‘q!"))
    check("input: regex", G({"type": "input", "answers": ["12"], "patterns": ["^(1[2-9]|[2-9][0-9])$"]}, "16"))
    check("spot: aynan belgilanganlar", G({"type": "spot", "segments": [{"t": "a"}, {"t": "b", "flag": "x"}, {"t": "c", "flag": "y"}]}, [2, 1]) and not G({"type": "spot", "segments": [{"t": "a"}, {"t": "b", "flag": "x"}]}, [0, 1]))
    check("noto'g'ri shakl — xato, istisno yo'q", not G({"type": "match", "pairs": [["a", "1"]]}, "abc") and not G({"type": "mcq", "answer": 1}, "x"))

    print("3. Darslar")
    course = courses[0]
    l1, l2, l3 = [lesson["id"] for lesson in course["lessons"]]
    check("mehmon darsni ocholmaydi", client.get(f"/api/v1/learn/lessons/{l1}").status_code == 401)
    r = client.get(f"/api/v1/learn/lessons/{l1}", headers=M)
    check("1-dars ochiladi", r.status_code == 200 and r.json()["exercises"], r.text[:150])
    check("2-dars qulf", client.get(f"/api/v1/learn/lessons/{l2}", headers=M).status_code == 403)
    exs = r.json()["exercises"]
    answers = {ex["id"]: solution(ex) for ex in exs}
    r = client.post(f"/api/v1/learn/lessons/{l1}/complete", headers=M, json={"answers": answers, "mistakes": [], "seconds": 95})
    res = r.json()
    check("xatosiz dars — 3 yulduz va 15 XP", r.status_code == 200 and res["stars"] == 3 and res["xp"] == 15, r.text[:200])
    check("streak boshlandi", res["streak"] == 1 and res["streak_extended"])
    r = client.post(f"/api/v1/learn/lessons/{l1}/complete", headers=M, json={"answers": answers, "mistakes": [], "seconds": 60})
    check("takrorlash — 5 XP, streak ikki marta oshmaydi", r.json()["xp"] == 5 and r.json()["streak"] == 1 and not r.json()["streak_extended"])
    exs2 = client.get(f"/api/v1/learn/lessons/{l2}", headers=M).json()["exercises"]
    bad = {ex["id"]: solution(ex) for ex in exs2}
    bad[exs2[0]["id"]] = "noto'g'ri"
    r = client.post(f"/api/v1/learn/lessons/{l2}/complete", headers=M, json={"answers": bad, "mistakes": [exs2[1]["id"]], "seconds": 80})
    check("server soxta javobni aniqlaydi — 1 yulduz", r.json()["stars"] == 1 and r.json()["accuracy"] < 100, r.text[:200])
    exs3 = client.get(f"/api/v1/learn/lessons/{l3}", headers=M).json()["exercises"]
    r = client.post(f"/api/v1/learn/lessons/{l3}/complete", headers=M, json={"answers": {ex["id"]: solution(ex) for ex in exs3}, "mistakes": [exs3[0]["id"]], "seconds": 70})
    check("1 xato — 2 yulduz, kurs tugadi", r.json()["stars"] == 2 and r.json()["course_done"])
    me = client.get("/api/v1/learn/me", headers=M).json()
    check("profil: XP (15+5+10+10) va darslar", me["xp"] == 40 and me["lessons_done"] == 3 and me["streak"] == 1, str(me))
    board = client.get("/api/v1/learn/leaderboard?scope=week", headers=M).json()
    check("haftalik reytingda bor", any(row["me"] for row in board))

    print("4. Imtihon va sertifikat")
    other = courses[1]["id"]
    check("darslar tugamagan kurs imtihoni yopiq", client.post(f"/api/v1/learn/courses/{other}/exam", headers=M).status_code == 400)
    r = client.post(f"/api/v1/learn/courses/{course['id']}/exam", headers=M)
    exam = r.json()
    check("yakuniy test boshlandi (30 savol, 40 daqiqa)", r.status_code == 200 and exam["mode"] == "test" and len(exam["items"]) == 30 and exam["time_limit"] == 40, r.text[:200])
    check("testda to'g'ri javoblar yashirin", all("answer" not in it and len(it["options"]) == 4 for it in exam["items"]))
    r = client.post(f"/api/v1/learn/exams/{exam['exam_id']}/check", headers=M, json={"key": exam["items"][0]["key"], "value": 0})
    check("yakuniy testda savolma-savol tekshiruv yo'q (javob oshkor bo'lmaydi)", r.status_code == 409)
    correct = {f"q:{q.id}": "ABCD".index(q.correct_answer) for q in db.query(QuizQuestion).filter(QuizQuestion.quiz_id == course_quizzes[0].id)}
    answers = {it["key"]: correct[it["key"]] for it in exam["items"]}
    first_key = exam["items"][0]["key"]
    answers[first_key] = (answers[first_key] + 1) % 4
    r = client.post(f"/api/v1/learn/exams/{exam['exam_id']}/finish", headers=M, json={"answers": answers})
    res = r.json()
    check("29/30 = 97% — o'tdi, sertifikat berildi", res.get("passed") and res["percent"] == 97 and res["cert_code"], r.text[:200])
    code = res["cert_code"]
    check("sertifikat tekshiruv sahifasida topiladi", client.get(f"/api/v1/certificates/{code}").status_code == 200)
    mine = client.get("/api/v1/me/certificates", headers=M).json()
    check("«Sertifikatlarim»da ko'rinadi", any(c.get("code") == code or c.get("cert_code") == code for c in mine), str(mine)[:200])
    attempts = client.get(f"/api/v1/admin/quizzes/attempts?quiz_id={course_quizzes[0].id}", headers=C)
    check("natija admin «Natijalar» bo'limida", attempts.status_code == 200 and "97" in attempts.text, attempts.text[:200])
    r = client.post(f"/api/v1/learn/exams/{exam['exam_id']}/finish", headers=M, json={"answers": answers})
    check("yakunlangan testni qayta yakunlab bo'lmaydi", r.status_code == 409)
    exam2 = client.post(f"/api/v1/learn/courses/{course['id']}/exam", headers=M).json()
    res2 = client.post(f"/api/v1/learn/exams/{exam2['exam_id']}/finish", headers=M, json={"answers": {it["key"]: correct[it["key"]] for it in exam2["items"]}}).json()
    check("qayta o'tganda o'sha sertifikat qaytariladi", res2["cert_code"] == code and res2["percent"] == 100)
    exam3 = client.post(f"/api/v1/learn/courses/{course['id']}/exam", headers=M).json()
    res3 = client.post(f"/api/v1/learn/exams/{exam3['exam_id']}/finish", headers=M, json={"answers": {}}).json()
    check("javobsiz test — 0%, o'tmadi", res3["percent"] == 0 and not res3["passed"])
    r = client.put(f"/api/v1/admin/quizzes/{course_quizzes[0].id}", headers=C, json={
        "title": course_quizzes[0].title, "description": course_quizzes[0].description, "direction_id": course_quizzes[0].direction_id,
        "time_limit": 40, "question_count": 25, "pass_percent": 85, "max_attempts": 0, "has_certificate": True,
        "template_id": course_quizzes[0].template_id, "points": 0, "is_active": True})
    db.expire_all()
    synced = db.query(LearnCourse).filter(LearnCourse.quiz_id == course_quizzes[0].id).first()
    check("admin testni tahrirlasa kurs sozlamasi ham yangilanadi", r.status_code == 200 and synced.pass_percent == 85 and synced.exam_size == 25, r.text[:200])
    exam4 = client.post(f"/api/v1/learn/courses/{course['id']}/exam", headers=M).json()
    check("savollar soni admin sozlamasidan olinadi", len(exam4["items"]) == 25 and exam4["pass_percent"] == 85)
    status = client.get("/api/v1/learn/courses", headers=M).json()[0]
    check("kurs kartasida sertifikat kodi", status["cert_code"] == code and status["done"])

    print("5. Admin")
    r = client.post("/api/v1/admin/learn/courses", headers=C, json={"slug": "sinov-kurs", "title": "Sinov kursi", "color": "#123456", "icon": "🧪"})
    check("matbuot xizmati kurs ochadi", r.status_code == 201, r.text[:200])
    cid = r.json()["id"]
    r = client.post(f"/api/v1/admin/learn/courses/{cid}/lessons", headers=C, json={"title": "Dars", "exercises": [{"id": "a", "type": "mcq", "prompt": "?", "options": ["x"], "answer": 3, "explain": "."}]})
    check("xato mashq saqlanmaydi", r.status_code == 400 and "Mashqlarda xato" in r.text)
    r = client.post(f"/api/v1/admin/learn/courses/{cid}/lessons", headers=C, json={"title": "Dars", "video_url": "https://youtu.be/abc", "guide": [{"h": "Kirish", "p": "Matn"}], "exercises": [{"id": "a", "type": "tf", "prompt": "Rostmi?", "answer": True, "explain": "Ha."}]})
    check("to'g'ri dars saqlanadi (video bilan)", r.status_code == 201 and r.json()["video_url"])
    r = client.post(f"/api/v1/learn/courses/{cid}/exam", headers=C)
    check("savolsiz kurs testi — darslar mashqidan zaxira imtihon", r.status_code == 200 and r.json()["mode"] == "practice", r.text[:200])
    check("oddiy a'zo admin bo'limiga kirmaydi", client.get("/api/v1/admin/learn/courses", headers=M).status_code == 403)
    v = client.post("/api/v1/admin/learn/validate", headers=C, json={"exercises": [{"id": "b", "type": "fill", "prompt": "?", "text": "a ___", "options": ["x"], "answer": ["y"], "explain": "."}]}).json()
    check("tekshiruv xatoni ko'rsatadi", not v["ok"] and v["errors"])
    r = client.post("/api/v1/admin/learn/video", headers=C, files={"file": ("dars.mp4", b"\x00\x00\x00\x18ftypmp42" + b"0" * 2048, "video/mp4")})
    check("dars videosi yuklanadi", r.status_code == 201 and r.json()["url"].startswith("/static/uploads/learn/"), r.text[:200])
    r = client.post("/api/v1/admin/learn/video", headers=C, files={"file": ("virus.exe", b"MZ", "application/octet-stream")})
    check("video bo'lmagan fayl rad etiladi", r.status_code == 400)
    check("a'zo video yuklay olmaydi", client.post("/api/v1/admin/learn/video", headers=M, files={"file": ("a.mp4", b"0", "video/mp4")}).status_code == 403)

    print("6. Statistika")
    r = client.get("/api/v1/admin/learn/stats?days=30", headers=C)
    check("statistika ochiladi", r.status_code == 200, r.text[:200])
    st = r.json()
    t = st["totals"]
    check("o'quvchi va darslar hisoblandi", t["learners"] >= 1 and t["lessons_completed"] >= 3, str(t))
    check("imtihon va sertifikat hisoblandi", t["exams"] >= 3 and t["certificates"] >= 1 and t["pass_rate"] > 0, str(t))
    check("kunlik dinamika 30 kun", len(st["daily"]) == 30 and sum(d["lessons"] for d in st["daily"]) >= 4)
    c0 = next(c for c in st["courses"] if c["id"] == course["id"])
    check("kurs voronkasi", c0["finished"] >= 1 and c0["passed"] >= 1 and len(c0["lessons"]) == 3 and c0["lessons"][0]["completed"] >= 1, str(c0)[:300])
    check("qiyin savollar ro'yxati", isinstance(st["hardest"], list))
    check("hududlar 14 ta + belgilanmagan", len([x for x in st["regions"] if x["code"]]) == 14)
    check("faollar ro'yxati va so'nggi harakatlar", st["top"] and st["recent"] and "_learners" not in st)
    r = client.get(f"/api/v1/admin/learn/stats?course_id={course['id']}", headers=C)
    check("kurs bo'yicha filtr", r.status_code == 200 and len(r.json()["courses"]) == 1)
    r = client.get("/api/v1/admin/learn/stats/export", headers=C)
    check("Excel yuklab olinadi", r.status_code == 200 and r.content[:2] == b"PK", r.text[:100] if r.status_code != 200 else "")
    check("a'zo statistikani ko'rmaydi", client.get("/api/v1/admin/learn/stats", headers=M).status_code == 403)
    db.close()

shutil.rmtree(WORK, ignore_errors=True)
print(f"\n{'✅' if not fail else '❌'} {ok} ta tekshiruv o'tdi" + (f", {len(fail)} ta xato:\n  - " + "\n  - ".join(fail) if fail else ""))
sys.exit(1 if fail else 0)
