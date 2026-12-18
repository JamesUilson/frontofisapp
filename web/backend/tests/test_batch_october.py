"""Oktabr yangilanishi: reyting chegarasi, muddat, rollar, ariza, agentlik.

  1. Reyting: faqat test yechib 10 balldan yuqoriga chiqib bo'lmaydi
  2. Hisobot va topshiriq bajarilsa — chegara 20 ga ochiladi
  3. Hisobot muddati: o'tgan oyni topshirib bo'lmaydi, jarima yoziladi
  4. Topshiriq rolga biriktirilsa — faqat shu roldagilarga ko'rinadi
  5. Ariza: yuborish → tasdiqlash → hujjat raqami, kod va QR tekshiruvi
  6. Agentlik paneli: ko'radi, lekin hech narsani o'zgartira olmaydi
  7. Tadbir QR kodi vaqti tugagach ishlamaydi
  8. Matbuot koordinatoriga guvohnoma beriladi
  9. Respublika tarkibidagi shaxs sahifasi ochiladi

Ishga tushirish:  python backend/tests/test_batch_october.py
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

WORK = Path(tempfile.mkdtemp(prefix="frontofis-oct-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "static" / "uploads")
os.environ["STATIC_DIR"] = str(WORK / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AttendanceEvent,
    OfficialDocument,
    Report,
    ReportStatus,
    Role,
    User,
    UserTask,
)
from app.services import card_service, rating_service, report_window  # noqa: E402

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
    row.rating = extra.pop("rating", 0)
    row.joined_date = extra.pop("joined_date", "2024-01-01")
    for key, value in extra.items():
        setattr(row, key, value)
    db.add(row)
    return row


init_db()

# Jarima qoidasini sinash uchun — boshlanish oyini o'tmishga suramiz
# (aks holda joriy sana bo'yicha hali birorta oy jarimaga tushmaydi)
from app.models import SiteSetting  # noqa: E402

_db = SessionLocal()
_row = _db.query(SiteSetting).filter(SiteSetting.key == report_window.PENALTY_FROM_KEY).first()
if _row is None:
    _row = SiteSetting(key=report_window.PENALTY_FROM_KEY)
    _db.add(_row)
_row.value = "2024-01"
_db.commit()
_db.close()

db = SessionLocal()
make_user(db, "oct_coord", Role.USER, "03", full_name="Koordinator Oktabr")
make_user(db, "oct_coord2", Role.USER, "03", full_name="Ikkinchi koordinator")
make_user(db, "oct_press", Role.CONTENT, "00", full_name="Umurzakova Samira")
make_user(db, "oct_admin", Role.ADMIN, "03", full_name="Hudud administratori")
make_user(db, "oct_super", Role.SUPERADMIN, "00", full_name="Bosh koordinator", position="Bosh koordinator")
make_user(db, "oct_agency", Role.AGENCY, "00", full_name="Agentlik vakili")
db.commit()
press_db_id = db.query(User).filter(User.user_id == "oct_press").first().id
db.close()

coord = login("oct_coord")
coord2 = login("oct_coord2")
press = login("oct_press")
admin = login("oct_admin")
boss = login("oct_super")
agency = login("oct_agency")


# ------------------------------------------------- 1. reyting chegarasi
print("\n1. Reyting chegarasi — testlar bilan 20 ball olib bo'lmaydi")

db = SessionLocal()
user = db.query(User).filter(User.user_id == "oct_coord").first()
info = rating_service.rating_cap(db, user)
check("Hisobot yo'q — chegara 10", info["cap"] == 10.0, str(info))
check("Hisobot bonusi 0", info["report_bonus"] == 0.0)

# 40 ta a'lo test yechamiz — chegaradan oshmasligi kerak
for index in range(40):
    rating_service.award(db, "oct_coord", points=5, source_type="quiz", source_id=f"q{index}")
db.refresh(user)
check("Faqat testlar bilan 10 balldan oshmadi", user.rating <= 10.0, str(user.rating))
db.close()

response = client.get("/api/v1/rating", headers=coord)
check("Chegara reyting sahifasida ko'rinadi", response.status_code == 200)
body = response.json()
check("cap = 10", body.get("cap") == 10.0, str(body.get("cap")))
check("Izoh berilgan", bool(body.get("cap_hint")), str(body.get("cap_hint")))

# Hisobotlar topshirilsa — chegara ko'tariladi
db = SessionLocal()
months = rating_service.required_months(db.query(User).filter(User.user_id == "oct_coord").first())
for month in months:
    db.add(
        Report(
            user_id="oct_coord",
            month_year=month,
            event_count=3,
            status=ReportStatus.APPROVED,
            submitted_date=datetime.utcnow(),
        )
    )
db.commit()
user = db.query(User).filter(User.user_id == "oct_coord").first()
info = rating_service.rating_cap(db, user)
check("Hisobotlar bilan chegara 15", info["cap"] == 15.0, str(info))

# Topshiriq ham bajarilsa — chegara 20 ga ochiladi
db.add(
    UserTask(
        task_id="OCT-DONE-1",
        title="Bajarilgan topshiriq",
        assigned_to="oct_coord",
        assigned_by="oct_admin",
        points=5,
        priority="medium",
        status="completed",
        completed_by="oct_coord",
        completed_at=datetime.utcnow(),
        created_at=datetime.utcnow(),
    )
)
db.commit()
info = rating_service.rating_cap(db, user)
check("Hisobot + topshiriq bilan chegara 20", info["cap"] == 20.0, str(info))

for index in range(40):
    rating_service.award(db, "oct_coord", points=5, source_type="quiz", source_id=f"q2-{index}")
db.refresh(user)
check("Chegara ochilgach ball o'sdi", user.rating > 10.0, str(user.rating))
db.close()


# --------------------------------------------------------- 2. hisobot muddati
print("\n2. Hisobot muddati")

today = date.today()
current = today.strftime("%Y-%m")
old_month = "2025-01"

allowed, _ = report_window.can_submit(current, today)
check("Joriy oy ochiq", allowed)
allowed, message = report_window.can_submit(old_month, today)
check("Eski oy yopiq", not allowed, message)

response = client.post(
    "/api/v1/reports",
    json={"month_year": old_month, "event_count": 1, "material_count": 1, "message_count": 1, "safety_score": 5},
    headers=coord2,
)
check("Eski oy hisoboti qabul qilinmaydi", response.status_code == 400, response.text[:120])

available = client.get("/api/v1/reports/available-months", headers=coord2).json()
check("Mavjud oylar ro'yxatida eski oy yo'q", old_month not in available, str(available[:3]))

# Jarima
db = SessionLocal()
user2 = db.query(User).filter(User.user_id == "oct_coord2").first()
before = float(user2.rating or 0)
missed = report_window.missed_months(db, user2)
check("Topshirilmagan oylar aniqlandi", len(missed) > 0, str(missed))
applied = report_window.apply_penalties(db, user2)
db.refresh(user2)
check("Jarima yozildi", len(applied) > 0, str(applied))
# Takroriy chaqiruv qo'shimcha jarima bermaydi
after_first = float(user2.rating or 0)
report_window.apply_penalties(db, user2)
db.refresh(user2)
check("Jarima ikki marta yozilmaydi", float(user2.rating or 0) == after_first)
db.close()

stats = client.get("/api/v1/reports/stats", headers=coord2).json()
check("Statistikada topshirilmagan oylar bor", len(stats.get("missed_months", [])) > 0)
check("Muddat ko'rsatilgan", bool(stats.get("next_deadline")), str(stats.get("next_deadline")))


# ------------------------------------------------- 3. rol bo'yicha topshiriq
print("\n3. Topshiriqni rol bo'yicha biriktirish")

response = client.post(
    "/api/v1/admin/tasks",
    json={
        "title": "Matbuot uchun topshiriq",
        "assigned_to": "role:content",
        "points": 5,
        "priority": "medium",
    },
    headers=boss,
)
check("Rolga topshiriq berildi", response.status_code == 201, response.text[:150])
role_task = response.json().get("task_id") if response.status_code == 201 else None
check(
    "Nomi tushunarli",
    response.json().get("assigned_to_label") == "Matbuot xizmati"
    if response.status_code == 201
    else False,
    str(response.json().get("assigned_to_label")),
)

def task_ids(payload) -> set[str]:
    rows = payload.get("items", []) if isinstance(payload, dict) else payload
    return {item["task_id"] for item in rows}


press_tasks = task_ids(client.get("/api/v1/tasks", headers=press).json())
check("Matbuot koordinatorida ko'rinadi", role_task in press_tasks, str(sorted(press_tasks)[:3]))
coord_tasks = task_ids(client.get("/api/v1/tasks", headers=coord).json())
check("Oddiy koordinatorda ko'rinmaydi", role_task not in coord_tasks)

response = client.post(
    "/api/v1/admin/tasks",
    json={"title": "Hududiy adminlarga", "assigned_to": "role:admin", "points": 3, "priority": "medium"},
    headers=admin,
)
check(
    "Hudud admini boshqa rolga topshiriq bera olmaydi",
    response.status_code == 403,
    str(response.status_code),
)


# ------------------------------------------------------------ 4. ariza
print("\n4. Ariza va rasmiy hujjat")

response = client.post(
    "/api/v1/my/applications",
    json={
        "kind": "ariza",
        "subject": "Targ'ibot tadbirida ishtirok etishga ruxsat so'rash",
        "body": "Toshkent viloyatida o'tkaziladigan tadbirda ishtirok etishim uchun ruxsat berishingizni so'rayman.",
        "recipient": "Yoshlar ishlari agentligi",
    },
    headers=coord,
)
check("Ariza yuborildi", response.status_code == 201, response.text[:150])
app_id = response.json().get("id") if response.status_code == 201 else None
check("Boshida raqam yo'q", response.json().get("doc_number") is None if app_id else False)

mine = client.get("/api/v1/my/applications", headers=coord).json()
check("O'z arizalarida ko'rinadi", any(item["id"] == app_id for item in mine))

pending = client.get("/api/v1/admin/applications", params={"status": "pending"}, headers=boss).json()
check("Bosh koordinator ro'yxatda ko'radi", any(item["id"] == app_id for item in pending))

response = client.post(
    f"/api/v1/admin/applications/{app_id}/decide",
    json={"approve": False, "note": "Sana aniq emas"},
    headers=admin,
)
check("Hudud admini tasdiqlay olmaydi", response.status_code == 403, str(response.status_code))

response = client.post(
    f"/api/v1/admin/applications/{app_id}/decide",
    json={"approve": True},
    headers=boss,
)
check("Tasdiqlandi", response.status_code == 200, response.text[:150])
doc = response.json() if response.status_code == 200 else {}
check("Hujjat raqami berildi", bool(doc.get("doc_number")), str(doc.get("doc_number")))
check(
    "Raqam ijro.gov.uz tartibida",
    str(doc.get("doc_number", "")).startswith("4-10-21-"),
    str(doc.get("doc_number")),
)
check(
    "Tasdiq kodi «VD» bilan",
    str(doc.get("verify_code", "")).startswith("VD") and len(doc.get("verify_code", "")) == 10,
    str(doc.get("verify_code")),
)
check("Imzolagan rahbar ko'rsatilgan", doc.get("signed_name") == "Bosh koordinator")

code = doc.get("verify_code")
if code:
    public = client.get(f"/api/v1/official/{code}")
    check("Blanka ochiq ko'rinadi", public.status_code == 200, public.text[:120])
    verify = client.get(f"/api/v1/verify/{code}")
    check("QR kod bo'yicha tekshiriladi", verify.status_code == 200, verify.text[:120])
    check("Tekshiruv «haqiqiy» deydi", verify.json().get("valid") is True, verify.text[:150])
    check("Turi — hujjat", verify.json().get("kind") == "document")

# Ikkinchi ariza — raqam ketma-ket o'sadi
client.post(
    "/api/v1/my/applications",
    json={"subject": "Ikkinchi ariza matni", "body": "Sinov"},
    headers=coord,
)
pending = client.get("/api/v1/admin/applications", params={"status": "pending"}, headers=boss).json()
second = pending[0]["id"] if pending else None
if second:
    doc2 = client.post(
        f"/api/v1/admin/applications/{second}/decide", json={"approve": True}, headers=boss
    ).json()
    check(
        "Raqamlar takrorlanmaydi",
        doc2.get("doc_number") != doc.get("doc_number"),
        f"{doc.get('doc_number')} / {doc2.get('doc_number')}",
    )


# --------------------------------------------------------- 5. agentlik paneli
print("\n5. Nazorat organi paneli")

response = client.get("/api/v1/agency/overview", headers=agency)
check("Agentlik umumiy manzarani ko'radi", response.status_code == 200, response.text[:150])
data = response.json() if response.status_code == 200 else {}
check("KPI lar bor", len(data.get("kpis", [])) >= 8, str(len(data.get("kpis", []))))
check("Hududlar kesimi bor", len(data.get("regions", [])) > 0)
check("Yo'nalishlar bor", len(data.get("directions", [])) >= 6)
check("Oylik dinamika bor", len(data.get("months", [])) == 6)

response = client.get("/api/v1/agency/reports", headers=agency)
check("Hisobotlar ro'yxatini ko'radi", response.status_code == 200, response.text[:120])

response = client.get("/api/v1/agency/status", headers=agency)
check("Topshirish holati ko'rinadi", response.status_code == 200)

check(
    "Oddiy koordinator panelga kira olmaydi",
    client.get("/api/v1/agency/overview", headers=coord).status_code == 403,
)
check(
    "Agentlik foydalanuvchini o'zgartira olmaydi",
    client.get("/api/v1/admin/users", headers=agency).status_code == 403,
)
check(
    "Agentlik hisobot baholay olmaydi",
    client.post(
        "/api/v1/admin/reports/1/review",
        json={"faollik": 5, "tashabbus": 5, "intizom": 5, "tasir": 5},
        headers=agency,
    ).status_code
    == 403,
)
check("Bosh administrator ham ko'ra oladi", client.get("/api/v1/agency/overview", headers=boss).status_code == 200)


# --------------------------------------------------- 6. tadbir QR vaqti
print("\n6. Tadbir QR kodi vaqt bilan cheklanadi")

db = SessionLocal()
now = datetime.utcnow()
past = AttendanceEvent(
    code="OCTPAST",
    secret="s" * 16,
    title="Tugagan tadbir",
    created_by="oct_admin",
    region_code="03",
    starts_at=now - timedelta(hours=5),
    ends_at=now - timedelta(hours=2),
    points=2,
    is_open=True,
)
future = AttendanceEvent(
    code="OCTFUT",
    secret="f" * 16,
    title="Kelgusi tadbir",
    created_by="oct_admin",
    region_code="03",
    starts_at=now + timedelta(days=2),
    ends_at=now + timedelta(days=2, hours=3),
    points=2,
    is_open=True,
)
live = AttendanceEvent(
    code="OCTLIVE",
    secret="l" * 16,
    title="Hozirgi tadbir",
    created_by="oct_admin",
    region_code="03",
    starts_at=now - timedelta(minutes=30),
    ends_at=now + timedelta(hours=2),
    points=2,
    is_open=True,
)
db.add_all([past, future, live])
db.commit()

from app.api.v1.attendance import event_window  # noqa: E402

state, note = event_window(past)
check("Tugagan tadbir «closed»", state == "closed", f"{state} — {note}")
state, note = event_window(future)
check("Kelgusi tadbir «upcoming»", state == "upcoming", f"{state} — {note}")
state, _ = event_window(live)
check("Davom etayotgan tadbir «open»", state == "open", state)
db.close()

response = client.get("/api/v1/attendance/events/OCTPAST/qr", headers=admin)
check("Tugagan tadbirga QR berilmaydi", response.status_code == 409, response.text[:120])
response = client.get("/api/v1/attendance/events/OCTFUT/qr", headers=admin)
check("Boshlanmagan tadbirga QR berilmaydi", response.status_code == 409, response.text[:120])
response = client.get("/api/v1/attendance/events/OCTLIVE/qr", headers=admin)
check("Davom etayotgan tadbirga QR beriladi", response.status_code == 200, response.text[:120])

response = client.post(
    "/api/v1/attendance/join", json={"code": "OCTPAST"}, headers=coord
)
check(
    "Tugagan tadbirga kod bilan ham qo'shilib bo'lmaydi",
    response.status_code == 200 and response.json().get("ok") is not True,
    response.text[:150],
)


# ------------------------------------------- 7. guvohnoma va respublika tarkibi
print("\n7. Guvohnoma va respublika tarkibi")

db = SessionLocal()
press_user = db.query(User).filter(User.user_id == "oct_press").first()
check("Matbuot koordinatoriga guvohnoma beriladi", card_service.eligible(press_user))
card = card_service.ensure_card(db, press_user)
check("Guvohnoma rasmiylashtirildi", card is not None)
check(
    "Lavozim to'g'ri",
    card_service.position_of(press_user) == "Matbuot xizmati koordinatori",
    card_service.position_of(press_user),
)
db.close()

profile = client.get("/api/v1/me/bot-profile", headers=press)
check("Kabinetda guvohnoma ko'rinadi", profile.status_code == 200, profile.text[:150])
check(
    "Guvohnoma ma'lumotlari to'liq",
    bool(profile.json().get("card")) if profile.status_code == 200 else False,
    profile.text[:200],
)

detail = client.get(f"/api/v1/members/{press_db_id}")
check("Respublika tarkibidagi shaxs sahifasi ochiladi", detail.status_code == 200, detail.text[:150])
check(
    "Ismi ko'rinadi",
    detail.json().get("full_name") == "Umurzakova Samira" if detail.status_code == 200 else False,
    detail.text[:150],
)


# ------------------------------------------------- 8. admin nomidan hisobot
print("\n8. «E'tibor talab qiladi» — admin hisobot kiritadi")

db = SessionLocal()
user2 = db.query(User).filter(User.user_id == "oct_coord2").first()
target_month = report_window.missed_months(db, user2)[0]
db.close()

response = client.post(
    "/api/v1/admin/reports/on-behalf",
    json={
        "user_id": "oct_coord2",
        "month_year": target_month,
        "event_count": 2,
        "material_count": 1,
        "message_count": 0,
        "safety_score": 7,
        "description": "Administrator tomonidan kiritildi",
    },
    headers=admin,
)
check("Admin koordinator nomidan hisobot kiritdi", response.status_code == 201, response.text[:150])

db = SessionLocal()
user2 = db.query(User).filter(User.user_id == "oct_coord2").first()
check(
    "Oy endi topshirilmaganlar ichida yo'q",
    target_month not in report_window.missed_months(db, user2),
)
db.close()

analytics = client.get("/api/v1/admin/analytics/overview", headers=boss)
check("Analitika ochiladi", analytics.status_code == 200, analytics.text[:120])
rows = analytics.json().get("needs_attention", []) if analytics.status_code == 200 else []
check(
    "«E'tibor» ro'yxatida topshirilmagan oylar ko'rsatiladi",
    all("missed_months" in row for row in rows),
)

print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  • {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
