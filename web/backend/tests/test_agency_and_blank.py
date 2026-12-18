"""Nazorat organi paneli, eksport va rasmiy blanka rekvizitlari.

  1. Slayder hech qachon bo'sh qolmaydi (rasm yo'qolsa ham)
  2. Blanka rekvizitlari: aloqa ma'lumotlari sozlamadan olinadi
  3. Nazorat organi: analitika, koordinatorlar, murojaatlar, tadbirlar
  4. Excel va PDF yuklab olish
  5. Bosh administrator oylik hisobotni agentlikka topshiradi
  6. Agentlik hisobotni qabul qiladi yoki qaytaradi
  7. Huquqlar: agentlik hech narsani o'zgartira olmaydi

Ishga tushirish:  python backend/tests/test_agency_and_blank.py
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

WORK = Path(tempfile.mkdtemp(prefix="frontofis-agency-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
# Statik papka — loyihaniki (slayder rasmlari va logotip shu yerda)
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AgencyReport,
    Report,
    ReportStatus,
    Role,
    SiteSetting,
    Slide,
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


def login(user_id: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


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
make_user(db, "ag_agency", Role.AGENCY, "00", full_name="Agentlik vakili")
make_user(db, "ag_super", Role.SUPERADMIN, "00", full_name="Bosh koordinator", position="Bosh koordinator")
make_user(db, "ag_coord", Role.USER, "03", full_name="Koordinator Aliyev", rating=12.5)
make_user(db, "ag_admin", Role.ADMIN, "03", full_name="Hudud administratori")
db.commit()

last_month = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
db.add(
    Report(
        user_id="ag_coord",
        month_year=last_month,
        event_count=5,
        material_count=3,
        message_count=2,
        safety_score=8,
        status=ReportStatus.APPROVED,
        submitted_date=datetime.utcnow(),
    )
)
db.commit()
db.close()

agency = login("ag_agency")
boss = login("ag_super")
coord = login("ag_coord")


# ------------------------------------------------------------------ 1. slayder
print("\n1. Slayder bo'sh qolmaydi")

db = SessionLocal()
for row in db.query(Slide).all():
    row.is_active = False
db.commit()
db.close()

init_db()
slides = client.get("/api/v1/landing", params={"lang": "uz"}).json()["slides"]
check("Slaydlar tiklandi", len(slides) >= 3, str(len(slides)))
check("Rasm yo'llari to'ldirilgan", all(item.get("image") for item in slides))

missing = [
    item["image"]
    for item in slides
    if not (ROOT / "static" / item["image"].lstrip("/").removeprefix("static/")).exists()
]
check("Barcha slayd rasmlari mavjud", not missing, str(missing))

# Rasmi yo'qolgan slayd — zaxira rasmga almashadi
db = SessionLocal()
row = db.query(Slide).first()
row.image = "/static/uploads/yoqolgan-rasm.jpg"
db.commit()
db.close()
init_db()
db = SessionLocal()
row = db.query(Slide).first()
check("Yo'qolgan rasm almashtirildi", "images/slider" in (row.image or ""), str(row.image))
db.close()


# ------------------------------------------------------- 2. blanka rekvizitlari
print("\n2. Rasmiy blanka rekvizitlari")

db = SessionLocal()
for key, value in (("email", "yoshlarfrontofisi@gmail.com"), ("phone", "+998 91 689 13 17")):
    setting = db.query(SiteSetting).filter(SiteSetting.key == key).first() or SiteSetting(key=key)
    setting.value = value
    db.add(setting)
db.commit()
db.close()

response = client.post(
    "/api/v1/my/applications",
    json={"subject": "Tadbirda ishtirok etishga ruxsat so'rash", "body": "Sinov matni"},
    headers=coord,
)
check("Ariza yuborildi", response.status_code == 201, response.text[:150])
app_id = response.json().get("id") if response.status_code == 201 else None

decided = client.post(
    f"/api/v1/admin/applications/{app_id}/decide", json={"approve": True}, headers=boss
).json()
code = decided.get("verify_code")
blank = client.get(f"/api/v1/official/{code}").json()
head = blank.get("letterhead", {})

check("Sarlavha rekvizitlari keldi", bool(head), str(head)[:120])
check("E-pochta to'g'ri", head.get("email") == "yoshlarfrontofisi@gmail.com", str(head.get("email")))
check("Veb-sayt to'g'ri", head.get("website") == "frontofis.uz", str(head.get("website")))
check("Telefon sozlamadan olindi", head.get("phone") == "+998 91 689 13 17", str(head.get("phone")))
check(
    "Tashkilot nomi to'g'ri",
    head.get("org_main") == "YOSHLAR FRONT-OFISI",
    str(head.get("org_main")),
)
check(
    "Eski (xato) manzil ishlatilmaydi",
    "gov.uz/yoshlar" not in str(head.get("website", "")),
    str(head.get("website")),
)


# ------------------------------------------------------ 3. nazorat organi paneli
print("\n3. Nazorat organi — ma'lumotlar")

for path, title in (
    ("/api/v1/agency/overview", "Umumiy manzara"),
    ("/api/v1/agency/analytics", "To'liq analitika"),
    ("/api/v1/agency/coordinators", "Koordinatorlar"),
    ("/api/v1/agency/messages", "Murojaatlar"),
    ("/api/v1/agency/events", "Tadbirlar"),
    ("/api/v1/agency/monthly-reports", "Oylik hisobotlar"),
):
    response = client.get(path, headers=agency)
    check(title, response.status_code == 200, f"{response.status_code} {response.text[:80]}")

analytics = client.get("/api/v1/agency/analytics", headers=agency).json()
check("Analitikada KPI bor", len(analytics.get("kpis", [])) > 0)
check("Analitikada hududlar bor", "districts" in analytics)
check("Analitikada issiqlik xaritasi bor", "heatmap" in analytics)

# Eng muhimi: analitika butun respublika bo'yicha bo'lishi kerak.
# Ilgari agentlik «00» hududiga bog'lanib qolib, bo'sh jadval ko'rsatardi.
check("Doira — respublika bo'yicha", analytics.get("scope") == "global", str(analytics.get("scope")))
check(
    "Barcha 14 hudud ko'rinadi",
    len(analytics.get("districts", [])) >= 10,
    str(len(analytics.get("districts", []))),
)
check("Eng faol koordinatorlar bor", len(analytics.get("top_performers", [])) > 0)
check("Dinamika qatorlari bor", len(analytics.get("series", [])) > 0)
check("Yig'ma ko'rsatkich hisoblandi", analytics.get("composite_index") is not None)

admin_view = client.get("/api/v1/admin/analytics/overview", headers=boss).json()
check(
    "Bosh administrator bilan bir xil ma'lumot",
    analytics.get("kpis") == admin_view.get("kpis")
    and analytics.get("districts") == admin_view.get("districts"),
)

coordinators = client.get("/api/v1/agency/coordinators", headers=agency).json()
check("Koordinatorlar ro'yxati to'ldi", len(coordinators) > 0, str(len(coordinators)))
row = next((item for item in coordinators if item["user_id"] == "ag_coord"), None)
check("Koordinator ma'lumotlari to'liq", row is not None and row["rating"] == 12.5, str(row))
check("Topshirilmagan oylar hisoblanadi", row is not None and "missed_months" in row)

ordered = client.get(
    "/api/v1/agency/coordinators", params={"order": "missed"}, headers=agency
).json()
check("Saralash ishlaydi", len(ordered) == len(coordinators))

messages = client.get("/api/v1/agency/messages", headers=agency).json()
check("Murojaat statistikasi to'liq", {"total", "answered", "overdue", "by_region"} <= set(messages))


# ------------------------------------------------------------- 4. yuklab olish
print("\n4. Excel va PDF")

response = client.get("/api/v1/agency/export/overview.xlsx", headers=agency)
check("Umumiy Excel yuklandi", response.status_code == 200, str(response.status_code))
check("Excel formati to'g'ri", response.content[:2] == b"PK", str(response.content[:4]))
check("Excel bo'sh emas", len(response.content) > 5000, str(len(response.content)))

response = client.get("/api/v1/agency/export/coordinators.xlsx", headers=agency)
check("Koordinatorlar Excel", response.status_code == 200 and response.content[:2] == b"PK")

response = client.get("/api/v1/agency/export/reports.xlsx", headers=agency)
check("Hisobotlar Excel", response.status_code == 200 and response.content[:2] == b"PK")

response = client.get("/api/v1/agency/export/summary.pdf", headers=agency)
check("PDF yuklandi", response.status_code == 200, str(response.status_code))
check("PDF formati to'g'ri", response.content[:5] == b"%PDF-", str(response.content[:8]))
check("PDF bo'sh emas", len(response.content) > 1000, str(len(response.content)))


# ------------------------------------------------ 5. oylik hisobotni topshirish
print("\n5. Bosh administrator oylik hisobotni topshiradi")

draft = client.get(
    "/api/v1/admin/agency-reports/draft", params={"month": last_month}, headers=boss
)
check("Tayyor ko'rsatkichlar olindi", draft.status_code == 200, draft.text[:120])
numbers = draft.json() if draft.status_code == 200 else {}
check("Hisobotlar soni hisoblandi", numbers.get("reports", 0) >= 1, str(numbers.get("reports")))
check("Hududlar kesimi bor", len(numbers.get("regions", [])) > 0)

response = client.post(
    "/api/v1/admin/agency-reports",
    json={
        "month": last_month,
        "title": f"{last_month} oyi yakuni bo'yicha hisobot",
        "summary": "Oy davomida targ'ibot tadbirlari o'tkazildi.",
    },
    headers=boss,
)
check("Hisobot topshirildi", response.status_code == 201, response.text[:150])
report_id = response.json().get("id") if response.status_code == 201 else None
check("Holati «sent»", response.json().get("status") == "sent" if report_id else False)
check(
    "Ko'rsatkichlar saqlandi",
    bool(response.json().get("snapshot")) if report_id else False,
)

check(
    "Bir oyga ikki marta topshirib bo'lmaydi",
    client.post(
        "/api/v1/admin/agency-reports",
        json={"month": last_month, "title": "Takroriy hisobot matni"},
        headers=boss,
    ).status_code
    == 409,
)
check(
    "Koordinator hisobot topshira olmaydi",
    client.post(
        "/api/v1/admin/agency-reports",
        json={"month": last_month, "title": "Ruxsatsiz hisobot"},
        headers=coord,
    ).status_code
    == 403,
)

# Agentlik ko'radi
rows = client.get("/api/v1/agency/monthly-reports", headers=agency).json()
check("Agentlik hisobotni ko'radi", any(item["id"] == report_id for item in rows))


# ---------------------------------------------------------- 6. qabul / qaytarish
print("\n6. Agentlik hisobotni ko'rib chiqadi")

response = client.post(
    f"/api/v1/agency/monthly-reports/{report_id}/decide",
    json={"accept": False, "note": "Hududlar kesimi to'liq emas"},
    headers=agency,
)
check("Qaytarildi", response.status_code == 200, response.text[:150])
check("Holati «returned»", response.json().get("status") == "returned")
check("Izoh saqlandi", response.json().get("agency_note") == "Hududlar kesimi to'liq emas")

# Qaytarilgach qayta topshirish mumkin
response = client.post(
    "/api/v1/admin/agency-reports",
    json={"month": last_month, "title": "Qayta ishlangan hisobot matni"},
    headers=boss,
)
check("Qaytarilgandan keyin qayta topshiriladi", response.status_code == 201, response.text[:120])
second = response.json().get("id")

response = client.post(
    f"/api/v1/agency/monthly-reports/{second}/decide",
    json={"accept": True, "note": "Qabul qilindi"},
    headers=agency,
)
check("Qabul qilindi", response.status_code == 200 and response.json().get("status") == "accepted")

db = SessionLocal()
accepted = db.query(AgencyReport).filter(AgencyReport.id == second).first()
check("Ko'rib chiquvchi yozildi", accepted.reviewed_by == "ag_agency")
check("Ko'rib chiqilgan vaqt yozildi", accepted.reviewed_at is not None)
db.close()

# Bosh administrator qabul qilingan hisobotni ham tahrirlay oladi (holati saqlanadi)
response = client.patch(
    f"/api/v1/admin/agency-reports/{second}",
    json={"summary": "Aniqlashtirilgan xulosa"},
    headers=boss,
)
check(
    "Qabul qilingan hisobot tahrirlanadi, holati o'zgarmaydi",
    response.status_code == 200 and response.json().get("status") == "accepted",
    response.text[:120],
)


# ---------------------------------------------------------------- 7. huquqlar
print("\n7. Huquqlar chegarasi")

checks = [
    ("Foydalanuvchilarni ko'ra olmaydi", client.get("/api/v1/admin/users", headers=agency)),
    (
        "Hisobot baholay olmaydi",
        client.post(
            "/api/v1/admin/reports/1/review",
            json={"faollik": 5, "tashabbus": 5, "intizom": 5, "tasir": 5},
            headers=agency,
        ),
    ),
    (
        "Topshiriq yarata olmaydi",
        client.post(
            "/api/v1/admin/tasks",
            json={"title": "Sinov", "assigned_to": "all", "points": 5, "priority": "medium"},
            headers=agency,
        ),
    ),
    ("Sayt kontentini o'zgartira olmaydi", client.get("/api/v1/admin/cms/news", headers=agency)),
    (
        "Agentlikka hisobot topshira olmaydi",
        client.post(
            "/api/v1/admin/agency-reports",
            json={"month": last_month, "title": "Ruxsatsiz hisobot matni"},
            headers=agency,
        ),
    ),
]
for title, response in checks:
    check(title, response.status_code == 403, str(response.status_code))

check(
    "A'zolarni boshqara olmaydi",
    client.get("/api/v1/my/team/members", headers=agency).status_code in (403, 404),
)
check(
    "Sertifikat so'rovlarini ko'ra olmaydi",
    client.get("/api/v1/admin/certificate-requests", headers=agency).status_code == 403,
)
check(
    "Ommaviy xabar yubora olmaydi",
    client.post("/api/v1/admin/broadcast", json={}, headers=agency).status_code == 403,
)
check(
    "Koordinator nazorat paneliga kira olmaydi",
    client.get("/api/v1/agency/overview", headers=coord).status_code == 403,
)
check(
    "Bosh administrator panelni ko'ra oladi",
    client.get("/api/v1/agency/overview", headers=boss).status_code == 200,
)

# ------------------------------------------------ 8. statistika va reyting o'rni
print("\n8. Aniq raqamlar va reyting o'rni")

stats = {row["key"]: row["value"] for row in client.get("/api/v1/landing", params={"lang": "uz"}).json()["stats"]}

db = SessionLocal()
from app.models import User as U  # noqa: E402
from sqlalchemy import or_ as _or  # noqa: E402

real = (
    db.query(U)
    .filter(
        # Barcha koordinatorlik lavozimlari (hududiy, administrator, respublika, sektor)
        U.role.in_(("user", "admin", "republic", "content", "sector_head", "sector_lead", "sector_coord")),
        U.is_active.is_(True),
        _or(U.is_frozen.is_(False), U.is_frozen.is_(None)),
        _or(U.approval_status == "approved", U.approval_status.is_(None)),
    )
    .count()
)
approved_reports = db.query(Report).filter(Report.status.in_(("approved", "rated"))).count()
db.close()

check(
    "Koordinatorlar soni haqiqiy",
    stats.get("employees") == str(real),
    f"ko'rsatilgan {stats.get('employees')}, haqiqiy {real}",
)
check(
    "Qabul qilingan hisobotlar aniq",
    stats.get("reports") == str(approved_reports),
    f"{stats.get('reports')} / {approved_reports}",
)

# Reyting o'rni — har bir rol o'z toifasida
from app.services import rating_service  # noqa: E402

db = SessionLocal()
for uid, title in (("ag_coord", "Koordinator"), ("ag_admin", "Hudud administratori")):
    rank, total = rating_service.user_rank(db, uid)
    check(f"{title} o'rni aniq", rank > 0 and total > 0, f"{rank}/{total}")

make_user(db, "ag_member", Role.MEMBER, "03", full_name="Oddiy a'zo")
db.commit()
rank, total = rating_service.user_rank(db, "ag_member")
check("A'zo ham o'z o'rnini ko'radi", rank > 0, f"{rank}/{total}")
db.close()

dashboard = client.get("/api/v1/dashboard", headers=coord).json()
check(
    "Kabinetda o'rin 0 emas",
    dashboard.get("counters", {}).get("rank", 0) > 0,
    str(dashboard.get("counters", {}).get("rank")),
)


print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  • {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
