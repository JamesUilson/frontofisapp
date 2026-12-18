"""Qo'yilgan bahoni tuzatish va hudud filtri.

  1. Hudud administratori baholangan hisobotni qayta baholay olmaydi (409)
  2. Bosh administrator qayta baholaydi: eski ball reytingdan olib tashlanadi,
     yangisi qo'yiladi — reyting ikki marta qo'shilmaydi
  3. Topshiriq javobi uchun ham shunday
  4. Foydalanuvchilar ro'yxatida hudud filtri har bir administratorda
     o'z doirasida ishlaydi

Ishga tushirish:  python backend/tests/test_regrade_and_scope.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-regrade-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "static" / "uploads")
os.environ["STATIC_DIR"] = str(WORK / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    Report,
    Role,
    TaskSubmission,
    User,
    UserTask,
)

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


def login(user_id: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_user(db, user_id: str, role: str, district: str | None, **extra) -> User:
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = extra.pop("full_name", f"Sinov {user_id}")
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.approval_status = "approved"
    row.rating = extra.pop("rating", 0)
    for key, value in extra.items():
        setattr(row, key, value)
    db.add(row)
    return row


init_db()

db = SessionLocal()
make_user(db, "rg_coord", Role.USER, "03", full_name="Koordinator Aliyev")
make_user(db, "rg_admin", Role.ADMIN, "03", full_name="Hudud administratori")
make_user(db, "rg_super", Role.SUPERADMIN, "00", full_name="Bosh administrator")
make_user(db, "rg_rep", Role.REPUBLIC, "00", supervised_regions="03,05")
db.commit()

report = Report(
    user_id="rg_coord",
    month_year="2026-08",
    event_count=4,
    material_count=2,
    message_count=3,
    safety_score=8,
    description="Sinov hisoboti",
    status="pending",
    submitted_date=datetime.utcnow(),
)
db.add(report)

task = db.query(UserTask).filter(UserTask.task_id == "RG-TASK-1").first()
if not task:
    task = UserTask(
        task_id="RG-TASK-1",
        title="Sinov topshirig'i",
        assigned_to="rg_coord",
        assigned_by="rg_admin",
        points=5,
        priority="normal",
        status="pending",
        created_at=datetime.utcnow(),
    )
    db.add(task)
db.commit()

submission = TaskSubmission(
    task_id="RG-TASK-1",
    user_id="rg_coord",
    comment="Bajarildi",
    status="pending",
    created_at=datetime.utcnow(),
)
db.add(submission)
db.commit()
report_id = report.id
submission_id = submission.id
db.close()

admin = login("rg_admin")
boss = login("rg_super")
republic = login("rg_rep")


def rating_of(user_id: str = "rg_coord") -> float:
    session = SessionLocal()
    value = session.query(User).filter(User.user_id == user_id).first().rating
    session.close()
    return round(float(value or 0), 2)


# ------------------------------------------------------------ 1. hisobot bahosi
print("\n1. Hisobotni baholash")

before = rating_of()
response = client.post(
    f"/api/v1/admin/reports/{report_id}/review",
    json={"faollik": 5, "tashabbus": 5, "intizom": 5, "tasir": 5, "comment": "A'lo"},
    headers=admin,
)
check("Hudud administratori baholadi", response.status_code == 200, response.text[:150])
check("Ball 20/20", response.json().get("rating_total") == 20, response.text[:120])
after_first = rating_of()
check("Reyting ko'tarildi", after_first > before, f"{before} → {after_first}")

print("\n2. Qayta baholash huquqi")
response = client.post(
    f"/api/v1/admin/reports/{report_id}/review",
    json={"faollik": 1, "tashabbus": 1, "intizom": 1, "tasir": 1},
    headers=admin,
)
check("Hudud administratori qayta baholay olmaydi", response.status_code == 409, str(response.status_code))
check("Reyting o'zgarmadi", rating_of() == after_first, str(rating_of()))

response = client.post(
    f"/api/v1/admin/reports/{report_id}/review",
    json={"faollik": 2, "tashabbus": 2, "intizom": 2, "tasir": 2, "comment": "Tuzatildi"},
    headers=boss,
)
check("Bosh administrator qayta baholadi", response.status_code == 200, response.text[:150])
check("Yangi ball 8/20", response.json().get("rating_total") == 8, response.text[:120])
check("Izoh yangilandi", response.json().get("admin_comment") == "Tuzatildi")

after_second = rating_of()
check("Eski ball bekor qilindi (reyting pasaydi)", after_second < after_first, f"{after_first} → {after_second}")
check("Reyting boshlang'ichdan yuqori qoldi", after_second > before, f"{before} → {after_second}")

# Baho ikki marta yozilmasin
session = SessionLocal()
from app.models import Rating  # noqa: E402

count = session.query(Rating).filter(Rating.report_id == report_id).count()
session.close()
check("Baho yozuvi bitta qoldi", count == 1, str(count))

# Yana bir marta — aynan o'sha ball bilan
again = client.post(
    f"/api/v1/admin/reports/{report_id}/review",
    json={"faollik": 2, "tashabbus": 2, "intizom": 2, "tasir": 2},
    headers=boss,
)
check("Uchinchi marta ham ishlaydi", again.status_code == 200, again.text[:150])
check("Bir xil ballda reyting o'zgarmaydi", rating_of() == after_second, f"{after_second} → {rating_of()}")

# ------------------------------------------------------ 3. topshiriq javobi
print("\n3. Topshiriq javobini qayta baholash")

before_task = rating_of()
response = client.post(
    f"/api/v1/admin/tasks/submissions/{submission_id}/review",
    json={"faollik": 5, "tashabbus": 5, "intizom": 5, "tasir": 5, "approved": True},
    headers=admin,
)
check("Javob baholandi", response.status_code == 200, response.text[:150])
after_task = rating_of()
check("Reyting ko'tarildi", after_task > before_task, f"{before_task} → {after_task}")

response = client.post(
    f"/api/v1/admin/tasks/submissions/{submission_id}/review",
    json={"faollik": 1, "tashabbus": 1, "intizom": 1, "tasir": 1, "approved": True},
    headers=admin,
)
check("Hudud administratori qayta baholay olmaydi", response.status_code == 409, str(response.status_code))

response = client.post(
    f"/api/v1/admin/tasks/submissions/{submission_id}/review",
    json={"faollik": 1, "tashabbus": 1, "intizom": 1, "tasir": 1, "approved": True, "comment": "Kamroq"},
    headers=boss,
)
check("Bosh administrator qayta baholadi", response.status_code == 200, response.text[:150])

session = SessionLocal()
row = session.query(TaskSubmission).filter(TaskSubmission.id == submission_id).first()
session.close()
check("Yangi ball saqlandi", row.score == 4, str(row.score))
check("Izoh yangilandi", row.reviewer_comment == "Kamroq")
check("Reyting pasaydi", rating_of() < after_task, f"{after_task} → {rating_of()}")

# tasdiq olib tashlansa — topshiriq ochiq holatga qaytadi
response = client.post(
    f"/api/v1/admin/tasks/submissions/{submission_id}/review",
    json={"faollik": 0, "tashabbus": 0, "intizom": 0, "tasir": 0, "approved": False},
    headers=boss,
)
check("Tasdiqni bekor qilish ishlaydi", response.status_code == 200, response.text[:150])
session = SessionLocal()
task_row = session.query(UserTask).filter(UserTask.task_id == "RG-TASK-1").first()
sub_row = session.query(TaskSubmission).filter(TaskSubmission.id == submission_id).first()
session.close()
check("Javob holati «rejected»", sub_row.status == "rejected", sub_row.status)
check("Topshiriq qayta ochildi", task_row.status == "pending", task_row.status)

# ---------------------------------------------------------- 4. hudud filtri
print("\n4. Foydalanuvchilar ro'yxatida hudud filtri")

response = client.get("/api/v1/admin/users", params={"district": "03"}, headers=admin)
check("Hudud administratori o'z hududini filtrlaydi", response.status_code == 200, response.text[:150])
items = response.json().get("items", []) if response.status_code == 200 else []
check("Faqat o'z hududidagilar keldi", all(item["district"] == "03" for item in items), str(len(items)))
check("Koordinator ro'yxatda bor", any(item["user_id"] == "rg_coord" for item in items))

response = client.get(
    "/api/v1/admin/users", params={"district": "03", "role": "user"}, headers=admin
)
items = response.json().get("items", []) if response.status_code == 200 else []
check("Hudud + rol birga ishlaydi", all(item["role"] == "user" for item in items) and bool(items))

response = client.get("/api/v1/admin/users", params={"district": "05"}, headers=admin)
items = response.json().get("items", []) if response.status_code == 200 else []
check("Begona hudud bo'sh qaytadi", len(items) == 0, str(len(items)))

response = client.get("/api/v1/admin/users", params={"district": "03"}, headers=republic)
check("Respublika koordinatori ham filtrlaydi", response.status_code == 200, response.text[:150])
items = response.json().get("items", []) if response.status_code == 200 else []
check("Biriktirilgan hudud ko'rinadi", any(item["user_id"] == "rg_coord" for item in items))

response = client.get("/api/v1/admin/users", params={"district": "03"}, headers=boss)
items = response.json().get("items", []) if response.status_code == 200 else []
check("Bosh administrator barcha hududni ko'radi", response.status_code == 200 and bool(items))

print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  • {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
