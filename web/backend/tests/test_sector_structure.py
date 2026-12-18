"""Sektor A/B: yangi tashkiliy tuzilma, lavozim, KPI, sektor hisobotlari.

  1. Rollar: bosh muvofiqlashtiruvchi (viloyatlar bilan), muvofiqlashtiruvchi,
     sektor bosh koordinatori (birlikda bitta), koordinator
  2. Lavozim: faqat rahbarlar o'zgartiradi, guvohnomada ko'rinadi
  3. Sektor paneli: doira, xodim qo'shish/tahrirlash, OTM qo'shish, parol, a'zoga tushirish
  4. KPI: boshlang'ich namunalar, bosh muvofiq. tahrirlaydi, keyingi oyga ko'chadi
  5. Sektor hisoboti: rasm talabi, zanjir (baholash → tasdiqlash), qaytarish, Word
  6. Ko'rinish: hudud administratori faqat ko'radi, boshqa birlik ko'rmaydi
  7. Jamoa ijrosi va jarima; koordinator muddati 2 kun oldin
  8. Sektor panelidan topshiriq va javobni baholash; reyting

Ishga tushirish:  python backend/tests/test_sector_structure.py
"""
from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
import zipfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-sstruct-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    MemberCard,
    Notification,
    RatingHistory,
    Role,
    SectorKind,
    SectorReport,
    SectorUnit,
    User,
)
from app.services import report_window  # noqa: E402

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
    data = response.json()
    if data.get("must_change_password"):
        pass
    return {"Authorization": f"Bearer {data['access_token']}"}


def make_user(db, user_id: str, role: str, district: str | None, **extra) -> User:
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = extra.pop("full_name", f"Sinov {user_id}")
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.is_frozen = False
    row.must_change_password = False
    row.approval_status = "approved"
    row.joined_date = "2024-01-01"
    for key, value in extra.items():
        setattr(row, key, value)
    db.add(row)
    return row


def user(uid: str) -> User | None:
    db = SessionLocal()
    row = db.query(User).filter(User.user_id == uid).first()
    if row:
        db.expunge(row)
    db.close()
    return row


def set_password(uid: str) -> None:
    db = SessionLocal()
    row = db.query(User).filter(User.user_id == uid).first()
    row.password = hash_password(PASSWORD)
    row.must_change_password = False
    db.commit()
    db.close()


def jpeg(color=(200, 30, 30)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (2400, 1600), color).save(buffer, "JPEG")
    return buffer.getvalue()


init_db()
db = SessionLocal()
make_user(db, "st_super", Role.SUPERADMIN, "00")
make_user(db, "st_admin", Role.ADMIN, "03")
otm = SectorUnit(kind=SectorKind.OTM, region_code="03", name_uz="Andijon sinov universiteti", is_active=True)
otm2 = SectorUnit(kind=SectorKind.OTM, region_code="03", name_uz="Andijon ikkinchi instituti", is_active=True)
otm_nam = SectorUnit(kind=SectorKind.OTM, region_code="05", name_uz="Namangan sinov universiteti", is_active=True)
db.add_all([otm, otm2, otm_nam])
db.commit()
OTM, OTM2, OTM_NAM = otm.id, otm2.id, otm_nam.id
db.close()

boss = login("st_super")
admin = login("st_admin")


def create(headers, **payload):
    body = {"user_id": payload.pop("user_id"), "full_name": payload.pop("full_name", "Sinov Xodim Ismi"),
            "password": PASSWORD, **payload}
    return client.post("/api/v1/admin/users", json=body, headers=headers)


# ------------------------------------------------------------- 1. rollar
print("1. Rollar va viloyat biriktirish")

response = create(boss, user_id="st_head_a1", role="sector_head", sector="A", supervised_regions="03,05")
check("Bosh muvofiqlashtiruvchi viloyatlar bilan tayinlandi", response.status_code == 201, response.text[:160])
check("Viloyatlar saqlandi", (user("st_head_a1").supervised_regions or "") == "03,05")
# Bosh muvofiqlashtiruvchi sektor bo'yicha butun respublikaga mas'ul —
# biriktirilgan viloyatlar sektor panelini cheklamaydi va kesishish tekshirilmaydi
response = create(boss, user_id="st_head_a2", role="sector_head", sector="A", supervised_regions="05,07")
check("Kesishgan viloyat ham qabul qilinadi (sektor — butun respublika)", response.status_code == 201, response.text[:160])
client.put("/api/v1/admin/users/st_head_a2", json={"is_active": False}, headers=boss)
response = create(boss, user_id="st_head_a4", role="sector_head", sector="A", supervised_regions="07,08")
check("Kesishmaydigan viloyatlar bilan ikkinchi bosh muvofiq. tayinlandi", response.status_code == 201, response.text[:160])
detail = client.get("/api/v1/admin/users/st_head_a1", headers=boss).json()
check("Ro'yxatda viloyat nomlari", "Andijon viloyati" in (detail.get("supervised_names") or []), str(detail.get("supervised_names")))

