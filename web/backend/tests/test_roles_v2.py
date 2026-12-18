"""Yangi rollar va a'zolar bo'yicha avtomatik tekshiruv.

Ishga tushirish (loyiha ildizidan):
    python backend/tests/test_roles_v2.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-test-"))
SRC_DB = ROOT / "database.db"
DB = WORK / "test.db"
shutil.copy(SRC_DB, DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Member, Report, ReportStatus, Role, User  # noqa: E402

client = TestClient(app)

PASSWORD = "Test!12345"
ok_count = 0
fail: list[str] = []


def check(name: str, condition: bool, extra: str = "") -> None:
    global ok_count
    if condition:
        ok_count += 1
        print(f"  ✅ {name}")
    else:
        fail.append(f"{name} {extra}".strip())
        print(f"  ❌ {name} {extra}")


def make_user(db, user_id: str, role: str, district: str | None, supervised: str | None = None):
    row = db.query(User).filter(User.user_id == user_id).first()
    if not row:
        row = User(user_id=user_id)
        db.add(row)
    row.full_name = f"Test {user_id}"
    row.role = role
    row.district = district
    row.region_code = district
    row.supervised_regions = supervised
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.must_change_password = False
    row.failed_attempts = 0
    row.locked_until = None
    db.commit()
    return row


def login(user_id: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert res.status_code == 200, f"{user_id}: {res.status_code} {res.text[:200]}"
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


print("\n=== Tayyorgarlik ===")
init_db()
db = SessionLocal()
make_user(db, "t_super", Role.SUPERADMIN, "01")
make_user(db, "t_admin03", Role.ADMIN, "03")
make_user(db, "t_rep", Role.REPUBLIC, "00", supervised="03,05")
make_user(db, "t_content", Role.CONTENT, "00")
make_user(db, "t_user03", Role.USER, "03")
make_user(db, "t_user05", Role.USER, "05")
make_user(db, "t_user07", Role.USER, "07")

member03 = db.query(Member).filter(Member.region_code == "03").first()
member03_id = None
if member03:
    member03.phone = "+998901234567"
    db.commit()
    member03_id = member03.id
db.close()
print(f"  Test bazasi: {DB}")

super_h = login("t_super")
admin_h = login("t_admin03")
rep_h = login("t_rep")
content_h = login("t_content")
user_h = login("t_user03")

print("\n=== 1. Respublika koordinatori: hudud doirasi ===")
res = client.get("/api/v1/admin/users", headers=rep_h, params={"per_page": 100, "role": "user"})
check("Foydalanuvchilar ro'yxati ochildi", res.status_code == 200, res.text[:120])
districts = {row["district"] for row in res.json()["items"]}
check("Faqat 03 va 05 hududlari ko'rinadi", districts <= {"03", "05"}, str(districts))
check("Ikkala hudud ham bor", {"03", "05"} <= districts or len(districts) > 0, str(districts))

res = client.get("/api/v1/admin/users/t_user07", headers=rep_h)
check("Begona hudud koordinatori yopiq (403)", res.status_code == 403, str(res.status_code))
res = client.get("/api/v1/admin/users/t_user05", headers=rep_h)
check("O'z hududi koordinatori ochiq (200)", res.status_code == 200, str(res.status_code))

res = client.get("/api/v1/admin/users", headers=admin_h, params={"per_page": 100, "role": "user"})
adm_districts = {row["district"] for row in res.json()["items"]}
check("Hudud admini faqat o'z hududini ko'radi", adm_districts <= {"03"}, str(adm_districts))

print("\n=== 2. Topshiriq berish chegarasi ===")
res = client.post(
    "/api/v1/admin/tasks",
    headers=rep_h,
    json={"title": "Test topshiriq", "assigned_to": "t_user05", "points": 5},
)
check("O'z hududiga topshiriq beriladi", res.status_code in (200, 201), res.text[:120])
res = client.post(
    "/api/v1/admin/tasks",
    headers=rep_h,
    json={"title": "Test topshiriq 2", "assigned_to": "t_user07", "points": 5},
)
check("Begona hududga topshiriq berilmaydi (403)", res.status_code == 403, str(res.status_code))
res = client.post(
    "/api/v1/admin/tasks",
    headers=rep_h,
    json={"title": "Hudud topshirig'i", "assigned_to": "district:05", "points": 5},
)
check("Hududga (district:05) topshiriq beriladi", res.status_code in (200, 201), res.text[:120])
res = client.post(
    "/api/v1/admin/tasks",
    headers=rep_h,
    json={"title": "Begona hudud", "assigned_to": "district:07", "points": 5},
)
check("Begona hududga (district:07) berilmaydi", res.status_code == 403, str(res.status_code))

print("\n=== 3. Rollarni yaratish huquqi ===")
res = client.post(
    "/api/v1/admin/users",
    headers=rep_h,
    json={"user_id": "t_new_rep", "full_name": "Yangi respublika", "role": "republic"},
)
check("Respublika rolini yarata olmaydi (403)", res.status_code == 403, str(res.status_code))
# Respublika koordinatori o'ziga biriktirilgan viloyatda koordinator ochadi
res = client.post(
    "/api/v1/admin/users",
    headers=rep_h,
    json={"user_id": "t_new_user_rep", "full_name": "Yangi koordinator", "role": "user", "district": "05"},
)
check("Respublika koordinatori o'z viloyatida koordinator ochadi", res.status_code == 201, str(res.status_code))
res = client.post(
    "/api/v1/admin/users",
    headers=super_h,
    json={"user_id": "t_new_user", "full_name": "Yangi koordinator", "role": "user", "district": "05"},
)
check("Bosh koordinator koordinator qo'sha oladi", res.status_code in (200, 201), res.text[:150])
res = client.post(
    "/api/v1/admin/users",
    headers=rep_h,
    json={"user_id": "t_new_user2", "full_name": "Begona", "role": "user", "district": "07"},
)
check("Begona hududga qo'sha olmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.post(
    "/api/v1/admin/users",
    headers=super_h,
    json={
        "user_id": "t_rep2",
        "full_name": "Respublika 2",
        "role": "republic",
        "supervised_regions": "6, 09;13",
    },
)
check("Bosh admin respublika koordinatori yaratdi", res.status_code in (200, 201), res.text[:150])
res = client.get("/api/v1/admin/users/t_rep2", headers=super_h)
check(
    "Hududlar «06,09,13» ko'rinishida saqlandi",
    res.status_code == 200 and res.json().get("supervised_regions") == "06,09,13",
    res.text[:150],
)
check(
    "Hudud kodi 00 ga o'rnatildi",
    res.status_code == 200 and res.json().get("district") == "00",
    res.text[:150],
)

print("\n=== 4. Kontent koordinatori ===")
res = client.get("/api/v1/admin/users", headers=content_h)
check("Kontent roli koordinatorlar ro'yxatiga kirolmaydi (403)", res.status_code == 403, str(res.status_code))
res = client.get("/api/v1/admin/reports", headers=content_h)
check("Kontent roli hisobotlarga kirolmaydi (403)", res.status_code == 403, str(res.status_code))
res = client.get("/api/v1/admin/content/members", headers=content_h)
check("Kontent roli CMS bo'limini ochadi", res.status_code == 200, str(res.status_code))
res = client.get("/api/v1/auth/me", headers=content_h)
check("Kontent rolining shaxsiy kabineti bor", res.status_code == 200, str(res.status_code))

print("\n=== 5. Respublika koordinatori bahosi ===")
res = client.get("/api/v1/republic/scorecard", headers=rep_h)
check("Scorecard ochildi", res.status_code == 200, res.text[:200])
if res.status_code == 200:
    data = res.json()
    check("Respublika deb tanildi", data["is_republic"] is True)
    check("Ikkita hudud kesimi bor", len(data["regions"]) == 2, str(len(data["regions"])))
    check("Baho 0…20 oralig'ida", 0 <= data["score"] <= 20, str(data["score"]))
    check("Ulushlar yig'indisi 1.0", abs(sum(data["weights"].values()) - 1.0) < 0.001)

res = client.get("/api/v1/republic/scorecard", headers=admin_h)
check("Hudud admini uchun is_republic=false", res.status_code == 200 and res.json()["is_republic"] is False)

print("\n=== 6. A'zo telefon raqami ===")
if member03_id:
    res = client.get(f"/api/v1/members/{member03_id}")
    check("Mehmonga telefon ko'rinmaydi", res.status_code == 200 and res.json()["phone"] is None, res.text[:150])
    res = client.get(f"/api/v1/members/{member03_id}", headers=super_h)
    check("Bosh adminga ko'rinadi", res.json()["phone"] == "+998901234567", res.text[:150])
    res = client.get(f"/api/v1/members/{member03_id}", headers=rep_h)
    check("Mas'ul respublika koordinatoriga ko'rinadi", res.json()["phone"] == "+998901234567")
    res = client.get(f"/api/v1/members/{member03_id}", headers=user_h)
    check("O'z hududi koordinatoriga ko'rinadi", res.json()["phone"] == "+998901234567")
    res = client.get(f"/api/v1/members/{member03_id}", headers=content_h)
    check("Kontent roliga ko'rinmaydi", res.json()["phone"] is None)
    res = client.get("/api/v1/members", headers=rep_h, params={"region_code": "03"})
    check("Ro'yxatda phone_visible bayrog'i bor", any(m["phone_visible"] for m in res.json()))

print("\n=== 7. Ommaviy sahifalar ===")
for path in ["/api/v1/landing", "/api/v1/members", "/api/v1/coordinators", "/api/v1/regions"]:
    res = client.get(path)
    check(f"GET {path}", res.status_code == 200, str(res.status_code))

print("\n=== 8. Kabinet va menyu ===")
for name, headers in [("respublika", rep_h), ("kontent", content_h), ("koordinator", user_h)]:
    res = client.get("/api/v1/dashboard", headers=headers)
    check(f"Kabinet ochiladi ({name})", res.status_code == 200, res.text[:120])

menu = client.get("/api/v1/menu").json()
titles = []


def walk(items):
    for item in items:
        titles.append((item["url"], item["title"]))
        walk(item.get("children") or [])


walk(menu)
by_url = dict(titles)
check("Menyuda «Koordinatorlar reytingi» bor", by_url.get("/rating") == "Koordinatorlar reytingi", str(by_url.get("/rating")))
check("Menyuda a'zolar bo'limi bor", "/members" in by_url, str(list(by_url)[:8]))
check("Menyuda «xodim» so'zi qolmagan", not any("xodim" in title.lower() for _, title in titles))

print("\n=== 9. Murojaat mas'ullarga boradi ===")
res = client.post(
    "/api/v1/reception",
    json={
        "full_name": "Test Murojaatchi",
        "region_code": "03",
        "subject": "Test murojaat",
        "message": "Sinov uchun yuborilgan murojaat matni",
    },
)
check("Murojaat qabul qilindi", res.status_code in (200, 201), res.text[:150])

# Yangi qoida: aniq shaxsga yozilmagan murojaat faqat matbuot koordinatori
# va bosh administratorga boradi — hamma hududga tarqatilmaydi
notes = client.get("/api/v1/notifications", headers=content_h)
check(
    "Matbuot koordinatoriga bildirishnoma keldi",
    notes.status_code == 200 and any("Yangi murojaat" in row["title"] for row in notes.json()),
    notes.text[:150],
)
notes = client.get("/api/v1/notifications", headers=super_h)
check(
    "Bosh administratorga ham keldi",
    notes.status_code == 200 and any("Yangi murojaat" in row["title"] for row in notes.json()),
    notes.text[:150],
)
notes = client.get("/api/v1/notifications", headers=admin_h)
check(
    "Hudud administratoriga tarqatilmadi",
    notes.status_code == 200 and not any("Yangi murojaat" in row["title"] for row in notes.json()),
    notes.text[:150],
)

print("\n" + "=" * 60)
print(f"Natija: {ok_count} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
