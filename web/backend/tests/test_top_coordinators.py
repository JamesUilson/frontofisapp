"""Oyning eng faol koordinatorlari va nazorat organiga hisobotni tahrirlash.

  1. Reyting: oy ballari bo'yicha tartib, faqat faol hududiy koordinatorlar
  2. Shablonga 10 nafar, qolganlari nomzodlar ro'yxatida
  3. Rasm bor-yo'qligi aniqlanadi, rasmsizlarga eslatma yuboriladi
  4. Huquqlar: faqat matbuot koordinatori va bosh administrator
  5. Bosh administrator agentlikka yuborilgan hisobotni tahrirlaydi,
     faylni almashtiradi / olib tashlaydi va o'chiradi

Ishga tushirish:  python backend/tests/test_top_coordinators.py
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

WORK = Path(tempfile.mkdtemp(prefix="frontofis-top-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AgencyReport,
    Notification,
    Rating,
    RatingHistory,
    Report,
    ReportStatus,
    Role,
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
    row.is_frozen = False
    row.approval_status = "approved"
    row.joined_date = "2024-01-01"
    for key, value in extra.items():
        setattr(row, key, value)
    db.add(row)
    return row


init_db()

MONTH = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
IN_MONTH = datetime.strptime(MONTH + "-15", "%Y-%m-%d")
OUTSIDE = IN_MONTH - timedelta(days=60)

db = SessionLocal()
# Sinov uchun bazadagi boshqa koordinatorlarni chetga olamiz — natija aniq bo'lsin
db.query(User).filter(User.role == Role.USER).update({User.is_active: False})
make_user(db, "tp_content", Role.CONTENT, "00", full_name="Matbuot koordinatori")
make_user(db, "tp_super", Role.SUPERADMIN, "00", full_name="Bosh administrator")
make_user(db, "tp_admin", Role.ADMIN, "03", full_name="Hudud administratori")
make_user(db, "tp_agency", Role.AGENCY, "00", full_name="Agentlik vakili")

# 12 nafar faol koordinator: tp_c01 eng ko'p, tp_c12 eng kam ball
for index in range(1, 13):
    uid = f"tp_c{index:02d}"
    make_user(db, uid, Role.USER, f"{(index % 14) + 1:02d}", full_name=f"Koordinator {index:02d} Testov", rating=5)
db.commit()
for index in range(1, 13):
    db.add(
        RatingHistory(
            user_id=f"tp_c{index:02d}", points=30 - index * 2, source_type="report", created_at=IN_MONTH
        )
    )
# Boshqa oydagi katta ball hisobga olinmasligi kerak
db.add(RatingHistory(user_id="tp_c12", points=500, source_type="task", created_at=OUTSIDE))

# Teng ball: tp_c05 va tp_tie — hisobot bahosi yuqorisi oldinda turadi
make_user(db, "tp_tie", Role.USER, "05", full_name="Teng Ballik", rating=1)
db.commit()
db.add(RatingHistory(user_id="tp_tie", points=20, source_type="report", created_at=IN_MONTH))
report = Report(
    user_id="tp_tie", month_year=MONTH, status=ReportStatus.APPROVED, submitted_date=IN_MONTH
)
db.add(report)
db.commit()
db.add(Rating(report_id=report.id, faollik=5, tashabbus=5, intizom=5, tasir=5, total=20))

# Muzlatilgan va tasdiqlanmagan koordinatorlar ro'yxatga tushmaydi
make_user(db, "tp_frozen", Role.USER, "03", full_name="Muzlatilgan", is_frozen=True)
make_user(db, "tp_pending", Role.USER, "03", full_name="Kutilmoqda", approval_status="pending")
db.commit()
for uid in ("tp_frozen", "tp_pending"):
    db.add(RatingHistory(user_id=uid, points=999, source_type="report", created_at=IN_MONTH))
db.commit()

# tp_c01 ning profil rasmi bor
photos = settings.UPLOAD_DIR / "photos"
photos.mkdir(parents=True, exist_ok=True)
(photos / "tp_c01.jpg").write_bytes(b"\xff\xd8\xff\xe0fake-jpeg")
db.close()

content = login("tp_content")
boss = login("tp_super")
admin = login("tp_admin")
coord = login("tp_c01")
agency = login("tp_agency")


# ------------------------------------------------------------------ 1. reyting
print("1. Oy bo'yicha reyting")

response = client.get("/api/v1/admin/top-coordinators", params={"month": MONTH}, headers=content)
check("Matbuot koordinatori ochadi", response.status_code == 200, response.text[:150])
data = response.json() if response.status_code == 200 else {}
items = data.get("items", [])
ids = [row["user_id"] for row in items]

check("Shablonda aynan 10 nafar", len(items) == 10, str(len(items)))
check("Birinchi o'rinda eng ko'p ball olgan", ids[:1] == ["tp_c01"], str(ids[:3]))
check("Tartib kamayib boradi", [row["month_points"] for row in items] == sorted(
    [row["month_points"] for row in items], reverse=True
))
check("Boshqa oy ballari hisobga olinmaydi", "tp_c12" not in ids, str(ids))
check("O'rin raqamlari 1 dan boshlanadi", [row["rank"] for row in items] == list(range(1, 11)))
check("Muzlatilgan koordinator kirmaydi", "tp_frozen" not in [r["user_id"] for r in data.get("candidates", [])])
check("Tasdiqlanmagan koordinator kirmaydi", "tp_pending" not in [r["user_id"] for r in data.get("candidates", [])])
check("Hudud administratori kirmaydi", "tp_admin" not in [r["user_id"] for r in data.get("candidates", [])])

position = {uid: index for index, uid in enumerate(ids)}
check(
    "Teng ballda hisobot bahosi yuqorisi oldinda",
    "tp_tie" in position and "tp_c05" in position and position["tp_tie"] < position["tp_c05"],
    str(ids),
)
tie = next((row for row in items if row["user_id"] == "tp_tie"), {})
check("Hisobot bahosi qaytariladi", tie.get("report_score") == 20 and tie.get("report_done") is True)

check("Oy nomi o'zbekcha", data.get("month_label") in (
    "yanvar", "fevral", "mart", "aprel", "may", "iyun",
    "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
))
check("Nomzodlar ro'yxati to'liq", len(data.get("candidates", [])) == 13, str(len(data.get("candidates", []))))
check("Hudud nomi qo'shilgan", all(row.get("region") for row in items))


# ------------------------------------------------------------------ 2. rasmlar
print("\n2. Rasm va eslatma")

first = items[0] if items else {}
check("Rasmi bor koordinatorda manzil qaytadi", (first.get("photo_url") or "").startswith("/static/uploads/photos/tp_c01.jpg"))
missing = [row["user_id"] for row in items if not row["photo_url"]]
check("Rasmsizlar soni to'g'ri", data.get("missing_photos") == len(missing) == 9, str(data.get("missing_photos")))

response = client.post(
    "/api/v1/admin/top-coordinators/remind-photo", json={"user_ids": missing[:3]}, headers=content
)
check("Eslatma yuborildi", response.status_code == 200 and response.json().get("sent") == 3, response.text[:120])
db = SessionLocal()
notes = db.query(Notification).filter(
    Notification.user_id.in_(missing[:3]), Notification.link == "/cabinet/profile"
).count()
db.close()
check("Koordinatorlarga bildirishnoma tushdi", notes == 3, str(notes))

check(
    "Bo'sh ro'yxat bilan eslatma yuborilmaydi",
    client.post("/api/v1/admin/top-coordinators/remind-photo", json={"user_ids": []}, headers=content).status_code == 422,
)
check(
    "Noto'g'ri oy formati rad etiladi",
    client.get("/api/v1/admin/top-coordinators", params={"month": "2026-13x"}, headers=content).status_code == 422,
)
response = client.get("/api/v1/admin/top-coordinators", headers=content)
check("Oy ko'rsatilmasa o'tgan oy olinadi", response.status_code == 200 and response.json().get("month") == MONTH)


# ------------------------------------------------------------------ 3. huquqlar
print("\n3. Huquqlar")

check("Bosh administrator ochadi", client.get("/api/v1/admin/top-coordinators", headers=boss).status_code == 200)
check("Hudud administratori ocholmaydi", client.get("/api/v1/admin/top-coordinators", headers=admin).status_code == 403)
check("Koordinator ocholmaydi", client.get("/api/v1/admin/top-coordinators", headers=coord).status_code == 403)
check("Agentlik ocholmaydi", client.get("/api/v1/admin/top-coordinators", headers=agency).status_code == 403)
check(
    "Koordinator eslatma yubora olmaydi",
    client.post("/api/v1/admin/top-coordinators/remind-photo", json={"user_ids": ["tp_c02"]}, headers=coord).status_code == 403,
)


# --------------------------------------------- 4. agentlik hisobotini tahrirlash
print("\n4. Nazorat organiga yuborilgan hisobotni tahrirlash")

db = SessionLocal()
db.query(AgencyReport).delete()
db.commit()
db.close()

response = client.post(
    "/api/v1/admin/agency-reports",
    json={"month": MONTH, "title": "Oylik hisobot sinovi", "file_path": "/static/uploads/eski.pdf"},
    headers=boss,
)
check("Hisobot yuborildi", response.status_code == 201, response.text[:150])
rid = response.json().get("id")

response = client.patch(
    f"/api/v1/admin/agency-reports/{rid}",
    json={"title": "Yangilangan sarlavha", "file_path": "/static/uploads/yangi.pdf"},
    headers=boss,
)
check("Sarlavha va fayl almashtirildi", response.status_code == 200, response.text[:150])
body = response.json() if response.status_code == 200 else {}
check("Yangi sarlavha saqlandi", body.get("title") == "Yangilangan sarlavha")
check("Yangi fayl saqlandi", body.get("file_path") == "/static/uploads/yangi.pdf")
check("Xulosa tegilmagan", body.get("summary") is None)

response = client.patch(f"/api/v1/admin/agency-reports/{rid}", json={"file_path": None}, headers=boss)
check("Fayl olib tashlandi", response.status_code == 200 and response.json().get("file_path") is None)
check("Sarlavha saqlanib qoldi", response.json().get("title") == "Yangilangan sarlavha")

check(
    "Tashqi fayl manzili rad etiladi",
    client.patch(f"/api/v1/admin/agency-reports/{rid}", json={"file_path": "https://evil.example/x.pdf"}, headers=boss).status_code == 400,
)
check(
    "Juda qisqa sarlavha rad etiladi",
    client.patch(f"/api/v1/admin/agency-reports/{rid}", json={"title": "abc"}, headers=boss).status_code == 422,
)
check(
    "Bo'sh so'rov rad etiladi",
    client.patch(f"/api/v1/admin/agency-reports/{rid}", json={}, headers=boss).status_code == 400,
)
check(
    "Mavjud bo'lmagan hisobot — 404",
    client.patch("/api/v1/admin/agency-reports/999999", json={"title": "Yangi sarlavha"}, headers=boss).status_code == 404,
)

db = SessionLocal()
told = db.query(Notification).filter(
    Notification.user_id == "tp_agency", Notification.title == "Hisobot yangilandi"
).count()
db.close()
check("Agentlik o'zgarishdan xabardor", told >= 2, str(told))

# Qaytarilgan hisobot tahrirlangach qayta yuboriladi
client.post(f"/api/v1/agency/monthly-reports/{rid}/decide", json={"accept": False, "note": "Fayl yo'q"}, headers=agency)
response = client.patch(
    f"/api/v1/admin/agency-reports/{rid}", json={"file_path": "/static/uploads/tuzatilgan.pdf"}, headers=boss
)
check("Qaytarilgan hisobot tahrirlandi", response.status_code == 200)
check("Holati yana «sent»", response.json().get("status") == "sent", str(response.json().get("status")))
check("Agentlik izohi saqlanib qoldi", response.json().get("agency_note") == "Fayl yo'q")

# Qabul qilingan hisobotni ham o'chirish mumkin
client.post(f"/api/v1/agency/monthly-reports/{rid}/decide", json={"accept": True}, headers=agency)
check(
    "Agentlik tahrirlay olmaydi",
    client.patch(f"/api/v1/admin/agency-reports/{rid}", json={"title": "Agentlik o'zgartirdi"}, headers=agency).status_code == 403,
)
check(
    "Matbuot koordinatori tahrirlay olmaydi",
    client.patch(f"/api/v1/admin/agency-reports/{rid}", json={"title": "Matbuot o'zgartirdi"}, headers=content).status_code == 403,
)
check(
    "Agentlik o'chira olmaydi",
    client.delete(f"/api/v1/admin/agency-reports/{rid}", headers=agency).status_code == 403,
)
response = client.delete(f"/api/v1/admin/agency-reports/{rid}", headers=boss)
check("Qabul qilingan hisobot o'chirildi", response.status_code == 200, response.text[:120])
db = SessionLocal()
check("Bazadan o'chdi", db.query(AgencyReport).filter(AgencyReport.id == rid).first() is None)
gone = db.query(Notification).filter(
    Notification.user_id == "tp_agency", Notification.title == "Hisobot o'chirildi"
).count()
db.close()
check("Agentlikka o'chirilgani haqida xabar", gone == 1, str(gone))

response = client.post(
    "/api/v1/admin/agency-reports", json={"month": MONTH, "title": "O'chirilgandan keyin yangi"}, headers=boss
)
check("O'chirilgach shu oyga qayta yuborish mumkin", response.status_code == 201, response.text[:120])


# ------------------------------------------------------------------ yakun
print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  - {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
