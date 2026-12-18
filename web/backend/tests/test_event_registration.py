"""Tadbirga ro'yxatdan o'tish va volontyor bedjigi.

  1. Forma sozlamalari: faqat matbuot xizmati/bosh administrator; savollar tekshiruvi
  2. Ochiq ro'yxatdan o'tish: saytga kirmasdan, majburiy savollar, takroriy telefon,
     yopiq forma, muddat
  3. Holatni tekshirish: ariza raqami + telefon
  4. Tasdiqlash: ommaviy, joylar soni, rad etish sababi, hudud cheklovi
  5. Bedjik: VL-raqam, PDF (yakka va ommaviy), yo'riqnoma qismi o'zgarmagan,
     /verify, kabinet, Excel

Ishga tushirish:  python backend/tests/test_event_registration.py
"""
from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-evreg-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Event, EventApplication, Role, User  # noqa: E402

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
    token = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_user(db, user_id: str, role: str, district: str | None, **extra) -> None:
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


init_db()
db = SessionLocal()
make_user(db, "er_content", Role.CONTENT, "00")
make_user(db, "er_super", Role.SUPERADMIN, "00")
make_user(db, "er_admin", Role.ADMIN, "03")
make_user(db, "er_member", Role.MEMBER, "03", full_name="Kabinet A'zosi", phone="+998 90 555 44 33")
start = datetime(2026, 11, 5, 9, 0)
event = Event(title_uz="Yoshlar forumi", starts_at=start, ends_at=start + timedelta(days=2), is_published=True)
hidden = Event(title_uz="Yashirin tadbir", starts_at=start, is_published=False)
db.add_all([event, hidden])
db.commit()
EVENT = event.id
HIDDEN = hidden.id
db.close()

content = login("er_content")
boss = login("er_super")
admin = login("er_admin")
member = login("er_member")


# ------------------------------------------------------------- 1. sozlamalar
print("1. Ro'yxatdan o'tish sozlamalari")

form = client.get(f"/api/v1/events/{EVENT}/registration").json()
check("Sozlanmagan tadbirda ro'yxat yopiq", form.get("is_open") is False and form.get("exists") is False)
check("Sana matni tadbirdan avtomatik", form["event"]["date_text"] == "05–07.11.2026", form["event"]["date_text"])

questions = [
    {"id": "q1size", "type": "dropdown", "label": "Futbolka o'lchami", "required": True, "options": ["S", "M", "L", "XL"]},
    {"id": "q2lang", "type": "multiple", "label": "Qaysi tillarni bilasiz?", "required": False, "options": ["O'zbek", "Rus", "Ingliz"]},
    {"id": "q3why", "type": "long", "label": "Nega volontyor bo'lmoqchisiz?", "required": True},
    {"id": "q4birth", "type": "date", "label": "Tug'ilgan sana", "required": False},
]
settings_payload = {
    "is_open": True, "mode": "form", "intro": "Forumga volontyorlar kerak", "deadline": None,
    "capacity": 3, "auto_approve": False, "badge_enabled": True, "badge_date": None, "questions": questions,
}
check(
    "Hudud administratori formani o'zgartira olmaydi",
    client.put(f"/api/v1/admin/events/{EVENT}/registration", json=settings_payload, headers=admin).status_code == 403,
)
bad = {**settings_payload, "questions": [{"id": "qbad1", "type": "single", "label": "Tanlang", "options": ["Faqat bitta"]}]}
check("Bitta variantli savol rad etiladi", client.put(f"/api/v1/admin/events/{EVENT}/registration", json=bad, headers=content).status_code == 422)
check(
    "Savolsiz «savollar bilan» rejimi rad etiladi",
    client.put(f"/api/v1/admin/events/{EVENT}/registration", json={**settings_payload, "questions": []}, headers=content).status_code == 422,
)
response = client.put(f"/api/v1/admin/events/{EVENT}/registration", json=settings_payload, headers=content)
check("Matbuot xizmati formani saqladi", response.status_code == 200, response.text[:200])
check("Saqlangan savollar soni", len(response.json().get("questions", [])) == 4)
form = client.get(f"/api/v1/events/{EVENT}/registration").json()
check("Forma ochiq, joylar 3", form["is_open"] is True and form["spots_left"] == 3 and len(form["questions"]) == 4)
listing = client.get("/api/v1/events", params={"limit": 50}).json()
check("Tadbirlar ro'yxatida «ro'yxat ochiq» belgisi", any(item["id"] == EVENT and item["registration_open"] for item in listing))
check("Admin forma ko'rinishida tahrirlash huquqi yo'q", client.get(f"/api/v1/admin/events/{EVENT}/registration", headers=admin).json().get("can_edit") is False)
check("Nashr qilinmagan tadbirga ochiq forma yo'q", client.get(f"/api/v1/events/{HIDDEN}/registration").status_code == 404)


