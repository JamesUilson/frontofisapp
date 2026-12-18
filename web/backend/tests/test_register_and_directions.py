"""Saytdan a'zo bo'lib ro'yxatdan o'tish va yo'nalishlar kartalari.

  1. `/auth/register` — ariza: hisob ochiladi, holati «pending»
  2. Tasdiqlanmagan a'zo ham kirib **testni ishlay oladi** (sertifikat uchun)
  3. Bosh koordinator tasdiqlagach a'zo bo'ladi
  4. Takroriy telefon/e-pochta bilan ariza qabul qilinmaydi
  5. Yo'nalishlarda rang va ikonka bor — kartalar chiroyli chiqishi uchun
  6. Test sozlamasi: sertifikat beriladigan bo'lsa shablon majburiy

Ishga tushirish:  python backend/tests/test_register_and_directions.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-register-"))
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
    CertificateTemplate,
    Quiz,
    QuizDirection,
    QuizQuestion,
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


# ------------------------------------------------------------------ tayyorgarlik
init_db()

db = SessionLocal()

boss = db.query(User).filter(User.user_id == "reg-boss").first() or User(user_id="reg-boss")
boss.full_name = "Bosh koordinator"
boss.role = Role.SUPERADMIN
boss.district = "00"
boss.password = hash_password(PASSWORD)
boss.is_active = True
boss.approval_status = "approved"
db.add(boss)

template = db.query(CertificateTemplate).filter(CertificateTemplate.name == "Reg sinov").first()
if not template:
    template = CertificateTemplate(
        name="Reg sinov",
        kind="test",
        source="site",
        file_path="static/templates/reg-sinov.png",
        is_active=True,
    )
    db.add(template)

direction = db.query(QuizDirection).filter(QuizDirection.slug == "kiberjinoyatchilik").first()
db.commit()

quiz = db.query(Quiz).filter(Quiz.title == "Reg sinov testi").first()
if not quiz:
    quiz = Quiz(
        direction_id=direction.id if direction else None,
        title="Reg sinov testi",
        time_limit=10,
        question_count=2,
        pass_percent=50,
        has_certificate=True,
        template_id=template.id,
        points=3,
        is_active=True,
    )
    db.add(quiz)
    db.commit()
    for index in range(2):
        db.add(
            QuizQuestion(
                quiz_id=quiz.id,
                question_text=f"Sinov savol {index + 1}?",
                option_a="To'g'ri",
                option_b="Xato",
                option_c="Xato",
                option_d="Xato",
                correct_answer="A",
            )
        )
    db.commit()
quiz_id = quiz.id
template_id = template.id
db.close()


# ------------------------------------------------------------- 1. ro'yxatdan o'tish
print("\n1. A'zolikka ariza")

payload = {
    "full_name": "Sinov Foydalanuvchi Oglи",
    "phone": "+998901112233",
    "district": "14",
    "password": PASSWORD,
    "email": "sinov.register@example.com",
    # Yo'nalish majburiy: A — OTM talabalari, B — tuman yoshlari
    "sector": "B",
}
response = client.post("/api/v1/auth/register", json=payload)
check("Ariza qabul qilindi", response.status_code == 201, response.text[:200])
new_id = response.json().get("user_id", "") if response.status_code == 201 else ""
check("Login ID raqamli berildi", new_id.isdigit(), new_id)
check("ID 50000 dan boshlanadi", bool(new_id) and int(new_id) >= 50000, new_id)

db = SessionLocal()
row = db.query(User).filter(User.user_id == new_id).first()
check("Hisob a'zo roli bilan ochildi", row is not None and row.role == Role.MEMBER)
check("Holati «pending»", row is not None and row.approval_status == "pending")
check("Hudud saqlandi", row is not None and row.district == "14")
db.close()

# to'liq bo'lmagan ma'lumotlar
check(
    "Familiyasiz ariza rad etiladi",
    client.post("/api/v1/auth/register", json={**payload, "full_name": "Alisher"}).status_code == 422,
)
check(
    "Noto'g'ri hudud rad etiladi",
    client.post(
        "/api/v1/auth/register",
        json={**payload, "district": "99", "phone": "+998901112255", "email": None},
    ).status_code
    == 400,
)
check(
    "Qisqa parol rad etiladi",
    client.post(
        "/api/v1/auth/register", json={**payload, "password": "123", "phone": "+998901112266"}
    ).status_code
    == 422,
)

print("\n2. Takroriy ariza")
check(
    "Bir xil telefon ikkinchi marta o'tmaydi",
    client.post("/api/v1/auth/register", json={**payload, "email": None}).status_code == 409,
)
check(
    "Bir xil e-pochta ikkinchi marta o'tmaydi",
    client.post(
        "/api/v1/auth/register", json={**payload, "phone": "+998901119999"}
    ).status_code
    == 409,
)

# -------------------------------------------------- 3. tasdiqlashni kutayotgan a'zo
print("\n3. Tasdiqlashni kutayotgan a'zo testni ishlaydi")

headers = login(new_id)
me = client.get("/api/v1/auth/me", headers=headers)
check("Kabinetga kira oladi", me.status_code == 200, me.text[:120])
check("Holati javobda ko'rinadi", me.json().get("approval_status") == "pending")

start = client.post(f"/api/v1/quizzes/{quiz_id}/start", headers=headers)
check("Testni boshlay oladi", start.status_code == 200, start.text[:200])

if start.status_code == 200:
    data = start.json()
    answers = {str(item["id"]): "A" for item in data["questions"]}
    finish = client.post(
        f"/api/v1/attempts/{data['attempt_id']}/finish",
        json={"answers": answers},
        headers=headers,
    )
    check("Natija hisoblandi", finish.status_code == 200, finish.text[:200])
    result = finish.json() if finish.status_code == 200 else {}
    check("Test o'tildi", result.get("passed") is True, str(result)[:150])
    check("Sertifikat kodi berildi", bool(result.get("cert_code")), str(result)[:150])

    code = result.get("cert_code")
    if code:
        verify = client.get(f"/api/v1/verify/{code}")
        check("Sertifikat saytda tasdiqlanadi", verify.status_code == 200, verify.text[:150])

attempts = client.get("/api/v1/me/quiz-attempts", headers=headers)
check("Kabinetda natijalar ko'rinadi", attempts.status_code == 200 and len(attempts.json()) >= 1)

# ------------------------------------------------------------- 4. tasdiqlash
print("\n4. Bosh koordinator tasdiqlaydi")

boss_headers = login("reg-boss")
pending = client.get("/api/v1/admin/membership/pending", headers=boss_headers)
check("Ariza ro'yxatda turibdi", pending.status_code == 200)
check(
    "Yangi a'zo ro'yxatda bor",
    any(item["user_id"] == new_id for item in pending.json()) if pending.status_code == 200 else False,
)

decide = client.post(
    f"/api/v1/admin/membership/{new_id}/decide",
    json={"approve": True, "district": "14"},
    headers=boss_headers,
)
check("Tasdiqlandi", decide.status_code == 200, decide.text[:150])

db = SessionLocal()
row = db.query(User).filter(User.user_id == new_id).first()
check("Holat «approved» bo'ldi", row is not None and row.approval_status == "approved")
check("Roli a'zo bo'lib qoldi", row is not None and row.role == Role.MEMBER)
db.close()

me = client.get("/api/v1/auth/me", headers=headers)
check("Endi holat «approved» ko'rinadi", me.json().get("approval_status") == "approved")

# --------------------------------------------------------- 5. yo'nalish kartalari
print("\n5. Yo'nalishlar kartalari")

directions = client.get("/api/v1/directions")
check("Yo'nalishlar ochiq (avtorizatsiyasiz)", directions.status_code == 200)
items = directions.json() if directions.status_code == 200 else []
check("Oltita asosiy yo'nalish bor", len(items) >= 6, str(len(items)))
check("Har birida rang bor", all(item.get("color") for item in items))
check("Har birida ikonka bor", all(item.get("icon") for item in items))
check(
    "Kiberjinoyatchilik yo'nalishi bor",
    any(item["slug"] == "kiberjinoyatchilik" for item in items),
)
check(
    "Testlar soni ko'rsatiladi",
    all(isinstance(item.get("quiz_count"), int) for item in items),
)

filtered = client.get("/api/v1/quizzes", params={"direction": "kiberjinoyatchilik"})
check("Yo'nalish bo'yicha filtr ishlaydi", filtered.status_code == 200, filtered.text[:150])

# ------------------------------------------------- 6. sertifikat shabloni majburiy
print("\n6. Test sozlamasida sertifikat shabloni")

base = {
    "direction_id": items[0]["id"] if items else None,
    "title": "Shablonsiz test",
    "time_limit": 10,
    "question_count": 5,
    "pass_percent": 86,
    "max_attempts": 0,
    "points": 5,
    "is_active": True,
}

response = client.post(
    "/api/v1/admin/quizzes",
    json={**base, "has_certificate": True, "template_id": None},
    headers=boss_headers,
)
check("Shablonsiz sertifikatli test saqlanmaydi", response.status_code == 400, response.text[:150])

response = client.post(
    "/api/v1/admin/quizzes",
    json={**base, "has_certificate": True, "template_id": 999999},
    headers=boss_headers,
)
check("Mavjud bo'lmagan shablon rad etiladi", response.status_code == 404, response.text[:150])

response = client.post(
    "/api/v1/admin/quizzes",
    json={**base, "has_certificate": True, "template_id": template_id},
    headers=boss_headers,
)
check("Shablon tanlansa saqlanadi", response.status_code == 201, response.text[:150])
created_id = response.json().get("id") if response.status_code == 201 else None
check(
    "Shablon testga biriktirildi",
    response.status_code == 201 and response.json().get("template_id") == template_id,
)

response = client.post(
    "/api/v1/admin/quizzes",
    json={**base, "title": "Sertifikatsiz test", "has_certificate": False, "template_id": None},
    headers=boss_headers,
)
check("Sertifikatsiz test shablonsiz saqlanadi", response.status_code == 201, response.text[:150])

if created_id:
    response = client.put(
        f"/api/v1/admin/quizzes/{created_id}",
        json={**base, "has_certificate": True, "template_id": None},
        headers=boss_headers,
    )
    check("Tahrirlashda ham shablon so'raladi", response.status_code == 400, response.text[:150])

# ----------------------------------------------------------------------- xulosa
print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  • {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
