"""Yo'nalish testlari, topshiriq–test sharti, murojaat xabari va rotatsiya.

  1. Yo'nalishlar avtomatik yaratiladi, admin ularni boshqaradi
  2. Test sozlamalari (vaqt, savollar soni, o'tish foizi) ishlaydi
  3. Test ishlash: savollar to'g'ri javobsiz beriladi, natija hisoblanadi
  4. O'tsa — sertifikat beriladi va u sertifikatlar tizimida ko'rinadi
  5. Topshiriqqa test biriktirilsa — o'tmaguncha topshirib bo'lmaydi
  6. Umumiy murojaat faqat matbuot va bosh administratorga boradi
  7. Rotatsiya: a'zo 3 oy ketma-ket koordinatordan yuqori bo'lsa — nomzod

Ishga tushirish:  python backend/tests/test_quizzes_and_rotation.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-quiz-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "static" / "uploads")
os.environ["STATIC_DIR"] = str(WORK / "static")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    CertificateTemplate,
    Notification,
    QuizAttempt,
    QuizQuestion,
    Rating,
    Report,
    Role,
    User,
)
from app.services import event_certificate, rotation_service  # noqa: E402

client = TestClient(app)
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


def make_user(db, user_id: str, role: str, district: str | None, **kwargs) -> User:
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = kwargs.pop("full_name", f"Sinov {user_id}")
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.must_change_password = False
    row.failed_attempts = 0
    row.locked_until = None
    row.approval_status = "approved"
    row.is_frozen = False
    row.rating = 0
    for key, value in kwargs.items():
        setattr(row, key, value)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def login(user_id: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert res.status_code == 200, res.text[:200]
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


print("\n=== Tayyorgarlik ===")
init_db()
db = SessionLocal()
make_user(db, "q_member", Role.MEMBER, "03", full_name="A'zo Sinov")
make_user(db, "q_coord", Role.USER, "03", full_name="Koordinator Sinov")
make_user(db, "q_admin", Role.ADMIN, "03", full_name="Hudud Admini")
make_user(db, "q_content", Role.CONTENT, "00", full_name="Matbuot Koordinatori")
make_user(db, "q_super", Role.SUPERADMIN, "00", full_name="Bosh Administrator")

# Umumiy «test» shabloni — sertifikat chizilishi uchun
template_path = event_certificate.template_dir() / "quiz_template.png"
Image.new("RGB", (1400, 990), (248, 250, 255)).save(template_path)
quiz_template = CertificateTemplate(
    name="Test sertifikati", file_path=str(template_path),
    kind="test", source="site", is_active=True,
)
db.add(quiz_template)
db.commit()
# Sertifikat beriladigan testga shablon majburiy — ID ni eslab qolamiz
template_id = quiz_template.id
db.close()

member = login("q_member")
coord = login("q_coord")
admin = login("q_admin")
content = login("q_content")
super_h = login("q_super")
print(f"  Test bazasi: {DB}")

# ------------------------------------------------------------------ 1-qism
print("\n=== 1. Yo'nalishlar ===")
res = client.get("/api/v1/directions")
slugs = [row["slug"] for row in res.json()]
check("Yo'nalishlar ochiq ro'yxatda", res.status_code == 200, res.text[:120])
for needed in ("kiberjinoyatchilik", "firibgarlik", "narkotika", "odam-savdosi", "bezorilik"):
    check(f"«{needed}» yo'nalishi bor", needed in slugs, str(slugs)[:150])

res = client.post(
    "/api/v1/admin/quizzes/directions",
    headers=content,
    json={"slug": "test-yonalish", "title": "Sinov yo'nalishi", "sort_order": 9},
)
check("Matbuot koordinatori yo'nalish qo'shdi", res.status_code == 201, res.text[:200])
direction_id = res.json().get("id")

res = client.post(
    "/api/v1/admin/quizzes/directions",
    headers=admin,
    json={"slug": "begona", "title": "Begona"},
)
check("Hudud admini yo'nalish qo'sha olmaydi (403)", res.status_code == 403, str(res.status_code))

# ------------------------------------------------------------------ 2-qism
print("\n=== 2. Test va uning sozlamalari ===")
res = client.post(
    "/api/v1/admin/quizzes",
    headers=super_h,
    json={
        "title": "Kiberxavfsizlik asoslari",
        "direction_id": direction_id,
        "time_limit": 15,
        "question_count": 4,
        "pass_percent": 86,
        "points": 5,
        "has_certificate": True,
        "template_id": template_id,
    },
)
check("Test yaratildi", res.status_code == 201, res.text[:200])
quiz_id = res.json().get("id")
check("Sozlamalar saqlandi", res.json().get("pass_percent") == 86, res.text[:150])

for index in range(4):
    res = client.post(
        f"/api/v1/admin/quizzes/{quiz_id}/questions",
        headers=super_h,
        json={
            "question_text": f"{index + 1}-savol matni",
            "option_a": "A varianti",
            "option_b": "B varianti",
            "option_c": "C varianti",
            "option_d": "D varianti",
            "correct_answer": "B",
        },
    )
    assert res.status_code == 201, res.text[:200]

res = client.get(f"/api/v1/admin/quizzes/{quiz_id}/questions", headers=super_h)
check("4 ta savol qo'shildi", len(res.json()) == 4, str(len(res.json())))

res = client.get("/api/v1/quizzes", headers=member)
mine = [row for row in res.json() if row["id"] == quiz_id]
check("Test ommaviy ro'yxatda", len(mine) == 1, str(len(mine)))
check("Savollar soni ko'rsatilgan", bool(mine) and mine[0]["questions_total"] == 4, str(mine[:1])[:150])

# ------------------------------------------------------------------ 3-qism
print("\n=== 3. Testni ishlash ===")
res = client.post(f"/api/v1/quizzes/{quiz_id}/start", headers=member)
check("Test boshlandi", res.status_code == 200, res.text[:200])
attempt = res.json()
check("Savollar berildi", len(attempt.get("questions", [])) == 4, str(len(attempt.get("questions", []))))
check(
    "To'g'ri javob yashirilgan",
    all("correct_answer" not in item for item in attempt.get("questions", [])),
    str(attempt.get("questions", [])[:1])[:150],
)
check("Qolgan vaqt berildi", attempt.get("seconds_left", 0) > 0, str(attempt.get("seconds_left")))

res2 = client.post(f"/api/v1/quizzes/{quiz_id}/start", headers=member)
check(
    "Sahifa yangilansa — o'sha urinish davom etadi",
    res2.json().get("attempt_id") == attempt["attempt_id"],
    str(res2.json().get("attempt_id")),
)

# 3 tasi to'g'ri = 75% → o'tmaydi
answers = {str(item["id"]): ("B" if index < 3 else "A") for index, item in enumerate(attempt["questions"])}
res = client.post(f"/api/v1/attempts/{attempt['attempt_id']}/finish", headers=member, json={"answers": answers})
check("Natija hisoblandi", res.status_code == 200, res.text[:200])
check("75% — o'tmadi", res.json().get("percent") == 75 and res.json().get("passed") is False, res.text[:150])
check("Sertifikat berilmadi", res.json().get("cert_code") is None, res.text[:150])

res = client.post(f"/api/v1/attempts/{attempt['attempt_id']}/finish", headers=member, json={"answers": answers})
check("Yakunlangan urinishni qayta yubora olmaydi (409)", res.status_code == 409, str(res.status_code))

# Ikkinchi urinish — hammasi to'g'ri
res = client.post(f"/api/v1/quizzes/{quiz_id}/start", headers=member)
second = res.json()
answers = {str(item["id"]): "B" for item in second["questions"]}
res = client.post(f"/api/v1/attempts/{second['attempt_id']}/finish", headers=member, json={"answers": answers})
check("100% — o'tdi", res.json().get("percent") == 100 and res.json().get("passed"), res.text[:150])
cert_code = res.json().get("cert_code")
check("Sertifikat kodi berildi", bool(cert_code), str(cert_code))

db = SessionLocal()
rating_now = db.query(User).filter(User.user_id == "q_member").first().rating
db.close()
check("Ball qo'shildi", rating_now > 0, str(rating_now))

print("\n=== 3b. Sertifikat tizimga qo'shildi ===")
res = client.get(f"/api/v1/certificates/{cert_code}")
check("Sertifikat topildi", res.status_code == 200, res.text[:150])
check("Turi — test", res.json().get("kind") == "test", res.text[:150])
check("Egasi to'g'ri", (res.json().get("full_name") or "").startswith("A'zo"), res.text[:150])

res = client.get(f"/api/v1/certificates/{cert_code}.png")
check("Sertifikat rasmi chizildi", res.status_code == 200, str(res.status_code))
check("PNG qaytdi", res.content[:4] == b"\x89PNG", str(res.content[:8]))

res = client.get(f"/api/v1/verify/{cert_code}")
check("QR tekshiruvi ishlaydi", res.json().get("valid") is True, res.text[:150])

res = client.get("/api/v1/me/certificates", headers=member)
codes = [row["code"] for row in res.json()]
check("Profildagi sertifikatlarda ko'rinadi", cert_code in codes, str(codes)[:150])

# ------------------------------------------------------------------ 4-qism
print("\n=== 4. Topshiriq uchun test sharti ===")
res = client.post(
    "/api/v1/admin/tasks",
    headers=admin,
    json={
        "title": "Testdan keyin bajariladigan topshiriq",
        "assigned_to": "q_coord",
        "deadline": date.today().isoformat(),
        "points": 5,
        "priority": "medium",
        "quiz_id": quiz_id,
    },
)
check("Test sharti bilan topshiriq yaratildi", res.status_code == 201, res.text[:200])
task_id = res.json().get("task_id")
check("Shart topshiriqda saqlandi", res.json().get("quiz_id") == quiz_id, res.text[:150])

res = client.get("/api/v1/tasks", headers=coord)
row = next((item for item in res.json() if item["task_id"] == task_id), {})
check("Ijrochiga shart ko'rinadi", row.get("quiz_id") == quiz_id, str(row)[:150])
check("Hali o'tilmagan deb belgilangan", row.get("quiz_passed") is False, str(row)[:150])

client.post(f"/api/v1/tasks/{task_id}/start", headers=coord)
res = client.post(f"/api/v1/tasks/{task_id}/submit", headers=coord, json={"comment": "Bajarildi"})
check("Testsiz topshirib bo'lmaydi (409)", res.status_code == 409, str(res.status_code))
check("Xabar tushunarli", "test" in res.text.lower(), res.text[:150])

# Koordinator testni topshiradi
res = client.post(f"/api/v1/quizzes/{quiz_id}/start", headers=coord)
data = res.json()
res = client.post(
    f"/api/v1/attempts/{data['attempt_id']}/finish",
    headers=coord,
    json={"answers": {str(item["id"]): "B" for item in data["questions"]}},
)
check("Koordinator testni o'tdi", res.json().get("passed") is True, res.text[:150])

res = client.post(f"/api/v1/tasks/{task_id}/submit", headers=coord, json={"comment": "Bajarildi"})
check("Endi topshirish mumkin", res.status_code == 200, res.text[:200])

# ------------------------------------------------------------------ 5-qism
print("\n=== 5. Umumiy murojaat kimga boradi ===")
db = SessionLocal()
db.query(Notification).delete()
db.commit()
db.close()

res = client.post(
    "/api/v1/reception",
    json={
        "full_name": "Fuqaro Umumiy",
        "phone": "+998901112255",
        "region_code": "03",
        "subject": "Umumiy savol",
        "message": "Kimgadir emas, umumiy murojaat.",
    },
)
check("Umumiy murojaat yuborildi", res.status_code == 201, res.text[:200])

db = SessionLocal()
targets = {row.user_id for row in db.query(Notification).all()}
db.close()
check("Matbuot koordinatoriga bordi", "q_content" in targets, str(targets))
check("Bosh administratorga bordi", "q_super" in targets, str(targets))
check("Hudud administratoriga ketmadi", "q_admin" not in targets, str(targets))
check("Koordinatorga ketmadi", "q_coord" not in targets, str(targets))

# ------------------------------------------------------------------ 6-qism
print("\n=== 6. Rotatsiya: 3 oy ketma-ket ===")
check("Davr 3 oyga o'zgardi", rotation_service.PERIOD_MONTHS == 3, str(rotation_service.PERIOD_MONTHS))

months = rotation_service.recent_months()
check("Uchta oy olinadi", len(months) == 3, str(months))

db = SessionLocal()
# A'zo har uch oyda hisobot topshirib, yuqori baho oladi; koordinator — yo'q
for month in months:
    report = Report(user_id="q_member", month_year=month, status="approved",
                    submitted_date=datetime.utcnow())
    db.add(report)
    db.commit()
    db.refresh(report)
    db.add(Rating(report_id=report.id, faollik=5, tashabbus=5, intizom=5, tasir=5, total=20))
db.commit()

member_row = db.query(User).filter(User.user_id == "q_member").first()
coord_row = db.query(User).filter(User.user_id == "q_coord").first()
verdict = rotation_service.outperforms(db, member_row, coord_row, months)
candidates = rotation_service.promotion_candidates(db, "03", months)
db.close()

check("Uch oyda ham ustun keldi", verdict["wins"] == 3, str(verdict["wins"]))
check("Ketma-ketlik tasdiqlandi", verdict["streak"] is True, str(verdict))
check(
    "Ko'tarilishga nomzod ro'yxatida",
    any(item["member_id"] == "q_member" for item in candidates),
    str(candidates)[:200],
)

res = client.get("/api/v1/admin/rotation/candidates?region_code=03", headers=super_h)
check("Admin API nomzodlarni qaytardi", res.status_code == 200, res.text[:150])
check(
    "Ro'yxatda a'zo bor",
    any(item.get("member_id") == "q_member" for item in res.json()),
    res.text[:200],
)

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  ✗ {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