response = create(boss, user_id="st_lead", role="sector_lead", sector="A", district="03", position="Sektor A muvofiqlashtiruvchisi")
check("Viloyat muvofiqlashtiruvchisi tayinlandi", response.status_code == 201, response.text[:160])
response = create(admin, user_id="st_coord_admin", role="sector_coord", sector="A", district="03", unit_id=OTM2,
                  position="Soxta lavozim")
check("Hudud administratori koordinator qo'shdi", response.status_code == 201, response.text[:160])
check("Hudud administratori sektor xodimiga lavozim bera olmaydi", user("st_coord_admin").position is None)
response = create(admin, user_id="st_chief_admin", role="sector_chief", sector="A", district="03", unit_id=OTM2)
check("Hudud administratori OTMga bosh koordinator tayinladi", response.status_code == 201, response.text[:160])
response = create(admin, user_id="st_chief_dup", role="sector_chief", sector="A", district="03", unit_id=OTM2)
check("OTMda ikkinchi bosh koordinator — 409", response.status_code == 409, response.text[:160])
response = create(admin, user_id="st_lead_x", role="sector_lead", sector="A", district="03")
check("Hudud administratori muvofiqlashtiruvchi tayinlay olmaydi", response.status_code == 403)
check(
    "Hudud administratori sektor xodimi lavozimini o'zgartira olmaydi",
    client.put("/api/v1/admin/users/st_coord_admin", json={"position": "Boshqa"}, headers=admin).status_code == 200
    and user("st_coord_admin").position is None,
)

head = login("st_head_a1")
lead = login("st_lead")


# ------------------------------------------------------------- 2. panel
print("\n2. Sektor paneli va xodimlar")

panel = client.get("/api/v1/my/sector", headers=head).json()
check("Bosh muvofiq. butun respublikani ko'radi", len(panel.get("scope_codes", [])) == 14, str(panel.get("scope_codes")))
check("Tayinlash huquqlari", panel.get("manage_roles") == ["sector_lead", "sector_chief", "sector_coord"], str(panel.get("manage_roles")))
check("Lavozimlar ro'yxati keladi", "Talabalar turar joyi (TTJ) mas'uli" in panel.get("position_presets", {}).get("coord", []))
check("KPI tahrirlash huquqi", panel.get("can_edit_kpis") is True)

response = client.post(
    "/api/v1/my/sector/people",
    json={"user_id": "st_chief1", "full_name": "Sardor Bosh Koordinator", "role": "sector_chief", "unit_id": OTM,
          "position": "OTM guruhi sardori", "password": PASSWORD},
    headers=lead,
)
check("Muvofiqlashtiruvchi OTMga bosh koordinator tayinladi", response.status_code == 201, response.text[:160])
for uid, pos in (("st_c1", "TTJ mas'uli"), ("st_c2", "Fakultetlar mas'uli")):
    response = client.post(
        "/api/v1/my/sector/people",
        json={"user_id": uid, "full_name": f"Koordinator {uid}", "role": "sector_coord", "unit_id": OTM,
              "position": pos, "password": PASSWORD},
        headers=lead,
    )
    check(f"Koordinator {uid} lavozim bilan qo'shildi", response.status_code == 201, response.text[:160])
check(
    "Muvofiqlashtiruvchi boshqa viloyatga qo'sha olmaydi",
    client.post(
        "/api/v1/my/sector/people",
        json={"user_id": "st_alien", "full_name": "Begona Viloyat", "role": "sector_coord", "unit_id": OTM_NAM},
        headers=lead,
    ).status_code == 403,
)
check(
    "Muvofiqlashtiruvchi boshqa muvofiqlashtiruvchi tayinlay olmaydi",
    client.post(
        "/api/v1/my/sector/people",
        json={"user_id": "st_lead2", "full_name": "Ikkinchi Muvofiq", "role": "sector_lead", "region_code": "03"},
        headers=lead,
    ).status_code == 403,
)
response = client.post(
    "/api/v1/my/sector/people",
    json={"user_id": "st_lead_nam", "full_name": "Namangan Muvofiq", "role": "sector_lead", "region_code": "05",
          "password": PASSWORD},
    headers=head,
)
check("Bosh muvofiq. o'z viloyatiga muvofiqlashtiruvchi tayinladi", response.status_code == 201, response.text[:160])
check(
    "Bosh muvofiq. boshqa sektorga tayinlay olmaydi",
    client.post(
        "/api/v1/my/sector/people",
        json={"user_id": "st_lead_tash", "full_name": "Toshkent Muvofiq", "role": "sector_lead", "region_code": "01",
              "sector": "B"},
        headers=head,
    ).status_code in (201, 403) and (user("st_lead_tash") is None or user("st_lead_tash").sector == "A"),
)

card = None
db = SessionLocal()
card = db.query(MemberCard).filter(MemberCard.user_id == "st_c1").first()
db.close()
check("Guvohnomada OTM va lavozim", card is not None and card.position == "Andijon sinov universiteti — TTJ mas'uli",
      str(card.position if card else None))

