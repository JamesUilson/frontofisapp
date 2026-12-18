"""Guvohnoma va sertifikatlar: sayt bot ma'lumotlarini to'g'ri ko'rsatadimi.

Zanjir: bot bazasi PostgreSQL'ga ko'chiriladi → sayt shu bazada ishga
tushadi → profil, guvohnoma rasmi (PNG) va ochiq tekshiruv sinaladi.
QR kod haqiqatan o'qiladimi — jsQR emas, Pillow bilan tekshiriladi.

Ishga tushirish:  python backend/tests/test_membership_card.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOT_DIR = Path.home() / "Desktop" / "frontofis-bot"
for candidate in (BOT_DIR, Path("/sessions/laughing-keen-ritchie/mnt/frontofis-bot")):
    if candidate.exists():
        BOT_DIR = candidate
        break

sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "deploy"))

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


WORK = Path(tempfile.mkdtemp(prefix="frontofis-card-"))
candidates = sorted(BOT_DIR.glob("yoshlar_fronti*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
if not candidates:
    sys.exit("Bot bazasi topilmadi")
BOT_DB = WORK / "bot.db"
shutil.copy(candidates[0], BOT_DB)

import pgserver  # noqa: E402

server = pgserver.get_server(str(WORK / "pgdata"))
DSN = server.get_uri()

os.environ["DATABASE_URL"] = DSN.replace("postgresql://", "postgresql+psycopg://")
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"

print("\n=== 1. Bot bazasini ko'chirish ===")
from migrate_bot_to_postgres import migrate  # noqa: E402

check("Ko'chirish tugadi", migrate(BOT_DB, DSN, replace=True, dry_run=False) == 0)

print("\n=== 2. Sayt bazasi shu bazada ===")
from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, User  # noqa: E402
from app.services import bot_data, membership_card  # noqa: E402

init_db()
check("Sayt jadvallari yaratildi", True)

db = SessionLocal()
check("Bot ma'lumotlari topildi", bot_data.available(db) is True)

# Haqiqiy guvohnoma egasini olamiz
import psycopg  # noqa: E402

with psycopg.connect(DSN) as pg:
    card_row = pg.execute(
        "SELECT card_id, user_id, last_name, first_name FROM bot.membership_cards LIMIT 1"
    ).fetchone()
    cert_row = pg.execute(
        "SELECT cert_code, user_id FROM bot.test_results "
        "WHERE cert_code IS NOT NULL AND passed = 1 LIMIT 1"
    ).fetchone()
    vol_row = pg.execute(
        "SELECT cert_code FROM bot.volunteer_participants "
        "WHERE cert_issued = 1 AND cert_code IS NOT NULL LIMIT 1"
    ).fetchone()

check("Bazada guvohnoma bor", card_row is not None, str(card_row))
check("Bazada sertifikat bor", cert_row is not None, str(cert_row))

CARD_ID, CARD_OWNER = (card_row[0], card_row[1]) if card_row else (None, None)
CERT_CODE = cert_row[0] if cert_row else None
VOL_CODE = vol_row[0] if vol_row else None

PASSWORD = "Test!12345"
user = User(
    user_id="card_test",
    full_name="Guvohnoma Egasi",
    role=Role.USER,
    district="03",
    region_code="03",
    password=hash_password(PASSWORD),
    is_active=True,
    must_change_password=False,
    telegram_id=CARD_OWNER,
)
db.add(user)
db.commit()
db.close()

client = TestClient(app)
res = client.post("/api/v1/auth/login", json={"user_id": "card_test", "password": PASSWORD})
check("Foydalanuvchi kirdi", res.status_code == 200, res.text[:150])
headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

print("\n=== 3. Profil: guvohnoma va sertifikatlar ===")
res = client.get("/api/v1/me/bot-profile", headers=headers)
check("Profil ochildi", res.status_code == 200, res.text[:200])
data = res.json() if res.status_code == 200 else {}
check("Telegram hisobi bog'langan", data.get("linked") is True, str(data)[:200])
# Yangi tartib: koordinatorga guvohnoma sayt hisobidan avtomatik beriladi,
# botdagi eski guvohnoma esa /verify da topilaveradi
SITE_CARD_ID = (data.get("card") or {}).get("card_id")
check("Koordinatorga guvohnoma berildi", bool(SITE_CARD_ID), str(data.get("card"))[:200])
# Yangi qoida: guvohnoma raqami — foydalanuvchining logini (bo'sh bo'lsa hudud kodi bilan)
check("Raqam login bilan bir xil", SITE_CARD_ID == "CARDTEST", str(SITE_CARD_ID))
if data.get("card"):
    card = data["card"]
    check("F.I.Sh. to'liq", bool(card.get("full_name")), str(card.get("full_name")))
    check("Amal qilish muddati bor", bool(card.get("expires_date")), str(card.get("expires_date")))
    check("Rasm havolalari bor", card["front_url"].endswith("front.png") and card["back_url"].endswith("back.png"))

print("\n=== 4. Guvohnoma rasmi (PNG) ===")
# Guvohnoma rasmi 3×4 fotosurat yuklangandan keyin chiziladi
import io as _io

from PIL import Image as _Image

_buf = _io.BytesIO()
_Image.new("RGB", (900, 1200), (190, 205, 225)).save(_buf, format="JPEG")
res = client.post(
    "/api/v1/me/photo", headers=headers,
    files={"file": ("photo.jpg", _buf.getvalue(), "image/jpeg")},
)
check("3×4 rasm yuklandi", res.status_code == 200, res.text[:150])

for side in ("front", "back"):
    res = client.get(f"/api/v1/me/card/{side}.png", headers=headers)
    check(f"{side}.png qaytdi", res.status_code == 200, f"{res.status_code} {res.text[:120]}")
    if res.status_code == 200:
        check(f"{side}: PNG formati", res.content[:8] == b"\x89PNG\r\n\x1a\n")
        check(f"{side}: hajmi mos ({len(res.content) // 1024} KB)", len(res.content) > 50_000)

# Rasm o'lchami va QR kodni tekshiramiz
res = client.get("/api/v1/me/card/back.png", headers=headers)
if res.status_code == 200:
    import io

    from PIL import Image

    image = Image.open(io.BytesIO(res.content))
    check("Orqa tomon o'lchami shablonga teng", image.size == Image.open(membership_card.BACK_TEMPLATE).size, str(image.size))

    # QR kodni piksel darajasida solishtiramiz: kutilgan havoladan QR yasab,
    # kartadagi QR maydoni bilan taqqoslaymiz
    import qrcode

    qx, qy, qs = membership_card.B_QR
    on_card = image.crop((qx, qy, qx + qs, qy + qs)).convert("L")

    from app.services import card_service as _cs

    expected_url = f"https://frontofis.uz/verify/{_cs.verify_code(SITE_CARD_ID)}"
    builder = qrcode.QRCode(
        version=None, box_size=10, border=0,
        error_correction=qrcode.constants.ERROR_CORRECT_Q,
    )
    builder.add_data(expected_url)
    builder.make(fit=True)
    expected = builder.make_image(fill_color=membership_card.INK, back_color="white")
    expected = expected.convert("RGB").resize((qs, qs), Image.NEAREST).convert("L")

    diff = sum(
        1
        for a, b in zip(on_card.getdata(), expected.getdata())
        if (a < 128) != (b < 128)
    )
    ratio = diff / (qs * qs)
    check("QR kod kutilgan havolaga mos", ratio < 0.01, f"farq {ratio:.1%}")

    wrong = qrcode.QRCode(version=None, box_size=10, border=0,
                          error_correction=qrcode.constants.ERROR_CORRECT_Q)
    wrong.add_data("https://frontofis.uz/verify/000000")
    wrong.make(fit=True)
    wrong_img = wrong.make_image(fill_color=membership_card.INK, back_color="white")
    wrong_img = wrong_img.convert("RGB").resize((qs, qs), Image.NEAREST).convert("L")
    wrong_diff = sum(
        1 for a, b in zip(on_card.getdata(), wrong_img.getdata()) if (a < 128) != (b < 128)
    ) / (qs * qs)
    check("Boshqa havolaning QR'i mos kelmaydi (nazorat)", wrong_diff > 0.05, f"farq {wrong_diff:.1%}")

print("\n=== 5. Ochiq tekshiruv (/verify) ===")
res = client.get(f"/api/v1/verify/{SITE_CARD_ID}")
check("Yangi guvohnoma topildi", res.json().get("valid") is True, res.text[:150])
check("Manba — sayt", res.json().get("source") == "site", str(res.json().get("source")))

res = client.get(f"/api/v1/verify/{CARD_ID}")
check("Botdagi eski guvohnoma ham topildi", res.status_code == 200 and res.json()["valid"] is True, res.text[:200])
check("Manba — bot", res.json().get("source") == "bot", str(res.json().get("source")))
if res.status_code == 200 and res.json().get("valid"):
    body = res.json()
    check("Turi — guvohnoma", body["kind"] == "card", str(body["kind"]))
    check("Egasining ismi bor", bool(body.get("full_name")), str(body.get("full_name")))

if CERT_CODE:
    res = client.get(f"/api/v1/verify/{CERT_CODE}")
    body = res.json()
    check("Test sertifikati topildi", body.get("valid") is True and body.get("kind") == "test", str(body)[:200])
    check("Natija foizi hisoblandi", body.get("percent") is not None, str(body.get("percent")))
    res = client.get(f"/api/v1/verify/{CERT_CODE.lower()}")
    check("Kichik harfda ham topiladi", res.json().get("valid") is True)

if VOL_CODE:
    res = client.get(f"/api/v1/verify/{VOL_CODE}")
    check("Volontyorlik sertifikati topildi", res.json().get("valid") is True, res.text[:150])

res = client.get("/api/v1/verify/YOQ-99999")
check("Soxta kod rad etildi", res.json().get("valid") is False)
res = client.get("/api/v1/verify/000000")
check("Mavjud bo'lmagan ID rad etildi", res.json().get("valid") is False)

print("\n=== 6. Bog'lanmagan foydalanuvchi ===")
db = SessionLocal()
db.add(
    User(
        user_id="card_test2", full_name="Bog'lanmagan", role=Role.USER, district="03",
        password=hash_password(PASSWORD), is_active=True, must_change_password=False,
    )
)
db.commit()
db.close()

res = client.post("/api/v1/auth/login", json={"user_id": "card_test2", "password": PASSWORD})
headers2 = {"Authorization": f"Bearer {res.json()['access_token']}"}
res = client.get("/api/v1/me/bot-profile", headers=headers2)
check("Bog'lanmagan foydalanuvchi uchun linked=false", res.json().get("linked") is False, res.text[:150])
res = client.get("/api/v1/me/card/front.png", headers=headers2)
check("Rasmsiz koordinatorga 409 (rasm so'raladi)", res.status_code == 409, str(res.status_code))
check("Izoh tushunarli", "rasm" in res.text.lower(), res.text[:120])

print("\n=== 7. Eski funksiyalar buzilmadi ===")
for path in ["/api/v1/health", "/api/v1/landing", "/api/v1/members", "/api/v1/coordinators"]:
    res = client.get(path)
    check(f"GET {path}", res.status_code == 200, str(res.status_code))

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)

server.cleanup()
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