# --------------------------------------------------------- 2. ariza topshirish
print("\n2. Ariza topshirish (saytga kirmasdan)")

base = {
    "last_name": "Bahodirov", "first_name": "Baxtiyorjon", "middle_name": "Baxodir o'g'li",
    "phone": "+998 90 111 22 33", "region_code": "03", "consent": True,
    "answers": {"q1size": "L", "q2lang": ["O'zbek", "Ingliz"], "q3why": "Yoshlarga yordam bermoqchiman", "q4birth": "2006-05-14"},
}
check(
    "Majburiy savolsiz rad etiladi",
    client.post(f"/api/v1/events/{EVENT}/register", json={**base, "answers": {"q1size": "L"}}).status_code == 400,
)
check(
    "Variantdan tashqari javob rad etiladi",
    client.post(f"/api/v1/events/{EVENT}/register", json={**base, "answers": {**base["answers"], "q1size": "XXL"}}).status_code == 400,
)
check(
    "Noto'g'ri sana rad etiladi",
    client.post(f"/api/v1/events/{EVENT}/register", json={**base, "answers": {**base["answers"], "q4birth": "14-05-2006"}}).status_code == 400,
)
check("Rozilik bo'lmasa rad etiladi", client.post(f"/api/v1/events/{EVENT}/register", json={**base, "consent": False}).status_code == 400)
check("Ismda raqam bo'lsa rad etiladi", client.post(f"/api/v1/events/{EVENT}/register", json={**base, "first_name": "Ali2"}).status_code == 422)
response = client.post(f"/api/v1/events/{EVENT}/register", json=base)
check("Ariza qabul qilindi", response.status_code == 201, response.text[:200])
first = response.json()
check("Ariza raqami berildi, holat — kutilmoqda", len(first.get("code", "")) == 6 and first.get("status") == "pending")
check(
    "Takroriy telefon rad etiladi",
    client.post(f"/api/v1/events/{EVENT}/register", json={**base, "phone": "90-111-22-33"}).status_code == 409,
)

def apply(last: str, phone: str, region: str = "03", headers=None):
    payload = {**base, "last_name": last, "phone": phone, "region_code": region}
    return client.post(f"/api/v1/events/{EVENT}/register", json=payload, headers=headers or {})

second = apply("Karimov", "+998901112244").json()
third = apply("Rahimov", "+998901112255", region="10").json()
fourth = apply("Nazarov", "+998901112266").json()
via_cabinet = apply("Kabinetov", "+998905554433", headers=member)
check("Kabinetdan kirgan holda ham topshiradi", via_cabinet.status_code == 201)


# --------------------------------------------------------- 3. holatni tekshirish
print("\n3. Ariza holati")

status_resp = client.post("/api/v1/events/applications/lookup", json={"code": first["code"].lower(), "phone": "901112233"})
check("Ariza raqami va telefon bilan topiladi", status_resp.status_code == 200 and status_resp.json()["status"] == "pending", status_resp.text[:150])
check("Tasdiqlanmaguncha bedjik yo'q", status_resp.json().get("badge_available") is False)
check(
    "Telefon mos kelmasa topilmaydi",
    client.post("/api/v1/events/applications/lookup", json={"code": first["code"], "phone": "+998909999999"}).status_code == 404,
)
check(
    "Tasdiqlanmagan arizaga bedjik berilmaydi",
    client.post("/api/v1/events/applications/badge", json={"code": first["code"], "phone": base["phone"]}).status_code == 409,
)


# ------------------------------------------------------------- 4. tasdiqlash
print("\n4. Ko'rib chiqish")