response = client.put("/api/v1/my/sector/people/st_c2", json={"position": "O'rinbosar"}, headers=lead)
check("Muvofiqlashtiruvchi lavozimni o'zgartirdi", response.status_code == 200 and user("st_c2").position == "O'rinbosar")
check(
    "Koordinator o'z lavozimini o'zgartira olmaydi",
    client.put("/api/v1/profile", json={"position": "Rahbar"}, headers=login("st_c1")).status_code == 200
    and user("st_c1").position == "TTJ mas'uli",
)
response = client.put("/api/v1/my/sector/people/st_lead", json={"position": "X"}, headers=lead)
check("O'zini tahrirlay olmaydi", response.status_code == 404)

response = client.post("/api/v1/my/sector/people/st_c2/password", headers=lead)
check("Parol yangilandi", response.status_code == 200 and len(response.json().get("password", "")) >= 6)
set_password("st_c2")

chief = login("st_chief1")
chief_panel = client.get("/api/v1/my/sector", headers=chief)
check("Bosh koordinatorga panel ochiladi", chief_panel.status_code == 200, chief_panel.text[:160])
data = chief_panel.json()
unit_row = (data.get("units") or [{}])[0]
check("Bosh koordinator o'z jamoasini ko'radi", {m["user_id"] for m in unit_row.get("coordinators", [])} == {"st_c1", "st_c2"})
check("Bosh koordinator odam qo'sha olmaydi", client.post(
    "/api/v1/my/sector/people",
    json={"user_id": "st_x", "full_name": "Qo'shilmaydi Kishi", "role": "sector_coord", "unit_id": OTM},
    headers=chief,
).status_code == 403)
check("Koordinatorga panel yopiq", client.get("/api/v1/my/sector", headers=login("st_c1")).status_code == 403)

lead_panel = client.get("/api/v1/my/sector", headers=lead).json()
row = next((u for u in lead_panel.get("units", []) if u["id"] == OTM), {})
check("Muvofiqlashtiruvchi panelida bosh koordinator va koordinatorlar",
      (row.get("chief") or {}).get("user_id") == "st_chief1" and len(row.get("coordinators", [])) == 2,
      str(row)[:200])

response = client.post("/api/v1/my/sector/units", json={"name_uz": "Andijon yangi OTM"}, headers=lead)
check("Muvofiqlashtiruvchi OTM qo'shdi", response.status_code == 201, response.text[:160])
new_unit = response.json().get("id")
check("Takror nom — 409", client.post("/api/v1/my/sector/units", json={"name_uz": "Andijon yangi OTM"}, headers=lead).status_code == 409)
check(
    "OTM nomini tahrirladi",
    client.put(f"/api/v1/my/sector/units/{new_unit}", json={"name_uz": "Andijon yangi OTM (tahrir)"}, headers=lead).status_code == 200,
)
check(
    "Xodimi bor OTMni yopib bo'lmaydi",
    client.put(f"/api/v1/my/sector/units/{OTM}", json={"name_uz": "Andijon sinov universiteti", "is_active": False}, headers=lead).status_code == 409,
)

people = client.get("/api/v1/my/sector/people", params={"unit_id": OTM}, headers=lead).json()
check("Xodimlar ro'yxati filtr bilan", {p["user_id"] for p in people} >= {"st_chief1", "st_c1", "st_c2"})


# ------------------------------------------------------------------ 3. KPI
print("\n3. KPI")

month = date.today().strftime("%Y-%m")
kpis = client.get("/api/v1/my/sector/kpis", params={"month": month}, headers=head).json()
check("Boshlang'ich KPI namunalari", len(kpis.get("items", [])) >= 3 and kpis.get("editable") is True, str(kpis)[:200])
items = kpis["items"]
payload = {
    "month": month,
    "items": [
        {"id": items[0]["id"], "title": "Targ'ibot tadbirlari", "target": 4, "unit_label": "ta", "audience": "all", "photo_required": True},
        {"title": "Qamrab olingan talabalar", "target": 100, "unit_label": "nafar", "audience": "all", "photo_required": False},
        {"title": "Jamoa yig'ilishlari", "target": 2, "unit_label": "ta", "audience": "chief", "photo_required": False},
    ],
}
response = client.put("/api/v1/my/sector/kpis", json=payload, headers=head)
check("Bosh muvofiq. KPI'ni saqladi", response.status_code == 200 and len(response.json().get("items", [])) == 3, response.text[:200])
KPI_EVENTS = response.json()["items"][0]["id"]
KPI_REACH = response.json()["items"][1]["id"]
KPI_CHIEF = response.json()["items"][2]["id"]
check("Muvofiqlashtiruvchi KPI'ni o'zgartira olmaydi", client.put("/api/v1/my/sector/kpis", json=payload, headers=lead).status_code == 403)
check("Birinchi KPI'ning ID'si saqlandi", KPI_EVENTS == items[0]["id"])

