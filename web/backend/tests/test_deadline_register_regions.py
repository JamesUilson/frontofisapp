"""Topshiriq muddati, mavzu toifalari, ro'yxatdan o'tishda sektor va hududlar tartibi.

  1. Muddati tugagan topshiriq yopiladi — javob qabul qilinmaydi
  2. Topshiriqlar mavzu bo'yicha toifalanadi va filtrlanadi
  3. Ro'yxatdan o'tishda Sektor A/B (va ixtiyoriy OTM/tuman) tanlanadi
  4. Hududlar tartibi: Toshkent, vodiy, ..., oxirida Xorazm va Qoraqalpog'iston
  5. Xaritadagi a'zolar soni ro'yxatdan o'tgan barcha a'zolarni hisoblaydi

Ishga tushirish:  python backend/tests/test_deadline_register_regions.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-deadline-"))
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
from app.models import Role, SectorKind, SectorUnit, User, UserTask  # noqa: E402
from app.utils.regions import code_by_name  # noqa: E402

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


def login(user_id: str, password: str = PASSWORD) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_user(db, user_id: str, role: str, district: str | None, **extra) -> User:
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = extra.pop("full_name", f"Sinov Xodim {user_id}")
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


init_db()
db = SessionLocal()
make_user(db, "dl_super", Role.SUPERADMIN, "00")
make_user(db, "dl_coord", Role.USER, "03")
db.commit()
db.close()
boss = login("dl_super")
coord = login("dl_coord")

yesterday = (date.today() - timedelta(days=1)).isoformat()
today = date.today().isoformat()
later = (date.today() + timedelta(days=5)).isoformat()


def task(title: str, deadline: str | None, **extra) -> dict:
    body = {"title": title, "assigned_to": "dl_coord", "points": 5, "priority": "medium", "deadline": deadline}
    body.update(extra)
    response = client.post("/api/v1/admin/tasks", json=body, headers=boss)
    assert response.status_code == 201, response.text
    return response.json()


# -------------------------------------------------- 1. muddati tugagan
print("1. Muddati tugagan topshiriq")

old = task("Muddati o'tgan topshiriq", yesterday)
fresh = task("Bugungi topshiriq", today)

mine = {row["task_id"]: row for row in client.get("/api/v1/tasks", headers=coord).json()}
check("Muddati o'tgani «yopilgan» belgisi bilan", mine.get(old["task_id"], {}).get("is_closed") is True)
check("Bugungi topshiriq ochiq", mine.get(fresh["task_id"], {}).get("is_closed") is False)

response = client.post(f"/api/v1/tasks/{old['task_id']}/submit", json={"comment": "Kech qoldim"}, headers=coord)
check("Muddat o'tgach topshirib bo'lmaydi", response.status_code == 409, response.text[:120])
check("Sabab tushunarli", "muddati tugagan" in response.text)
check(
    "Boshlab ham bo'lmaydi",
    client.post(f"/api/v1/tasks/{old['task_id']}/start", headers=coord).status_code == 409,
)
check(
    "Bugun oxirigacha topshiriladi",
    client.post(f"/api/v1/tasks/{fresh['task_id']}/submit", json={"comment": "Bajarildi"}, headers=coord).status_code == 200,
)

closed = client.get("/api/v1/tasks", params={"status": "closed"}, headers=coord).json()
closed_ids = [row["task_id"] for row in closed]
check(
    "«Yopilgan» filtri",
    old["task_id"] in closed_ids and fresh["task_id"] not in closed_ids and all(row["is_closed"] for row in closed),
    str(closed_ids),
)

admin_rows = {row["task_id"]: row for row in client.get("/api/v1/admin/tasks", headers=boss).json()["items"]}
check("Panelda ham yopilgani ko'rinadi", admin_rows.get(old["task_id"], {}).get("is_closed") is True)

# Administrator muddatni uzaytirsa — qayta ochiladi
client.put(f"/api/v1/admin/tasks/{old['task_id']}", json={"deadline": later}, headers=boss)
check(
    "Muddat uzaytirilgach topshirish mumkin",
    client.post(f"/api/v1/tasks/{old['task_id']}/submit", json={"comment": "Endi topshirdim"}, headers=coord).status_code == 200,
)

# Muddat tugagach topshirilgan javobni qaytarib olib bo'lmaydi
late = task("Javobni qaytarish sinovi", later)
client.post(f"/api/v1/tasks/{late['task_id']}/submit", json={"comment": "Javob"}, headers=coord)
db = SessionLocal()
row = db.query(UserTask).filter(UserTask.task_id == late["task_id"]).first()
row.deadline = date.today() - timedelta(days=2)
db.commit()
db.close()
check(
    "Muddat tugagach javobni qaytarib olib bo'lmaydi",
    client.post(f"/api/v1/tasks/{late['task_id']}/cancel", headers=coord).status_code == 409,
)
check("Muddatsiz topshiriq yopilmaydi", task("Muddatsiz", None).get("is_closed") is False)


# --------------------------------------------------- 2. mavzu toifalari
print("\n2. Mavzu bo'yicha toifalar")

narko = task("Narkotikaga qarshi uchrashuv", later, category="narkotika")
check("Toifa saqlandi", narko.get("category") == "narkotika")
check("Toifasiz — «boshqa»", fresh.get("category") == "other")
check(
    "Noto'g'ri toifa rad etiladi",
    client.post(
        "/api/v1/admin/tasks",
        json={"title": "Xato toifa", "assigned_to": "dl_coord", "points": 5, "priority": "low", "category": "sport"},
        headers=boss,
    ).status_code == 422,
)
filtered = client.get("/api/v1/admin/tasks", params={"category": "narkotika"}, headers=boss).json()["items"]
check("Panelda toifa bo'yicha filtr", [row["task_id"] for row in filtered] == [narko["task_id"]])
others = client.get("/api/v1/admin/tasks", params={"category": "other"}, headers=boss).json()["items"]
check("«Boshqa» filtri eski (toifasiz) topshiriqlarni ham oladi", any(row["task_id"] == fresh["task_id"] for row in others))
mine = client.get("/api/v1/tasks", params={"category": "narkotika"}, headers=coord).json()
check("Kabinetda toifa filtri", [row["task_id"] for row in mine] == [narko["task_id"]])
client.put(f"/api/v1/admin/tasks/{narko['task_id']}", json={"category": "tadbir"}, headers=boss)
check(
    "Toifa tahrirlanadi",
    client.get(f"/api/v1/admin/tasks/{narko['task_id']}", headers=boss).json().get("category") == "tadbir",
)


# ------------------------------------------------ 3. ro'yxatdan o'tish
print("\n3. Ro'yxatdan o'tishda yo'nalish")

db = SessionLocal()
otm = SectorUnit(kind=SectorKind.OTM, region_code="05", name_uz="Namangan davlat universiteti", is_active=True)
db.add(otm)
db.commit()
otm_id = otm.id
district_unit = (
    db.query(SectorUnit).filter(SectorUnit.kind == SectorKind.DISTRICT, SectorUnit.region_code == "05").first()
)
district_id = district_unit.id
db.close()

units = client.get("/api/v1/sectors/units", params={"region": "05", "kind": "otm"}).json()
check("Ro'yxatdan o'tish uchun OTMlar ochiq", any(item["id"] == otm_id for item in units))
check("Faqat nomlar (koordinator ma'lumotisiz)", all(set(item) == {"id", "name", "short_name"} for item in units))
check(
    "Tumanlar ham",
    len(client.get("/api/v1/sectors/units", params={"region": "05", "kind": "district"}).json()) >= 10,
)

base = {"full_name": "Sinov Talaba Aliyev", "district": "05", "password": PASSWORD}
check(
    "Yo'nalishsiz ro'yxatdan o'tib bo'lmaydi",
    client.post("/api/v1/auth/register", json={**base, "phone": "+998907770001"}).status_code == 422,
)
check(
    "Noto'g'ri yo'nalish rad etiladi",
    client.post("/api/v1/auth/register", json={**base, "phone": "+998907770002", "sector": "C"}).status_code == 422,
)
check(
    "Sektor A ga tuman tanlansa rad etiladi",
    client.post(
        "/api/v1/auth/register", json={**base, "phone": "+998907770003", "sector": "A", "unit_id": district_id}
    ).status_code == 400,
)
response = client.post(
    "/api/v1/auth/register", json={**base, "phone": "+998907770004", "sector": "A", "unit_id": otm_id}
)
check("Sektor A + OTM bilan ro'yxatdan o'tdi", response.status_code == 201, response.text[:150])
student_id = response.json().get("user_id")
response = client.post(
    "/api/v1/auth/register",
    json={**base, "full_name": "Sinov Yigit Valiyev", "phone": "+998907770005", "sector": "b"},
)
check("Sektor B (OTM/tumansiz) ham bo'ladi", response.status_code == 201, response.text[:150])
youth_id = response.json().get("user_id")

db = SessionLocal()
student = db.query(User).filter(User.user_id == student_id).first()
youth = db.query(User).filter(User.user_id == youth_id).first()
check("Talabaning yo'nalishi saqlandi", student.sector == "A" and student.unit_id == otm_id and student.role == Role.MEMBER)
check("Yo'nalish katta harfda", youth.sector == "B" and youth.unit_id is None)
db.close()

pending = client.get("/api/v1/admin/membership/pending", headers=boss).json()
row = next((item for item in pending if item["user_id"] == student_id), {})
check("Tasdiqlash ro'yxatida yo'nalish va OTM", row.get("sector") == "A" and row.get("unit_name") == "Namangan davlat universiteti")

client.put(f"/api/v1/admin/users/{student_id}", json={"phone": "+998907770099"}, headers=boss)
db = SessionLocal()
student = db.query(User).filter(User.user_id == student_id).first()
check("A'zoni tahrirlaganda yo'nalish saqlanib qoladi", student.sector == "A" and student.unit_id == otm_id)
db.close()


# --------------------------------------------------- 4. hududlar tartibi
print("\n4. Hududlar tartibi")

codes = [item["code"] for item in client.get("/api/v1/regions").json()]
check("Toshkent shahri va viloyati boshida", codes[:2] == ["01", "02"], str(codes))
check("Keyin Farg'ona vodiysi", set(codes[2:5]) == {"03", "04", "05"}, str(codes))
check("Oxirida Xorazm va Qoraqalpog'iston", codes[-2:] == ["08", "14"], str(codes))
check("Hammasi 14 ta", len(codes) == 14 and len(set(codes)) == 14)
map_codes = [item["code"] for item in client.get("/api/v1/regions/map").json()]
check("Xaritada ham shu tartib", map_codes == codes)

check("Hudud nomlari kodga aylanadi", code_by_name("Farg'ona") == "04" and code_by_name("Qoraqalpog'iston") == "14")
check("Toshkent shahri va viloyati farqlanadi", code_by_name("Toshkent shahri") == "01" and code_by_name("Toshkent viloyati") == "02")
check("Viloyat so'zi bilan ham", code_by_name("Andijon viloyati") == "03" and code_by_name("Xorazm") == "08")
check("Noma'lum nom — None", code_by_name("Moskva") is None)


# ------------------------------------------------- 5. xaritadagi a'zolar
print("\n5. Xaritadagi a'zolar soni")

namangan = next(item for item in client.get("/api/v1/regions/map").json() if item["code"] == "05")
check("Tasdiqlanmagan (ro'yxatdan o'tgan) a'zolar ham sanaladi", namangan["members"] >= 2, str(namangan))
db = SessionLocal()
make_user(db, "dl_rejected", Role.MEMBER, "05", approval_status="rejected")
db.commit()
db.close()
after = next(item for item in client.get("/api/v1/regions/map").json() if item["code"] == "05")
check("Rad etilganlar sanalmaydi", after["members"] == namangan["members"])


print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  - {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
