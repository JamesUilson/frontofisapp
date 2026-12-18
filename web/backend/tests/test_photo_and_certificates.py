"""3×4 rasm va tadbir sertifikatlari bo'yicha tekshiruv.

Ishga tushirish:  python backend/tests/test_photo_and_certificates.py
"""
from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-cert-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AttendanceRecord, Role, User  # noqa: E402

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


def image_bytes(width: int, height: int, color=(200, 210, 220), fmt="JPEG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buffer, format=fmt)
    return buffer.getvalue()


PASSWORD = "Test!12345"
init_db()

db = SessionLocal()
for user_id, role, district in [
    ("pc_super", Role.SUPERADMIN, "01"),
    ("pc_coord", Role.ADMIN, "03"),          # hududiy koordinator = hudud admini
    ("pc_coord2", Role.ADMIN, "05"),
    ("pc_user", Role.USER, "03"),            # tumanga mas'ul koordinator
]:
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = f"Test {user_id}"
    row.role, row.district, row.region_code = role, district, district
    row.password = hash_password(PASSWORD)
    row.is_active, row.must_change_password = True, False
    db.add(row)
db.commit()
db.close()

client = TestClient(app)


def login(user_id: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert res.status_code == 200, res.text[:200]
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


super_h, coord_h, coord2_h = login("pc_super"), login("pc_coord"), login("pc_coord2")
user_h = login("pc_user")

print("\n=== 1. 3×4 rasm ===")
res = client.get("/api/v1/me/photo", headers=coord_h)
check("Rasm bo'limi ochildi", res.status_code == 200, res.text[:150])
info = res.json() if res.status_code == 200 else {}
check("Namuna havolasi bor", info.get("sample_url", "").endswith("namuna.jpg"), str(info.get("sample_url")))
check("Talablar ro'yxati bor", len(info.get("requirements", [])) >= 5, str(len(info.get("requirements", []))))
check("Boshida rasm yo'q", info.get("url") is None)

res = client.post(
    "/api/v1/me/photo",
    headers=coord_h,
    files={"file": ("photo.jpg", image_bytes(900, 1200), "image/jpeg")},
)
check("Rasm yuklandi", res.status_code == 200, res.text[:200])

res = client.get("/api/v1/me/photo", headers=coord_h)
check("Rasm saqlandi", bool(res.json().get("url")), res.text[:150])

saved = Path(os.environ["UPLOAD_DIR"]) / "photos" / "pc_coord.jpg"
check("Fayl diskda", saved.exists(), str(saved))
if saved.exists():
    image = Image.open(saved)
    ratio = image.width / image.height
    check(f"3:4 nisbatga keltirildi ({image.width}×{image.height})", abs(ratio - 0.75) < 0.02, f"{ratio:.3f}")

res = client.post(
    "/api/v1/me/photo",
    headers=coord_h,
    files={"file": ("small.jpg", image_bytes(120, 160), "image/jpeg")},
)
check("Juda kichik rasm rad etildi", res.status_code == 400, str(res.status_code))

res = client.post(
    "/api/v1/me/photo",
    headers=coord_h,
    files={"file": ("doc.pdf", b"%PDF-1.4 fake", "application/pdf")},
)
check("PDF rad etildi", res.status_code == 400, str(res.status_code))

res = client.delete("/api/v1/me/photo", headers=coord_h)
check("Rasm o'chirildi", res.status_code == 200 and not saved.exists(), str(res.status_code))

print("\n=== 2. Tadbir va sertifikat ruxsati ===")
res = client.post(
    "/api/v1/attendance/events",
    headers=coord_h,
    json={"title": "Sertifikatli tadbir", "points": 3},
)
check("Koordinator tadbir yaratdi", res.status_code in (200, 201), res.text[:200])
code = res.json()["code"]

res = client.post(
    f"/api/v1/attendance/events/{code}/certificate-template",
    headers=coord_h,
    files={"file": ("tpl.png", image_bytes(1600, 1131, (250, 250, 250), "PNG"), "image/png")},
)
check("Ruxsatsiz shablon yuklab bo'lmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.post(f"/api/v1/attendance/events/{code}/issue-certificates", headers=coord_h)
check("Shablonsiz sertifikat berib bo'lmaydi", res.status_code == 400, str(res.status_code))

res = client.post(f"/api/v1/attendance/events/{code}/certificate-request", headers=coord_h,
                  json={"comment": "Tadbirimiz uchun sertifikat kerak"})
check("Ruxsat so'rovi yuborildi", res.status_code == 200, res.text[:200])
request_id = res.json().get("id")

res = client.post(f"/api/v1/attendance/events/{code}/certificate-request", headers=coord_h, json={})
check("Takroriy so'rov rad etildi (409)", res.status_code == 409, str(res.status_code))

res = client.get("/api/v1/admin/certificate-requests", headers=super_h, params={"status": "pending"})
check("Bosh koordinator so'rovni ko'radi", res.status_code == 200 and any(r["id"] == request_id for r in res.json()), res.text[:200])

res = client.get("/api/v1/admin/certificate-requests", headers=coord2_h)
check("Begona koordinatorga so'rov ko'rinmaydi", all(r["id"] != request_id for r in res.json()), res.text[:150])

res = client.post(f"/api/v1/admin/certificate-requests/{request_id}/decide", headers=coord_h,
                  json={"approve": True})
check("Koordinator o'zi tasdiqlay olmaydi (403)", res.status_code == 403, str(res.status_code))

# Tasdiqlashda qaysi sertifikat berilishi tanlanadi (botdagi shablonlardan biri)
templates = client.get("/api/v1/admin/certificate-templates", headers=super_h).json()
check("Boshlang'ich shablonlar mavjud", len(templates) >= 1, str(len(templates)))
first_template = templates[0]["id"] if templates else None

res = client.post(f"/api/v1/admin/certificate-requests/{request_id}/decide", headers=super_h,
                  json={"approve": True, "note": "Ruxsat berildi", "template_id": first_template})
check("Bosh koordinator tasdiqladi", res.status_code == 200 and res.json()["status"] == "approved", res.text[:200])
check("Qaysi sertifikat berilishi ko'rsatildi", bool(res.json().get("template_name")), res.text[:200])

notes = client.get("/api/v1/notifications", headers=coord_h)
check("Koordinatorga xabar keldi", any("Sertifikat" in row["title"] for row in notes.json()), notes.text[:200])

print("\n=== 3. Shablon va sertifikat berish ===")
res = client.post(
    f"/api/v1/attendance/events/{code}/certificate-template",
    headers=coord_h,
    files={"file": ("tpl.png", image_bytes(1600, 1131, (250, 250, 250), "PNG"), "image/png")},
)
check("Ruxsatdan keyin shablon yuklandi", res.status_code == 200, res.text[:200])

# Qatnashchi qo'shamiz
res = client.post("/api/v1/my/members", headers=coord_h, json={"full_name": "Qatnashchi A'zo"})
member_id = res.json()["user_id"]
res = client.post(f"/api/v1/attendance/events/{code}/mark", headers=coord_h,
                  json={"user_id": member_id, "status": "present"})
check("Qatnashchi belgilandi", res.status_code == 200, res.text[:150])

res = client.post(f"/api/v1/attendance/events/{code}/issue-certificates", headers=coord_h)
check("Sertifikat berildi", res.status_code == 200 and res.json()["issued"] == 1, res.text[:200])

res = client.post(f"/api/v1/attendance/events/{code}/issue-certificates", headers=coord_h)
check("Takroriy berishda dublikat yo'q", res.json().get("issued") == 0 and res.json().get("skipped") == 1, res.text[:200])

db = SessionLocal()
record = db.query(AttendanceRecord).filter(AttendanceRecord.user_id == member_id).first()
cert_code = record.cert_code if record else None
db.close()
check("Sertifikat kodi yozildi", bool(cert_code), str(cert_code))

print("\n=== 4. Sertifikat rasmi va tekshiruv ===")
if cert_code:
    res = client.get(f"/api/v1/certificate/{cert_code}.png")
    check("Sertifikat rasmi ochildi", res.status_code == 200, f"{res.status_code} {res.text[:120]}")
    if res.status_code == 200:
        check("PNG formati", res.content[:8] == b"\x89PNG\r\n\x1a\n")
        image = Image.open(io.BytesIO(res.content))
        check(f"Shablon o'lchami saqlandi ({image.width}×{image.height})", image.size == (1600, 1131), str(image.size))

    res = client.get(f"/api/v1/verify/{cert_code}")
    body = res.json()
    check("Ochiq tekshiruvda topildi", body.get("valid") is True and body.get("kind") == "event", str(body)[:200])
    check("Egasining ismi ko'rinadi", bool(body.get("full_name")), str(body.get("full_name")))

res = client.get("/api/v1/certificate/YOQ-0000.png")
check("Mavjud bo'lmagan sertifikat — 404", res.status_code == 404, str(res.status_code))

print("\n=== 5. A'zoning sertifikatlari ===")
res = client.post("/api/v1/my/members", headers=coord_h, json={"full_name": "Ikkinchi"})
member2 = res.json()
res = client.post("/api/v1/auth/login", json={"user_id": member2["user_id"], "password": member2["password"]})
member_headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
res = client.get("/api/v1/me/event-certificates", headers=member_headers)
check("A'zoda hali sertifikat yo'q", res.status_code == 200 and res.json() == [], res.text[:150])

print("\n=== 6. Begona hudud koordinatori ===")
res = client.post(f"/api/v1/attendance/events/{code}/issue-certificates", headers=coord2_h)
check("Begona koordinator sertifikat bera olmaydi", res.status_code == 403, str(res.status_code))
res = client.post(
    f"/api/v1/attendance/events/{code}/certificate-template",
    headers=coord2_h,
    files={"file": ("tpl.png", image_bytes(800, 600, (250, 250, 250), "PNG"), "image/png")},
)
check("Begona koordinator shablon yuklay olmaydi", res.status_code == 403, str(res.status_code))

print("\n=== 7. Tadbir yaratish huquqi ===")
res = client.post("/api/v1/attendance/events", headers=user_h, json={"title": "Koordinator tadbiri"})
check("Koordinator (user) tadbir yarata olmaydi", res.status_code == 403, str(res.status_code))
res = client.get(f"/api/v1/attendance/events/{code}/participants", headers=coord_h)
check("Qatnashchilar ro'yxati ochildi", res.status_code == 200, res.text[:150])
check(
    "Ro'yxatda hududdagi koordinator ham bor",
    any(row["user_id"] == "pc_user" for row in res.json()),
    str(res.json())[:200],
)
res = client.get(f"/api/v1/attendance/events/{code}/participants", headers=user_h)
check("Koordinatorga davomat ro'yxati yopiq", res.status_code == 403, str(res.status_code))

print("\n=== 8. Shablonlar kutubxonasi ===")
res = client.get("/api/v1/admin/certificate-templates", headers=super_h)
check("Shablonlar ro'yxati ochildi", res.status_code == 200, res.text[:150])
bot_templates = [row for row in res.json() if row["source"] == "bot"]
check("Botdagi shablonlar ko'rinadi", len(bot_templates) >= 2, str(len(bot_templates)))

res = client.post(
    "/api/v1/admin/certificate-templates",
    headers=super_h,
    files={"file": ("tpl.png", image_bytes(1600, 1131, (245, 245, 250), "PNG"), "image/png")},
    data={"name": "Sinov shabloni", "kind": "event"},
)
check("Yangi shablon yuklandi", res.status_code in (200, 201), res.text[:200])
template_id = res.json().get("id") if res.status_code < 300 else None

res = client.get(f"/api/v1/admin/certificate-templates/{template_id}/preview.png", headers=super_h)
check("Shablon namunasi chizildi", res.status_code == 200 and res.content[:8] == b"\x89PNG\r\n\x1a\n", str(res.status_code))

res = client.post(
    "/api/v1/admin/certificate-templates",
    headers=coord_h,
    files={"file": ("tpl.png", image_bytes(800, 600, (240, 240, 240), "PNG"), "image/png")},
    data={"name": "Ruxsatsiz", "kind": "event"},
)
check("Admin bo'lmagan shablon qo'sha olmaydi", res.status_code == 403, str(res.status_code))

print("\n=== 9. Ruxsat berishda shablon tanlash ===")
res = client.post("/api/v1/attendance/events", headers=coord_h, json={"title": "Ikkinchi tadbir", "points": 2})
code2 = res.json()["code"]
res = client.post(f"/api/v1/attendance/events/{code2}/certificate-request", headers=coord_h, json={})
req2 = res.json()["id"]

res = client.post(f"/api/v1/admin/certificate-requests/{req2}/decide", headers=super_h, json={"approve": True})
check("Shablonsiz tasdiqlab bo'lmaydi", res.status_code == 400, str(res.status_code))

res = client.post(
    f"/api/v1/admin/certificate-requests/{req2}/decide",
    headers=super_h,
    json={"approve": True, "template_id": template_id},
)
check("Shablon tanlab tasdiqlandi", res.status_code == 200, res.text[:200])
check("So'rovda shablon nomi ko'rinadi", res.json().get("template_name") == "Sinov shabloni", res.text[:200])

res = client.post(f"/api/v1/attendance/events/{code2}/issue-certificates", headers=coord_h)
check("Shablon avtomatik biriktirildi — sertifikat berildi", res.status_code == 200, res.text[:200])

print("\n=== 10. Botdagi ma'lumotlar ===")
res = client.get("/api/v1/admin/bot-overview", headers=super_h)
check("Bot ko'rinishi ochildi", res.status_code == 200, res.text[:150])

print("\n=== 11. Menyuda tekshirish bo'limi ===")
menu = client.get("/api/v1/menu").json()
urls = []


def walk(items):
    for item in items:
        urls.append(item["url"])
        walk(item.get("children") or [])


walk(menu)
check("Menyuda /verify bor", "/verify" in urls, str(urls[:10]))

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