next_month = (date.today().replace(day=28) + __import__("datetime").timedelta(days=5)).strftime("%Y-%m")
copied = client.get("/api/v1/my/sector/kpis", params={"month": next_month}, headers=head).json()
check("Keyingi oyga avtomatik ko'chdi", [i["title"] for i in copied.get("items", [])] == [i["title"] for i in payload["items"]])


# --------------------------------------------------------------- 4. hisobot
print("\n4. Sektor hisoboti va zanjir")

c1 = login("st_c1")
form = client.get("/api/v1/my/sector-reports/form", headers=c1).json()
check("Shablon: koordinatorga 2 ta KPI (bosh koordinatorniki yo'q)", {k["id"] for k in form.get("kpis", [])} == {KPI_EVENTS, KPI_REACH},
      str([k["title"] for k in form.get("kpis", [])]))
check("Zanjir: sektor bosh koordinatori baholaydi", [s["stage"] for s in form.get("chain", [])] == ["chief"]
      and form["chain"][0]["names"] == ["Sardor Bosh Koordinator"], str(form.get("chain")))
check("Muddat: keyingi oyning 8-sanasi", (form.get("deadline") or "").startswith("08."), str(form.get("deadline")))

response = client.post("/api/v1/my/sector-reports/photo", files={"file": ("rasm.jpg", jpeg(), "image/jpeg")}, headers=c1)
check("Rasm yuklandi va kichraytirildi", response.status_code == 201 and response.json().get("width") == 1600, response.text[:160])
photo = response.json().get("url")
check("Rasm bo'lmagan fayl rad etiladi",
      client.post("/api/v1/my/sector-reports/photo", files={"file": ("x.jpg", b"not image", "image/jpeg")}, headers=c1).status_code == 400)

body = {
    "month_year": month,
    "items": [
        {"kpi_id": KPI_EVENTS, "fact": 3, "note": "Uchta davra suhbati o'tkazildi"},
        {"kpi_id": KPI_REACH, "fact": 150},
    ],
    "summary": "Oy davomida rejadagi ishlar bajarildi",
}
response = client.post("/api/v1/my/sector-reports", json=body, headers=c1)
check("Rasmsiz dalil — 400", response.status_code == 400 and "rasm" in response.text, response.text[:160])
body["items"][0]["photos"] = [{"url": photo, "caption": "TTJdagi davra suhbati"}]
body["items"].append({"title": "Qo'shimcha: sport musobaqasi", "note": "Fakultetlararo turnir", "photos": [{"url": photo}]})
response = client.post("/api/v1/my/sector-reports", json=body, headers=c1)
check("Koordinator hisobot topshirdi", response.status_code == 201, response.text[:200])
report = response.json()
R1 = report.get("id")
check("Bosqich — bosh koordinator", report.get("stage") == "chief" and report.get("status") == "pending")
check("KPI ijrosi hisoblandi (75% va 100% → 87.5%)", report.get("kpi_percent") == 87.5, str(report.get("kpi_percent")))
check("Takror topshirish — 409", client.post("/api/v1/my/sector-reports", json=body, headers=c1).status_code == 409)

db = SessionLocal()
told = db.query(Notification).filter(Notification.user_id == "st_chief1", Notification.title == "Sektor hisoboti baholashni kutmoqda").count()
db.close()
check("Bosh koordinatorga xabar bordi", told == 1)

inbox = client.get("/api/v1/sector-reports", params={"box": "todo"}, headers=chief).json()
check("Bosh koordinatorning navbatida", [r["id"] for r in inbox.get("items", [])] == [R1] and inbox.get("todo") == 1, str(inbox)[:200])
check("Muvofiqlashtiruvchi ko'radi, lekin navbati emas", client.get("/api/v1/sector-reports", params={"box": "todo"}, headers=lead).json().get("todo") == 0)
check("Hudud administratori ko'radi", client.get(f"/api/v1/sector-reports/{R1}", headers=admin).status_code == 200)
check("Hudud administratori baholay olmaydi", client.post(
    f"/api/v1/sector-reports/{R1}/rate", json={"faollik": 5, "tashabbus": 5, "intizom": 5, "tasir": 5}, headers=admin
).status_code == 403)
check("Boshqa koordinator ko'rmaydi", client.get(f"/api/v1/sector-reports/{R1}", headers=login("st_c2")).status_code == 404)
check("Boshqa OTM bosh koordinatori ko'rmaydi",
      client.get(f"/api/v1/sector-reports/{R1}", headers=login("st_chief_admin")).status_code == 404)