page = client.get(f"/api/v1/admin/events/{EVENT}/applications", headers=content).json()
ids = {item["last_name"]: item["id"] for item in page["items"]}
check("Matbuot xizmati barcha arizalarni ko'radi", page["counts"]["total"] == 5, str(page["counts"]))
check("Javoblar savol nomi bilan", any(answer["label"] == "Futbolka o'lchami" for answer in page["items"][-1]["answers"]))
admin_page = client.get(f"/api/v1/admin/events/{EVENT}/applications", headers=admin).json()
check("Hudud administratori faqat o'z hududini ko'radi", admin_page["counts"]["total"] == 4, str(admin_page["counts"]))
check(
    "Boshqa hududdagi arizani tasdiqlay olmaydi",
    client.post(f"/api/v1/admin/events/{EVENT}/applications/decide", json={"ids": [ids["Rahimov"]], "approve": True}, headers=admin).json().get("affected") == 0,
)
check(
    "Sababsiz rad etib bo'lmaydi",
    client.post(f"/api/v1/admin/events/{EVENT}/applications/decide", json={"ids": [ids["Nazarov"]], "approve": False}, headers=content).status_code == 400,
)
check(
    "Joylar sonidan ortiq tasdiqlab bo'lmaydi",
    client.post(
        f"/api/v1/admin/events/{EVENT}/applications/decide",
        json={"ids": [ids["Bahodirov"], ids["Karimov"], ids["Rahimov"], ids["Nazarov"]], "approve": True},
        headers=content,
    ).status_code == 409,
)
response = client.post(
    f"/api/v1/admin/events/{EVENT}/applications/decide",
    json={"ids": [ids["Bahodirov"], ids["Karimov"]], "approve": True},
    headers=admin,
)
check("Hudud administratori o'z hududidagini tasdiqladi", response.status_code == 200 and response.json()["affected"] == 2, response.text[:150])
response = client.post(
    f"/api/v1/admin/events/{EVENT}/applications/decide",
    json={"ids": [ids["Nazarov"]], "approve": False, "reason": "Yoshi to'g'ri kelmaydi"},
    headers=content,
)
check("Rad etildi", response.status_code == 200 and response.json()["affected"] == 1)
lookup = client.post("/api/v1/events/applications/lookup", json={"code": fourth["code"], "phone": "+998901112266"}).json()
check("Rad etish sababi arizachiga ko'rinadi", lookup["status"] == "rejected" and lookup["reject_reason"] == "Yoshi to'g'ri kelmaydi")

page = client.get(f"/api/v1/admin/events/{EVENT}/applications", params={"status": "approved"}, headers=content).json()
badge_ids = sorted(item["badge_id"] for item in page["items"])
check("Tasdiqlanganlarga VL-raqam berildi", len(badge_ids) == 2 and all(value.startswith("VL-") and len(value) == 7 for value in badge_ids), str(badge_ids))
form = client.get(f"/api/v1/events/{EVENT}/registration").json()
check("Qolgan joylar kamaydi", form["spots_left"] == 1)


# ---------------------------------------------------------------- 5. bedjik
print("\n5. Bedjik")

response = client.post("/api/v1/events/applications/badge", json={"code": first["code"], "phone": base["phone"]})
check("Arizachi bedjikni yuklab oladi (PDF)", response.status_code == 200 and response.headers["content-type"] == "application/pdf", response.text[:120])
reader = PdfReader(io.BytesIO(response.content))
page_obj = reader.pages[0]
check("A4 o'lchamli bitta varaq", len(reader.pages) == 1 and round(float(page_obj.mediabox.width)) == 595 and round(float(page_obj.mediabox.height)) == 842)
text = page_obj.extract_text() or ""
check(
    "3–4-qismlardagi yo'riqnoma o'zgarmagan",
    all(part in text for part in ("YO'RIQNOMA", "Varaqni tayyorlang", "Gorizontal buklang", "Vertikal buklang", "YAKUN", "OLD TOMON", "ORQA TOMON")),
)
template_text = PdfReader(str(ROOT / "static" / "badges" / "template.pdf")).pages[0].extract_text()
check("Yo'riqnoma matni shablon bilan aynan bir xil", text == template_text)
images = page_obj["/Resources"]["/XObject"]
sizes = sorted((int(obj.get_object()["/Width"]), int(obj.get_object()["/Height"])) for obj in images.values())
check("Old va orqa tomon to'liq sifatli rasm", sizes == [(1440, 2048), (1440, 2048)], str(sizes))

