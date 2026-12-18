"""Topshiriq bahosi (hisobotdagi mezonlar), email xabarnomalar va bot uchun
parol tiklash bo'yicha tekshiruv.

  1. Topshiriq javobi 4 mezon bo'yicha baholanadi, tafsiloti ikkala tomonda ko'rinadi
  2. Reytingga topshiriq balidan oshmagan qiymat qo'shiladi
  3. Murojaat yuborilganda va javob berilganda email tayyorlanadi
  4. Bot uchun ichki parol tiklash: kalit, login tekshiruvi, yangi parol bilan kirish

Ishga tushirish:  python backend/tests/test_task_grading_and_mail.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-grade-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

INTERNAL_TOKEN = "test-internal-token-77777"
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["INTERNAL_TOKEN"] = INTERNAL_TOKEN
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "static" / "uploads")
os.environ["STATIC_DIR"] = str(WORK / "static")
# Pochta: haqiqiy SMTP yo'q — xatlar ro'yxatga yig'iladi (pastda almashtiriladi)
os.environ["SMTP_HOST"] = "smtp.test.local"
os.environ["SMTP_FROM"] = "front@test.local"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password, verify_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, TaskSubmission, User  # noqa: E402
from app.services import mail_service  # noqa: E402

# Haqiqiy SMTP o'rniga — xotiradagi ro'yxat
SENT: list[tuple[str, str, str]] = []
mail_service._send = lambda to, subject, body: (SENT.append((to, subject, body)), True)[1]

client = TestClient(app)
PASSWORD = "Test!12345"
HEAD = {"X-Internal-Token": INTERNAL_TOKEN}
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


def login(user_id: str, password: str = PASSWORD) -> dict:
    res = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": password})
    assert res.status_code == 200, res.text[:200]
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


print("\n=== Tayyorgarlik ===")
init_db()
db = SessionLocal()
coord = make_user(db, "g_coord", Role.USER, "03", full_name="Koordinator Grading")
make_user(db, "g_admin", Role.ADMIN, "03", full_name="Hudud Admini Grading")
coord_pk = coord.id
db.close()

coord_h = login("g_coord")
admin_h = login("g_admin")
print(f"  Test bazasi: {DB}")

# ------------------------------------------------------------------ 1-qism
print("\n=== 1. Topshiriq javobini hisobot mezonlari bilan baholash ===")
res = client.post(
    "/api/v1/admin/tasks",
    headers=admin_h,
    json={
        "title": "Hududda targ'ibot tadbiri",
        "assigned_to": "g_coord",
        "deadline": date.today().isoformat(),
        "points": 10,
        "priority": "high",
    },
)
check("Topshiriq yaratildi", res.status_code == 201, res.text[:200])
task_id = res.json().get("task_id")

up = client.post(
    "/api/v1/files/upload",
    headers=coord_h,
    files={"file": ("natija.pdf", b"%PDF-1.4 natija", "application/pdf")},
)
client.post(f"/api/v1/tasks/{task_id}/start", headers=coord_h)
res = client.post(
    f"/api/v1/tasks/{task_id}/submit",
    headers=coord_h,
    json={"comment": "Tadbir o'tkazildi", "file_path": up.json()["url"]},
)
check("Javob yuborildi", res.status_code == 200, res.text[:200])

res = client.get("/api/v1/admin/tasks/submissions", headers=admin_h)
rows = [row for row in res.json().get("items", []) if row["task_id"] == task_id]
check("Javob baholash ro'yxatida", len(rows) == 1, str(len(rows)))
check("Javobda fayl bor", bool(rows and rows[0]["file_path"]), str(rows[:1])[:120])
check("Mezonlar bo'sh (hali baholanmagan)", bool(rows) and rows[0]["faollik"] == 0, str(rows[:1])[:120])
submission_id = rows[0]["id"] if rows else 0

res = client.post(
    f"/api/v1/admin/tasks/submissions/{submission_id}/review",
    headers=admin_h,
    json={"faollik": 5, "tashabbus": 4, "intizom": 5, "tasir": 4,
          "comment": "Yaxshi ishlangan", "approved": True},
)
check("Baho saqlandi", res.status_code == 200, res.text[:200])

db = SessionLocal()
saved = db.query(TaskSubmission).filter(TaskSubmission.id == submission_id).first()
rating_after = db.query(User).filter(User.user_id == "g_coord").first().rating
db.close()
check("Yig'indi to'g'ri (18/20)", saved is not None and saved.score == 18, str(saved.score if saved else None))
check("Mezonlar saqlandi", saved is not None and saved.faollik == 5 and saved.tasir == 4,
      str((saved.faollik, saved.tasir) if saved else None))
# Reytingga 18 emas, topshiriqning o'z bali (10) beriladi — u koeffitsient
# bilan hisoblanadi (rating_service), shuning uchun kutilgan qiymatni hisoblaymiz
from app.services import rating_service  # noqa: E402

expected = rating_service.calculate(0, 10, "task").new_rating
check(
    f"Reytingga topshiriq bali (10 → {expected}) qo'shildi",
    rating_after == expected,
    f"{rating_after} != {expected}",
)
check(
    "Baho yig'indisi (18) reytingga to'g'ridan-to'g'ri ketmadi",
    rating_after != rating_service.calculate(0, 18, "task").new_rating,
    str(rating_after),
)

res = client.get("/api/v1/tasks", headers=coord_h)
mine = [row for row in res.json() if row["task_id"] == task_id]
check("Ijrochi bahoni ko'radi", bool(mine) and mine[0]["my_score"] == 18, str(mine[:1])[:150])
check(
    "Mezonlar tafsiloti ham ko'rinadi",
    bool(mine) and (mine[0].get("my_score_detail") or {}).get("tashabbus") == 4,
    str(mine[:1])[:200],
)

res = client.post(
    f"/api/v1/admin/tasks/submissions/{submission_id}/review",
    headers=admin_h,
    json={"faollik": 5, "tashabbus": 5, "intizom": 5, "tasir": 5, "approved": True},
)
check("Qayta baholab bo'lmaydi (409)", res.status_code == 409, str(res.status_code))

res = client.post(
    f"/api/v1/admin/tasks/submissions/{submission_id}/review",
    headers=admin_h,
    json={"faollik": 9, "approved": True},
)
check("Mezon 5 dan oshmaydi (422)", res.status_code == 422, str(res.status_code))

# ------------------------------------------------------------------ 2-qism
print("\n=== 2. Murojaat bo'yicha email ===")
SENT.clear()
res = client.post(
    "/api/v1/reception",
    json={
        "full_name": "Fuqaro Email Test",
        "phone": "+998901112233",
        "email": "fuqaro@test.local",
        "member_id": coord_pk,
        "subject": "Ish bilan ta'minlash",
        "message": "Savolim bor edi.",
    },
)
check("Murojaat yuborildi", res.status_code == 201, res.text[:200])
ticket = res.json().get("ticket", "")
check("«Qabul qilindi» xati tayyorlandi", len(SENT) == 1, str(SENT)[:150])
check("Xat to'g'ri manzilga", bool(SENT) and SENT[0][0] == "fuqaro@test.local", str(SENT[:1])[:120])
check("Mavzuda ticket bor", bool(SENT) and ticket in SENT[0][1], str(SENT[:1])[:120])

db = SessionLocal()
message_id = db.query(__import__("app.models", fromlist=["ContactMessage"]).ContactMessage).filter_by(
    ticket=ticket
).first().id
db.close()

SENT.clear()
res = client.post(
    f"/api/v1/me/reception/{message_id}/answer",
    headers=coord_h,
    json={"answer": "Bo'sh ish o'rinlari ro'yxati saytda e'lon qilinadi."},
)
check("Koordinator javob berdi", res.status_code == 200, res.text[:200])
check("«Javob berildi» xati ketdi", len(SENT) == 1, str(SENT)[:150])
check("Xat ichida javob matni bor", bool(SENT) and "Bo'sh ish o'rinlari" in SENT[0][2], str(SENT[:1])[:200])

SENT.clear()
res = client.post(
    "/api/v1/reception",
    json={
        "full_name": "Pochtasiz Fuqaro",
        "phone": "+998901112244",
        "subject": "Pochtasiz murojaat",
        "message": "Emailsiz yuborilgan murojaat.",
    },
)
check("Pochtasiz murojaat ham qabul qilinadi", res.status_code == 201, res.text[:150])
check("Xat yuborilmadi", len(SENT) == 0, str(SENT)[:120])

# ------------------------------------------------------------------ 3-qism
print("\n=== 3. Bot orqali parol tiklash ===")
res = client.get("/api/v1/internal/user/g_coord")
check("Kalitsiz yopiq (401)", res.status_code == 401, str(res.status_code))

res = client.get("/api/v1/internal/user/g_coord", headers=HEAD)
check("Login bo'yicha topildi", res.status_code == 200, res.text[:150])
check("Ismi qaytdi", res.json().get("full_name") == "Koordinator Grading", res.text[:150])

res = client.get("/api/v1/internal/user/yoq-bunday", headers=HEAD)
check("Yo'q login uchun 404", res.status_code == 404, str(res.status_code))

res = client.post(
    "/api/v1/internal/password-reset",
    headers=HEAD,
    json={"user_id": "g_coord", "full_name": "Koordinator Grading", "approved_by": 12345},
)
check("Parol tiklandi", res.status_code == 200, res.text[:200])
new_password = res.json().get("password", "")
check("Yangi parol qaytdi", len(new_password) >= 8, new_password)

db = SessionLocal()
row = db.query(User).filter(User.user_id == "g_coord").first()
check("Yangi parol bazada", verify_password(new_password, row.password), "")
check("Parolni o'zgartirish talab qilinadi", bool(row.must_change_password), str(row.must_change_password))
db.close()

res = client.post("/api/v1/auth/login", json={"user_id": "g_coord", "password": new_password})
check("Yangi parol bilan kirish mumkin", res.status_code == 200, res.text[:150])
res = client.post("/api/v1/auth/login", json={"user_id": "g_coord", "password": PASSWORD})
check("Eski parol ishlamaydi", res.status_code != 200, str(res.status_code))

res = client.post("/api/v1/internal/password-reset", headers=HEAD, json={"user_id": "yoq-bunday"})
check("Yo'q login uchun tiklanmaydi (404)", res.status_code == 404, str(res.status_code))

res = client.post(
    "/api/v1/internal/password-reset",
    headers={"X-Internal-Token": "yolg'on"},
    json={"user_id": "g_coord"},
)
check("Noto'g'ri kalit rad etildi (401)", res.status_code == 401, str(res.status_code))

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  ✗ {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