before = float(user("st_c1").rating or 0)
response = client.post(
    f"/api/v1/sector-reports/{R1}/rate",
    json={"faollik": 4, "tashabbus": 4, "intizom": 4, "tasir": 4, "comment": "Yaxshi"},
    headers=chief,
)
check("Bosh koordinator baholadi", response.status_code == 200, response.text[:200])
check("Koordinator hisoboti yakunlandi", response.json().get("status") == "approved" and response.json().get("stage") == "done")
check("Reytingga ball qo'shildi (16/20 → 4 ball, hisobot og'irligi bilan)", float(user("st_c1").rating or 0) > before, str(user("st_c1").rating))
db = SessionLocal()
award = db.query(RatingHistory).filter(RatingHistory.user_id == "st_c1", RatingHistory.source_type == "sector_report").first()
db.close()
check("Tarixda manba va oy to'g'ri", award is not None and award.points == 4.0 and award.period == month and award.source_id == str(R1))

docx = client.get(f"/api/v1/sector-reports/{R1}/docx", headers=chief)
check("Word hujjat yuklanadi", docx.status_code == 200 and docx.content[:2] == b"PK", str(docx.status_code))
archive = zipfile.ZipFile(io.BytesIO(docx.content))
xml = archive.read("word/document.xml").decode("utf-8")
check("Word ichida sarlavha, KPI va izoh", "FAOLIYAT HISOBOTI" in xml and "Targ'ibot tadbirlari" in xml and "TTJdagi davra suhbati" in xml)
check("Word ichida rasmlar (logo + dalillar)", sum(1 for n in archive.namelist() if n.startswith("word/media/")) >= 2)

# Bosh koordinator hisoboti: muvofiqlashtiruvchi baholaydi → bosh muvofiq. tasdiqlaydi
form = client.get("/api/v1/my/sector-reports/form", headers=chief).json()
check("Bosh koordinator shablonida o'z KPI'si bor", KPI_CHIEF in {k["id"] for k in form.get("kpis", [])})
check("Zanjir: muvofiq. → bosh muvofiq.", [s["stage"] for s in form.get("chain", [])] == ["lead", "head"], str(form.get("chain")))
check("Jamoa ijrosi 1/2", (form.get("team") or {}).get("done") == 1 and form["team"]["total"] == 2, str(form.get("team"))[:200])
response = client.post(
    "/api/v1/my/sector-reports",
    json={"month_year": month, "items": [{"kpi_id": KPI_CHIEF, "fact": 2, "note": "Ikki yig'ilish"}], "summary": "Jamoa ishladi"},
    headers=chief,
)
check("Bosh koordinator hisobot topshirdi", response.status_code == 201, response.text[:200])
R2 = response.json().get("id")
detail = client.get(f"/api/v1/sector-reports/{R2}", headers=lead).json()
check("Hisobotda jamoa jadvali", {row["user_id"] for row in detail.get("team") or []} == {"st_c1", "st_c2"}, str(detail.get("team"))[:200])
check("Tasdiqlashdan oldin baholash shart", client.post(f"/api/v1/sector-reports/{R2}/approve", json={}, headers=lead).status_code == 409)
chief_initial = float(user("st_chief1").rating or 0)
response = client.post(
    f"/api/v1/sector-reports/{R2}/rate", json={"faollik": 5, "tashabbus": 4, "intizom": 5, "tasir": 4}, headers=lead
)
check("Muvofiqlashtiruvchi baholadi → bosh muvofiq.ga o'tdi", response.status_code == 200 and response.json().get("stage") == "head",
      response.text[:200])
check("Bosh muvofiq. navbatida", R2 in [r["id"] for r in client.get("/api/v1/sector-reports", params={"box": "todo"}, headers=head).json()["items"]])
check("Ikkinchi bosh muvofiq. ham ko'radi (sektor — butun respublika)",
      client.get(f"/api/v1/sector-reports/{R2}", headers=login("st_head_a4")).status_code == 200)
response = client.post(f"/api/v1/sector-reports/{R2}/return", json={"comment": "Rasm qo'shing"}, headers=head)
check("Bosh muvofiq. qaytardi", response.status_code == 200 and response.json().get("status") == "revision")
check("Qaytarilganda ball bekor qilindi (reyting avvalgi holatiga qaytdi)",
      round(float(user("st_chief1").rating or 0), 2) == round(chief_initial, 2), f"{user('st_chief1').rating} != {chief_initial}")
check("Qaytarilganda baho tozalandi", response.json().get("score") is None)
response = client.put(
    f"/api/v1/my/sector-reports/{R2}",
    json={"month_year": month, "items": [{"kpi_id": KPI_CHIEF, "fact": 2, "note": "Ikki yig'ilish, rasmlar bilan"}], "summary": "Tuzatildi"},
    headers=chief,
)
check("Qayta topshirildi — zanjir boshidan", response.status_code == 200 and response.json().get("stage") == "lead"
      and response.json().get("status") == "pending", response.text[:200])
client.post(f"/api/v1/sector-reports/{R2}/rate", json={"faollik": 5, "tashabbus": 5, "intizom": 5, "tasir": 5}, headers=lead)
response = client.post(f"/api/v1/sector-reports/{R2}/approve", json={"comment": "Tasdiqlandi"}, headers=head)
check("Bosh muvofiq. tasdiqladi — yakunlandi", response.status_code == 200 and response.json().get("status") == "approved")
history = [h["action"] for h in response.json().get("history", [])]
check("Tarix to'liq", history == ["submit", "rate", "return", "resubmit", "rate", "approve"], str(history))
check("Muallif tahrirlay olmaydi (yakunlangan)", client.put(
    f"/api/v1/my/sector-reports/{R2}", json={"month_year": month, "summary": "x"}, headers=chief).status_code == 400)
