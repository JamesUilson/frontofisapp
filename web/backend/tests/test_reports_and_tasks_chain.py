"""Hisobot zanjiri, topshiriq–hisobot integratsiyasi va eslatmalar.

Tekshiriladi:
  1. Hisobot fayli: koordinator biriktiradi — rahbar ko'radi va yuklab oladi
  2. Ko'rinish doirasi: begona hudud administratoriga ko'rinmaydi, o'z hududi
     administratori, mas'ul respublika koordinatori va debugger ko'radi
  3. O'z hisobotini o'zi baholay olmaydi (ro'yxatga tushmaydi)
  4. Hudud administratori va respublika koordinatori ham hisobot topshiradi,
     bildirishnoma to'g'ri manzilga boradi
  5. «Oylik hisobot» turidagi topshiriq — javob hisobotlar bo'limida paydo bo'ladi
  6. Muddatga 3 va 1 kun qolganda eslatma (bir martadan)
  7. Saytdagi a'zolar ro'yxatida hudud administratori ham ko'rinadi

Ishga tushirish:  python backend/tests/test_reports_and_tasks_chain.py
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

WORK = Path(tempfile.mkdtemp(prefix="frontofis-chain-"))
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
from app.models import Notification, Report, Role, TaskStatus, User, UserTask  # noqa: E402

client = TestClient(app)

#: Hisobot muddati joriy oy bo'yicha tekshiriladi
MONTH = datetime.utcnow().strftime("%Y-%m")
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
make_user(db, "ch_coord", Role.USER, "03", full_name="Koordinator Andijon")
make_user(db, "ch_admin", Role.ADMIN, "03", full_name="Hudud Admini Andijon")
make_user(db, "ch_admin2", Role.ADMIN, "05", full_name="Hudud Admini Namangan")
make_user(db, "ch_rep", Role.REPUBLIC, "00", full_name="Respublika Koordinatori",
          supervised_regions="03,05")
make_user(db, "ch_rep2", Role.REPUBLIC, "00", full_name="Boshqa Respublika",
          supervised_regions="09")
make_user(db, "ch_super", Role.SUPERADMIN, "00", full_name="Bosh Administrator")
db.close()

coord = login("ch_coord")
admin = login("ch_admin")
admin2 = login("ch_admin2")
rep = login("ch_rep")
rep2 = login("ch_rep2")
super_h = login("ch_super")
print(f"  Test bazasi: {DB}")

# ------------------------------------------------------------------ 1-qism
print("\n=== 1. Hisobot fayli: biriktirish va ko'rish ===")
up = client.post(
    "/api/v1/files/upload",
    headers=coord,
    files={"file": ("hisobot-avgust.pdf", b"%PDF-1.4 sinov", "application/pdf")},
)
check("Fayl yuklandi", up.status_code == 201, up.text[:150])
file_url = up.json().get("url", "")

res = client.post(
    "/api/v1/reports",
    headers=coord,
    json={"month_year": MONTH, "event_count": 4, "file_path": file_url,
          "description": "Iyul oyi hisoboti"},
)
check("Hisobot topshirildi", res.status_code == 201, res.text[:200])
report_id = res.json().get("id")
check("Fayl hisobotga saqlandi", res.json().get("file_path") == file_url, res.text[:150])

res = client.get(f"/api/v1/admin/reports?q=ch_coord", headers=admin)
rows = [row for row in res.json().get("items", []) if row["id"] == report_id]
check("Hudud administratori ro'yxatda ko'rdi", len(rows) == 1, str(len(rows)))
check("Ro'yxatda fayl havolasi bor", bool(rows and rows[0].get("file_path")), str(rows[:1])[:120])

res = client.get(f"/api/v1/reports/{report_id}/file", headers=admin)
check("Administrator faylni yuklab oldi", res.status_code == 200, str(res.status_code))
check("Fayl mazmuni to'g'ri", res.content.startswith(b"%PDF"), str(res.content[:20]))

res = client.get(file_url)
check("Fayl statik manzildan ham ochiladi", res.status_code == 200, str(res.status_code))

# ------------------------------------------------------------------ 2-qism
print("\n=== 2. Ko'rinish doirasi ===")
for name, headers, expected in (
    ("Begona hudud administratori", admin2, False),
    ("Mas'ul respublika koordinatori", rep, True),
    ("Begona respublika koordinatori", rep2, False),
    ("Bosh administrator", super_h, True),
):
    res = client.get("/api/v1/admin/reports?q=ch_coord", headers=headers)
    found = any(row["id"] == report_id for row in res.json().get("items", []))
    verdict = "ko'radi" if expected else "ko'rmaydi"
    check(f"{name}: {verdict}", found is expected, str(found))

res = client.get(f"/api/v1/admin/reports/{report_id}", headers=admin2)
check("Begona admin tafsilotni ocha olmaydi (404)", res.status_code == 404, str(res.status_code))

res = client.get(f"/api/v1/admin/reports/{report_id}", headers=rep)
check("Respublika koordinatori bahoni ham ko'radi", res.status_code == 200, res.text[:120])
check("Unga fayl ham ko'rinadi", bool(res.json().get("file_path")), res.text[:120])

# ------------------------------------------------------------------ 3-qism
print("\n=== 3. Hudud administratori hisoboti ===")
db = SessionLocal()
db.query(Notification).delete()
db.commit()
db.close()

res = client.post(
    "/api/v1/reports",
    headers=admin,
    json={"month_year": MONTH, "event_count": 12, "description": "Hudud bo'yicha umumiy"},
)
check("Hudud administratori hisobot topshirdi", res.status_code == 201, res.text[:200])
admin_report_id = res.json().get("id")

db = SessionLocal()
targets = {row.user_id for row in db.query(Notification).all()}
db.close()
check("Respublika koordinatoriga xabar ketdi", "ch_rep" in targets, str(targets))
check("Bosh administratorga xabar ketdi", "ch_super" in targets, str(targets))
check("Begona respublikaga xabar ketmadi", "ch_rep2" not in targets, str(targets))
check("O'ziga xabar ketmadi", "ch_admin" not in targets, str(targets))

res = client.get("/api/v1/admin/reports?q=ch_admin", headers=admin)
check(
    "O'z hisobotini o'zi baholay olmaydi",
    all(row["id"] != admin_report_id for row in res.json().get("items", [])),
    res.text[:150],
)

res = client.get("/api/v1/admin/reports?q=ch_admin", headers=rep)
check(
    "Respublika koordinatori uni ko'radi",
    any(row["id"] == admin_report_id for row in res.json().get("items", [])),
    res.text[:150],
)

print("\n=== 3b. Respublika koordinatorining umumlashtirilgan hisoboti ===")
db = SessionLocal()
db.query(Notification).delete()
db.commit()
db.close()

res = client.post(
    "/api/v1/reports",
    headers=rep,
    json={"month_year": MONTH, "event_count": 30, "description": "Ikki hudud bo'yicha jamlanma"},
)
check("Respublika koordinatori hisobot topshirdi", res.status_code == 201, res.text[:200])
rep_report_id = res.json().get("id")

db = SessionLocal()
targets = {row.user_id for row in db.query(Notification).all()}
db.close()
check("Bosh administrator xabar oldi", "ch_super" in targets, str(targets))
check(
    "Hudud administratorlariga ketmadi",
    not {"ch_admin", "ch_admin2"} & targets,
    str(targets),
)

res = client.get("/api/v1/admin/reports?q=ch_rep", headers=super_h)
check(
    "Debugger uni tekshirish uchun ko'radi",
    any(row["id"] == rep_report_id for row in res.json().get("items", [])),
    res.text[:150],
)
res = client.get("/api/v1/admin/reports?q=ch_rep", headers=admin)
check(
    "Hudud administratoriga ko'rinmaydi",
    all(row["id"] != rep_report_id for row in res.json().get("items", [])),
    res.text[:150],
)

# ------------------------------------------------------------------ 4-qism
print("\n=== 4. «Oylik hisobot» turidagi topshiriq ===")
# Muddat kelajakda bo'lishi shart — muddati o'tgan topshiriq yopiladi
deadline = date.today() + timedelta(days=20)
DEADLINE_MONTH = deadline.strftime("%Y-%m")
res = client.post(
    "/api/v1/admin/tasks",
    headers=admin,
    json={
        "title": "Iyun oyi hisobotini topshirish",
        "description": "Belgilangan shaklda",
        "assigned_to": "ch_coord",
        "deadline": deadline.isoformat(),
        "points": 5,
        "priority": "high",
        "task_type": "report",
    },
)
check("Hisobot turidagi topshiriq yaratildi", res.status_code == 201, res.text[:200])
task_id = res.json().get("task_id")

res = client.post("/api/v1/admin/tasks", headers=admin, json={
    "title": "Noto'g'ri tur", "assigned_to": "ch_coord", "points": 3,
    "priority": "low", "task_type": "boshqa",
})
check("Noma'lum tur rad etildi (422)", res.status_code == 422, str(res.status_code))

up2 = client.post(
    "/api/v1/files/upload",
    headers=coord,
    files={"file": ("iyun.pdf", b"%PDF-1.4 iyun", "application/pdf")},
)
task_file = up2.json()["url"]

client.post(f"/api/v1/tasks/{task_id}/start", headers=coord)
res = client.post(
    f"/api/v1/tasks/{task_id}/submit",
    headers=coord,
    json={"comment": "Iyun hisoboti tayyor", "file_path": task_file},
)
check("Topshiriq topshirildi", res.status_code == 200, res.text[:200])

res = client.get("/api/v1/reports", headers=coord)
june = [row for row in res.json().get("items", []) if row["month_year"] == DEADLINE_MONTH]
check("Hisobotlar bo'limida paydo bo'ldi", len(june) == 1, str(len(june)))
check("Fayl o'sha fayl", bool(june) and june[0]["file_path"] == task_file, str(june[:1])[:150])
check("Izoh ko'chdi", bool(june) and june[0]["description"] == "Iyun hisoboti tayyor",
      str(june[:1])[:150])

res = client.get("/api/v1/admin/reports?q=ch_coord", headers=admin)
check(
    "Rahbar uni baholash ro'yxatida ko'radi",
    any(row["month_year"] == DEADLINE_MONTH for row in res.json().get("items", [])),
    res.text[:150],
)

# ------------------------------------------------------------------ 5-qism
print("\n=== 5. Muddat eslatmalari (3 va 1 kun) ===")
db = SessionLocal()
db.query(Notification).filter(Notification.user_id == "ch_coord").delete()
today = date.today()
for days, title in ((3, "Uch kunlik topshiriq"), (1, "Bir kunlik topshiriq"), (10, "Uzoq topshiriq")):
    db.add(
        UserTask(
            task_id=f"rem-{days}",
            title=title,
            assigned_to="ch_coord",
            assigned_by="ch_admin",
            deadline=today + timedelta(days=days),
            points=5,
            priority="medium",
            status=TaskStatus.PENDING,
            created_at=datetime.utcnow(),
        )
    )
db.commit()
db.close()

client.get("/api/v1/tasks", headers=coord)
db = SessionLocal()
notes = db.query(Notification).filter(Notification.user_id == "ch_coord").all()
db.close()
links = {row.link for row in notes}
check("3 kunlik eslatma yuborildi", "/cabinet/tasks?task=rem-3&d=3" in links, str(links))
check("1 kunlik eslatma yuborildi", "/cabinet/tasks?task=rem-1&d=1" in links, str(links))
check("10 kunlik uchun eslatma yo'q", "/cabinet/tasks?task=rem-10&d=10" not in links, str(links))

client.get("/api/v1/tasks", headers=coord)
db = SessionLocal()
again = db.query(Notification).filter(Notification.user_id == "ch_coord").count()
db.close()
check("Takroriy eslatma yuborilmadi", again == len(notes), f"{again} != {len(notes)}")

# ------------------------------------------------------------------ 6-qism
print("\n=== 6. Saytdagi a'zolar ro'yxati ===")
res = client.get("/api/v1/members?region_code=03")
names = [row["full_name"] for row in res.json()]
check("Hudud administratori ro'yxatda", "Hudud Admini Andijon" in names, str(names)[:150])
check("Koordinator ham ro'yxatda", "Koordinator Andijon" in names, str(names)[:150])
check(
    "Hudud administratori koordinatorlardan oldin turibdi",
    names.index("Hudud Admini Andijon") < names.index("Koordinator Andijon"),
    str(names[:4]),
)

res = client.get("/api/v1/members?region_code=05")
names5 = [row["full_name"] for row in res.json()]
check("Boshqa hududga aralashmadi", "Hudud Admini Andijon" not in names5, str(names5)[:150])

db = SessionLocal()
admin_row = db.query(User).filter(User.user_id == "ch_admin").first()
admin_pk = admin_row.id
db.close()
res = client.get(f"/api/v1/members/{admin_pk}")
check("Uning kartochkasi ochiladi", res.status_code == 200, res.text[:150])
check(
    "Lavozimi ko'rsatilgan",
    bool(res.status_code == 200 and res.json().get("position")),
    res.text[:150],
)

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  ✗ {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
