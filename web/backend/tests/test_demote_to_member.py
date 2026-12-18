"""Koordinatorni a'zoga tushirish: tahrirlash oynasi va ommaviy amal.

  1. Rolni «member» ga o'zgartirish — hisob muzlatiladi, guvohnoma yopiladi
  2. Foydalanuvchiga «A'zoga tushirildingiz» xabari boradi (sabab bilan)
  3. Ommaviy a'zoga tushirish — bir nechta koordinator birdan
  4. Cheklovlar: o'zini, bosh administratorni, agentlikni tushirib bo'lmaydi;
     hudud administratori bu amalni bajara olmaydi
  5. A'zodan qayta koordinator qilinganda muzlatish olinadi

Ishga tushirish:  python backend/tests/test_demote_to_member.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-demote-"))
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
from app.models import MemberCard, Notification, Role, User  # noqa: E402
from app.services import card_service  # noqa: E402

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
    row.full_name = extra.pop("full_name", f"Sinov Foydalanuvchi {user_id}")
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.is_frozen = False
    row.approval_status = "approved"
    row.joined_date = "2024-01-01"
    for key, value in extra.items():
        setattr(row, key, value)
    db.add(row)
    return row


def user(uid: str) -> User:
    db = SessionLocal()
    row = db.query(User).filter(User.user_id == uid).first()
    db.expunge(row)
    db.close()
    return row


def notes(uid: str, title: str) -> list[Notification]:
    db = SessionLocal()
    rows = db.query(Notification).filter(Notification.user_id == uid, Notification.title == title).all()
    db.close()
    return rows


init_db()
db = SessionLocal()
make_user(db, "dm_super", Role.SUPERADMIN, "00")
make_user(db, "dm_admin", Role.ADMIN, "03")
make_user(db, "dm_agency", Role.AGENCY, "00")
make_user(db, "dm_rep", Role.REPUBLIC, "00", supervised_regions="03,04")
for uid in ("dm_c1", "dm_c2", "dm_c3", "dm_c4"):
    make_user(db, uid, Role.USER, "03")
db.commit()
card_service.ensure_card(db, db.query(User).filter(User.user_id == "dm_c1").first())
db.close()

boss = login("dm_super")
admin = login("dm_admin")


# --------------------------------------------------------- 1. tahrirlash orqali
print("1. Tahrirlash oynasidan a'zoga tushirish")

response = client.put(
    "/api/v1/admin/users/dm_c1",
    json={"full_name": "Sinov Foydalanuvchi dm_c1", "role": "member", "reason": "Hisobotlar topshirilmagan"},
    headers=boss,
)
check("So'rov muvaffaqiyatli", response.status_code == 200, response.text[:150])
row = user("dm_c1")
check("Roli «member»", row.role == Role.MEMBER, row.role)
check("Hisob muzlatildi", row.is_frozen is True)
check("Sabab saqlandi", row.frozen_reason == "Hisobotlar topshirilmagan", str(row.frozen_reason))
check("Hudud saqlanib qoldi", row.district == "03")

db = SessionLocal()
card = db.query(MemberCard).filter(MemberCard.user_id == "dm_c1").first()
db.close()
check("Guvohnoma muzlatildi", card is not None and card.is_active is False)

sent = notes("dm_c1", "A'zoga tushirildingiz")
check("«A'zoga tushirildingiz» xabari bordi", len(sent) == 1, str(len(sent)))
check("Xabarda sabab bor", bool(sent) and "Hisobotlar topshirilmagan" in (sent[0].body or ""))

# Sababsiz — standart matn
client.put("/api/v1/admin/users/dm_rep", json={"role": "member"}, headers=boss)
row = user("dm_rep")
check("Respublika koordinatori ham tushiriladi", row.role == Role.MEMBER)
check("Biriktirilgan hududlar tozalandi", not row.supervised_regions)
check("Sababsiz — standart izoh", bool(row.frozen_reason))
check("Xabar bordi", len(notes("dm_rep", "A'zoga tushirildingiz")) == 1)

# Takroran saqlash ikkinchi xabar yubormaydi
client.put("/api/v1/admin/users/dm_c1", json={"role": "member", "phone": "+998901112233"}, headers=boss)
check("Qayta saqlashda xabar takrorlanmaydi", len(notes("dm_c1", "A'zoga tushirildingiz")) == 1)
check("Boshqa maydonlar saqlanadi", user("dm_c1").phone == "+998901112233")


# ------------------------------------------------------------ 2. cheklovlar
print("\n2. Cheklovlar")

check(
    "O'zini tushira olmaydi",
    client.put("/api/v1/admin/users/dm_super", json={"role": "member"}, headers=boss).status_code == 400,
)
check(
    "Agentlikni a'zoga tushirib bo'lmaydi",
    client.put("/api/v1/admin/users/dm_agency", json={"role": "member"}, headers=boss).status_code == 400,
)
check("Agentlik roli o'zgarmadi", user("dm_agency").role == Role.AGENCY)
check(
    "Hudud administratori rolni o'zgartira olmaydi",
    client.put("/api/v1/admin/users/dm_c2", json={"role": "member"}, headers=admin).status_code == 403,
)
check("Koordinator roli o'zgarmadi", user("dm_c2").role == Role.USER)
check(
    "Noma'lum rol rad etiladi",
    client.put("/api/v1/admin/users/dm_c2", json={"role": "boss"}, headers=boss).status_code == 400,
)


# ------------------------------------------------------------- 3. ommaviy amal
print("\n3. Ommaviy a'zoga tushirish")

response = client.post(
    "/api/v1/admin/bulk/users",
    json={"ids": ["dm_c2", "dm_c3", "dm_super", "dm_agency", "yoq_odam"], "action": "demote", "reason": "Rotatsiya"},
    headers=boss,
)
check("Ommaviy so'rov bajarildi", response.status_code == 200, response.text[:150])
body = response.json() if response.status_code == 200 else {}
check("2 nafari tushirildi", body.get("affected") == 2, str(body))
check("3 tasi o'tkazib yuborildi", body.get("skipped") == 3, str(body))
check("dm_c2 — a'zo", user("dm_c2").role == Role.MEMBER)
check("dm_c3 — a'zo", user("dm_c3").role == Role.MEMBER)
check("Bosh administrator tegilmadi", user("dm_super").role == Role.SUPERADMIN)
check("Har biriga xabar bordi", all(len(notes(uid, "A'zoga tushirildingiz")) == 1 for uid in ("dm_c2", "dm_c3")))
check("Sabab yozildi", user("dm_c3").frozen_reason == "Rotatsiya")

check(
    "Hudud administratori ommaviy tushira olmaydi",
    client.post("/api/v1/admin/bulk/users", json={"ids": ["dm_c4"], "action": "demote"}, headers=admin).status_code == 403,
)
check("dm_c4 koordinatorligicha qoldi", user("dm_c4").role == Role.USER)
check(
    "Eski ommaviy amallar ishlayveradi",
    client.post("/api/v1/admin/bulk/users", json={"ids": ["dm_c4"], "action": "block"}, headers=admin).status_code == 200,
)
check("Bloklandi", user("dm_c4").is_active is False)


# --------------------------------------------------- 4. qayta koordinator qilish
print("\n4. Qayta tiklash")

response = client.put("/api/v1/admin/users/dm_c1", json={"role": "user"}, headers=boss)
check("A'zodan koordinatorga qaytarildi", response.status_code == 200 and user("dm_c1").role == Role.USER)
check("Muzlatish olindi", user("dm_c1").is_frozen is False and user("dm_c1").frozen_reason is None)
db = SessionLocal()
card = db.query(MemberCard).filter(MemberCard.user_id == "dm_c1").first()
db.close()
check("Guvohnoma qayta ochildi", card is not None and card.is_active is True)

response = client.get("/api/v1/admin/rotation/frozen", headers=boss)
frozen_ids = [item["user_id"] for item in response.json()] if response.status_code == 200 else []
check("Muzlatilganlar ro'yxatida tushirilganlar bor", {"dm_c2", "dm_c3"} <= set(frozen_ids), str(frozen_ids[:5]))
check("Tiklangan ro'yxatda yo'q", "dm_c1" not in frozen_ids)


print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  - {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
