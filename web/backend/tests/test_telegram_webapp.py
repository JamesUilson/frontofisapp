"""Telegram WebApp orqali kirish: imzo tekshiruvi va hisob ochilishi.

Ishga tushirish:  python backend/tests/test_telegram_webapp.py
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-tg-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

BOT_TOKEN = "123456789:TEST-TOKEN-FOR-CHECKS-ONLY"
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["TELEGRAM_BOT_TOKEN"] = BOT_TOKEN

from fastapi.testclient import TestClient  # noqa: E402

from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, User  # noqa: E402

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


def make_init_data(user: dict, token: str = BOT_TOKEN, auth_date: int | None = None) -> str:
    """Telegram yuboradigan initData satrini yasaydi (imzo bilan)."""
    pairs = {
        "auth_date": str(auth_date or int(time.time())),
        "query_id": "AAF_test",
        "user": json.dumps(user, separators=(",", ":"), ensure_ascii=False),
    }
    check_string = "\n".join(f"{key}={pairs[key]}" for key in sorted(pairs))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)


init_db()
client = TestClient(app)

TG_USER = {"id": 555000111, "first_name": "Sinov", "last_name": "Foydalanuvchi", "username": "sinov"}

print("\n=== 1. Imzo tekshiruvi va tasdiqlash ===")
res = client.post("/api/v1/auth/telegram", json={"init_data": make_init_data(TG_USER)})
check("To'g'ri imzo qabul qilindi, ariza tushdi (403)", res.status_code == 403, res.text[:200])

db = SessionLocal()
row = db.query(User).filter(User.telegram_id == TG_USER["id"]).first()
check("Ariza «pending» holatda", row is not None and row.approval_status == "pending")
check("Foydalanuvchi a'zo roli bilan yaratildi", row is not None and row.role == Role.MEMBER)
# Bosh koordinator tasdiqlaydi
row.approval_status = "approved"
db.commit()
db.close()

res = client.post("/api/v1/auth/telegram", json={"init_data": make_init_data(TG_USER)})
check("Tasdiqdan keyin kirdi", res.status_code == 200, res.text[:200])
token = res.json().get("access_token") if res.status_code == 200 else None
check("Token berildi", bool(token))

bad = make_init_data(TG_USER, token="000000:BOSHQA-TOKEN")
res = client.post("/api/v1/auth/telegram", json={"init_data": bad})
check("Boshqa token bilan imzolangan ma'lumot rad etildi", res.status_code == 401, str(res.status_code))

tampered = make_init_data(TG_USER).replace("Sinov", "Buzilgan")
res = client.post("/api/v1/auth/telegram", json={"init_data": tampered})
check("O'zgartirilgan ma'lumot rad etildi", res.status_code == 401, str(res.status_code))

res = client.post("/api/v1/auth/telegram", json={"init_data": "user=%7B%22id%22%3A1%7D&hash=deadbeef"})
check("Imzosiz ma'lumot rad etildi", res.status_code == 401, str(res.status_code))

old = make_init_data(TG_USER, auth_date=int(time.time()) - 3 * 24 * 3600)
res = client.post("/api/v1/auth/telegram", json={"init_data": old})
check("Eskirgan ma'lumot rad etildi (3 kunlik)", res.status_code == 401, str(res.status_code))

print("\n=== 2. Takroriy kirish — yangi hisob ochilmaydi ===")
db = SessionLocal()
before = db.query(User).filter(User.telegram_id == TG_USER["id"]).count()
db.close()

res = client.post("/api/v1/auth/telegram", json={"init_data": make_init_data(TG_USER)})
check("Ikkinchi marta ham kirdi", res.status_code == 200, res.text[:150])

db = SessionLocal()
after = db.query(User).filter(User.telegram_id == TG_USER["id"]).count()
db.close()
check("Hisob dublikat bo'lmadi", before == after == 1, f"{before} → {after}")

print("\n=== 3. Kirgan foydalanuvchi kabinetni ochadi ===")
headers = {"Authorization": f"Bearer {token}"}
res = client.get("/api/v1/auth/me", headers=headers)
check("/auth/me ishladi", res.status_code == 200, res.text[:150])
check("telegram_id qaytdi", res.json().get("telegram_id") == TG_USER["id"], res.text[:150])
res = client.get("/api/v1/dashboard", headers=headers)
check("Kabinet ochildi", res.status_code == 200, str(res.status_code))
res = client.get("/api/v1/me/bot-profile", headers=headers)
check("Guvohnoma bo'limi ochildi", res.status_code == 200, str(res.status_code))

print("\n=== 4. Mavjud hisobga bog'lash ===")
from app.core.security import hash_password  # noqa: E402

db = SessionLocal()
db.add(
    User(
        user_id="tg_link_test", full_name="Koordinator", role=Role.USER, district="03",
        password=hash_password("Test!12345"), is_active=True, must_change_password=False,
    )
)
db.commit()
db.close()

res = client.post("/api/v1/auth/login", json={"user_id": "tg_link_test", "password": "Test!12345"})
staff_headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

OTHER = {"id": 555000222, "first_name": "Koordinator"}
res = client.post("/api/v1/auth/telegram/link", json={"init_data": make_init_data(OTHER)}, headers=staff_headers)
check("Telegram hisobi bog'landi", res.status_code == 200, res.text[:150])

res = client.get("/api/v1/auth/me", headers=staff_headers)
check("Bog'langani saqlandi", res.json().get("telegram_id") == OTHER["id"], res.text[:150])

res = client.post("/api/v1/auth/telegram/link", json={"init_data": make_init_data(TG_USER)}, headers=staff_headers)
check("Band hisobni bog'lab bo'lmaydi (409)", res.status_code == 409, str(res.status_code))

print("\n=== 5. Token sozlanmagan holat ===")
from app.core.config import settings  # noqa: E402

saved = settings.TELEGRAM_BOT_TOKEN
settings.TELEGRAM_BOT_TOKEN = ""
res = client.post("/api/v1/auth/telegram", json={"init_data": make_init_data(TG_USER)})
check("Token yo'q bo'lsa 503 qaytadi", res.status_code == 503, str(res.status_code))
settings.TELEGRAM_BOT_TOKEN = saved

print("\n=== 6. Oddiy kirish buzilmadi ===")
res = client.post("/api/v1/auth/login", json={"user_id": "tg_link_test", "password": "Test!12345"})
check("Login va parol bilan kirish ishlayapti", res.status_code == 200, str(res.status_code))
res = client.post("/api/v1/auth/login", json={"user_id": "tg_link_test", "password": "notogri"})
check("Noto'g'ri parol rad etildi", res.status_code == 401, str(res.status_code))

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