response = client.get(f"/api/v1/admin/events/{EVENT}/badges", headers=content)
check("Ommaviy bedjiklar — bitta PDF, har biri alohida varaq", response.status_code == 200 and len(PdfReader(io.BytesIO(response.content)).pages) == 2)
response = client.get(f"/api/v1/admin/event-applications/{ids['Nazarov']}/badge", headers=content)
check("Rad etilganga bedjik yo'q", response.status_code == 409)

# Shablonlar: yo'riqnomasiz (old+orqa bitta varaqda) va ikki tomonlama
response = client.get(f"/api/v1/admin/events/{EVENT}/badges", params={"layout": "sheet"}, headers=content)
sheet_pdf = PdfReader(io.BytesIO(response.content)) if response.status_code == 200 else None
check("Yo'riqnomasiz: 2 bedjik bitta varaqda", sheet_pdf is not None and len(sheet_pdf.pages) == 1, response.text[:120])
check("Yo'riqnomasiz varaqda yo'riqnoma matni yo'q",
      sheet_pdf is not None and "YO'RIQNOMA" not in (sheet_pdf.pages[0].extract_text() or ""))
check("Yo'riqnomasiz varaqda 4 ta rasm (2 × old/orqa)",
      sheet_pdf is not None and len(sheet_pdf.pages[0]["/Resources"]["/XObject"]) == 4)
check("Fayl nomida shablon", "sheet" in response.headers.get("content-disposition", ""))
response = client.get(f"/api/v1/admin/events/{EVENT}/badges", params={"layout": "duplex"}, headers=content)
duplex_pdf = PdfReader(io.BytesIO(response.content)) if response.status_code == 200 else None
check("Ikki tomonlama: old va orqa alohida varaqlarda", duplex_pdf is not None and len(duplex_pdf.pages) == 2)
check("Noma'lum shablon — 422",
      client.get(f"/api/v1/admin/events/{EVENT}/badges", params={"layout": "xyz"}, headers=content).status_code == 422)
response = client.put(f"/api/v1/admin/events/{EVENT}/registration", json={**settings_payload, "badge_layout": "sheet"}, headers=content)
check("Tadbirning standart shabloni saqlandi", response.status_code == 200 and response.json().get("badge_layout") == "sheet", response.text[:160])
response = client.get(f"/api/v1/admin/events/{EVENT}/badges", headers=content)
check("Standart shablon ishlatiladi", response.status_code == 200 and len(PdfReader(io.BytesIO(response.content)).pages) == 1)
client.put(f"/api/v1/admin/events/{EVENT}/registration", json={**settings_payload, "badge_layout": "fold"}, headers=content)

from app.services import verify_token as _vt  # noqa: E402

plain = client.get(f"/api/v1/verify/{badge_ids[0]}").json()
check("Imzosiz bedjik raqami — qisqartirilgan javob", plain.get("limited") is True and plain.get("valid") is True, str(plain)[:200])
verify = client.get(f"/api/v1/verify/{_vt.sign('badge', badge_ids[0])}").json()
check("QR — /verify da bedjik tekshiriladi", verify.get("valid") is True and verify.get("kind") == "badge" and "Yoshlar forumi" in (verify.get("title") or ""), str(verify)[:200])
check("Tekshiruvda sana", verify.get("issued_date") == "05–07.11.2026")

mine = client.get("/api/v1/my/event-applications", headers=member).json()
check("Kabinetda arizalarim ko'rinadi", len(mine) == 1 and mine[0]["event"]["title"] == "Yoshlar forumi")
response = client.patch(
    f"/api/v1/admin/event-applications/{ids['Kabinetov']}", json={"first_name": "Jasurbek", "last_name": "Kabinetov"}, headers=content
)
check("Ism xatosini to'g'rilash", response.status_code == 200 and response.json()["first_name"] == "Jasurbek")
client.post(f"/api/v1/admin/events/{EVENT}/applications/decide", json={"ids": [ids["Kabinetov"]], "approve": True}, headers=content)
check("Joylar to'lgach ro'yxat yopiladi", client.get(f"/api/v1/events/{EVENT}/registration").json()["closed_reason"] == "full")
check("To'lgan tadbirga ariza qabul qilinmaydi", apply("Kechikkan", "+998901119999").status_code == 409)
mine = client.get("/api/v1/my/event-applications", headers=member).json()
response = client.get(f"/api/v1/my/event-applications/{mine[0]['id']}/badge", headers=member)
check("Kabinetdan bedjik yuklab olinadi", response.status_code == 200 and response.content[:4] == b"%PDF")

