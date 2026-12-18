"""Sektor A/B, davriy hisobotlar, topshiriqni tahrirlash va menyu.

  1. Tumanlar ro'yxati bazaga qo'shildi, OTMni administrator qo'shadi
  2. Sektor xodimlari: tayinlash huquqi, birlikka bir nechta koordinator, guvohnoma
  3. Muvofiqlashtiruvchi paneli: jamoa, koordinator qo'shish/tahrirlash
  4. Sektor bo'yicha topshiriq: faqat o'sha sektor xodimlariga ko'rinadi
  5. Ochiq statistika: ism-familiya ko'rinmaydi, sektor xodimlari «A'zolar»da yo'q
  6. Davriy hisobotlar: admin e'lon qiladi, agentlik qabul qilsa avtomatik chiqadi
  7. Topshiriqni tahrirlash va ijrochilarga xabar
  8. Menyu: «Hududiy koordinatorlar» — «Front-ofis haqida» ichida

Ishga tushirish:  python backend/tests/test_sectors_and_reports.py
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

WORK = Path(tempfile.mkdtemp(prefix="frontofis-sector-"))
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
from app.models import (  # noqa: E402
    MemberCard,
    MenuItem,
    Notification,
    PublicReport,
    Report,
    ReportStatus,
    Role,
    SectorKind,
    SectorUnit,
    User,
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


def get_user(uid: str) -> User | None:
    db = SessionLocal()
    row = db.query(User).filter(User.user_id == uid).first()
    if row:
        db.expunge(row)
    db.close()
    return row


init_db()
db = SessionLocal()
make_user(db, "sc_super", Role.SUPERADMIN, "00")
make_user(db, "sc_admin", Role.ADMIN, "03")          # Andijon hudud administratori
make_user(db, "sc_admin2", Role.ADMIN, "05")         # Namangan
make_user(db, "sc_content", Role.CONTENT, "00")
make_user(db, "sc_agency", Role.AGENCY, "00")
make_user(db, "sc_coord", Role.USER, "03")           # oddiy hududiy koordinator
db.commit()
db.close()

boss = login("sc_super")
admin = login("sc_admin")
admin2 = login("sc_admin2")
content = login("sc_content")
agency = login("sc_agency")
regular = login("sc_coord")


# --------------------------------------------------------- 1. birliklar
print("1. OTM va tumanlar")

db = SessionLocal()
districts = db.query(SectorUnit).filter(SectorUnit.kind == SectorKind.DISTRICT).count()
andijan = (
    db.query(SectorUnit)
    .filter(SectorUnit.kind == SectorKind.DISTRICT, SectorUnit.region_code == "03")
    .order_by(SectorUnit.sort_order)
    .all()
)
regions_with = {row.region_code for row in db.query(SectorUnit).all()}
db.close()
check("Tumanlar ro'yxati qo'shildi (≈200)", districts >= 190, str(districts))
check("14 ta hududning hammasida tumanlar bor", len(regions_with) == 14, str(len(regions_with)))
check("Andijonda tumanlar bor", len(andijan) >= 14, str(len(andijan)))
district_a, district_b = andijan[0].id, andijan[1].id

init_db()   # qayta ishga tushirish takrorlamasligi kerak
db = SessionLocal()
check("Qayta ishga tushirishda takrorlanmaydi", db.query(SectorUnit).filter(SectorUnit.kind == "district").count() == districts)
db.close()

response = client.post(
    "/api/v1/admin/sector-units",
    json={"kind": "otm", "region_code": "03", "name_uz": "Andijon davlat universiteti", "short_name": "ADU"},
    headers=admin,
)
check("Hudud administratori OTM qo'shdi", response.status_code == 201, response.text[:150])
otm_id = response.json().get("id")
response = client.post(
    "/api/v1/admin/sector-units",
    json={"kind": "otm", "region_code": "03", "name_uz": "Andijon mashinasozlik instituti"},
    headers=admin,
)
otm2_id = response.json().get("id")
check(
    "Takroriy nom rad etiladi",
    client.post(
        "/api/v1/admin/sector-units",
        json={"kind": "otm", "region_code": "03", "name_uz": "andijon davlat universiteti"},
        headers=admin,
    ).status_code == 409,
)
check(
    "Boshqa hududga OTM qo'sha olmaydi",
    client.post(
        "/api/v1/admin/sector-units",
        json={"kind": "otm", "region_code": "05", "name_uz": "Namangan davlat universiteti"},
        headers=admin,
    ).status_code == 403,
)
check(
    "Koordinator OTM qo'sha olmaydi",
    client.post(
        "/api/v1/admin/sector-units",
        json={"kind": "otm", "region_code": "03", "name_uz": "Ruxsatsiz OTM"},
        headers=regular,
    ).status_code == 403,
)
rows = client.get("/api/v1/admin/sector-units", params={"region": "03", "kind": "otm"}, headers=admin).json()
check("OTMlar ro'yxati", {row["id"] for row in rows} >= {otm_id, otm2_id})
check(
    "Boshqa hudud administratori Andijonni ko'rmaydi",
    client.get("/api/v1/admin/sector-units", params={"region": "03"}, headers=admin2).json() == [],
)


# ----------------------------------------------------- 2. sektor xodimlari
print("\n2. Sektor xodimlarini tayinlash")

def create(headers, **payload):
    base = {"full_name": "Sinov Sektor Xodimi", "password": PASSWORD}
    base.update(payload)
    return client.post("/api/v1/admin/users", json=base, headers=headers)

response = create(boss, user_id="sc_head_a", role="sector_head", sector="A")
check("Bosh administrator Sektor A rahbarini tayinladi", response.status_code == 201, response.text[:150])
head = get_user("sc_head_a")
check("Rahbar respublika darajasida («00»)", head and head.district == "00" and head.sector == "A")
check(
    "Ikkinchi Sektor A rahbari ham tayinlanadi (sektor — butun respublika)",
    create(boss, user_id="sc_head_a2", role="sector_head", sector="A").status_code == 201,
)
client.put("/api/v1/admin/users/sc_head_a2", json={"is_active": False}, headers=boss)
check(
    "Sektor B rahbari alohida tayinlanadi",
    create(boss, user_id="sc_head_b", role="sector_head", sector="B").status_code == 201,
)

check(
    "Hudud administratori muvofiqlashtiruvchi tayinlay olmaydi",
    create(admin, user_id="sc_lead_x", role="sector_lead", sector="A", district="03").status_code == 403,
)
response = create(boss, user_id="sc_lead_a", role="sector_lead", sector="A", district="03")
check("Andijon Sektor A muvofiqlashtiruvchisi tayinlandi", response.status_code == 201, response.text[:150])
check(
    "Viloyatga ikkinchi muvofiqlashtiruvchi rad etiladi",
    create(boss, user_id="sc_lead_a2", role="sector_lead", sector="A", district="03").status_code == 409,
)
check(
    "Sektorsiz rad etiladi",
    create(boss, user_id="sc_lead_none", role="sector_lead", district="03").status_code == 400,
)
create(boss, user_id="sc_lead_b", role="sector_lead", sector="B", district="03")

response = create(admin, user_id="sc_otm1", role="sector_coord", sector="A", district="03", unit_id=otm_id)
check("Hudud administratori OTM koordinatorini qo'shdi", response.status_code == 201, response.text[:150])
check(
    "Bitta OTMga ikkinchi koordinator ham qo'shiladi (cheklov yo'q)",
    create(admin, user_id="sc_otm1b", role="sector_coord", sector="A", district="03", unit_id=otm_id).status_code == 201,
)
check(
    "Sektor A koordinatorini tumanga biriktirib bo'lmaydi",
    create(admin, user_id="sc_wrong", role="sector_coord", sector="A", district="03", unit_id=district_a).status_code == 400,
)
check(
    "Birliksiz koordinator rad etiladi",
    create(admin, user_id="sc_nounit", role="sector_coord", sector="B", district="03").status_code == 400,
)
check(
    "Boshqa hudud administratori Andijon koordinatorini qo'sha olmaydi",
    create(admin2, user_id="sc_alien", role="sector_coord", sector="B", district="03", unit_id=district_a).status_code == 403,
)
response = create(admin, user_id="sc_tum1", role="sector_coord", sector="B", district="03", unit_id=district_a)
check("Tuman koordinatori qo'shildi", response.status_code == 201, response.text[:150])

db = SessionLocal()
card = db.query(MemberCard).filter(MemberCard.user_id == "sc_otm1").first()
lead_card = db.query(MemberCard).filter(MemberCard.user_id == "sc_lead_a").first()
db.close()
check("OTM koordinatoriga guvohnoma berildi", card is not None and card.is_active)
check("Guvohnomada OTM nomi va sektor", card is not None and "Andijon davlat universiteti" in (card.position or "") and "Sektor A" in (card.position or ""), str(card.position if card else None))
check("Muvofiqlashtiruvchiga guvohnoma berildi", lead_card is not None and "muvofiqlashtiruvchisi" in (lead_card.position or ""))

listed = client.get("/api/v1/admin/users", params={"role": "sector_coord"}, headers=admin).json()
row = next((item for item in listed["items"] if item["user_id"] == "sc_otm1"), {})
check("Foydalanuvchilar ro'yxatida OTM nomi", row.get("unit_name") == "Andijon davlat universiteti" and row.get("sector") == "A")
check(
    "Sektor bo'yicha filtr",
    all(item["sector"] == "B" for item in client.get("/api/v1/admin/users", params={"sector": "B"}, headers=boss).json()["items"]),
)
check(
    "Hudud administratori muvofiqlashtiruvchini tahrirlay olmaydi",
    client.put("/api/v1/admin/users/sc_lead_a", json={"phone": "+998900000000"}, headers=admin).status_code == 403,
)
check(
    "Hudud administratori koordinatorni boshqa OTMga o'tkaza oladi",
    client.put("/api/v1/admin/users/sc_otm1", json={"unit_id": otm2_id}, headers=admin).status_code == 200
    and get_user("sc_otm1").unit_id == otm2_id,
)
client.put("/api/v1/admin/users/sc_otm1", json={"unit_id": otm_id}, headers=admin)

check(
    "Koordinator biriktirilgan OTMni o'chirib bo'lmaydi",
    client.delete(f"/api/v1/admin/sector-units/{otm_id}", headers=admin).status_code == 409,
)


# ------------------------------------------------- 3. muvofiqlashtiruvchi paneli
print("\n3. Sektor paneli")

lead = login("sc_lead_a")
head_a = login("sc_head_a")
otm_coord = login("sc_otm1")

panel = client.get("/api/v1/my/sector", headers=lead)
check("Muvofiqlashtiruvchi paneli ochiladi", panel.status_code == 200, panel.text[:150])
data = panel.json() if panel.status_code == 200 else {}
check("Faqat Sektor A va o'z viloyati", data.get("sector") == "A" and data.get("region_code") == "03")
unit_ids = [item["id"] for item in data.get("units", [])]
check("Viloyat OTMlari ro'yxatda", {otm_id, otm2_id} <= set(unit_ids), str(unit_ids))
check("Tumanlar Sektor A panelida yo'q", district_a not in unit_ids)
otm_row = next((item for item in data.get("units", []) if item["id"] == otm_id), {})
check("OTM koordinatori ko'rinadi", (otm_row.get("coordinator") or {}).get("user_id") == "sc_otm1")
check("Qamrov hisoblandi", data.get("totals", {}).get("covered") == 1, str(data.get("totals")))

response = client.post(
    "/api/v1/my/sector/coordinators",
    json={"user_id": "sc_otm2", "full_name": "Ikkinchi OTM Koordinatori", "unit_id": otm2_id, "password": PASSWORD},
    headers=lead,
)
check("Muvofiqlashtiruvchi koordinator qo'shdi", response.status_code == 201, response.text[:150])
added = get_user("sc_otm2")
check("Yangi koordinator to'g'ri biriktirildi", added and added.role == "sector_coord" and added.sector == "A" and added.district == "03")
check(
    "Boshqa sektor birligiga qo'sha olmaydi",
    client.post(
        "/api/v1/my/sector/coordinators",
        json={"user_id": "sc_bad", "full_name": "Noto'g'ri Koordinator", "unit_id": district_b},
        headers=lead,
    ).status_code == 400,
)
check(
    "Koordinatori bor OTMga ham qo'sha oladi",
    client.post(
        "/api/v1/my/sector/coordinators",
        json={"user_id": "sc_bad2", "full_name": "Uchinchi OTM Koordinatori", "unit_id": otm_id},
        headers=lead,
    ).status_code == 201,
)
check(
    "Koordinatorni tahrirlaydi",
    client.put("/api/v1/my/sector/coordinators/sc_otm2", json={"phone": "+998911112233"}, headers=lead).status_code == 200
    and get_user("sc_otm2").phone == "+998911112233",
)
check(
    "Boshqa sektor xodimini tahrirlay olmaydi",
    client.put("/api/v1/my/sector/coordinators/sc_tum1", json={"phone": "+998"}, headers=lead).status_code == 404,
)
check("Koordinatorga panel yopiq", client.get("/api/v1/my/sector", headers=otm_coord).status_code == 403)
check("Oddiy koordinatorga panel yopiq", client.get("/api/v1/my/sector", headers=regular).status_code == 403)

panel = client.get("/api/v1/my/sector", headers=head_a).json()
andijon = next((item for item in panel.get("regions", []) if item["code"] == "03"), {})
check("Rahbar 14 hududni ko'radi", len(panel.get("regions", [])) == 14)
check("Rahbar Andijon muvofiqlashtiruvchisini ko'radi", (andijon.get("lead") or {}).get("user_id") == "sc_lead_a")
check("Rahbar qamrovni ko'radi", andijon.get("units_covered") == 2, str(andijon))
check(
    "Bosh muvofiqlashtiruvchi ham koordinator qo'sha oladi (yangi tuzilma)",
    client.post(
        "/api/v1/my/sector/coordinators",
        json={"user_id": "sc_bad3", "full_name": "Rahbar Qo'shgan", "unit_id": otm2_id},
        headers=head_a,
    ).status_code == 201,
)


# --------------------------------------------------- 4. topshiriqlar
print("\n4. Sektor bo'yicha topshiriqlar")

response = client.post(
    "/api/v1/admin/tasks",
    json={"title": "OTMlarda profilaktika uchrashuvi", "assigned_to": "sector:A:coord", "points": 5, "priority": "medium"},
    headers=boss,
)
check("Sektor A koordinatorlariga topshiriq berildi", response.status_code == 201, response.text[:150])
task = response.json() if response.status_code == 201 else {}
check("Auditoriya nomi to'g'ri", "Sektor A" in (task.get("assigned_to_label") or ""), str(task.get("assigned_to_label")))
check("Ijrochilar soni = 5", task.get("target_count") == 5, str(task.get("target_count")))

mine = client.get("/api/v1/tasks", headers=otm_coord).json()
check("OTM koordinatori topshiriqni ko'radi", any(row["task_id"] == task.get("task_id") for row in mine))
tum = login("sc_tum1")
check("Tuman koordinatori ko'rmaydi", all(row["task_id"] != task.get("task_id") for row in client.get("/api/v1/tasks", headers=tum).json()))
check("Muvofiqlashtiruvchi ko'rmaydi (faqat koordinatorlarga)", all(row["task_id"] != task.get("task_id") for row in client.get("/api/v1/tasks", headers=lead).json()))
check("Oddiy koordinator ko'rmaydi", all(row["task_id"] != task.get("task_id") for row in client.get("/api/v1/tasks", headers=regular).json()))

db = SessionLocal()
told = db.query(Notification).filter(Notification.user_id == "sc_otm1", Notification.title == "Yangi topshiriq").count()
db.close()
check("Koordinatorga xabar bordi", told == 1, str(told))

response = client.post(
    "/api/v1/admin/tasks",
    json={"title": "Sektor B barchasiga", "assigned_to": "sector:B", "points": 3, "priority": "low"},
    headers=admin,
)
check("Hudud administratori Sektor B ga topshiriq beradi", response.status_code == 201)
check("Faqat o'z hududidagilar (rahbar kirmaydi)", response.json().get("target_count") == 2, str(response.json().get("target_count")))
check(
    "Hudud administratori sektor rahbariga topshiriq bera olmaydi",
    client.post(
        "/api/v1/admin/tasks",
        json={"title": "Rahbarga topshiriq", "assigned_to": "sector:A:head", "points": 3, "priority": "low"},
        headers=admin,
    ).status_code == 403,
)
check(
    "Noto'g'ri sektor rad etiladi",
    client.post(
        "/api/v1/admin/tasks",
        json={"title": "Noto'g'ri sektor", "assigned_to": "sector:C", "points": 3, "priority": "low"},
        headers=boss,
    ).status_code == 400,
)


# ----------------------------------------------------- 5. hisobot zanjiri
print("\n5. Hisobot topshirish")

month = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
response = client.post(
    "/api/v1/reports",
    json={"month_year": date.today().strftime("%Y-%m"), "event_count": 2, "material_count": 1, "message_count": 0, "description": "Sinov hisobot matni"},
    headers=otm_coord,
)
check("Sektor xodimi oddiy hisobot shaklidan foydalanmaydi", response.status_code == 400, response.text[:200])
response = client.post(
    "/api/v1/my/sector-reports",
    json={"month_year": date.today().strftime("%Y-%m"), "summary": "Sinov hisobot matni"},
    headers=otm_coord,
)
check("Sektor koordinatori sektor hisobotini topshiradi", response.status_code == 201, response.text[:200])
db = SessionLocal()
to_lead = (
    db.query(Notification)
    .filter(Notification.user_id == "sc_lead_a", Notification.title == "Sektor hisoboti baholashni kutmoqda")
    .first()
)
db.close()
check("Muvofiqlashtiruvchiga xabar (sektor paneliga havola)", to_lead is not None and to_lead.link == "/cabinet/sector?tab=reports")
listed = client.get("/api/v1/sector-reports", headers=admin).json()
check("Hudud administratori sektor hisobotini ko'radi", listed.get("total", 0) >= 1 and listed.get("todo") == 0, str(listed)[:200])


# --------------------------------------------------- 6. ochiq statistika
print("\n6. Front-ofislar: ochiq statistika")

response = client.get("/api/v1/sectors/regions/03")
check("Viloyat statistikasi ochiq", response.status_code == 200, response.text[:150])
data = response.json() if response.status_code == 200 else {}
check("OTMlar soni", data.get("otm", {}).get("total") == 2)
check("OTM qamrovi 100%", data.get("otm", {}).get("coverage") == 100.0, str(data.get("otm", {}).get("coverage")))
check("Tumanlar soni", data.get("district", {}).get("total") == len(andijan))
check("Tuman qamrovi 1 ta", data.get("district", {}).get("covered") == 1)
check("Muvofiqlashtiruvchi borligi belgilangan", data.get("otm", {}).get("has_lead") is True)
text = response.text
check("Ism-familiya oshkor qilinmaydi", "Sinov Sektor Xodimi" not in text and "Ikkinchi OTM" not in text and "sc_otm1" not in text)
check("Noma'lum hudud — 404", client.get("/api/v1/sectors/regions/99").status_code == 404)

overview = client.get("/api/v1/sectors/overview").json()
andijon = next((item for item in overview["regions"] if item["code"] == "03"), {})
check("Umumiy ko'rinish: Andijon OTMlari", andijon.get("otm_total") == 2 and andijon.get("otm_covered") == 2)
check("Umumiy tumanlar soni", overview.get("district_total") == districts)

members = client.get("/api/v1/members").json()
member_ids = {str(item.get("user_id") or item.get("id")) for item in members}
names = " ".join(str(item.get("full_name") or item.get("name") or "") for item in members)
check("Sektor xodimlari «Hududiy koordinatorlar»da ko'rinmaydi", "Sinov Sektor Xodimi" not in names and "Ikkinchi OTM" not in names)


# ------------------------------------------------- 7. davriy hisobotlar
print("\n7. Davriy hisobotlar")

response = client.post(
    "/api/v1/admin/public-reports",
    json={"title_uz": "2026-yil III chorak hisoboti", "period": "2026-Q3", "summary_uz": "Qisqa xulosa", "file_path": "/static/uploads/chorak.pdf"},
    headers=content,
)
check("Matbuot xizmati hisobot e'lon qildi", response.status_code == 201, response.text[:150])
manual_id = response.json().get("id")
check(
    "Tashqi fayl manzili rad etiladi",
    client.post("/api/v1/admin/public-reports", json={"title_uz": "Xato fayl", "file_path": "http://x/y.pdf"}, headers=content).status_code == 400,
)
check(
    "Hudud administratori e'lon qila olmaydi",
    client.post("/api/v1/admin/public-reports", json={"title_uz": "Ruxsatsiz"}, headers=admin).status_code == 403,
)
public = client.get("/api/v1/public-reports").json()
check("Saytda ko'rinadi", any(item["id"] == manual_id for item in public))
client.put(
    f"/api/v1/admin/public-reports/{manual_id}",
    json={"title_uz": "2026-yil III chorak hisoboti", "title_ru": "Отчёт за III квартал", "is_published": False},
    headers=content,
)
check("Yashirilgan hisobot saytda yo'q", all(item["id"] != manual_id for item in client.get("/api/v1/public-reports").json()))
client.put(
    f"/api/v1/admin/public-reports/{manual_id}",
    json={"title_uz": "2026-yil III chorak hisoboti", "title_ru": "Отчёт за III квартал", "is_published": True},
    headers=content,
)
ru = client.get("/api/v1/public-reports", params={"lang": "ru"}).json()
check("Rus tilidagi sarlavha", any(item["title"] == "Отчёт за III квартал" for item in ru))

# Agentlik qabul qilgan hisobot avtomatik e'lon qilinadi
response = client.post(
    "/api/v1/admin/agency-reports",
    json={"month": month, "title": "Oylik hisobot — nazorat organiga", "summary": "Asosiy natijalar"},
    headers=boss,
)
agency_id = response.json().get("id")
check("Yuborilgan (hali qabul qilinmagan) hisobot saytda yo'q", all(item["source"] != "agency" for item in client.get("/api/v1/public-reports").json()))
client.post(f"/api/v1/agency/monthly-reports/{agency_id}/decide", json={"accept": True}, headers=agency)
public = client.get("/api/v1/public-reports").json()
auto = next((item for item in public if item["source"] == "agency"), None)
check("Qabul qilingach avtomatik e'lon qilindi", auto is not None and auto["title"] == "Oylik hisobot — nazorat organiga")
check("Davr va ko'rsatkichlar ko'chirildi", auto is not None and auto["period"] == month and isinstance(auto.get("stats"), dict))

client.patch(f"/api/v1/admin/agency-reports/{agency_id}", json={"title": "Yangilangan oylik hisobot"}, headers=boss)
auto = next((item for item in client.get("/api/v1/public-reports").json() if item["source"] == "agency"), None)
check("Tahrirlansa saytdagi nusxa yangilanadi", auto is not None and auto["title"] == "Yangilangan oylik hisobot")

client.delete(f"/api/v1/admin/agency-reports/{agency_id}", headers=boss)
check("O'chirilsa saytdan ham olinadi", all(item["source"] != "agency" for item in client.get("/api/v1/public-reports").json()))
db = SessionLocal()
check("Bazada qolmadi", db.query(PublicReport).filter(PublicReport.agency_report_id == agency_id).count() == 0)
db.close()

# Qaytarilgan hisobot e'lon qilinmaydi
response = client.post(
    "/api/v1/admin/agency-reports", json={"month": month, "title": "Qaytariladigan hisobot"}, headers=boss
)
second = response.json().get("id")
client.post(f"/api/v1/agency/monthly-reports/{second}/decide", json={"accept": False, "note": "Tuzating"}, headers=agency)
check("Qaytarilgan hisobot saytda yo'q", all(item["source"] != "agency" for item in client.get("/api/v1/public-reports").json()))


# ---------------------------------------------------- 8. topshiriqni tahrirlash
print("\n8. Topshiriqni tahrirlash")

task_id = task.get("task_id")
response = client.put(
    f"/api/v1/admin/tasks/{task_id}",
    json={"title": "OTMlarda profilaktika uchrashuvi (yangilangan)", "points": 8, "deadline": "2030-01-15", "description": None},
    headers=boss,
)
check("Topshiriq tahrirlandi", response.status_code == 200, response.text[:150])
body = response.json() if response.status_code == 200 else {}
check("Nomi va bali yangilandi", body.get("title", "").endswith("(yangilangan)") and body.get("points") == 8)
check("Muddat yangilandi", str(body.get("deadline", "")).startswith("2030-01-15"))
db = SessionLocal()
updated = db.query(Notification).filter(Notification.user_id == "sc_otm1", Notification.title == "Topshiriq yangilandi").count()
db.close()
check("Ijrochilarga «Topshiriq yangilandi» xabari", updated == 1, str(updated))
check(
    "Bo'sh so'rov rad etiladi",
    client.put(f"/api/v1/admin/tasks/{task_id}", json={}, headers=boss).status_code == 400,
)
check(
    "Noto'g'ri holat rad etiladi",
    client.put(f"/api/v1/admin/tasks/{task_id}", json={"status": "zo'r"}, headers=boss).status_code == 422,
)
response = client.put(f"/api/v1/admin/tasks/{task_id}", json={"priority": "high"}, headers=boss)
check("Faqat ustuvorlik o'zgarsa xabar yuborilmaydi", response.status_code == 200)
db = SessionLocal()
check(
    "Xabarlar soni o'zgarmadi",
    db.query(Notification).filter(Notification.user_id == "sc_otm1", Notification.title == "Topshiriq yangilandi").count() == 1,
)
db.close()


# --------------------------------------------------------------- 9. menyu
print("\n9. Menyu")

db = SessionLocal()
about = db.query(MenuItem).filter(MenuItem.url == "/about", MenuItem.parent_id.is_(None)).first()
children = db.query(MenuItem).filter(MenuItem.parent_id == about.id).order_by(MenuItem.sort_order).all()
urls = [row.url for row in children]
members_row = next((row for row in children if row.url == "/members"), None)
offices = db.query(MenuItem).filter(MenuItem.url == "/offices", MenuItem.parent_id.is_(None)).first()
office_urls = [row.url for row in db.query(MenuItem).filter(MenuItem.parent_id == offices.id).all()]
check("«Hududiy koordinatorlar» — «Front-ofis haqida» ichida", members_row is not None)
check("Nomi to'g'ri", members_row is not None and members_row.title_uz == "Hududiy koordinatorlar")
check(
    "«Respublika tarkibi»dan keyin turadi",
    "/about/republic" in urls and "/members" in urls and urls.index("/members") == urls.index("/about/republic") + 1,
    str(urls),
)
check("«Front-ofislar» ichidan olib tashlandi", "/members" not in office_urls, str(office_urls))
check("Butun menyuda bitta", db.query(MenuItem).filter(MenuItem.url == "/members").count() == 1)
db.close()


# ------------------------------------------------------- 10. a'zoga tushirish
print("\n10. Sektor koordinatorini a'zoga tushirish")

response = client.put("/api/v1/admin/users/sc_tum1", json={"role": "member"}, headers=boss)
person = get_user("sc_tum1")
check("A'zoga tushirildi", response.status_code == 200 and person.role == "member")
check("Tuman bo'shatildi", person.unit_id is None and person.sector is None)
check(
    "Bo'shagan tumanga yangi koordinator qo'shiladi",
    create(admin, user_id="sc_tum2", role="sector_coord", sector="B", district="03", unit_id=district_a).status_code == 201,
)


print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  - {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
