"""Xavfsizlik hisoboti (2026-11-29) bo'yicha tuzatishlar.

  F1  /verify — imzosiz (ketma-ket) kodga qisqartirilgan javob, imzolangan QR — to'liq
  F2  ochiq /members — email va telegram mehmonlarga ko'rinmaydi
  F3  API hujjati DEBUG=false da yopiq
  F9  ichki kalit tekshiruvi

Ishga tushirish:  python backend/tests/test_security_fixes.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
WORK = Path(tempfile.mkdtemp(prefix="frontofis-sec-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")
os.environ["INTERNAL_TOKEN"] = "internal-test-token-1234567890"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import MemberCard, Role, User  # noqa: E402
from app.services import card_service, verify_token  # noqa: E402

ok, fail = 0, []


def check(name, cond, extra=""):
    global ok
    if cond:
        ok += 1
        print(f"  ✅ {name}")
    else:
        fail.append(name)
        print(f"  ❌ {name} {extra}")


with TestClient(app) as client:
    init_db()
    db = SessionLocal()
    user = db.query(User).filter(User.user_id == "sec-1").first() or User(user_id="sec-1")
    user.full_name, user.role, user.password, user.is_active = (
        "Eshquvvatova Iroda Anvarovna", Role.USER, hash_password("Test!12345"), True,
    )
    user.district, user.approval_status, user.must_change_password = "07", "approved", False
    user.email, user.telegram = "iroda@example.com", "@iroda_test"
    db.add(user)
    db.add(MemberCard(
        user_id="sec-1", card_id="SEC1", serial="0099", last_name="Eshquvvatova", first_name="Iroda",
        middle_name="Anvarovna", region="Navoiy viloyati", region_code="07", position="Koordinator",
        issued_date="01.12.2026", is_active=True,
    ))
    db.commit()

    print("F1. /verify")
    plain = client.get("/api/v1/verify/SEC1").json()
    check("imzosiz kod: haqiqiy deb topiladi", plain["valid"] is True and plain["kind"] == "card", str(plain))
    check("imzosiz kod: qisqartirilgan", plain.get("limited") is True)
    check("imzosiz kod: to'liq ism yo'q", plain["full_name"] == "Iroda E.", plain["full_name"])
    check("imzosiz kod: lavozim/hudud/seriya yo'q",
          not plain.get("position") and not plain.get("region") and not plain.get("serial"), str(plain))

    code = card_service.verify_code("SEC1")
    check("QR kodi imzolangan", code.startswith("SEC1.") and len(code) == len("SEC1.") + 12, code)
    full = client.get(f"/api/v1/verify/{code}").json()
    check("imzoli kod: to'liq ma'lumot", full["full_name"] == "Eshquvvatova Iroda Anvarovna"
          and full["position"] and full["serial"] == "0099" and not full.get("limited"), str(full))
    check("QR manzili imzoli", card_service.verify_url("SEC1").endswith("/verify/" + code))

    fake = client.get("/api/v1/verify/SEC1.AAAAAAAAAAAA").json()
    check("soxta imzo: qisqartirilgan", fake.get("limited") is True and fake["full_name"] == "Iroda E.", str(fake))
    other = verify_token.sign("card", "SEC2")
    check("boshqa kartaning imzosi to'g'ri kelmaydi", not verify_token.check("card", "SEC1", other.split(".")[1]))
    check("imzo turga bog'liq (bedjik ≠ karta)", verify_token.sign("badge", "SEC1") != code)
    check("bot prefiksi bilan ham ishlaydi", client.get(f"/api/v1/verify/guv_{code}").json().get("limited") is False)
    check("topilmagan kod", client.get("/api/v1/verify/NOPE.AAAAAAAAAAAA").json()["valid"] is False)

    print("F2. /members")
    rows = client.get("/api/v1/members", params={"region_code": "07"}).json()
    me = next((row for row in rows if row["full_name"] == "Eshquvvatova Iroda Anvarovna"), None)
    check("ro'yxatda bor", me is not None)
    check("mehmonga email ko'rinmaydi", me is not None and me["email"] is None, str(me))
    check("mehmonga telegram ko'rinmaydi", me is not None and me["telegram"] is None, str(me))
    token = client.post("/api/v1/auth/login", json={"user_id": "sec-1", "password": "Test!12345"}).json()["access_token"]
    rows = client.get("/api/v1/members", params={"region_code": "07"}, headers={"Authorization": f"Bearer {token}"}).json()
    me = next((row for row in rows if row["full_name"] == "Eshquvvatova Iroda Anvarovna"), None)
    check("o'z hududidagi koordinatorga ko'rinadi", me is not None and me["email"] == "iroda@example.com", str(me))

    print("F9. ichki API")
    check("kalitsiz — 401", client.get("/api/v1/internal/health").status_code == 401)
    check("noto'g'ri kalit — 401",
          client.get("/api/v1/internal/health", headers={"X-Internal-Token": "x"}).status_code == 401)
    check("to'g'ri kalit — 200", client.get(
        "/api/v1/internal/health", headers={"X-Internal-Token": "internal-test-token-1234567890"}).status_code == 200)

    print("IP")
    from starlette.requests import Request

    from app.api.deps import client_ip

    scope = {"type": "http", "headers": [(b"x-forwarded-for", b"1.2.3.4, 9.9.9.9"), (b"x-real-ip", b"9.9.9.9")],
             "client": ("10.0.0.1", 1)}
    check("X-Real-IP ustun (XFF soxtalashtirilmaydi)", client_ip(Request(scope)) == "9.9.9.9")
    db.close()

print("F3. API hujjati")
import subprocess  # noqa: E402

probe = subprocess.run(
    [sys.executable, "-c",
     "import sys; sys.path.insert(0, 'backend');"
     "from app.main import app; print(app.docs_url, app.openapi_url)"],
    cwd=ROOT, capture_output=True, text=True,
    env={**os.environ, "DEBUG": "false"},
)
check("DEBUG=false — /api/docs va openapi.json yopiq", probe.stdout.strip().endswith("None None"), probe.stdout + probe.stderr[-300:])

print(f"\n{ok} ta tekshiruv o'tdi, {len(fail)} ta xato")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