response = client.get(f"/api/v1/admin/events/{EVENT}/applications/export", headers=content)
check("Excel eksport", response.status_code == 200 and response.content[:2] == b"PK")
from openpyxl import load_workbook  # noqa: E402

sheet = load_workbook(io.BytesIO(response.content)).active
header = [cell.value for cell in sheet[1]]
check("Excel'da savollar ustun bo'lib chiqadi", "Futbolka o'lchami" in header and "Nega volontyor bo'lmoqchisiz?" in header)

# Muddat va to'g'ridan-to'g'ri ariza
response = client.put(
    f"/api/v1/admin/events/{EVENT}/registration",
    json={**settings_payload, "capacity": None, "mode": "direct", "questions": [], "deadline": (datetime.utcnow() - timedelta(hours=1)).isoformat()},
    headers=content,
)
check("Savolsiz (to'g'ridan-to'g'ri) rejim saqlandi", response.status_code == 200 and response.json()["mode"] == "direct")
check("Muddat o'tgach yopiladi", client.get(f"/api/v1/events/{EVENT}/registration").json()["closed_reason"] == "deadline")
client.put(
    f"/api/v1/admin/events/{EVENT}/registration",
    json={**settings_payload, "capacity": None, "mode": "direct", "questions": [], "auto_approve": True, "badge_date": "5-noyabr, 2026"},
    headers=content,
)
response = apply("Avtomatov", "+998901117777")
check("Avtomatik tasdiqlash: darhol bedjik raqami", response.status_code == 201 and response.json().get("badge_id", "").startswith("VL-"), response.text[:150])
check("Bedjik sanasi qo'lda belgilanadi", client.get(f"/api/v1/events/{EVENT}/registration").json()["event"]["date_text"] == "5-noyabr, 2026")
# Familiyasiz: bedjikda «Ism Otasining ismi»
check(
    "Familiya ham, otasining ismi ham bo'lmasa rad etiladi",
    client.post(
        f"/api/v1/events/{EVENT}/register",
        json={**base, "last_name": None, "middle_name": None, "phone": "+998901118888"},
    ).status_code == 422,
)
response = client.post(
    f"/api/v1/events/{EVENT}/register",
    json={**base, "last_name": "", "first_name": "Shaxnoza", "middle_name": "Muqumjon qizi", "phone": "+998901118899"},
)
check("Familiyasiz ariza qabul qilindi", response.status_code == 201, response.text[:150])
page = client.get(f"/api/v1/admin/events/{EVENT}/applications", params={"q": "Shaxnoza"}, headers=content).json()
check("Familiya bo'lmasa bedjikda ism va otasining ismi", page["items"][0]["badge_name"] == "Shaxnoza Muqumjon qizi", str(page["items"][:1])[:200])
page = client.get(f"/api/v1/admin/events/{EVENT}/applications", params={"q": "Bahodirov"}, headers=content).json()
check("Familiya bo'lsa bedjikda faqat familiya va ism (otasining ismisiz)", page["items"][0]["badge_name"] == "Bahodirov Baxtiyorjon")
from app.api.v1.event_registration import _badge_data  # noqa: E402

db = SessionLocal()
row = db.query(EventApplication).filter(EventApplication.first_name == "Shaxnoza").first()
check("Bedjik chizilganda ham shu ism", _badge_data(row, db.query(Event).get(EVENT), None).full_name == "Shaxnoza Muqumjon qizi")
db.close()
check("O'chirish", client.delete(f"/api/v1/admin/event-applications/{ids['Nazarov']}", headers=content).status_code == 200)

db = SessionLocal()
check("Bazada arizalar to'g'ri", db.query(EventApplication).filter(EventApplication.event_id == EVENT).count() == 6)
db.close()

print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
