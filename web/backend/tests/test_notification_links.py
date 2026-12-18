"""Bildirishnoma havolalari va foydalanuvchilar ro'yxatidagi rol filtri.

  1. Topshiriq bajarilganda yuborilgan xabarning «Batafsil» havolasi
     saytdagi mavjud sahifaga olib boradi (404 emas)
  2. Eski noto'g'ri havolalar init_db paytida to'g'rilanadi
  3. Admin panelda foydalanuvchilarni rol bo'yicha saralash

Ishga tushirish:  python backend/tests/test_notification_links.py
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-links-"))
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
from app.models import Notification, Role, User  # noqa: E402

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
    for key, value in kwargs.items():
        setattr(row, key, value)
    db.add(row)
    db.commit()
    return row


def login(user_id: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert res.status_code == 200, res.text[:200]
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def routes_from_app() -> list[str]:
    """Frontend marshrutlari (App.tsx) — havolalarni shu ro'yxat bilan solishtiramiz."""
    source = (ROOT / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    paths = re.findall(r'path="([^"]+)"', source)
    return paths


print("\n=== Tayyorgarlik ===")
init_db()
db = SessionLocal()
make_user(db, "n_coord", Role.USER, "03")
make_user(db, "n_admin", Role.ADMIN, "03")
make_user(db, "n_member", Role.MEMBER, "03")
make_user(db, "n_rep", Role.REPUBLIC, "00", supervised_regions="03")
make_user(db, "n_super", Role.SUPERADMIN, "00")
db.close()

coord = login("n_coord")
admin = login("n_admin")
super_h = login("n_super")
print(f"  Test bazasi: {DB}")

print("\n=== 1. Topshiriq bajarilgandagi havola ===")
res = client.post(
    "/api/v1/admin/tasks",
    headers=admin,
    json={"title": "Havola tekshiruvi", "assigned_to": "n_coord",
          "deadline": date.today().isoformat(), "points": 5, "priority": "medium"},
)
task_id = res.json().get("task_id")
client.post(f"/api/v1/tasks/{task_id}/start", headers=coord)
client.post(f"/api/v1/tasks/{task_id}/submit", headers=coord, json={"comment": "Bajarildi"})

db = SessionLocal()
note = (
    db.query(Notification)
    .filter(Notification.user_id == "n_admin", Notification.title.like("%bajarildi%"))
    .order_by(Notification.id.desc())
    .first()
)
db.close()
check("Adminga xabar keldi", note is not None, "")
link = note.link if note else ""
check("Havola /admin/tasks ga ishora qiladi", link.startswith("/admin/tasks?"), link)
check("Topshiriq kodi havolada bor", task_id in link, link)

print("\n=== 2. Barcha havolalar mavjud sahifalarga ketadi ===")
known = set(routes_from_app())
db = SessionLocal()
links = {row.link for row in db.query(Notification).filter(Notification.link.isnot(None)).all()}
db.close()

def route_exists(value: str) -> bool:
    path = value.split("?")[0].strip("/")
    if not path:
        return True
    if path in known or f"/{path}" in known:
        return True
    # ichki marshrutlar: "admin/tasks" → layout "/admin" + "tasks"
    parts = path.split("/")
    return parts[-1] in known or "/".join(parts[1:]) in known

bad = sorted(item for item in links if not route_exists(item))
check("Barcha bildirishnoma havolalari ishlaydi", not bad, str(bad)[:200])

print("\n=== 3. Eski havolalar to'g'rilanadi ===")
db = SessionLocal()
db.add(Notification(user_id="n_admin", title="Eski xabar", body="", type="info",
                    link="/admin/tasks/TASK-20260101-AB"))
db.commit()
db.close()

init_db()  # qayta ishga tushirish — migratsiya ishlaydi
db = SessionLocal()
fixed = (
    db.query(Notification)
    .filter(Notification.title == "Eski xabar")
    .order_by(Notification.id.desc())
    .first()
)
left = db.query(Notification).filter(Notification.link.like("/admin/tasks/%")).count()
db.close()
check("Eski havola yangilandi", fixed is not None and fixed.link == "/admin/tasks?task=TASK-20260101-AB",
      str(fixed.link if fixed else None))
check("Buzuq havola qolmadi", left == 0, str(left))

print("\n=== 4. Rol bo'yicha filtr ===")
res = client.get("/api/v1/admin/users?role=admin&per_page=100", headers=super_h)
roles = {row["role"] for row in res.json().get("items", [])}
check("Faqat hudud administratorlari", roles == {"admin"}, str(roles))

res = client.get("/api/v1/admin/users?role=republic&per_page=100", headers=super_h)
ids = [row["user_id"] for row in res.json().get("items", [])]
check("Respublika koordinatori ro'yxatda", "n_rep" in ids, str(ids)[:120])

res = client.get("/api/v1/admin/users?role=member&per_page=100", headers=super_h)
member_ids = [row["user_id"] for row in res.json().get("items", [])]
check("A'zolar alohida saralandi", "n_member" in member_ids and "n_coord" not in member_ids,
      str(member_ids)[:120])

res = client.get("/api/v1/admin/users?per_page=100", headers=super_h)
all_roles = {row["role"] for row in res.json().get("items", [])}
check("Filtrsiz bir nechta rol chiqadi", len(all_roles) > 1, str(all_roles))

res = client.get("/api/v1/admin/users?role=admin&per_page=100", headers=admin)
scoped = {row["district"] for row in res.json().get("items", [])}
check("Hudud admini faqat o'z hududini ko'radi", scoped <= {"03"}, str(scoped))

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  ✗ {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
