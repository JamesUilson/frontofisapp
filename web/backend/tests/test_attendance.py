"""QR davomat, a'zo roli va hisobot oqimi bo'yicha tekshiruv.

Ishga tushirish:  python backend/tests/test_attendance.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-att-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AttendanceEvent, Member, Role, User  # noqa: E402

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
        fail.append(name)
        print(f"  ❌ {name} {extra}")


def make_user(db, user_id, role, district, **kwargs):
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = f"Test {user_id}"
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.must_change_password = False
    row.failed_attempts = 0
    row.locked_until = None
    row.rating = kwargs.pop("rating", 0)
    for key, value in kwargs.items():
        setattr(row, key, value)
    db.add(row)
    db.commit()
    return row


def login(user_id: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert res.status_code == 200, f"{user_id}: {res.text[:200]}"
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


print("\n=== Tayyorgarlik ===")
init_db()
db = SessionLocal()
make_user(db, "at_super", Role.SUPERADMIN, "01")
make_user(db, "at_rep", Role.REPUBLIC, "00", supervised_regions="03,05")
# Hududiy koordinator = hudud administratori (tadbirni u tashkil qiladi)
make_user(db, "at_coord", Role.ADMIN, "03")
make_user(db, "at_coord2", Role.ADMIN, "05")
# Tumanga mas'ul koordinator — tadbirda qatnashadi, yarata olmaydi
make_user(db, "at_user", Role.USER, "03")
make_user(db, "at_member_other", Role.MEMBER, "07", mentor_id="someone")
db.close()

super_h = login("at_super")
rep_h = login("at_rep")
coord_h = login("at_coord")
coord2_h = login("at_coord2")
other_member_h = login("at_member_other")
district_user_h = login("at_user")

print("\n=== 1. Koordinator a'zoga hisob ochadi ===")
res = client.post(
    "/api/v1/my/members",
    headers=coord_h,
    json={"full_name": "Sinov A'zosi", "phone": "+998901112233", "age": 19},
)
check("A'zo yaratildi", res.status_code in (200, 201), res.text[:200])
member_id = res.json().get("user_id") if res.status_code < 300 else None
member_password = res.json().get("password") if res.status_code < 300 else None
check("Login avtomatik berildi (a03-…)", bool(member_id) and member_id.startswith("a03-"), str(member_id))

res = client.get("/api/v1/my/members", headers=coord_h)
check("Koordinator o'z a'zolarini ko'radi", res.status_code == 200 and any(m["user_id"] == member_id for m in res.json()), res.text[:150])
res = client.get("/api/v1/my/members", headers=coord2_h)
check("Boshqa hudud koordinatoriga ko'rinmaydi", all(m["user_id"] != member_id for m in res.json()), res.text[:150])
res = client.get("/api/v1/my/members", headers=rep_h)
check("Mas'ul respublika koordinatori ko'radi", any(m["user_id"] == member_id for m in res.json()), res.text[:150])

res = client.post("/api/v1/auth/login", json={"user_id": member_id, "password": member_password})
check("A'zo tizimga kirdi", res.status_code == 200, res.text[:150])
member_h = {"Authorization": f"Bearer {res.json()['access_token']}"} if res.status_code == 200 else {}
check("Birinchi kirishda parol almashtirish so'raladi", res.json().get("user", {}).get("must_change_password") is True)

print("\n=== 2. Tadbir va QR kod ===")
res = client.post(
    "/api/v1/attendance/events",
    headers=coord_h,
    json={"title": "Sinov tadbiri", "location": "Andijon", "points": 4},
)
check("Tadbir yaratildi", res.status_code in (200, 201), res.text[:200])
code = res.json().get("code") if res.status_code < 300 else None

res = client.post("/api/v1/attendance/events", headers=member_h, json={"title": "A'zo tadbiri"})
check("A'zo tadbir yarata olmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.post("/api/v1/attendance/events", headers=district_user_h, json={"title": "Koordinator tadbiri"})
check("Tumanga mas'ul koordinator ham yarata olmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.get(f"/api/v1/attendance/events/{code}/qr", headers=coord_h)
check("QR token olindi", res.status_code == 200, res.text[:150])
qr = res.json() if res.status_code == 200 else {}
check("QR havolasi to'g'ri", "/cabinet/scan?e=" in qr.get("payload", ""), qr.get("payload", ""))
check("Token muddati 30 soniyagacha", 0 < qr.get("expires_in", 0) <= 30, str(qr.get("expires_in")))

res = client.get(f"/api/v1/attendance/events/{code}/qr", headers=member_h)
check("A'zo QR kodni ko'ra olmaydi (403)", res.status_code == 403, str(res.status_code))

print("\n=== 3. Skaner va ball ===")
res = client.post("/api/v1/attendance/scan", headers=member_h, json={"code": code, "token": "yaroqsiz1234"})
check("Yaroqsiz token rad etildi", res.status_code == 400, str(res.status_code))

res = client.post("/api/v1/attendance/scan", headers=member_h, json={"code": code, "token": qr["token"]})
check("Davomat qabul qilindi", res.status_code == 200, res.text[:200])

db = SessionLocal()
member_row = db.query(User).filter(User.user_id == member_id).first()
check("Ball qo'shildi", (member_row.rating or 0) > 0, str(member_row.rating))
db.close()

res = client.post("/api/v1/attendance/scan", headers=member_h, json={"code": code, "token": qr["token"]})
check("Ikkinchi skaner — ketish sifatida qayd etildi", res.status_code == 200 and "ket" in res.json()["detail"].lower(), res.text[:150])

res = client.post("/api/v1/attendance/scan", headers=member_h, json={"code": code, "token": qr["token"]})
check("Uchinchi skaner ball qo'shmaydi", res.status_code == 200 and "allaqachon" in res.json()["detail"].lower(), res.text[:150])

db = SessionLocal()
rating_after = db.query(User).filter(User.user_id == member_id).first().rating
db.close()

res = client.post("/api/v1/attendance/scan", headers=other_member_h, json={"code": code, "token": qr["token"]})
check("Boshqa hudud a'zosi qo'shila olmaydi (403)", res.status_code == 403, str(res.status_code))

print("\n=== 4. Eskirgan token ===")
db = SessionLocal()
event = db.query(AttendanceEvent).filter(AttendanceEvent.code == code).first()
secret = event.secret
db.close()

from app.api.v1.attendance import TOKEN_WINDOW, _token_for  # noqa: E402

old_window = int(time.time()) // TOKEN_WINDOW - 10
old_token = _token_for(secret, old_window)
res = client.post("/api/v1/attendance/scan", headers=other_member_h, json={"code": code, "token": old_token})
check("Eski (5 daqiqalik) token ishlamaydi", res.status_code in (400, 403), str(res.status_code))

print("\n=== 5. Qo'lda davomat ===")
res = client.post(
    "/api/v1/my/members", headers=coord_h, json={"full_name": "Ikkinchi A'zo"}
)
member2 = res.json()["user_id"]

res = client.post(
    f"/api/v1/attendance/events/{code}/mark",
    headers=coord_h,
    json={"user_id": member2, "status": "present", "note": "Kechikmasdan keldi"},
)
check("Koordinator qo'lda belgiladi", res.status_code == 200, res.text[:150])

db = SessionLocal()
check("Qo'lda belgilanganda ham ball berildi", (db.query(User).filter(User.user_id == member2).first().rating or 0) > 0)
db.close()

res = client.post(
    f"/api/v1/attendance/events/{code}/mark",
    headers=coord2_h,
    json={"user_id": member2, "status": "absent"},
)
check("Begona koordinator belgilay olmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.get(f"/api/v1/attendance/events/{code}/records", headers=coord_h)
check("Davomat jurnali ochildi", res.status_code == 200 and len(res.json()) >= 2, res.text[:150])

res = client.get("/api/v1/attendance/my", headers=member_h)
check("A'zo o'z davomatini ko'radi", res.status_code == 200 and len(res.json()) >= 1, res.text[:150])

print("\n=== 6. Tadbirni yopish ===")
res = client.post(f"/api/v1/attendance/events/{code}/close", headers=coord_h)
check("Tadbir yopildi", res.status_code == 200, res.text[:150])
res = client.post("/api/v1/attendance/scan", headers=member_h, json={"code": code, "token": qr["token"]})
check("Yopilgan tadbirga skaner ishlamaydi", res.status_code == 409, str(res.status_code))

print("\n=== 7. Hisobot respublikaga boradi ===")
month = datetime.utcnow().strftime("%Y-%m")
res = client.post(
    "/api/v1/reports",
    headers=coord_h,
    json={
        "month_year": month,
        "event_count": 5,
        "material_count": 3,
        "message_count": 10,
        "safety_score": 8,
        "description": "Sinov hisoboti",
    },
)
check("Koordinator hisobot topshirdi", res.status_code in (200, 201), res.text[:200])
notes = client.get("/api/v1/notifications", headers=rep_h)
check(
    "Respublika koordinatoriga xabar keldi",
    any("hisobot" in row["title"].lower() for row in notes.json()),
    notes.text[:200],
)
res = client.get("/api/v1/admin/reports", headers=rep_h)
check("Respublika koordinatori hisobotni ko'radi", res.status_code == 200, res.text[:150])

print("\n=== 8. Rahbariyat telefoni ===")
db = SessionLocal()
leader = db.query(Member).filter(Member.group_type == "leadership").first()
leader_id = None
if leader:
    leader.phone = "+998711234567"
    leader.phone_public = True
    db.commit()
    leader_id = leader.id
db.close()

if leader_id:
    res = client.get(f"/api/v1/members/{leader_id}")
    check("Rahbariyat raqami mehmonga ko'rinadi", res.json().get("phone") == "+998711234567", res.text[:150])
    check("phone_public bayrog'i qaytdi", res.json().get("phone_public") is True)

print("\n=== 9. A'zo huquqlari cheklangan ===")
for path in ["/api/v1/admin/users", "/api/v1/admin/reports", "/api/v1/my/members"]:
    res = client.get(path, headers=member_h)
    check(f"A'zoga yopiq: {path}", res.status_code == 403, str(res.status_code))
res = client.get("/api/v1/dashboard", headers=member_h)
check("A'zoning shaxsiy kabineti ochiladi", res.status_code == 200, str(res.status_code))

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
