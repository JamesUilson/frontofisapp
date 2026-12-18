"""Faol seanslar, OTMga cheklovsiz biriktirish va ro'yxatda yo'q OTM bilan ro'yxatdan o'tish.

  1. Faol seanslar: kirish seans ochadi, qurilma aniqlanadi, yakunlangan seans
     tokeni darhol ishlamaydi, parol o'zgarsa boshqa seanslar yopiladi,
     chiqishda seans yopiladi, eski (sid'siz) token refresh'da seansga o'tadi
  2. Ro'yxatdan o'tish: OTM ro'yxatda bo'lmasa nomini yozib o'tadi
  3. Respublika koordinatori: o'z hududiga OTM qo'shadi, boshqa hududga yo'q;
     bitta OTMga bir nechta odam; yozilgan nomdan OTM yaratib a'zolarni biriktiradi

Ishga tushirish:  python backend/tests/test_sessions_and_units.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-sess-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import create_access_token, create_refresh_token, decode_token, hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, SectorUnit, User, UserSession  # noqa: E402
from app.services import session_service  # noqa: E402

client = TestClient(app)
PASSWORD = "Test!12345"
ok = 0
fail: list[str] = []

UA_MAC = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15"
)
UA_ANDROID = (
    "Mozilla/5.0 (Linux; Android 13; SM-A515F) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/129.0.0.0 Mobile Safari/537.36"
)
UA_IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
)
UA_WIN = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36 Edg/129.0.0.0"
)


def check(name: str, condition: bool, extra: str = "") -> None:
    global ok
    if condition:
        ok += 1
        print(f"  ✅ {name}")
    else:
        fail.append(f"{name} {extra}".strip())
        print(f"  ❌ {name} {extra}")


def login(user_id: str, password: str = PASSWORD, ua: str = UA_MAC, ip: str = "203.0.113.5"):
    return client.post(
        "/api/v1/auth/login",
        json={"user_id": user_id, "password": password},
        headers={"User-Agent": ua, "X-Forwarded-For": ip},
    )


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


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
make_user(db, "ss_user", Role.USER, "03", full_name="Seans Sinovchi")
make_user(db, "ss_super", Role.SUPERADMIN, "00")
make_user(db, "ss_rep", Role.REPUBLIC, "00", supervised_regions="03,06")
make_user(db, "ss_member", Role.MEMBER, "03", full_name="Biriktiriladigan A'zo", sector="A")
make_user(db, "ss_member_far", Role.MEMBER, "10", full_name="Boshqa Hudud A'zosi", sector="A")
db.commit()
db.close()


# --------------------------------------------------------- 1. seanslar
print("1. Faol seanslar")

first = login("ss_user", ua=UA_MAC, ip="203.0.113.5").json()
second = login("ss_user", ua=UA_ANDROID, ip="198.51.100.7").json()
a1 = bearer(first["access_token"])
a2 = bearer(second["access_token"])
check("Kirishda tokenga seans yoziladi", bool((decode_token(first["access_token"]) or {}).get("sid")))
check(
    "Refresh tokenda ham shu seans",
    (decode_token(first["refresh_token"]) or {}).get("sid") == (decode_token(first["access_token"]) or {}).get("sid"),
)

listing = client.get("/api/v1/auth/sessions", headers=a1).json()
items = listing.get("items", [])
check("Ikki faol seans ko'rinadi", len(items) == 2, str(len(items)))
current = next((item for item in items if item["current"]), {})
other = next((item for item in items if not item["current"]), {})
check("Joriy seans aniq belgilangan va birinchi turadi", bool(items) and items[0]["current"] and listing.get("current_known") is True)
check("Joriy seans: Safari · macOS · kompyuter", current.get("browser") == "Safari 17" and current.get("os") == "macOS" and current.get("kind") == "desktop", str(current))
check("Joriy seans IP manzili", current.get("ip") == "203.0.113.5", str(current.get("ip")))
check(
    "Boshqa seans: Chrome · Android · telefon modeli",
    other.get("browser") == "Chrome 129" and other.get("os") == "Android 13" and other.get("kind") == "mobile" and other.get("model") == "SM-A515F",
    str(other),
)
check("Boshqa seans IP manzili", other.get("ip") == "198.51.100.7")

info = session_service.describe(UA_IPHONE)
check("iPhone aniqlanadi", info["os"] == "iOS 17" and info["model"] == "iPhone" and info["kind"] == "mobile" and info["browser"] == "Safari 17", str(info))
info = session_service.describe(UA_WIN)
check("Edge · Windows aniqlanadi", info["browser"] == "Microsoft Edge 129" and info["os"] == "Windows" and info["kind"] == "desktop", str(info))

# Boshqa seansni yakunlash
response = client.delete(f"/api/v1/auth/sessions/{other['id']}", headers=a1)
check("Boshqa seans yakunlandi", response.status_code == 200, response.text[:120])
check("Yakunlangan seans tokeni darhol ishlamaydi", client.get("/api/v1/auth/me", headers=a2).status_code == 401)
check(
    "Yakunlangan seans refresh'i ham ishlamaydi",
    client.post("/api/v1/auth/refresh", json={"refresh_token": second["refresh_token"]}).status_code == 401,
)
check("Joriy seans ishlayveradi", client.get("/api/v1/auth/me", headers=a1).status_code == 200)
check("Ro'yxatda bitta seans qoldi", len(client.get("/api/v1/auth/sessions", headers=a1).json()["items"]) == 1)
check(
    "Yakunlangan seansni qayta yakunlab bo'lmaydi",
    client.delete(f"/api/v1/auth/sessions/{other['id']}", headers=a1).status_code == 404,
)

# Boshqa foydalanuvchi seansini yakunlay olmaydi
boss_login = login("ss_super").json()
boss = bearer(boss_login["access_token"])
boss_sid_id = client.get("/api/v1/auth/sessions", headers=boss).json()["items"][0]["id"]
check("Begona seansni yakunlab bo'lmaydi", client.delete(f"/api/v1/auth/sessions/{boss_sid_id}", headers=a1).status_code == 404)
check("Bosh administrator seansi saqlanib qoldi", client.get("/api/v1/auth/me", headers=boss).status_code == 200)

# Refresh: seans saqlanadi va muddati uzayadi
response = client.post(
    "/api/v1/auth/refresh",
    json={"refresh_token": first["refresh_token"]},
    headers={"User-Agent": UA_MAC, "X-Forwarded-For": "203.0.113.9"},
)
check("Refresh ishlaydi", response.status_code == 200, response.text[:120])
refreshed = response.json() if response.status_code == 200 else {}
check(
    "Refresh'dan keyin ham shu seans",
    (decode_token(refreshed.get("access_token", "")) or {}).get("sid") == (decode_token(first["access_token"]) or {}).get("sid"),
)
a1 = bearer(refreshed.get("access_token", ""))
check("Refresh yangi seans ochmaydi", len(client.get("/api/v1/auth/sessions", headers=a1).json()["items"]) == 1)
check(
    "Oxirgi IP yangilandi",
    client.get("/api/v1/auth/sessions", headers=a1).json()["items"][0]["ip"] == "203.0.113.9",
)

# «Boshqa barcha seanslarni yakunlash»
third = login("ss_user", ua=UA_IPHONE).json()
fourth = login("ss_user", ua=UA_WIN).json()
check("Yana ikki qurilmadan kirildi", len(client.get("/api/v1/auth/sessions", headers=a1).json()["items"]) == 3)
response = client.post("/api/v1/auth/sessions/revoke-others", headers=a1)
check("Boshqa barcha seanslar yakunlandi", response.status_code == 200 and "2 ta" in response.json().get("detail", ""), response.text[:120])
check(
    "Ular endi ishlamaydi",
    client.get("/api/v1/auth/me", headers=bearer(third["access_token"])).status_code == 401
    and client.get("/api/v1/auth/me", headers=bearer(fourth["access_token"])).status_code == 401,
)
check("Joriysi qoldi", client.get("/api/v1/auth/me", headers=a1).status_code == 200)

# Parol o'zgarsa — boshqa seanslar yopiladi, joriysi qoladi
fifth = login("ss_user", ua=UA_ANDROID).json()
response = client.post(
    "/api/v1/auth/change-password",
    json={"current_password": PASSWORD, "new_password": "Yangi!Parol77"},
    headers=a1,
)
check("Parol o'zgardi", response.status_code == 200, response.text[:120])
check("Parol o'zgargach boshqa seans yopildi", client.get("/api/v1/auth/me", headers=bearer(fifth["access_token"])).status_code == 401)
check("Parolni o'zgartirgan seans ishlayveradi", client.get("/api/v1/auth/me", headers=a1).status_code == 200)

# Chiqish — seans yopiladi
check("Chiqish", client.post("/api/v1/auth/logout", headers=a1).status_code == 200)
check("Chiqqandan keyin token ishlamaydi", client.get("/api/v1/auth/me", headers=a1).status_code == 401)
check(
    "Chiqqandan keyin refresh ham ishlamaydi",
    client.post("/api/v1/auth/refresh", json={"refresh_token": refreshed.get("refresh_token", "")}).status_code == 401,
)

# Administrator parolni belgilasa — barcha seanslar yopiladi
s6 = login("ss_user", password="Yangi!Parol77").json()
response = client.post(
    "/api/v1/admin/users/ss_user/set-password", json={"password": "Admin!Parol88", "must_change": False}, headers=boss
)
check("Administrator parol belgiladi", response.status_code == 200, response.text[:120])
check("Foydalanuvchining seansi yopildi", client.get("/api/v1/auth/me", headers=bearer(s6["access_token"])).status_code == 401)

# Eski (seanssiz) token: ishlaydi, refresh'da seansga o'tadi
legacy_access = create_access_token("ss_user", Role.USER)
legacy_refresh = create_refresh_token("ss_user")
check("Eski token muddati tugaguncha ishlaydi", client.get("/api/v1/auth/me", headers=bearer(legacy_access)).status_code == 200)
listing = client.get("/api/v1/auth/sessions", headers=bearer(legacy_access)).json()
check("Eski tokenda joriy seans noma'lum deb ko'rsatiladi", listing.get("current_known") is False)
response = client.post(
    "/api/v1/auth/refresh", json={"refresh_token": legacy_refresh}, headers={"User-Agent": UA_IPHONE}
)
# Refresh token bir martalik bo'lgach, seanssiz eski token yangilanmaydi — qayta kirish kerak
check("Seanssiz eski refresh token rad etiladi", response.status_code == 401, response.text[:120])
relogin = client.post(
    "/api/v1/auth/login", json={"user_id": "ss_user", "password": "Admin!Parol88"}, headers={"User-Agent": UA_IPHONE}
)
migrated = relogin.json() if relogin.status_code == 200 else {}
listing = client.get("/api/v1/auth/sessions", headers=bearer(migrated.get("access_token", ""))).json()
check(
    "Qayta kirgach yangi seans joriy va qurilmasi aniq",
    listing.get("current_known") is True and any(item["current"] and item["os"] == "iOS 17" for item in listing["items"]),
    str(listing)[:200],
)

# Kuzatuv rejimi seanslarni ko'rmaydi
imp = client.post("/api/v1/admin/users/ss_user/impersonate", headers=boss).json()
check(
    "Kuzatuv rejimida seanslar ro'yxati yopiq",
    client.get("/api/v1/auth/sessions", headers=bearer(imp.get("access_token", ""))).status_code == 403,
)

# Muddati o'tgan seans ro'yxatda ko'rinmaydi va tozalanadi
db = SessionLocal()
row = db.query(UserSession).filter(UserSession.user_id == "ss_user", UserSession.revoked_at.is_(None)).first()
from datetime import datetime, timedelta  # noqa: E402

row.expires_at = datetime.utcnow() - timedelta(days=40)
db.commit()
expired_sid = row.sid
db.close()
check("Muddati o'tgan seans faol emas", session_service.get_active(SessionLocal(), expired_sid) is None)
db = SessionLocal()
session_service.cleanup(db)
check("Eski seanslar tozalandi", db.query(UserSession).filter(UserSession.sid == expired_sid).first() is None)
db.close()


# --------------------------------------------- 2. ro'yxatdan o'tish (OTM yo'q)
print("\n2. Ro'yxatda yo'q OTM bilan ro'yxatdan o'tish")

base = {"full_name": "Talaba Buxoroliyev", "district": "03", "password": PASSWORD, "sector": "A"}
response = client.post("/api/v1/auth/register", json={**base, "phone": "+998901110001"})
check("Sektor A: OTMsiz va nomsiz rad etiladi", response.status_code == 400, response.text[:150])
response = client.post(
    "/api/v1/auth/register", json={**base, "phone": "+998901110002", "unit_note": "Buxoro  muhandislik-texnologiya instituti"}
)
check("OTM nomini yozib ro'yxatdan o'tdi", response.status_code == 201, response.text[:150])
noted_one = response.json().get("user_id")
response = client.post(
    "/api/v1/auth/register",
    json={**base, "full_name": "Ikkinchi Talaba", "phone": "+998901110003", "unit_note": "buxoro muhandislik-texnologiya instituti"},
)
noted_two = response.json().get("user_id")
response = client.post(
    "/api/v1/auth/register",
    json={**base, "full_name": "Uchinchi Talaba", "phone": "+998901110004", "unit_note": "Buxoro davlat tibbiyot instituti"},
)
noted_three = response.json().get("user_id")
response = client.post(
    "/api/v1/auth/register",
    json={**base, "full_name": "Yoshlar Vakili", "phone": "+998901110005", "sector": "B"},
)
check("Sektor B tumansiz ham bo'ladi", response.status_code == 201, response.text[:150])
db = SessionLocal()
row = db.query(User).filter(User.user_id == noted_one).first()
check("Nom tozalanib saqlandi", row is not None and row.unit_note == "Buxoro muhandislik-texnologiya instituti" and row.unit_id is None)
db.close()
pending = client.get("/api/v1/admin/membership/pending", headers=boss).json()
check("Tasdiqlash ro'yxatida yozilgan nom ko'rinadi", any(item.get("unit_note") == "Buxoro muhandislik-texnologiya instituti" for item in pending))


# --------------------------------------------- 3. respublika koordinatori
print("\n3. Respublika koordinatori va OTMlar")

rep = bearer(login("ss_rep").json()["access_token"])
unit_payload = {"kind": "otm", "region_code": "03", "name_uz": "Andijon iqtisodiyot instituti", "sort_order": 0, "is_active": True}
response = client.post("/api/v1/admin/sector-units", json=unit_payload, headers=rep)
check("Respublika koordinatori o'z hududiga OTM qo'shdi", response.status_code == 201, response.text[:150])
unit_id = response.json().get("id")
check(
    "Biriktirilmagan hududga qo'sha olmaydi",
    client.post("/api/v1/admin/sector-units", json={**unit_payload, "region_code": "12"}, headers=rep).status_code == 403,
)

def create_coord(user_id: str):
    return client.post(
        "/api/v1/admin/users",
        json={
            "user_id": user_id, "full_name": f"OTM Koordinatori {user_id}", "role": "sector_coord",
            "sector": "A", "district": "03", "unit_id": unit_id, "password": PASSWORD,
        },
        headers=rep,
    )


check("Birinchi koordinator qo'shildi", create_coord("ss_c1").status_code == 201)
response = create_coord("ss_c2")
check("Ikkinchi koordinator ham qo'shildi (cheklov yo'q)", response.status_code == 201, response.text[:150])
check("Uchinchisi ham", create_coord("ss_c3").status_code == 201)

response = client.post(f"/api/v1/admin/sector-units/{unit_id}/people", json={"user_id": "ss_member"}, headers=rep)
check("Mavjud a'zo OTMga biriktirildi", response.status_code == 200, response.text[:150])
unit = response.json() if response.status_code == 200 else {}
check("OTMda 3 koordinator va 1 a'zo", unit.get("coordinators_count") == 3 and unit.get("members_count") == 1, str(unit)[:200])
check("Odamlar ro'yxati to'liq", {person["user_id"] for person in unit.get("people", [])} == {"ss_c1", "ss_c2", "ss_c3", "ss_member"})
check(
    "Takroriy biriktirish rad etiladi",
    client.post(f"/api/v1/admin/sector-units/{unit_id}/people", json={"user_id": "ss_member"}, headers=rep).status_code == 409,
)
check(
    "Boshqa hududdagi a'zoni biriktira olmaydi",
    client.post(f"/api/v1/admin/sector-units/{unit_id}/people", json={"user_id": "ss_member_far"}, headers=rep).status_code == 403,
)
check(
    "Oddiy koordinatorni OTMga biriktirib bo'lmaydi",
    client.post(f"/api/v1/admin/sector-units/{unit_id}/people", json={"user_id": "ss_user"}, headers=rep).status_code == 400,
)
check(
    "Koordinatorni birliksiz qoldirib bo'lmaydi",
    client.delete(f"/api/v1/admin/sector-units/{unit_id}/people/ss_c1", headers=rep).status_code == 409,
)
response = client.delete(f"/api/v1/admin/sector-units/{unit_id}/people/ss_member", headers=rep)
check("A'zo OTMdan ajratildi", response.status_code == 200 and response.json().get("members_count") == 0)

listing = client.get("/api/v1/admin/sector-units", params={"region": "03", "kind": "otm"}, headers=rep).json()
row = next((item for item in listing if item["id"] == unit_id), {})
check("Ro'yxatda koordinatorlar soni ko'rinadi", row.get("coordinators_count") == 3)

# Ro'yxatda yo'q (qo'lda yozilgan) OTMlar
groups = client.get("/api/v1/admin/sector-units/unlisted", params={"region": "03", "kind": "otm"}, headers=rep).json()
first_group = groups[0] if groups else {}
check("Yozilgan nomlar guruhlanadi (katta-kichik harf farqsiz)", first_group.get("count") == 2 and len(groups) == 2, str(groups)[:200])
check(
    "Boshqa hudud uchun ko'ra olmaydi",
    client.get("/api/v1/admin/sector-units/unlisted", params={"region": "12", "kind": "otm"}, headers=rep).status_code == 403,
)
response = client.post(
    "/api/v1/admin/sector-units/from-note",
    json={"region_code": "03", "kind": "otm", "note": first_group.get("name", ""), "name_uz": "Buxoro muhandislik-texnologiya instituti", "short_name": "BMTI"},
    headers=rep,
)
check("Yozilgan nomdan OTM yaratildi", response.status_code == 201, response.text[:150])
created = response.json() if response.status_code == 201 else {}
check("Shu nomni yozgan 2 a'zo biriktirildi", created.get("members_count") == 2, str(created)[:200])
db = SessionLocal()
attached = db.query(User).filter(User.user_id.in_([noted_one, noted_two])).all()
check("A'zolarda OTM bor, yozilgan nom tozalandi", all(person.unit_id == created.get("id") and person.unit_note is None for person in attached))
third_row = db.query(User).filter(User.user_id == noted_three).first()
check("Boshqa nom yozgan a'zo tegilmadi", third_row.unit_id is None and third_row.unit_note == "Buxoro davlat tibbiyot instituti")
check("Yangi OTM ro'yxatda", db.query(SectorUnit).filter(SectorUnit.id == created.get("id")).first() is not None)
db.close()
groups = client.get("/api/v1/admin/sector-units/unlisted", params={"region": "03", "kind": "otm"}, headers=rep).json()
check("Endi bitta yozilgan nom qoldi", len(groups) == 1 and groups[0]["count"] == 1)
units = client.get("/api/v1/sectors/units", params={"region": "03", "kind": "otm"}).json()
check("Yangi OTM ro'yxatdan o'tish formasida chiqadi", any(item["id"] == created.get("id") for item in units))


print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
