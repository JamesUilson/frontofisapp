"""Guvohnoma va sertifikatlarning yagona tizimi bo'yicha tekshiruv.

  • koordinator bo'lsa — guvohnoma avtomatik (tasdiqlash yo'q)
  • rasm yuklansa — guvohnoma rasmi chiqadi
  • QR kod saytdagi /verify ga olib boradi
  • botdagi eski guvohnoma va sertifikatlar ham tekshiruvda topiladi
  • bot uchun ichki API ishlaydi (kalit bilan)
  • sertifikat ko'rinishi sozlanadi

Ishga tushirish:  python backend/tests/test_card_unification.py
"""
from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-card-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

INTERNAL_TOKEN = "test-internal-token-12345"
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["INTERNAL_TOKEN"] = INTERNAL_TOKEN
os.environ["DOMAIN"] = "frontofis.uz"
os.environ["DEBUG"] = "true"
# Yuklanadigan fayllar test papkasida qolsin (loyiha papkasi ifloslanmasin)
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AttendanceEvent,
    AttendanceRecord,
    CertificateTemplate,
    MemberCard,
    Role,
    User,
)
from app.services import card_service, event_certificate, template_layout  # noqa: E402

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
    return row


def login(user_id: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert res.status_code == 200, res.text[:200]
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def photo_bytes(color=(180, 200, 220)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (900, 1200), color).save(buffer, format="JPEG")
    return buffer.getvalue()


print("\n=== Tayyorgarlik ===")
init_db()
db = SessionLocal()
coord = make_user(db, "c_coord03", Role.USER, "03", telegram_id=770001, phone="+998901112233")
# Telegram bog'lanmagan koordinator — bog'lash oqimini sinash uchun
make_user(db, "c_coord04", Role.USER, "04", phone="+998935556677")
member = make_user(db, "c_member03", Role.MEMBER, "03", telegram_id=770002)
make_user(db, "c_super", Role.SUPERADMIN, "01")
db.close()
print(f"  Test bazasi: {DB}")

coord_h = login("c_coord03")
member_h = login("c_member03")
super_h = login("c_super")

print("\n=== 1. Guvohnoma avtomatik (tasdiqlashsiz) ===")
res = client.get("/api/v1/me/bot-profile", headers=coord_h)
check("Profil ochildi", res.status_code == 200, res.text[:150])
data = res.json() if res.status_code == 200 else {}
check("Koordinatorga guvohnoma berildi", bool(data.get("card")), str(data)[:150])
card_id = (data.get("card") or {}).get("card_id", "")
check("Guvohnoma raqami — login", card_id == card_service.normalize_login("c_coord03"), card_id)
check("Rasm yo'qligi ko'rsatildi", data.get("has_photo") is False)

res2 = client.get("/api/v1/me/bot-profile", headers=coord_h)
check(
    "Qayta so'rovda raqam o'zgarmadi",
    (res2.json().get("card") or {}).get("card_id") == card_id,
    res2.text[:120],
)

res = client.get("/api/v1/me/bot-profile", headers=member_h)
check("A'zoga guvohnoma berilmadi", not res.json().get("card"), res.text[:150])

print("\n=== 2. Rasm → guvohnoma rasmi ===")
res = client.get("/api/v1/me/card/front.png", headers=coord_h)
check("Rasmsiz guvohnoma rasmi berilmaydi (409)", res.status_code == 409, str(res.status_code))

res = client.post(
    "/api/v1/me/photo",
    headers=coord_h,
    files={"file": ("photo.jpg", photo_bytes(), "image/jpeg")},
)
check("3×4 rasm yuklandi", res.status_code == 200, res.text[:150])
check("Rasm guvohnomaga tushdi", res.json().get("on_card") is True, res.text[:150])

for side in ("front", "back"):
    res = client.get(f"/api/v1/me/card/{side}.png", headers=coord_h)
    check(f"Guvohnoma {side} tomoni chizildi", res.status_code == 200, str(res.status_code))
    check(f"{side}: PNG qaytdi", res.content[:4] == b"\x89PNG", str(res.content[:8]))

print("\n=== 3. QR kod saytga ishora qiladi ===")
check(
    "Tekshiruv havolasi sayt manzili bilan",
    card_service.verify_url(card_id) == f"https://frontofis.uz/verify/{card_service.verify_code(card_id)}",
    card_service.verify_url(card_id),
)

res = client.get(f"/api/v1/verify/{card_id}")
check("Guvohnoma tekshiruvi ochiq ishlaydi", res.status_code == 200, res.text[:150])
body = res.json()
check("Tekshiruv haqiqiy deb topdi", body.get("valid") is True, str(body)[:150])
check("Manba — sayt", body.get("source") == "site", str(body.get("source")))
check("Ismi to'g'ri", "c_coord03" in (body.get("full_name") or ""), str(body.get("full_name")))

res = client.get(f"/api/v1/verify/guv_{card_id}")
check("Botdagi eski QR (guv_ prefiks) ham ishlaydi", res.json().get("valid") is True, res.text[:120])

print("\n=== 4. Rotatsiyada guvohnoma muzlaydi ===")
db = SessionLocal()
row = db.query(User).filter(User.user_id == "c_coord03").first()
row.is_frozen = True
db.commit()
card_service.ensure_card(db, row)
frozen_card = db.query(MemberCard).filter(MemberCard.card_id == card_id).first()
check("Muzlatilganda guvohnoma faolsizlandi", frozen_card is not None and not frozen_card.is_active)
db.close()

res = client.get(f"/api/v1/verify/{card_id}")
check("Muzlatilgan guvohnoma tekshiruvda «yaroqsiz»", res.json().get("valid") is False, res.text[:150])
check("Sababi ko'rsatildi", bool(res.json().get("note")), res.text[:150])

db = SessionLocal()
row = db.query(User).filter(User.user_id == "c_coord03").first()
row.is_frozen = False
db.commit()
card_service.ensure_card(db, row)
db.close()
res = client.get(f"/api/v1/verify/{card_id}")
check("Qaytarilgach yana haqiqiy", res.json().get("valid") is True, res.text[:120])

print("\n=== 5. Bot uchun ichki API ===")
res = client.get(f"/api/v1/internal/profile/770001")
check("Kalitsiz kirish yopiq (401)", res.status_code == 401, str(res.status_code))

res = client.get("/api/v1/internal/profile/770001", headers={"X-Internal-Token": "yolg'on"})
check("Noto'g'ri kalit rad etildi (401)", res.status_code == 401, str(res.status_code))

res = client.get("/api/v1/internal/profile/770001", headers=HEAD)
check("Bot profilni oldi", res.status_code == 200, res.text[:150])
prof = res.json()
check("Koordinator deb tanildi", prof.get("is_coordinator") is True, str(prof)[:150])
check("Guvohnoma tayyor", prof.get("card_ready") is True, str(prof)[:150])
check("Guvohnoma raqami bir xil", (prof.get("card") or {}).get("card_id") == card_id)
check(
    "Tekshiruv havolasi berildi",
    (prof.get("card") or {}).get("verify_url", "").endswith(f"/verify/{card_service.verify_code(card_id)}"),
)

res = client.get("/api/v1/internal/card/770001/front.png", headers=HEAD)
check("Bot guvohnoma rasmini oldi", res.status_code == 200, str(res.status_code))
check("PNG qaytdi", res.content[:4] == b"\x89PNG")

res = client.get("/api/v1/internal/profile/999999", headers=HEAD)
check("Notanish Telegram uchun found=false", res.json().get("found") is False, res.text[:150])

res = client.post(
    "/api/v1/internal/link", headers=HEAD, json={"telegram_id": 880001, "phone": "+998935556677"}
)
check("Telefon orqali bog'lash ishladi", res.status_code == 200, res.text[:200])
check("Bog'langan hisob — koordinator", res.json().get("is_coordinator") is True, res.text[:150])
check("Guvohnoma darhol rasmiylashtirildi", bool(res.json().get("card")), res.text[:150])

res = client.post(
    "/api/v1/internal/link", headers=HEAD, json={"telegram_id": 990009, "phone": "+998901112233"}
)
check(
    "Band hisobni telefon orqali egallab bo'lmaydi",
    res.json().get("found") is False,
    res.text[:200],
)

res = client.post(
    "/api/v1/internal/link", headers=HEAD, json={"telegram_id": 880002, "phone": "+998900000000"}
)
check("Notanish raqam — found=false", res.json().get("found") is False, res.text[:150])

res = client.get("/api/v1/internal/coordinators", headers=HEAD)
check("Koordinatorlar ro'yxati berildi", res.status_code == 200, res.text[:120])
check(
    "Ro'yxatda koordinator bor, a'zo yo'q",
    any(row["user_id"] == "c_coord03" for row in res.json())
    and all(row["user_id"] != "c_member03" for row in res.json()),
)

res = client.get("/api/v1/internal/health", headers=HEAD)
check("Salomatlik tekshiruvi", res.status_code == 200 and res.json().get("ok") is True, res.text[:120])

print("\n=== 6. Botdan rasm yuborish ===")
res = client.post(
    "/api/v1/internal/photo/770001",
    headers=HEAD,
    files={"file": ("bot.jpg", photo_bytes((200, 180, 160)), "image/jpeg")},
)
check("Botdagi rasm saytga saqlandi", res.status_code == 200, res.text[:150])
check("Guvohnoma tayyor holatga o'tdi", res.json().get("card_ready") is True, res.text[:150])
check(
    "Rasm fayli saqlandi",
    (settings.UPLOAD_DIR / "photos" / "c_coord03.jpg").exists(),
)

print("\n=== 7. Sertifikatlar ===")
db = SessionLocal()
template_path = event_certificate.template_dir() / "test_tpl.png"
Image.new("RGB", (1600, 1131), (250, 250, 245)).save(template_path)
db.add(
    CertificateTemplate(
        name="Sinov shabloni",
        file_path=str(template_path),
        kind="event",
        source="site",
        is_active=True,
    )
)
event = AttendanceEvent(
    code="EVT123",
    title="Yoshlar forumi",
    region_code="03",
    created_by="c_coord03",
    secret="x" * 16,
    certificate_template=str(template_path),
)
db.add(event)
db.flush()
db.add(
    AttendanceRecord(
        event_id=event.id,
        user_id="c_coord03",
        status="present",
        cert_code="AB12-CD34",
        cert_issued_at=datetime.utcnow(),
    )
)
db.commit()
db.close()

res = client.get("/api/v1/certificates/AB12-CD34")
check("Sertifikat ma'lumoti ochiq", res.status_code == 200, res.text[:150])
info = res.json()
check("Egasi ko'rsatildi", "c_coord03" in (info.get("full_name") or ""), str(info)[:150])
check("Rasm havolasi bor", info.get("image_url", "").endswith("/certificates/AB12-CD34.png"))
check(
    "Tekshiruv havolasi sayt manzili bilan",
    info.get("verify_url") == "https://frontofis.uz/verify/AB12-CD34",
    str(info.get("verify_url")),
)

res = client.get("/api/v1/certificates/AB12-CD34.png")
check("Sertifikat rasmi chizildi", res.status_code == 200, str(res.status_code))
check("PNG qaytdi", res.content[:4] == b"\x89PNG")
default_size = len(res.content)

res = client.get("/api/v1/certificates/AB12-CD34.png?download=true")
check(
    "Yuklab olish sarlavhasi to'g'ri",
    "attachment" in res.headers.get("content-disposition", ""),
    res.headers.get("content-disposition", ""),
)

res = client.get("/api/v1/verify/AB12-CD34")
check("Tekshiruvda sertifikat topildi", res.json().get("valid") is True, res.text[:150])
check("Tekshiruvda rasm havolasi bor", bool(res.json().get("image_url")), res.text[:150])

res = client.get("/api/v1/verify/cert_AB12-CD34")
check("Botdagi eski QR (cert_ prefiks) ishlaydi", res.json().get("valid") is True, res.text[:120])

res = client.get("/api/v1/me/certificates", headers=coord_h)
check("«Sertifikatlarim» ro'yxati ishlaydi", res.status_code == 200, res.text[:150])
check("Ro'yxatda sertifikat bor", any(row["code"] == "AB12-CD34" for row in res.json()), res.text[:150])
check(
    "Har birida rasm va tekshiruv havolasi",
    all(row["image_url"] and row["verify_url"] for row in res.json()),
)

res = client.get("/api/v1/certificates/YOQ-BUNDAY")
check("Mavjud bo'lmagan sertifikat (404)", res.status_code == 404, str(res.status_code))

print("\n=== 8. Sertifikat ko'rinishini sozlash ===")
res = client.get("/api/v1/admin/certificate-layout", headers=super_h)
check("Sozlama o'qildi", res.status_code == 200, res.text[:150])
layout = res.json()["layout"]
check("Ism maydoni bor", "name" in layout and "color" in layout["name"], str(layout)[:150])

layout["name"]["color"] = "#B00020"
layout["name"]["size"] = 0.12
layout["name"]["uppercase"] = True
res = client.put("/api/v1/admin/certificate-layout", headers=super_h, json={"layout": layout})
check("Sozlama saqlandi", res.status_code == 200, res.text[:150])

db = SessionLocal()
saved = template_layout.load(db)
db.close()
check("Rang saqlandi", saved["name"]["color"] == "#B00020", str(saved["name"]))
check("O'lcham saqlandi", saved["name"]["size"] == 0.12, str(saved["name"]))

res = client.get("/api/v1/certificates/AB12-CD34.png")
check("Yangi ko'rinishda qayta chizildi", res.status_code == 200 and len(res.content) != default_size,
      f"{default_size} → {len(res.content)}")

res = client.post(
    "/api/v1/admin/certificate-layout/preview.png", headers=super_h, json={"layout": layout}
)
check("Namuna chizildi", res.status_code == 200 and res.content[:4] == b"\x89PNG", str(res.status_code))

res = client.put("/api/v1/admin/certificate-layout", headers=coord_h, json={"layout": layout})
check("Koordinator sozlamani o'zgartira olmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.post("/api/v1/admin/certificate-layout/reset", headers=super_h)
check("Standart ko'rinish tiklandi",
      res.status_code == 200 and res.json()["layout"]["name"]["color"] == "#0E346E", res.text[:150])

print("\n=== 9. Ism bo'laklarga to'g'ri ajraladi ===")
check("Uch bo'lakli ism", card_service.split_name("Baxodirov Baxtiyor Shuhrat o'g'li")
      == ("Baxodirov", "Baxtiyor", "Shuhrat o'g'li"))
check("Ikki bo'lakli ism", card_service.split_name("Baxodirov Baxtiyor") == ("Baxodirov", "Baxtiyor", ""))
check("Bo'sh ism", card_service.split_name(None) == ("", "", ""))

print("\n=== 10. Barcha koordinatorlarga guvohnoma ===")
db = SessionLocal()
make_user(db, "c_coord05", Role.USER, "05")
make_user(db, "c_coord07", Role.USER, "07")
result = card_service.sync_all(db)
total = db.query(MemberCard).filter(MemberCard.is_active.is_(True)).count()
db.close()
check("Yangi koordinatorlarga guvohnoma yaratildi", result["created"] >= 2, str(result))
check("Faol guvohnomalar soni ortdi", total >= 3, str(total))


print("\n=== 11. Shablon tahrirchisi (har biri alohida) ===")
db = SessionLocal()
tpl = db.query(CertificateTemplate).filter(CertificateTemplate.name == "Sinov shabloni").first()
second_path = event_certificate.template_dir() / "test_tpl2.png"
Image.new("RGB", (1400, 990), (245, 248, 255)).save(second_path)
db.add(
    CertificateTemplate(
        name="Ikkinchi shablon", file_path=str(second_path),
        kind="volunteer", source="site", is_active=True,
    )
)
db.commit()
tpl_id = tpl.id
second_id = db.query(CertificateTemplate).filter(
    CertificateTemplate.name == "Ikkinchi shablon"
).first().id
db.close()

res = client.get("/api/v1/admin/fonts", headers=super_h)
check("Shriftlar ro'yxati berildi", res.status_code == 200 and len(res.json()) >= 5, res.text[:150])
check(
    "Har bir shriftda fayl, nom va havola bor",
    all(f.get("file") and f.get("label") and f.get("url") for f in res.json()),
)

res = client.get(f"/api/v1/admin/certificate-templates/{tpl_id}/layout", headers=super_h)
check("Shablon ko'rinishi ochildi", res.status_code == 200, res.text[:200])
info = res.json()
check("Rasm o'lchami berildi", info.get("width") == 1600 and info.get("height") == 1131, str(info)[:150])
check("Tahrirchi uchun rasm havolasi bor", info.get("image_url", "").endswith("/raw.png"))
check("Shriftlar ham qo'shib yuborildi", len(info.get("fonts", [])) >= 5)
check("Boshida o'z sozlamasi yo'q", info.get("custom") is False, str(info.get("custom")))

res = client.get(f"/api/v1/admin/certificate-templates/{tpl_id}/raw.png", headers=super_h)
check("Toza shablon rasmi ochildi", res.status_code == 200 and res.content[:4] == b"\x89PNG")

# Ismni surib, shriftini almashtiramiz (tahrirchidagi kabi)
layout = info["layout"]
layout["name"]["x"] = 0.3
layout["name"]["y"] = 0.4
layout["name"]["font_file"] = "Poppins-Bold.ttf"
layout["name"]["color"] = "#123456"

res = client.post(
    f"/api/v1/admin/certificate-templates/{tpl_id}/render.png",
    headers=super_h, json={"layout": layout},
)
check("Jonli natija chizildi (saqlanmasdan)", res.status_code == 200 and res.content[:4] == b"\x89PNG",
      str(res.status_code))

db = SessionLocal()
check(
    "Namuna chizish shablonni o'zgartirmadi",
    db.query(CertificateTemplate).filter(CertificateTemplate.id == tpl_id).first().layout is None,
)
db.close()

res = client.put(
    f"/api/v1/admin/certificate-templates/{tpl_id}/layout",
    headers=super_h, json={"layout": layout},
)
check("Shablon ko'rinishi saqlandi", res.status_code == 200, res.text[:150])

res = client.get(f"/api/v1/admin/certificate-templates/{tpl_id}/layout", headers=super_h)
saved = res.json()
check("Joylashuv saqlandi", saved["layout"]["name"]["x"] == 0.3, str(saved["layout"]["name"])[:120])
check("Shrift saqlandi", saved["layout"]["name"]["font_file"] == "Poppins-Bold.ttf")
check("Endi o'z sozlamasiga ega", saved.get("custom") is True)

res = client.get(f"/api/v1/admin/certificate-templates/{second_id}/layout", headers=super_h)
check(
    "Ikkinchi shablon o'z holicha qoldi",
    res.json()["layout"]["name"]["x"] == template_layout.CERTIFICATE_DEFAULT["name"]["x"]
    and res.json().get("custom") is False,
    str(res.json()["layout"]["name"])[:120],
)

# Sertifikat aynan shu shablon sozlamasi bilan chiziladi
res = client.get("/api/v1/certificates/AB12-CD34.png")
check("Sertifikat shablon sozlamasi bilan chizildi", res.status_code == 200, str(res.status_code))

res = client.post(f"/api/v1/admin/certificate-templates/{tpl_id}/layout/reset", headers=super_h)
check("Umumiy ko'rinishga qaytdi", res.status_code == 200, res.text[:150])
res = client.get(f"/api/v1/admin/certificate-templates/{tpl_id}/layout", headers=super_h)
check("Qaytargandan keyin o'z sozlamasi yo'q", res.json().get("custom") is False)

res = client.put(
    f"/api/v1/admin/certificate-templates/{tpl_id}/layout",
    headers=coord_h, json={"layout": layout},
)
check("Koordinator shablonni o'zgartira olmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.get("/api/v1/admin/certificate-templates/999999/layout", headers=super_h)
check("Mavjud bo'lmagan shablon (404)", res.status_code == 404, str(res.status_code))


print("\n=== 12. QR shablondagi izida ===")
import numpy as _np

res = client.get("/api/v1/certificates/AB12-CD34.png")
_img = Image.open(io.BytesIO(res.content)).convert("L")
_arr = _np.array(_img)
_W, _H = _img.size


def _density(cx: float, cy: float, side: float = 0.12) -> float:
    x1, x2 = int((cx - side / 2) * _W), int((cx + side / 2) * _W)
    y1, y2 = int((cy - side / 2) * _H), int((cy + side / 2) * _H)
    return float((_arr[y1:y2, x1:x2] < 100).mean())


check("QR shablon izida (0.5055 × 0.778)", _density(0.5055, 0.778) > 0.25,
      f"{_density(0.5055, 0.778):.0%}")
check("Eski noto'g'ri joy bo'sh (0.88 × 0.84)", _density(0.88, 0.84) < 0.02,
      f"{_density(0.88, 0.84):.0%}")
check("Sertifikat raqami o'ng ustunda", _density(0.705, 0.786, 0.06) > 0.03,
      f"{_density(0.705, 0.786, 0.06):.0%}")
check("Ism o'rtadagi chiziq ustida", _density(0.5, 0.47, 0.10) > 0.03,
      f"{_density(0.5, 0.47, 0.10):.0%}")

check("Standart QR markazi botdagi bilan bir xil",
      template_layout.CERTIFICATE_DEFAULT["qr"]["x"] == 0.5055
      and template_layout.CERTIFICATE_DEFAULT["qr"]["y"] == 0.778)
check("«Sertifikat raqami» yozuvi standartda bor",
      template_layout.CERTIFICATE_DEFAULT["note"]["text"] == "Sertifikat raqami")

print("\n=== 13. Menyu: tekshirish alohida, tarqatma materiallar ===")
res = client.get("/api/v1/menu", params={"lang": "uz"})
check("Menyu ochildi", res.status_code == 200, res.text[:150])
menu = res.json()
top_urls = [item["url"] for item in menu]
check("«Hujjat tekshirish» yuqori qatorda", "/verify" in top_urls, str(top_urls))

verify_index = top_urls.index("/verify") if "/verify" in top_urls else -1
contact_index = top_urls.index("/contact") if "/contact" in top_urls else -1
check("Aloqadan oldin turadi", 0 <= verify_index < contact_index, f"{verify_index} < {contact_index}")

contact = next((item for item in menu if item["url"] == "/contact"), {})
check(
    "Aloqa ichida endi yo'q",
    all(child["url"] != "/verify" for child in contact.get("children", [])),
    str([c["url"] for c in contact.get("children", [])]),
)

press = next((item for item in menu if item["url"] == "/news"), {})
check(
    "Matbuot xizmatida «Tarqatma materiallar» bor",
    any(child["url"] == "/materials" for child in press.get("children", [])),
    str([c["url"] for c in press.get("children", [])]),
)

print("\n=== 14. Tarqatma materiallar bo'limi ===")
res = client.post(
    "/api/v1/admin/content/materials",
    headers=super_h,
    json={"title_uz": "Yoshlar uchun buklet", "description_uz": "Namuna material",
          "external_url": "https://frontofis.uz", "is_published": True},
)
check("Bosh koordinator material qo'shdi", res.status_code == 201, res.text[:200])
material_id = res.json().get("id")
check("Turi avtomatik «material» bo'ldi", res.json().get("doc_type") == "material",
      str(res.json().get("doc_type")))

res = client.post(
    "/api/v1/admin/content/materials", headers=coord_h,
    json={"title_uz": "Ruxsatsiz"},
)
check("Koordinator qo'sha olmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.get("/api/v1/admin/content/materials", headers=super_h)
check("Materiallar ro'yxati ishlaydi", res.status_code == 200 and res.json()["total"] >= 1,
      res.text[:150])

res = client.get("/api/v1/documents", params={"doc_type": "material"})
check("Ochiq sahifada material ko'rinadi",
      any(row["id"] == material_id for row in res.json()), res.text[:200])

res = client.get("/api/v1/documents")
check("Normativ hujjatlar ro'yxatiga tushmaydi",
      all(row["id"] != material_id for row in res.json()), res.text[:150])

res = client.get("/api/v1/admin/content/documents", headers=super_h)
check("Hujjatlar bo'limida ham ko'rinmaydi",
      all(row["id"] != material_id for row in res.json()["items"]), res.text[:150])


print("\n=== 15. Botga sayt tadbirlari va sertifikatlari ===")
res = client.get("/api/v1/internal/events", headers=HEAD)
check("Sayt tadbirlari ro'yxati berildi", res.status_code == 200, res.text[:150])
check("Ro'yxatda EVT123 bor", any(row["code"] == "EVT123" for row in res.json()), res.text[:200])
evt = next((row for row in res.json() if row["code"] == "EVT123"), {})
check("Sertifikat shabloni borligi ko'rsatildi", evt.get("has_certificate") is True, str(evt)[:150])
check("Ishtirokchilar soni hisoblandi", evt.get("participants", 0) >= 1, str(evt.get("participants")))

res = client.get("/api/v1/internal/events", headers={"X-Internal-Token": "yolg'on"})
check("Kalitsiz tadbirlar yopiq (401)", res.status_code == 401, str(res.status_code))

# Botdan tadbir kodini kiritish → sertifikat
db = SessionLocal()
make_user(db, "c_bot_member", Role.MEMBER, "03", telegram_id=880777)
db.close()

res = client.post("/api/v1/internal/attend", headers=HEAD,
                  json={"telegram_id": 880777, "code": "EVT123"})
check("Botdan tadbirga yozildi", res.status_code == 200 and res.json().get("ok") is True,
      res.text[:200])
new_cert = res.json().get("cert_code")
check("Sertifikat kodi berildi", bool(new_cert), str(res.json())[:150])
check("Rasm manzili qaytdi", bool(res.json().get("image_path")), str(res.json())[:150])

res = client.post("/api/v1/internal/attend", headers=HEAD,
                  json={"telegram_id": 880777, "code": "EVT123"})
check("Ikkinchi marta ham o'sha sertifikat", res.json().get("cert_code") == new_cert,
      str(res.json())[:150])

res = client.post("/api/v1/internal/attend", headers=HEAD,
                  json={"telegram_id": 880777, "code": "YOQ-BUNDAY"})
check("Notanish kod rad etildi", res.json().get("ok") is False, res.text[:150])

res = client.post("/api/v1/internal/attend", headers=HEAD,
                  json={"telegram_id": 999111, "code": "EVT123"})
check("Bog'lanmagan hisob rad etildi", res.json().get("ok") is False, res.text[:150])

res = client.get(f"/api/v1/certificates/{new_cert}.png")
check("Botdan berilgan sertifikat chizildi", res.status_code == 200, str(res.status_code))

res = client.get("/api/v1/internal/certificates/880777", headers=HEAD)
check("Bot uchun sertifikatlar ro'yxati", res.status_code == 200 and len(res.json()) >= 1,
      res.text[:150])
check("Ro'yxatda tekshiruv havolasi bor",
      all(row.get("verify_url") for row in res.json()), res.text[:150])

print("\n=== 16. Sertifikatni butunlay o'chirish ===")
bot_h = login("c_bot_member")

res = client.delete(f"/api/v1/me/certificates/{new_cert}", headers=coord_h)
check("Begona sertifikatni o'chirib bo'lmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.delete("/api/v1/me/certificates/YOQ-BUNDAY", headers=bot_h)
check("Mavjud bo'lmagan kod (404)", res.status_code == 404, str(res.status_code))

res = client.delete(f"/api/v1/me/certificates/{new_cert}", headers=bot_h)
check("Egasi o'z sertifikatini o'chirdi", res.status_code == 200, res.text[:150])

res = client.get(f"/api/v1/verify/{new_cert}")
check("O'chirilgan sertifikat tekshiruvda topilmaydi", res.json().get("valid") is False,
      res.text[:150])
res = client.get(f"/api/v1/certificates/{new_cert}.png")
check("Rasmi ham berilmaydi (404)", res.status_code == 404, str(res.status_code))
res = client.get("/api/v1/me/certificates", headers=bot_h)
check("Ro'yxatdan ham chiqdi", all(row["code"] != new_cert for row in res.json()), res.text[:150])

res = client.get("/api/v1/internal/certificates/880777", headers=HEAD)
check("Botdagi ro'yxatdan ham yo'qoldi",
      all(row["code"] != new_cert for row in res.json()), res.text[:150])

# Bosh koordinator boshqaning sertifikatini ham o'chira oladi
res = client.delete("/api/v1/me/certificates/AB12-CD34", headers=super_h)
check("Bosh koordinator o'chira oladi", res.status_code == 200, res.text[:150])
res = client.get("/api/v1/verify/AB12-CD34")
check("U ham tekshiruvdan chiqdi", res.json().get("valid") is False, res.text[:150])


print("\n=== 17. Sertifikat hamma uchun (saytda hisobi bo'lmasa ham) ===")
db = SessionLocal()
open_event = AttendanceEvent(
    code="JUMA24",
    title="Juma tadbiri",
    region_code="03",
    created_by="c_coord03",
    secret="y" * 16,
    is_open=True,
    certificate_template=str(template_path),
)
db.add(open_event)
db.commit()
db.close()

res = client.post(
    "/api/v1/internal/attend", headers=HEAD,
    json={"telegram_id": 555444333, "code": "JUMA24", "full_name": "Karimov Alisher Anvar o‘g‘li"},
)
check("Saytda hisobi yo'q odam sertifikat oldi", res.json().get("ok") is True, res.text[:250])
guest_cert = res.json().get("cert_code")
check("Unga ham kod berildi", bool(guest_cert), str(res.json())[:150])

res = client.get(f"/api/v1/certificates/{guest_cert}")
check("Sertifikatda botdagi ismi turibdi",
      res.json().get("full_name") == "Karimov Alisher Anvar o‘g‘li", res.text[:200])

res = client.get(f"/api/v1/certificates/{guest_cert}.png")
check("Sertifikat rasmi chizildi", res.status_code == 200 and res.content[:4] == b"\x89PNG",
      str(res.status_code))

res = client.get(f"/api/v1/verify/{guest_cert}")
check("Tekshiruvda ham ismi ko'rinadi",
      res.json().get("valid") is True
      and res.json().get("full_name") == "Karimov Alisher Anvar o‘g‘li",
      res.text[:200])

res = client.get("/api/v1/internal/certificates/555444333", headers=HEAD)
check("Botdagi «sertifikatlarim»da chiqadi",
      any(row["code"] == guest_cert for row in res.json()), res.text[:200])

res = client.post(
    "/api/v1/internal/attend", headers=HEAD,
    json={"telegram_id": 555444333, "code": "JUMA24", "full_name": "Karimov Alisher Anvar o‘g‘li"},
)
check("Ikkinchi marta yangi kod berilmadi", res.json().get("cert_code") == guest_cert,
      str(res.json())[:150])

res = client.post(
    "/api/v1/internal/attend", headers=HEAD,
    json={"telegram_id": 555444999, "code": "JUMA24"},
)
check("Ismsiz so'rov tushunarli xabar beradi",
      res.json().get("ok") is False and "ism" in (res.json().get("detail") or "").lower(),
      res.text[:200])

# Yopilgan tadbir — faqat ro'yxatdagilar
db = SessionLocal()
closed = db.query(AttendanceEvent).filter(AttendanceEvent.code == "JUMA24").first()
closed.is_open = False
db.commit()
db.close()
res = client.post(
    "/api/v1/internal/attend", headers=HEAD,
    json={"telegram_id": 555000777, "code": "JUMA24", "full_name": "Yangi Odam"},
)
check("Yopilgan tadbirga yangi odam qo'shilmaydi", res.json().get("ok") is False, res.text[:200])


print("\n=== 18. Tadbir kodi turlicha kiritilsa ham topiladi ===")
db = SessionLocal()
reopened = db.query(AttendanceEvent).filter(AttendanceEvent.code == "JUMA24").first()
reopened.is_open = True
db.commit()
db.close()

for raw, label in [
    ("juma24", "kichik harfda"),
    ("  JUMA24  ", "bo'sh joy bilan"),
    ("#JUMA24", "«#» belgisi bilan"),
    ("JUMA-24", "chiziqcha bilan"),
    ("Juma 24", "orasida probel bilan"),
]:
    res = client.post(
        "/api/v1/internal/attend", headers=HEAD,
        json={"telegram_id": 666111222, "code": raw, "full_name": "Sinov Foydalanuvchi"},
    )
    check(f"Kod {label}: «{raw}»", res.json().get("ok") is True, res.text[:150])

# Sertifikat kodi kiritilsa ham chalkashtirmaydi
res = client.post(
    "/api/v1/internal/attend", headers=HEAD,
    json={"telegram_id": 666111222, "code": guest_cert, "full_name": "Sinov Foydalanuvchi"},
)
check("Sertifikat kodi kiritilsa — o'sha sertifikat qaytadi",
      res.json().get("cert_code") == guest_cert, res.text[:200])

res = client.post(
    "/api/v1/internal/attend", headers=HEAD,
    json={"telegram_id": 666111222, "code": "ALLAQAYSI", "full_name": "Sinov"},
)
check("Haqiqatan yo'q kod uchun tushunarli xabar",
      res.json().get("ok") is False and "topilmadi" in (res.json().get("detail") or ""),
      res.text[:200])


print("\n=== 19. Respublika tarkibi sahifasi ===")
db = SessionLocal()
make_user(db, "r_rep_coord", Role.REPUBLIC, "00",
          full_name="Rahimov Sardor Akmal o‘g‘li", supervised_regions="03,05")
make_user(db, "r_content", Role.CONTENT, "00", full_name="Matbuot Xizmati Xodimi")
db.close()

res = client.get("/api/v1/members", params={"group_type": "republic"})
check("Respublika tarkibi ochiq", res.status_code == 200, res.text[:150])
names = {row["full_name"] for row in res.json()}
check("Respublika koordinatori ro'yxatda", "Rahimov Sardor Akmal o‘g‘li" in names, str(names)[:200])
check("Matbuot xizmati ham ro'yxatda", "Matbuot Xizmati Xodimi" in names, str(names)[:200])
check("Bosh koordinator ham ko'rinadi", any("c_super" in name for name in names), str(names)[:200])
check("Hududiy koordinator bu yerda yo'q",
      all("c_coord03" not in name for name in names), str(names)[:200])

rep = next((row for row in res.json() if row["full_name"] == "Rahimov Sardor Akmal o‘g‘li"), {})
check("Lavozimi avtomatik qo'yildi", rep.get("position") == "Respublika koordinatori",
      str(rep.get("position")))
check("Mas'ul hududlari ko'rsatildi",
      len(rep.get("supervised") or []) == 2
      and all(any(word in name for word in ("Andijon", "Namangan")) for name in rep["supervised"]),
      str(rep.get("supervised")))
check("Turi «republic»", rep.get("group_type") == "republic", str(rep.get("group_type")))

res = client.get("/api/v1/members", params={"region_code": "03"})
check("Hududiy ro'yxatga respublika xodimlari aralashmadi",
      all(row["group_type"] != "republic" for row in res.json()), res.text[:200])

res = client.get("/api/v1/menu", params={"lang": "uz"})
about = next((item for item in res.json() if item["url"] == "/about"), {})
check("Menyuda «Respublika tarkibi» bor",
      any(child["url"] == "/about/republic" for child in about.get("children", [])),
      str([c["url"] for c in about.get("children", [])]))


print("\n=== 20. Tartib raqami: kim birinchi turadi ===")
db = SessionLocal()
first = db.query(User).filter(User.user_id == "r_rep_coord").first()
first.sort_order = 1
second = db.query(User).filter(User.user_id == "r_content").first()
second.sort_order = 5
db.commit()
db.close()

res = client.get("/api/v1/members", params={"group_type": "republic"})
order = [row["full_name"] for row in res.json()]
check("Tartib raqami 1 bo'lgan birinchi turibdi",
      order and order[0] == "Rahimov Sardor Akmal o‘g‘li", str(order)[:200])
check("Keyingisi ikkinchi o'rinda", len(order) > 1 and order[1] == "Matbuot Xizmati Xodimi",
      str(order)[:200])

# Admin panel: tartib va rasm ko'rinadi hamda o'zgartiriladi
res = client.get("/api/v1/admin/users", headers=super_h,
                 params={"sort": "order", "q": "r_rep_coord"})
check("Admin ro'yxati tartib bo'yicha ochildi", res.status_code == 200, res.text[:150])
rows = {row["user_id"]: row for row in res.json()["items"]}
check("Tartib raqami ko'rinadi", rows.get("r_rep_coord", {}).get("sort_order") == 1,
      str(rows.get("r_rep_coord", {}).get("sort_order")))

res = client.put(
    "/api/v1/admin/users/r_content",
    headers=super_h,
    json={"sort_order": 2, "avatar": "/static/uploads/photos/namuna.jpg",
          "position": "Matbuot kotibi"},
)
check("Tartib va rasm saqlandi", res.status_code == 200, res.text[:200])
check("Yangi tartib qaytdi", res.json().get("sort_order") == 2, str(res.json().get("sort_order")))
check("Rasm saqlandi", (res.json().get("avatar") or "").endswith("namuna.jpg"),
      str(res.json().get("avatar")))

res = client.get("/api/v1/members", params={"group_type": "republic"})
row = next((item for item in res.json() if item["full_name"] == "Matbuot Xizmati Xodimi"), {})
check("Saytdagi kartochkada rasm bor", bool(row.get("photo")), str(row)[:150])
check("Lavozim ham yangilandi", row.get("position") == "Matbuot kotibi", str(row.get("position")))

# Koordinatorlar ro'yxati ham tartibga bo'ysunadi
db = SessionLocal()
db.query(User).filter(User.user_id == "c_coord03").first().sort_order = 1
db.commit()
db.close()
res = client.get("/api/v1/members", params={"region_code": "03"})
# Ro'yxat boshida hudud administratori turadi, koordinatorlar orasida esa
# tartib raqami ishlaydi
names = [row["full_name"] for row in res.json()]
coordinators = [
    row["full_name"] for row in res.json() if row.get("position") != "Hudud administratori"
]
check("Hududiy ro'yxatda ham tartib ishlaydi",
      bool(coordinators) and coordinators[0].endswith("c_coord03 Otasi"),
      str(names)[:200])

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
