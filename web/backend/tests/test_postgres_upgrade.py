"""PostgreSQL'da yangilanish tekshiruvi.

Serverda baza allaqachon yaratilgan bo'ladi — `create_all` unga yangi ustun
qo'shmaydi. Shu sababli `ensure_columns()` PostgreSQL uchun ham ishlashi shart.
Bu test aynan shu holatni takrorlaydi:

  1. Bazani eski holatda yaratadi (supervised_regions ustunisiz)
  2. init_db() ni ishga tushiradi
  3. Ustun qo'shilganini va API ishlayotganini tekshiradi

Ishga tushirish:  python backend/tests/test_postgres_upgrade.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import pgserver  # noqa: E402

WORK = Path(tempfile.mkdtemp(prefix="frontofis-pg-"))
server = pgserver.get_server(str(WORK / "pgdata"))
uri = server.get_uri()
DB_URL = uri.replace("postgresql://", "postgresql+psycopg://")

os.environ["DATABASE_URL"] = DB_URL
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"

ok = 0
fail: list[str] = []


def check(name: str, condition: bool, extra: str = "") -> None:
    global ok
    if condition:
        ok += 1
        print(f"  ✅ {name}")
    else:
        fail.append(name)
        print(f"  ❌ {name} {extra}")


from sqlalchemy import inspect, text  # noqa: E402

import app.models  # noqa: E402,F401  (jadvallar Base metadata uchun)
from app.db.session import Base, SessionLocal, engine  # noqa: E402

print("\n=== 1. Eski holatdagi baza (yangi ustunsiz) ===")
Base.metadata.create_all(engine)
with engine.begin() as conn:
    conn.execute(text('ALTER TABLE users DROP COLUMN IF EXISTS supervised_regions'))
columns = {c["name"] for c in inspect(engine).get_columns("users")}
check("supervised_regions ustuni yo'q (eski holat)", "supervised_regions" not in columns)

print("\n=== 2. init_db() yangilanishni bajaradi ===")
from app.db.init_db import init_db  # noqa: E402

init_db()
columns = {c["name"] for c in inspect(engine).get_columns("users")}
check("supervised_regions ustuni qo'shildi", "supervised_regions" in columns)

# Ikkinchi marta ishga tushirish xato bermasligi kerak
init_db()
check("Qayta ishga tushirish xatosiz", True)

print("\n=== 3. Ma'lumot yozish va o'qish ===")
from app.core.security import hash_password  # noqa: E402
from app.models import Role, User  # noqa: E402

db = SessionLocal()
db.add(
    User(
        user_id="pg_rep",
        full_name="PG Respublika",
        role=Role.REPUBLIC,
        district="00",
        region_code="00",
        supervised_regions="03,05",
        password=hash_password("Test!12345"),
        is_active=True,
        must_change_password=False,
    )
)
db.commit()
row = db.query(User).filter(User.user_id == "pg_rep").first()
check("Mas'ul hududlar saqlandi", row is not None and row.supervised_codes == ["03", "05"], str(row.supervised_regions if row else None))
db.close()

print("\n=== 4. API ishlayapti ===")
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)
res = client.post("/api/v1/auth/login", json={"user_id": "pg_rep", "password": "Test!12345"})
check("Respublika koordinatori tizimga kirdi", res.status_code == 200, res.text[:150])
if res.status_code == 200:
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
    card = client.get("/api/v1/republic/scorecard", headers=headers)
    check("Scorecard PostgreSQL'da ishlaydi", card.status_code == 200, card.text[:150])
    users = client.get("/api/v1/admin/users", headers=headers)
    check("Foydalanuvchilar ro'yxati ishlaydi", users.status_code == 200, users.text[:150])

for path in ["/api/v1/health", "/api/v1/landing", "/api/v1/coordinators", "/api/v1/members"]:
    res = client.get(path)
    check(f"GET {path}", res.status_code == 200, str(res.status_code))

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)

server.cleanup()
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