superadmin_list = client.get("/api/v1/sector-reports", params={"sector": "A"}, headers=boss).json()
check("Bosh administrator Sektor A hisobotlarini ko'radi", {R1, R2} <= {r["id"] for r in superadmin_list.get("items", [])})
check("Bosh administrator yakunlanganini qayta ochishi mumkin",
      client.get(f"/api/v1/sector-reports/{R2}", headers=boss).json().get("can_reopen") is True)

# Muvofiqlashtiruvchi hisoboti → bosh muvofiq. baholaydi
response = client.post("/api/v1/my/sector-reports", json={"month_year": month, "summary": "Viloyat bo'yicha xulosa"}, headers=lead)
check("Muvofiqlashtiruvchi hisoboti bosh muvofiq.ga", response.status_code == 201 and response.json().get("stage") == "head", response.text[:160])
check("Bosh koordinator muvofiqlashtiruvchi hisobotini ko'rmaydi",
      client.get(f"/api/v1/sector-reports/{response.json().get('id')}", headers=chief).status_code == 404)


# --------------------------------------------------- 5. jamoa ijrosi va muddat
print("\n5. Jamoa ijrosi, jarima va muddatlar")

check("Koordinator muddati — keyingi oyning 8-kuni",
      report_window.deadline_for("2026-10", report_window.grace_days(Role.SECTOR_COORD)) == date(2026, 11, 8))
check("Boshqalar — 10-kuni", report_window.deadline_for("2026-10", report_window.grace_days(Role.SECTOR_CHIEF)) == date(2026, 11, 10))
check("9-noyabrda koordinator oktabr hisobotini topshira olmaydi",
      report_window.can_submit("2026-10", date(2026, 11, 9), report_window.grace_days(Role.SECTOR_COORD))[0] is False)
check("9-noyabrda bosh koordinator topshira oladi",
      report_window.can_submit("2026-10", date(2026, 11, 9), report_window.grace_days(Role.SECTOR_CHIEF))[0] is True)

db = SessionLocal()
for uid in ("st_chief1", "st_c1", "st_c2"):
    row = db.query(User).filter(User.user_id == uid).first()
    row.approved_at = datetime(2026, 11, 1)
    row.joined_date = "2026-11-01"
db.commit()
chief_row = db.query(User).filter(User.user_id == "st_chief1").first()
progress = report_window.team_progress(db, chief_row, month)
check("Jamoa ijrosi hisoblanadi", progress["done"] == 1 and progress["total"] == 2 and progress["missing"][0]["user_id"] == "st_c2",
      str(progress))
before = float(chief_row.rating or 0)
applied = report_window.apply_team_penalties(db, chief_row, today=date(2027, 1, 15))
db.refresh(chief_row)
fines = db.query(RatingHistory).filter(RatingHistory.user_id == "st_chief1", RatingHistory.source_type == "team_missed").all()
check("Topshirmagan koordinatorlar uchun jarima yozildi", "2026-12" in applied and len(fines) == len(applied), str(applied))
dec = next((f for f in fines if f.source_id == "2026-12"), None)
check("Dekabr: 2 kishi topshirmagan → −2", dec is not None and round(dec.points, 2) == -2.0, str(dec.points if dec else None))
again = report_window.apply_team_penalties(db, chief_row, today=date(2027, 1, 15))
check("Jarima bir marta yoziladi", again == [])
check("Jarima reytingga ta'sir qildi", float(chief_row.rating or 0) < before)
db.close()


# ---------------------------------------------------- 6. topshiriq va reyting
print("\n6. Panel orqali topshiriq va reyting")

response = client.post(
    "/api/v1/my/sector/tasks",
    json={"title": "Bosh koordinatorlar uchun yig'ilish", "level": "chief", "points": 5},
    headers=lead,
)
check("Muvofiqlashtiruvchi bosh koordinatorlarga topshiriq berdi", response.status_code == 201, response.text[:160])
task = response.json()
check("Auditoriya: viloyat bo'yicha", task.get("assigned_to") == "sector:A:chief:r03" and task.get("target_count") == 2, str(task)[:200])
check("Bosh koordinator ko'radi", any(t["task_id"] == task["task_id"] for t in client.get("/api/v1/tasks", headers=chief).json()))
check("Koordinator ko'rmaydi", all(t["task_id"] != task["task_id"] for t in client.get("/api/v1/tasks", headers=c1).json()))
check("Muvofiqlashtiruvchi muvofiqlashtiruvchiga topshiriq bera olmaydi",
      client.post("/api/v1/my/sector/tasks", json={"title": "Noto'g'ri", "level": "lead"}, headers=lead).status_code == 403)

