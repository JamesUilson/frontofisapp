"""Yangilik va e'lonni uch tilda yozish va saytda ko'rsatish.

  1. Yangilik uz/ru/en sarlavha, qisqacha matn va to'liq matn bilan saqlanadi
  2. `/admin/cms/news/{id}` tahrirlash uchun hamma tilni qaytaradi
     (ilgari ro'yxat faqat sarlavhani berardi — tahrirlashda matn yo'qolardi)
  3. Saytda so'ralgan til ko'rsatiladi, bo'sh bo'lsa o'zbekchasi
  4. E'lon ham uch tilda yoziladi va tahrirlanadi

Ishga tushirish:  python backend/tests/test_cms_languages.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-cms-lang-"))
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
from app.models import Role, User  # noqa: E402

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


init_db()

db = SessionLocal()
editor = db.query(User).filter(User.user_id == "cms-lang").first() or User(user_id="cms-lang")
editor.full_name = "Matbuot koordinatori"
editor.role = Role.CONTENT
editor.district = "00"
editor.password = hash_password(PASSWORD)
editor.is_active = True
editor.approval_status = "approved"
db.add(editor)
db.commit()
db.close()

response = client.post("/api/v1/auth/login", json={"user_id": "cms-lang", "password": PASSWORD})
assert response.status_code == 200, response.text
headers = {"Authorization": f"Bearer {response.json()['access_token']}"}

# ------------------------------------------------------------------- yangilik
print("\n1. Yangilikni uch tilda saqlash")

payload = {
    "category": "news",
    "title_uz": "Front-ofisda uchrashuv",
    "title_ru": "Встреча во фронт-офисе",
    "title_en": "Meeting at the front office",
    "excerpt_uz": "Qisqacha o'zbekcha",
    "excerpt_ru": "Кратко по-русски",
    "excerpt_en": "Short in English",
    "body_uz": "To'liq o'zbekcha matn",
    "body_ru": "Полный текст на русском",
    "body_en": "Full text in English",
    "is_published": True,
}
response = client.post("/api/v1/admin/cms/news", json=payload, headers=headers)
check("Yangilik yaratildi", response.status_code == 201, response.text[:200])
news_id = response.json().get("id") if response.status_code == 201 else None
slug = response.json().get("slug") if response.status_code == 201 else None

detail = client.get(f"/api/v1/admin/cms/news/{news_id}", headers=headers)
check("Tahrirlash uchun to'liq yozuv keladi", detail.status_code == 200, detail.text[:150])
data = detail.json() if detail.status_code == 200 else {}
for field in ("title", "excerpt", "body"):
    for code in ("uz", "ru", "en"):
        key = f"{field}_{code}"
        check(f"«{key}» saqlandi", data.get(key) == payload[key], str(data.get(key)))

print("\n2. Saytda tilga qarab ko'rsatiladi")
for code, expected_title, expected_body in (
    ("uz", payload["title_uz"], payload["body_uz"]),
    ("ru", payload["title_ru"], payload["body_ru"]),
    ("en", payload["title_en"], payload["body_en"]),
):
    response = client.get(f"/api/v1/news/{slug}", params={"lang": code})
    body = response.json() if response.status_code == 200 else {}
    check(f"[{code}] sarlavha to'g'ri", body.get("title") == expected_title, str(body.get("title")))
    check(f"[{code}] matn to'g'ri", body.get("body") == expected_body, str(body.get("body"))[:60])

print("\n3. Tahrirlaganda boshqa tillar yo'qolmaydi")
update = {**payload, "title_ru": "Обновлённый заголовок"}
response = client.put(f"/api/v1/admin/cms/news/{news_id}", json=update, headers=headers)
check("Yangilandi", response.status_code == 200, response.text[:150])

detail = client.get(f"/api/v1/admin/cms/news/{news_id}", headers=headers)
data = detail.json()
check("Ruscha sarlavha yangilandi", data.get("title_ru") == "Обновлённый заголовок")
check("Inglizcha matn joyida", data.get("body_en") == payload["body_en"])
check("O'zbekcha qisqacha matn joyida", data.get("excerpt_uz") == payload["excerpt_uz"])

print("\n4. Bo'sh tilda o'zbekchasi ko'rsatiladi")
only_uz = {
    "category": "news",
    "title_uz": "Faqat o'zbekcha",
    "body_uz": "Faqat o'zbekcha matn",
    "is_published": True,
}
response = client.post("/api/v1/admin/cms/news", json=only_uz, headers=headers)
check("Bir tilda ham saqlanadi", response.status_code == 201, response.text[:150])
fallback_slug = response.json().get("slug") if response.status_code == 201 else None

for code in ("ru", "en"):
    body = client.get(f"/api/v1/news/{fallback_slug}", params={"lang": code}).json()
    check(f"[{code}] o'zbekchaga qaytadi", body.get("title") == only_uz["title_uz"], str(body.get("title")))

# --------------------------------------------------------------------- e'lon
print("\n5. E'lon uch tilda")

announcement = {
    "title_uz": "Muhim e'lon",
    "title_ru": "Важное объявление",
    "title_en": "Important announcement",
    "body_uz": "O'zbekcha tavsif",
    "body_ru": "Описание по-русски",
    "body_en": "Description in English",
    "type": "info",
    "audience": "public",
    "is_active": True,
}
response = client.post("/api/v1/admin/cms/announcements", json=announcement, headers=headers)
check("E'lon yaratildi", response.status_code == 201, response.text[:150])
item_id = response.json().get("id") if response.status_code == 201 else None

rows = client.get("/api/v1/admin/cms/announcements", headers=headers).json()
row = next((item for item in rows if item["id"] == item_id), {})
for code in ("uz", "ru", "en"):
    check(f"E'lon sarlavhasi [{code}]", row.get(f"title_{code}") == announcement[f"title_{code}"])
    check(f"E'lon matni [{code}]", row.get(f"body_{code}") == announcement[f"body_{code}"])

for code in ("uz", "ru", "en"):
    public = client.get("/api/v1/announcements", params={"lang": code}).json()
    found = next((item for item in public if item["id"] == item_id), {})
    check(
        f"Saytda e'lon [{code}]",
        found.get("title") == announcement[f"title_{code}"],
        str(found.get("title")),
    )

print("\n6. E'lonni tahrirlash")
response = client.put(
    f"/api/v1/admin/cms/announcements/{item_id}",
    json={**announcement, "title_en": "Updated announcement"},
    headers=headers,
)
check("E'lon yangilandi", response.status_code == 200, response.text[:150])

rows = client.get("/api/v1/admin/cms/announcements", headers=headers).json()
row = next((item for item in rows if item["id"] == item_id), {})
check("Inglizcha sarlavha yangilandi", row.get("title_en") == "Updated announcement")
check("Ruscha matn joyida", row.get("body_ru") == announcement["body_ru"])

print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  • {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
