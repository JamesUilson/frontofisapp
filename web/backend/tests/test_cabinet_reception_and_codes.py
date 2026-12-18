"""So'nggi beshta muammo bo'yicha tekshiruv.

  1. Koordinator o'z lavozimini o'zgartira olmaydi
  2. Murojaat shaxsiy kabinetda ko'rinadi va javob beriladi; admin panel
     kimga yuborilgani va qanday javob berilganini ko'rsatadi; bildirishnoma keladi
  3. Botdan kiritilgan tadbir kodi saytda ham ishlaydi
  4. Guvohnoma raqami — foydalanuvchining logini
  5. Botdan olingan sertifikatlar har kimning profilida ko'rinadi
     (Telegram bog'lanmagan, faqat telefon raqami mos kelsa ham)

Ishga tushirish:  python backend/tests/test_cabinet_reception_and_codes.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-recep-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

INTERNAL_TOKEN = "test-internal-token-54321"
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["INTERNAL_TOKEN"] = INTERNAL_TOKEN
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AttendanceEvent,
    ContactMessage,
    MemberCard,
    Notification,
    Role,
    User,
)
from app.services import card_service  # noqa: E402

client = TestClient(app)
PASSWORD = "Test!12345"
HEAD = {"X-Internal-Token": INTERNAL_TOKEN}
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


def make_user(db, user_id: str, role: str, district: str | None, **kwargs) -> User:
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = kwargs.pop("full_name", f"Familiya {user_id} Otasi")
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.must_change_password = False
    row.failed_attempts = 0
    row.locked_until = None
    row.approval_status = "approved"
    row.is_frozen = False
    for key, value in kwargs.items():
        setattr(row, key, value)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def login(user_id: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert res.status_code == 200, res.text[:200]
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


print("\n=== Tayyorgarlik ===")
init_db()
db = SessionLocal()
coord = make_user(
    db,
    "1111",
    Role.USER,
    "03",
    full_name="Tojiddinova Sevinchoy Baxtiyor qizi",
    position="Koordinator",
    phone="+998901234567",
)
coord_db_id = coord.id
make_user(db, "r_admin03", Role.ADMIN, "03")
make_user(db, "r_super", Role.SUPERADMIN, "01")
db.close()

coord_h = login("1111")
admin_h = login("r_admin03")
super_h = login("r_super")
print(f"  Test bazasi: {DB}")

# ---------------------------------------------------------------- 1-muammo
print("\n=== 1. Lavozimni koordinator o'zgartira olmaydi ===")
res = client.put(
    "/api/v1/profile",
    headers=coord_h,
    json={"position": "Bosh koordinator", "organization": "Front-ofis"},
)
check("Profil saqlandi", res.status_code == 200, res.text[:150])
check("Lavozim o'zgarmadi", res.json().get("position") == "Koordinator", res.text[:150])
check("Boshqa maydon saqlandi", res.json().get("organization") == "Front-ofis", res.text[:150])

res = client.put(
    "/api/v1/admin/users/1111", headers=super_h, json={"position": "Bosh koordinator"}
)
check("Administrator o'zgartira oladi", res.status_code == 200, res.text[:150])
db = SessionLocal()
check(
    "Bazada yangi lavozim turibdi",
    (db.query(User).filter(User.user_id == "1111").first().position) == "Bosh koordinator",
)
db.close()

# ---------------------------------------------------------------- 2-muammo
print("\n=== 2. Murojaat kabinetda: ko'rish va javob berish ===")
res = client.post(
    "/api/v1/reception",
    json={
        "full_name": "Fuqaro Anvar Akmal o'g'li",
        "phone": "+998907778899",
        "member_id": coord_db_id,
        "subject": "Ish bilan ta'minlash",
        "message": "Front-ofisda ish o'rinlari haqida ma'lumot bering.",
    },
)
check("Murojaat yuborildi", res.status_code == 201, res.text[:200])
ticket = res.json().get("ticket", "")
check("Ticket raqami berildi", bool(ticket), res.text[:150])

db = SessionLocal()
row = db.query(ContactMessage).filter(ContactMessage.ticket == ticket).first()
check("Murojaat koordinatorga biriktirildi", row is not None and row.assigned_to == "1111",
      str(row.assigned_to if row else None))
notif = (
    db.query(Notification)
    .filter(Notification.user_id == "1111", Notification.link == "/cabinet/reception")
    .count()
)
check("Koordinatorga bildirishnoma keldi", notif >= 1, str(notif))
# Yangi qoida: murojaat aniq koordinatorga yozilgan bo'lsa — faqat o'shanga
# boradi (hudud administratori uni admin panelda baribir ko'radi)
admin_notif = (
    db.query(Notification)
    .filter(Notification.user_id == "r_admin03", Notification.link == "/admin/reception")
    .count()
)
check("Hudud administratoriga ortiqcha xabar ketmadi", admin_notif == 0, str(admin_notif))
db.close()

res = client.get("/api/v1/me/reception", headers=coord_h)
check("Kabinetda murojaatlar ro'yxati ochildi", res.status_code == 200, res.text[:150])
items = res.json().get("items", []) if res.status_code == 200 else []
mine = [row for row in items if row["ticket"] == ticket]
check("O'ziga kelgan murojaat ko'rinadi", len(mine) == 1, str(len(mine)))
message_id = mine[0]["id"] if mine else 0
check("Muddat ko'rsatilgan", bool(mine and mine[0].get("due_at")), str(mine[:1])[:150])

res = client.get("/api/v1/me/reception/count", headers=coord_h)
check("Javob kutayotganlar soni", res.json().get("count", 0) >= 1, res.text[:120])

res = client.post(
    f"/api/v1/me/reception/{message_id}/answer",
    headers=coord_h,
    json={"answer": "Bo'sh ish o'rinlari ro'yxati front-ofis saytida e'lon qilinadi."},
)
check("Koordinator javob yozdi", res.status_code == 200, res.text[:200])
check("Holati «answered»", res.json().get("status") == "answered", res.text[:150])

res = client.get("/api/v1/me/reception?status=open", headers=coord_h)
check(
    "Javob berilgach ochiqlardan chiqdi",
    all(row["ticket"] != ticket for row in res.json().get("items", [])),
    res.text[:150],
)

# Boshqa koordinatorning murojaatiga tegib bo'lmaydi
db = SessionLocal()
make_user(db, "2222", Role.USER, "07")
db.close()
other_h = login("2222")
res = client.get("/api/v1/me/reception", headers=other_h)
check(
    "Begona murojaat ko'rinmaydi",
    all(row["ticket"] != ticket for row in res.json().get("items", [])),
    res.text[:150],
)
res = client.post(
    f"/api/v1/me/reception/{message_id}/answer",
    headers=other_h,
    json={"answer": "Begona javob"},
)
check("Begona javob bera olmaydi (404)", res.status_code == 404, str(res.status_code))

print("\n=== 2b. Admin panel: kimga yuborilgan va javobi ===")
res = client.get(f"/api/v1/admin/reception?q={ticket}", headers=admin_h)
check("Admin ro'yxati ochildi", res.status_code == 200, res.text[:150])
rows = [row for row in res.json().get("items", []) if row["ticket"] == ticket]
check("Murojaat admin panelda bor", len(rows) == 1, str(len(rows)))
if rows:
    row = rows[0]
    check("Kimga yuborilgani ko'rinadi", row.get("assigned_to") == "1111", str(row.get("assigned_to")))
    check(
        "Biriktirilgan koordinator ismi bilan",
        (row.get("assigned_name") or "").startswith("Tojiddinova"),
        str(row.get("assigned_name")),
    )
    check("Javob matni ko'rinadi", bool(row.get("answer")), str(row.get("answer"))[:80])
    check(
        "Javob bergan xodim ismi ko'rinadi",
        (row.get("answered_name") or "").startswith("Tojiddinova"),
        str(row.get("answered_name")),
    )

res = client.get(f"/api/v1/reception/{ticket}")
check("Fuqaro javobni ticket orqali ko'rdi", bool(res.json().get("answer")), res.text[:150])

# ---------------------------------------------------------------- 3-muammo
print("\n=== 3. Botdagi tadbir kodi saytda ham ishlaydi ===")
db = SessionLocal()
event = AttendanceEvent(
    title="Saytdagi tadbir",
    code="SAYT77",
    region_code="03",
    created_by="r_admin03",
    starts_at=datetime.utcnow() - timedelta(hours=1),
    ends_at=datetime.utcnow() + timedelta(hours=3),
    is_open=True,
    secret="sekret-sayt-77",
)
db.add(event)
db.commit()
db.close()

res = client.post("/api/v1/attendance/join", headers=coord_h, json={"code": "SAYT77"})
check("Saytdagi kod qabul qilindi", res.status_code == 200, res.text[:200])
check("Tadbir nomi qaytdi", res.json().get("event_title") == "Saytdagi tadbir", res.text[:150])
check("Manbasi «site»", res.json().get("source") == "site", res.text[:150])

res = client.post("/api/v1/attendance/join", headers=coord_h, json={"code": "  sayt-77 "})
check("Kod turlicha yozilsa ham topiladi", res.status_code == 200, res.text[:200])

res = client.post("/api/v1/attendance/join", headers=coord_h, json={"code": "YOQBUNDAY"})
check("Yo'q kod uchun 404", res.status_code == 404, str(res.status_code))

res = client.post("/api/v1/attendance/join", json={"code": "SAYT77"})
check("Avtorizatsiyasiz bo'lmaydi (401)", res.status_code == 401, str(res.status_code))

# Botdagi tadbir jadvallari faqat PostgreSQL'da bo'ladi, shu sababli test
# muhitida bot qatlamining javobini o'rnini bosuvchi funksiyalar bilan sinaymiz.
from app.services import bot_data  # noqa: E402

BOT_EVENT = {"id": 501, "title": "Botdagi tadbir", "code": "BOT99", "is_open": True}
issued: dict = {}


def fake_volunteer_event_by_code(db, code):
    return BOT_EVENT if card_service.normalize_login(code) == "BOT99" else None


def fake_issue_volunteer_certificate(db, event_id, telegram_id, full_name, open_mode=True):
    issued.update(event_id=event_id, telegram_id=telegram_id, full_name=full_name)
    return "BOTC-501"


bot_data.volunteer_event_by_code = fake_volunteer_event_by_code
bot_data.issue_volunteer_certificate = fake_issue_volunteer_certificate

# Telegrami bog'lanmagan, ammo telefon raqami botdagi bilan bir xil
BOT_TG = 880991


def fake_find_by_phone(db, phone_key_value):
    return {"telegram_id": BOT_TG} if phone_key_value.endswith("901234567") else None


bot_data.find_by_phone = fake_find_by_phone

res = client.post("/api/v1/attendance/join", headers=other_h, json={"code": "BOT99"})
check(
    "Bot bilan bog'lanmagan hisobga tushunarli javob",
    res.json().get("ok") is False and "bog'lang" in res.json().get("detail", ""),
    res.text[:150],
)

res = client.post("/api/v1/attendance/join", headers=coord_h, json={"code": "bot99"})
check("Botdagi kod saytda ishladi", res.status_code == 200, res.text[:200])
data = res.json() if res.status_code == 200 else {}
check("Manbasi «bot»", data.get("source") == "bot", str(data)[:150])
check("Sertifikat kodi berildi", data.get("cert_code") == "BOTC-501", str(data)[:150])
check("Tadbir nomi ko'rsatildi", data.get("event_title") == "Botdagi tadbir", str(data)[:150])
check("Sertifikat ism-familiya bilan chiqdi",
      (issued.get("full_name") or "").startswith("Tojiddinova"), str(issued)[:120])
check("Telefon orqali Telegram topildi", issued.get("telegram_id") == BOT_TG, str(issued)[:120])

# ---------------------------------------------------------------- 4-muammo
print("\n=== 4. Guvohnoma raqami — login ===")
res = client.get("/api/v1/me/bot-profile", headers=coord_h)
card = (res.json() or {}).get("card") or {}
check("Guvohnoma bor", bool(card), res.text[:150])
check("Raqam login bilan bir xil", card.get("card_id") == "1111", str(card.get("card_id")))
check("Seriya raqamdan olindi", card.get("serial") == "1111", str(card.get("serial")))

from app.services import card_service as _cs  # noqa: E402

res = client.get(f"/api/v1/verify/{_cs.verify_code('1111')}")
check("Login bo'yicha tekshiruv topdi", res.json().get("kind") == "card", res.text[:150])
check(
    "Egasi to'g'ri",
    (res.json().get("full_name") or "").startswith("Tojiddinova"),
    res.text[:150],
)

# Eski raqamli guvohnoma login bo'shatilsa ham begona hisobga o'tmaydi
db = SessionLocal()
busy = MemberCard(
    user_id="2222",
    card_id="3333",
    serial="3333",
    last_name="Boshqa",
    first_name="Foydalanuvchi",
    region="07",
    position="Koordinator",
    issued_date="01.01.2026",
    is_active=True,
)
db.add(busy)
db.commit()
db.close()
make_h = login("2222")
res = client.get("/api/v1/me/bot-profile", headers=make_h)
check(
    "Band raqam boshqa hisobga berilmadi",
    (res.json().get("card") or {}).get("card_id") in ("2222", "3333"),
    res.text[:150],
)

res = client.get("/api/v1/verify/AB12-CD34")
check(
    "Harfli kod guvohnoma deb topilmaydi",
    res.json().get("kind") != "card",
    res.text[:150],
)

# ---------------------------------------------------------------- 5-muammo
print("\n=== 5. Botdagi sertifikatlar profilda ko'rinadi ===")
# Sevinchoyning holati: Telegram hisobi saytga bog'lanmagan, ammo botdagi
# raqami bir xil. Bot jadvallari PostgreSQL'da bo'lgani uchun ularning
# javoblarini o'rnini bosuvchi funksiyalar bilan tekshiramiz.
def fake_test_certificates(db, telegram_id):
    if telegram_id != BOT_TG:
        return []
    return [
        {
            "cert_code": "BOTCERT1",
            "test_title": "Volontyorlik asoslari",
            "score": 9,
            "total": 10,
            "finished_at": datetime.utcnow(),
        }
    ]


def fake_volunteer_certificates(db, telegram_id):
    if telegram_id != BOT_TG:
        return []
    return [
        {"cert_code": "BOTVOL1", "event_title": "Xayriya aksiyasi", "issued_at": datetime.utcnow()}
    ]


bot_data.test_certificates = fake_test_certificates
bot_data.volunteer_certificates = fake_volunteer_certificates

res = client.get("/api/v1/me/certificates", headers=coord_h)
check("Sertifikatlar ro'yxati ochildi", res.status_code == 200, res.text[:150])
codes = [row["code"] for row in res.json()] if res.status_code == 200 else []
check("Telefon orqali topilgan test sertifikati ko'rinadi", "BOTCERT1" in codes, str(codes)[:150])
check("Volontyorlik sertifikati ham ko'rinadi", "BOTVOL1" in codes, str(codes)[:150])
check("Ro'yxatda takror yo'q", len(codes) == len(set(codes)), str(codes)[:150])

db = SessionLocal()
linked = db.query(User).filter(User.user_id == "1111").first().telegram_id
db.close()
check("Telegram hisobi avtomatik bog'landi", linked == BOT_TG, str(linked))

res = client.get("/api/v1/me/certificates", headers=other_h)
other_codes = [row["code"] for row in res.json()] if res.status_code == 200 else []
check("Begona profilda ko'rinmaydi", "BOTCERT1" not in other_codes, str(other_codes)[:150])

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  ✗ {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