response = client.post(
    "/api/v1/my/sector/tasks", json={"title": "TTJda suhbat o'tkazish", "level": "coord", "points": 4}, headers=chief
)
check("Bosh koordinator o'z jamoasiga topshiriq berdi", response.status_code == 201 and response.json().get("target_count") == 2,
      response.text[:160])
chief_task = response.json()["task_id"]
check("Koordinator ko'radi", any(t["task_id"] == chief_task for t in client.get("/api/v1/tasks", headers=c1).json()))
check("Boshqa OTM koordinatori ko'rmaydi",
      all(t["task_id"] != chief_task for t in client.get("/api/v1/tasks", headers=login("st_coord_admin")).json()))
response = client.post(f"/api/v1/tasks/{chief_task}/submit", json={"comment": "Bajarildi, 30 kishi qatnashdi"}, headers=c1)
check("Koordinator javob yubordi", response.status_code in (200, 201), response.text[:160])
subs = client.get("/api/v1/my/sector/tasks/submissions", headers=chief).json()
check("Bosh koordinator javobni ko'radi", len(subs) == 1 and subs[0]["user_id"] == "st_c1", str(subs)[:200])
before = float(user("st_c1").rating or 0)
response = client.post(
    f"/api/v1/my/sector/tasks/submissions/{subs[0]['id']}/review",
    json={"faollik": 1, "tashabbus": 1, "intizom": 1, "tasir": 1, "approved": True},
    headers=chief,
)
check("Bosh koordinator baholadi", response.status_code == 200, response.text[:160])
check("Reytingga ball qo'shildi", float(user("st_c1").rating or 0) > before)
check("Boshqa rahbar baholay olmaydi", client.post(
    f"/api/v1/my/sector/tasks/submissions/{subs[0]['id']}/review",
    json={"faollik": 1, "tashabbus": 1, "intizom": 1, "tasir": 1, "approved": True},
    headers=lead,
).status_code == 404)

rating = client.get("/api/v1/my/sector/rating", params={"month": month}, headers=head).json()
top = next((u for u in rating.get("units", []) if u["id"] == OTM), None)
check("Reytingda OTM indeksi", top is not None and top["submitted"] >= 2 and top["index"] > 0, str(rating.get("units"))[:200])
check("Bosh muvofiq. uchun viloyatlar reytingi", {"03", "05"} <= {r["code"] for r in rating.get("regions", [])})

response = client.post("/api/v1/my/sector/people/st_c2/demote", json={"reason": "Faol emas"}, headers=lead)
check("Koordinator a'zoga tushirildi", response.status_code == 200 and user("st_c2").role == "member", response.text[:160])



# ------------------------------------- 7. yo'nalish — respublika koordinatori
print("\n7. Bosh muvofiqlashtiruvchi = respublika koordinatori + yo'nalish")

head_row = user("st_head_a1")
check("Bosh muvofiq. — respublika koordinatori roli, yo'nalishi Sektor A",
      head_row.role == "republic" and head_row.sector == "A", f"{head_row.role} {head_row.sector}")
check("Respublika koordinatori funksiyalari saqlangan (boshqaruv paneli)",
      client.get("/api/v1/admin/users", headers=head).status_code == 200
      and client.get("/api/v1/admin/reports", headers=head).status_code == 200)
me_info = client.get("/api/v1/auth/me", headers=head).json()
check("Profilda yo'nalish keladi", me_info.get("sector") == "A" and me_info.get("role") == "republic", str(me_info)[:160])

response = create(boss, user_id="st_rep_b", role="republic", supervised_regions="10,11")
check("Oddiy respublika koordinatori yaratildi", response.status_code == 201, response.text[:160])
check("Yo'nalishsiz — sektor paneli yopiq", client.get("/api/v1/my/sector", headers=login("st_rep_b")).status_code == 403)
response = client.put("/api/v1/admin/users/st_rep_b", json={"sector": "B"}, headers=boss)
check("Yo'nalish berildi: Sektor B bosh muvofiqlashtiruvchisi", response.status_code == 200 and user("st_rep_b").sector == "B",
      response.text[:160])
rep_b = login("st_rep_b")
panel = client.get("/api/v1/my/sector", headers=rep_b)
check("Sektor paneli ochildi (respublika funksiyalari ham qoladi)",
      panel.status_code == 200 and panel.json().get("role") == "sector_head" and panel.json().get("sector") == "B"
      and len(panel.json().get("scope_codes", [])) == 14, panel.text[:200])
check("Admin paneli ham ishlaydi", client.get("/api/v1/admin/users", headers=rep_b).status_code == 200)
# ---- o'rinbosar: bosh muvofiqlashtiruvchini nazorat qiladi
response = create(boss, user_id="st_dep_b", role="republic", sector="B", sector_level="deputy")
check("O'rinbosar (Sektor B) tayinlandi", response.status_code == 201 and user("st_dep_b").sector_level == "deputy",
      response.text[:160])
