"""Test sahifasi qayta ochilganda o'zi 0% bilan yakunlanib qolmasligi.

  1. Vaqti o'tgan, javobsiz ochiq urinish — qayta boshlashda o'chiriladi, yangi urinish beriladi
  2. Vaqti ancha o'tgan urinishni javobsiz yakunlab bo'lmaydi (0% yozilmaydi)
  3. Oddiy yakunlash ishlaydi
  4. Bir martalik tozalash: avval 0% bilan yopilib qolganlar o'chiriladi, haqiqiy natijalar qoladi

Ishga tushirish:  python backend/tests/test_quiz_stale.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
WORK = Path(tempfile.mkdtemp(prefix="frontofis-qstale-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db import init_db as init_module  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Quiz, QuizAttempt, QuizDirection, QuizQuestion, Role, SiteSetting, User  # noqa: E402

ok, fail = 0, []


def check(name, cond, extra=""):
    global ok
    if cond:
        ok += 1
        print(f"  ✅ {name}")
    else:
        fail.append(name)
        print(f"  ❌ {name} {extra}")


with TestClient(app) as client:
    init_db()
    db = SessionLocal()
    u = db.query(User).filter(User.user_id == "qs-m").first() or User(user_id="qs-m")
    u.full_name, u.role, u.password, u.is_active = "Eshquvvatova Iroda", Role.MEMBER, hash_password("Test!12345"), True
    u.approval_status, u.must_change_password = "approved", False
    db.add(u)
    d = QuizDirection(slug="qs-dir", title="Sinov", is_active=True)
    db.add(d)
    db.flush()
    q = Quiz(title="Sinov testi", direction_id=d.id, is_active=True, time_limit=10, question_count=2, pass_percent=50, has_certificate=False, points=0)
    db.add(q)
    db.flush()
    for i in range(3):
        db.add(QuizQuestion(quiz_id=q.id, question_text=f"S{i}", option_a="a", option_b="b", option_c="c", option_d="d", correct_answer="A"))
    db.commit()
    H = {"Authorization": "Bearer " + client.post("/api/v1/auth/login", json={"user_id": "qs-m", "password": "Test!12345"}).json()["access_token"]}

    print("1. Eskirgan ochiq urinish")
    first = client.post(f"/api/v1/quizzes/{q.id}/start", headers=H).json()
    att = db.get(QuizAttempt, first["attempt_id"])
    att.started_at = datetime.utcnow() - timedelta(hours=5)
    db.commit()
    again = client.post(f"/api/v1/quizzes/{q.id}/start", headers=H).json()
    db.expire_all()
    rows = db.query(QuizAttempt).filter(QuizAttempt.user_id == "qs-m").all()
    check("yangi urinish beriladi, vaqt to'liq", again["seconds_left"] > 500, str(again.get("seconds_left")))
    check("eskisi o'chirildi (0% yozilmadi)", len(rows) == 1 and rows[0].finished_at is None
          and (datetime.utcnow() - rows[0].started_at).total_seconds() < 60, str([(r.id, r.started_at) for r in rows]))

    print("2. Javobsiz kech yakunlash")
    att = db.get(QuizAttempt, again["attempt_id"])
    att.started_at = datetime.utcnow() - timedelta(hours=3)
    db.commit()
    r = client.post(f"/api/v1/attempts/{again['attempt_id']}/finish", headers=H, json={"answers": {}})
    check("409 — natija yozilmaydi", r.status_code == 409, r.text[:120])
    db.expire_all()
    check("profilda urinish ko'rinmaydi", client.get(f"/api/v1/quizzes/{q.id}", headers=H).json()["my_attempts"] == 0)

    print("3. Oddiy yakunlash")
    s = client.post(f"/api/v1/quizzes/{q.id}/start", headers=H).json()
    ans = {str(x["id"]): "A" for x in s["questions"]}
    r = client.post(f"/api/v1/attempts/{s['attempt_id']}/finish", headers=H, json={"answers": ans}).json()
    check("100% — o'tdi", r["percent"] == 100 and r["passed"])

    print("4. Bir martalik tozalash")
    now = datetime.utcnow()
    bad = QuizAttempt(quiz_id=q.id, user_id="qs-m", question_ids="[1]", answers="{}", started_at=now - timedelta(days=2),
                      finished_at=now - timedelta(days=1), score=0, total=2, percent=0, passed=False)
    real = QuizAttempt(quiz_id=q.id, user_id="qs-m", question_ids="[1]", answers='{"1": "B"}', started_at=now - timedelta(days=2),
                       finished_at=now - timedelta(days=2) + timedelta(minutes=5), score=0, total=2, percent=0, passed=False)
    db.add_all([bad, real])
    db.query(SiteSetting).filter(SiteSetting.key == init_module.QUIZ_CLEANUP_KEY).delete()
    db.commit()
    bad_id, real_id = bad.id, real.id
    init_module._cleanup_stale_quiz_attempts(db)
    db.expire_all()
    check("o'zi 0% bilan yopilgani o'chirildi", db.get(QuizAttempt, bad_id) is None)
    check("haqiqiy (javobli) natija qoldi", db.get(QuizAttempt, real_id) is not None)
    check("100% natija qoldi", db.query(QuizAttempt).filter(QuizAttempt.user_id == "qs-m", QuizAttempt.percent == 100).count() == 1)

    print("5. Login qayta berilganda eski egasining testlari o'tmaydi")
    from app.models import RatingHistory, SystemLog
    from app.services import user_purge

    sup = db.query(User).filter(User.user_id == "qs-admin").first() or User(user_id="qs-admin")
    sup.full_name, sup.role, sup.password, sup.is_active = "Admin", Role.SUPERADMIN, hash_password("Test!12345"), True
    sup.must_change_password = False
    db.add(sup)
    old = User(user_id="qs-1125", full_name="Eski egasi", role=Role.MEMBER, password=hash_password("x"), is_active=True, approval_status="approved")
    db.add(old)
    q.points = 5
    db.commit()
    db.add(QuizAttempt(quiz_id=q.id, user_id="qs-1125", question_ids="[1]", answers='{"1":"A"}', started_at=datetime.utcnow(),
                       finished_at=datetime.utcnow(), score=2, total=2, percent=100, passed=True))
    db.commit()
    A = {"Authorization": "Bearer " + client.post("/api/v1/auth/login", json={"user_id": "qs-admin", "password": "Test!12345"}).json()["access_token"]}
    r = client.delete("/api/v1/admin/users/qs-1125", headers=A)
    db.expire_all()
    check("o'chirishda testlari ham o'chadi", r.status_code == 200 and db.query(QuizAttempt).filter(QuizAttempt.user_id == "qs-1125").count() == 0, r.text[:120])

    # Avvalgi (tuzatishdan oldingi) holat: eski egasining natijasi qolib ketgan
    t0 = datetime.utcnow() - timedelta(days=60)
    db.add(SystemLog(user_id="qs-admin", action="user_deleted", details="qs-7777", timestamp=t0))
    db.add(SystemLog(user_id="qs-admin", action="user_created", details="qs-7777 (user)", timestamp=t0 + timedelta(seconds=10)))
    db.add(User(user_id="qs-7777", full_name="Yangi egasi", role=Role.USER, password=hash_password("x"), is_active=True))
    db.add(QuizAttempt(quiz_id=q.id, user_id="qs-7777", question_ids="[1]", answers='{"1":"A"}', started_at=t0 - timedelta(days=10),
                       finished_at=t0 - timedelta(days=10), score=2, total=2, percent=100, passed=True))
    mine = QuizAttempt(quiz_id=q.id, user_id="qs-7777", question_ids="[1]", answers='{"1":"A"}', started_at=t0 + timedelta(days=15),
                       finished_at=t0 + timedelta(days=15), score=2, total=2, percent=100, passed=True)
    db.add(mine)
    db.query(SiteSetting).filter(SiteSetting.key == user_purge.REPAIR_KEY).delete()
    db.commit()
    user_purge.repair_reused_logins(db)
    db.expire_all()
    left = db.query(QuizAttempt).filter(QuizAttempt.user_id == "qs-7777").all()
    check("qayta ochilgandan oldingi natija o'chirildi, o'ziniki qoldi", len(left) == 1 and left[0].started_at > t0, str(len(left)))
    hist = db.query(RatingHistory).filter(RatingHistory.user_id == "qs-7777", RatingHistory.source_id == f"quiz-{q.id}").first()
    check("berilmay qolgan test bali qaytarildi (o'sha oyga)", hist is not None and hist.period == mine.finished_at.strftime("%Y-%m"),
          str(hist and hist.period))
    user_purge.repair_reused_logins(db)
    check("tuzatish bir marta ishlaydi", db.query(RatingHistory).filter(RatingHistory.user_id == "qs-7777").count() == 1)
    db.close()

print(f"\n{'✅' if not fail else '❌'} {ok} ta tekshiruv o'tdi" + (f", {len(fail)} ta xato" if fail else ""))
sys.exit(1 if fail else 0)
