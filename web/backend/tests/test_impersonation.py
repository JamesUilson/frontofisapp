"""Bosh administrator foydalanuvchi nomidan kirishi va parolni qo'lda belgilash.

  1. Bosh administrator foydalanuvchi nomidan kiradi — parol o'zgarmaydi
  2. Foydalanuvchi o'zi ham avvalgi paroli bilan kiraverishi mumkin
  3. Token «kim nomidan kirilgan»ini biladi, refresh uni uzaytirmaydi
  4. Cheklovlar: faqat bosh administrator; o'zini/boshqa bosh administratorni/
     bloklangan hisobni emas
  5. Parolni administrator o'zi belgilaydi

Ishga tushirish:  python backend/tests/test_impersonation.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-imp-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import decode_token, hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, SystemLog, User  # noqa: E402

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


def login(user_id: str, password: str = PASSWORD):
    return client.post("/api/v1/auth/login", json={"user_id": user_id, "password": password})


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def make_user(db, user_id: str, role: str, district: str | None, **extra) -> User:
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = extra.pop("full_name", f"Sinov {user_id}")
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.approval_status = "approved"
    row.joined_date = "2024-01-01"
    for key, value in extra.items():
        setattr(row, key, value)
    db.add(row)
    return row


init_db()
db = SessionLocal()
make_user(db, "im_super", Role.SUPERADMIN, "00")
make_user(db, "im_super2", Role.SUPERADMIN, "00")
make_user(db, "im_admin", Role.ADMIN, "03")
make_user(db, "im_coord", Role.USER, "03", full_name="Koordinator Sinovov")
make_user(db, "im_blocked", Role.USER, "03", is_active=False)
db.commit()
password_before = db.query(User.password).filter(User.user_id == "im_coord").scalar()
db.close()

boss = bearer(login("im_super").json()["access_token"])
admin = bearer(login("im_admin").json()["access_token"])


# ----------------------------------------------------- 1. nomidan kirish
print("1. Foydalanuvchi nomidan kirish")

response = client.post("/api/v1/admin/users/im_coord/impersonate", headers=boss)
check("Bosh administrator kirdi", response.status_code == 200, response.text[:150])
data = response.json() if response.status_code == 200 else {}
check("Foydalanuvchi ma'lumoti qaytdi", data.get("user", {}).get("user_id") == "im_coord")
check("Kim nomidan kirgani belgilangan", data.get("user", {}).get("impersonated_by") == "im_super")

payload = decode_token(data.get("access_token", "")) or {}
check("Tokenda «imp» bor", payload.get("imp") == "im_super" and payload.get("sub") == "im_coord")
check("Sessiya qisqa (≤ 2 soat)", payload.get("exp", 0) - payload.get("iat", 0) <= 2 * 3600)

as_coord = bearer(data.get("access_token", ""))
me = client.get("/api/v1/auth/me", headers=as_coord).json()
check("/auth/me — koordinator sifatida", me.get("user_id") == "im_coord" and me.get("impersonated_by") == "im_super")
check("Kabinet ochiladi", client.get("/api/v1/tasks", headers=as_coord).status_code == 200)

db = SessionLocal()
check("Parol o'zgarmadi", db.query(User.password).filter(User.user_id == "im_coord").scalar() == password_before)
logged = db.query(SystemLog).filter(SystemLog.user_id == "im_super", SystemLog.action == "impersonate").count()
db.close()
check("Jurnalga yozildi", logged == 1)
check("Foydalanuvchi o'z paroli bilan kiraveradi", login("im_coord").status_code == 200)

normal = client.get("/api/v1/auth/me", headers=bearer(login("im_coord").json()["access_token"])).json()
check("Oddiy kirishda belgi yo'q", normal.get("impersonated_by") is None)

# Refresh — «imp» saqlanadi, refresh token uzaytirilmaydi
refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": data.get("refresh_token")}).json()
check("Refreshdan keyin ham belgi bor", refreshed.get("user", {}).get("impersonated_by") == "im_super")
check("Refresh token o'zgarmaydi (uzaytirilmaydi)", refreshed.get("refresh_token") == data.get("refresh_token"))
check("Yangi access tokenda ham «imp»", (decode_token(refreshed.get("access_token", "")) or {}).get("imp") == "im_super")

check(
    "Kuzatuvchi parolni almashtira olmaydi (joriy parolni bilmaydi)",
    client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "noto'g'ri", "new_password": "Yangi!12345"},
        headers=as_coord,
    ).status_code == 400,
)


# -------------------------------------------------------- 2. cheklovlar
print("\n2. Cheklovlar")

check("Hudud administratori kira olmaydi", client.post("/api/v1/admin/users/im_coord/impersonate", headers=admin).status_code == 403)
check("Koordinator kira olmaydi", client.post("/api/v1/admin/users/im_admin/impersonate", headers=as_coord).status_code == 403)
check("O'z nomidan — rad", client.post("/api/v1/admin/users/im_super/impersonate", headers=boss).status_code == 400)
check("Boshqa bosh administrator — rad", client.post("/api/v1/admin/users/im_super2/impersonate", headers=boss).status_code == 403)
check("Bloklangan hisob — rad", client.post("/api/v1/admin/users/im_blocked/impersonate", headers=boss).status_code == 400)
check("Mavjud emas — 404", client.post("/api/v1/admin/users/yoq_odam/impersonate", headers=boss).status_code == 404)


# ----------------------------------------------- 3. parolni qo'lda belgilash
print("\n3. Parolni qo'lda belgilash")

response = client.post(
    "/api/v1/admin/users/im_coord/set-password", json={"password": "Oson2026", "must_change": False}, headers=boss
)
check("Parol saqlandi", response.status_code == 200, response.text[:120])
check("Yangi parol bilan kiriladi", login("im_coord", "Oson2026").status_code == 200)
check("Eski parol endi ishlamaydi", login("im_coord", PASSWORD).status_code == 401)
db = SessionLocal()
check("Almashtirish talab qilinmaydi", db.query(User.must_change_password).filter(User.user_id == "im_coord").scalar() is False)
db.close()

client.post("/api/v1/admin/users/im_coord/set-password", json={"password": "Vaqtincha1", "must_change": True}, headers=admin)
db = SessionLocal()
check("Hudud administratori ham belgilay oladi (o'z hududida)", db.query(User.must_change_password).filter(User.user_id == "im_coord").scalar() is True)
db.close()
check(
    "Qisqa parol rad etiladi",
    client.post("/api/v1/admin/users/im_coord/set-password", json={"password": "123"}, headers=boss).status_code == 422,
)
check(
    "Boshqa bosh administrator parolini o'zgartirib bo'lmaydi",
    client.post("/api/v1/admin/users/im_super2/set-password", json={"password": "Buzish123"}, headers=boss).status_code == 403,
)
check(
    "Koordinator boshqalarga parol qo'ya olmaydi",
    client.post("/api/v1/admin/users/im_admin/set-password", json={"password": "Buzish123"}, headers=as_coord).status_code == 403,
)


print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  - {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