dep_b = login("st_dep_b")
dep_panel = client.get("/api/v1/my/sector", headers=dep_b).json()
check("O'rinbosarga sektor paneli to'liq ochiq", dep_panel.get("role") == "sector_head" and dep_panel.get("deputy") is True
      and len(dep_panel.get("scope_codes", [])) == 14, str(dep_panel)[:200])
people = client.get("/api/v1/my/sector/people", headers=dep_b).json()
check("O'rinbosar bosh muvofiqlashtiruvchini ko'radi",
      any(p["user_id"] == "st_rep_b" and p["role"] == "sector_head" for p in people), str([p["user_id"] for p in people])[:200])
head_people = client.get("/api/v1/my/sector/people", headers=rep_b).json()
check("Bosh muvofiq. o'rinbosarni ko'rmaydi", all(p["user_id"] != "st_dep_b" for p in head_people))
check("O'rinbosar lavozimi", client.get("/api/v1/auth/me", headers=dep_b).json().get("sector_level") == "deputy")
from app.services import sector_service as _ss  # noqa: E402

check("O'rinbosar sektor topshiriqlari auditoriyasiga tushmaydi", _ss.audience_keys(user("st_dep_b")) == [])
response = create(boss, user_id="st_dep_a", role="republic", sector="A", sector_level="deputy")
dep_a = login("st_dep_a")
from app.api.scope import scoped_codes as _sc  # noqa: E402

check("Birinchi o'rinbosar — barcha viloyatlar (hududiy tarmoq)", len(_sc(user("st_dep_a"))) == 14)
check("Oddiy o'rinbosar (B) — faqat biriktirilgan viloyatlar", _sc(user("st_dep_b")) == [])
response = client.put("/api/v1/admin/users/st_dep_b", json={"sector_level": ""}, headers=boss)
check("O'rinbosarlik olib tashlandi — oddiy bosh muvofiq.", response.status_code == 200 and user("st_dep_b").sector_level is None)
response = client.put("/api/v1/admin/users/st_rep_b", json={"sector": ""}, headers=boss)
check("Yo'nalish olib tashlandi", response.status_code == 200 and user("st_rep_b").sector is None, response.text[:160])
check("Panel yana yopildi", client.get("/api/v1/my/sector", headers=rep_b).status_code == 403)

# Eski «sector_head» rolidagi hisob avtomatik respublika koordinatoriga qaytadi
from app.db.init_db import _migrate_sector_heads  # noqa: E402

db = SessionLocal()
legacy = make_user(db, "st_legacy_head", "sector_head", "00", sector="B", supervised_regions="13")
db.commit()
_migrate_sector_heads(db)
db.close()
legacy = user("st_legacy_head")
check("Eski sector_head → republic (yo'nalish va viloyat saqlandi)",
      legacy.role == "republic" and legacy.sector == "B" and legacy.supervised_regions == "13",
      f"{legacy.role} {legacy.sector} {legacy.supervised_regions}")
check("Ko'chirilgan hisobga sektor paneli ham, admin panel ham ochiq",
      client.get("/api/v1/my/sector", headers=login("st_legacy_head")).status_code == 200
      and client.get("/api/v1/admin/users", headers=login("st_legacy_head")).status_code == 200)


# ------------------------------- 8. respublika koordinatori — rollar huquqi
print("\n8. Respublika koordinatori o'z viloyatlarida xodim tayinlaydi")

rep_b = login("st_rep_b")   # viloyatlari: 10, 11
response = create(rep_b, user_id="st_rep_user", role="user", district="10")
check("Respublika koordinatori oddiy koordinator qo'shdi", response.status_code == 201, response.text[:160])
response = create(rep_b, user_id="st_rep_admin", role="admin", district="11")
check("Respublika koordinatori viloyat bosh koordinatorini tayinladi", response.status_code == 201
      and user("st_rep_admin").role == "admin", response.text[:160])
check("Boshqa viloyatga qo'sha olmaydi", create(rep_b, user_id="st_rep_alien", role="user", district="03").status_code == 403)
check("Respublika koordinatori yarata olmaydi",
      create(rep_b, user_id="st_rep_rep", role="republic", supervised_regions="10").status_code == 403)
response = client.put("/api/v1/admin/users/st_rep_user", json={"role": "admin"}, headers=rep_b)
check("Rolni o'zgartira oladi (koordinator → viloyat bosh koordinatori)",
      response.status_code == 200 and user("st_rep_user").role == "admin", response.text[:160])
response = client.put("/api/v1/admin/users/st_rep_user", json={"role": "user"}, headers=rep_b)
check("Qaytarib koordinator qila oladi", response.status_code == 200 and user("st_rep_user").role == "user")
check("Respublika roliga ko'tara olmaydi",
      client.put("/api/v1/admin/users/st_rep_user", json={"role": "republic"}, headers=rep_b).status_code == 403)
check("Hudud administratori koordinator ocha olmaydi (avvalgidek)",
      create(admin, user_id="st_adm_user", role="user", district="03").status_code == 403)

print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  -", item)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
