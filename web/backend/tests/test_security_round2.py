"""Xavfsizlik xulosasi (2026-12-11) bo'yicha tuzatishlar.

  1. Refresh token bir martalik: eskisi qayta kelsa rad etiladi va seans yopiladi
  2. HR so'rovlari soni — ro'yxat bilan bir xil ruxsat
  3. Yuklangan fayl mazmuni bo'yicha tekshiriladi (matn «.jpg» bo'lib o'tmaydi)

Ishga tushirish:  python backend/tests/test_security_round2.py
"""
from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
WORK = Path(tempfile.mkdtemp(prefix="frontofis-sec2-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, SystemLog, User  # noqa: E402

ok, fail = 0, []
PASSWORD = "Test!12345"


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
    for uid, role in (("s2-user", Role.USER), ("s2-hr", Role.HR_HEAD)):
        row = db.query(User).filter(User.user_id == uid).first() or User(user_id=uid)
        row.full_name, row.role, row.password, row.is_active = f"Sinov {uid}", role, hash_password(PASSWORD), True
        row.district, row.approval_status, row.must_change_password = "03" if role == Role.USER else "00", "approved", False
        db.add(row)
    db.commit()

    print("1. Refresh token bir martalik")
    first = client.post("/api/v1/auth/login", json={"user_id": "s2-user", "password": PASSWORD}).json()
    r1 = client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    check("Birinchi yangilash ishlaydi", r1.status_code == 200, r1.text[:120])
    second = r1.json()
    check("Yangi refresh token berildi", second["refresh_token"] != first["refresh_token"])
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    check("Eski token qayta qabul qilinmaydi", r2.status_code == 401)
    r3 = client.post("/api/v1/auth/refresh", json={"refresh_token": second["refresh_token"]})
    check("Qayta ishlatishdan keyin seans yopildi (yangi token ham ishlamaydi)", r3.status_code == 401)
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {second['access_token']}"})
    check("Access token ham yaroqsiz bo'ldi", me.status_code == 401)
    db.expire_all()
    check("Jurnalda qizil yozuv", db.query(SystemLog).filter(
        SystemLog.action == "refresh_token_reuse", SystemLog.user_id == "s2-user", SystemLog.level == "danger").count() == 1)

    fresh = client.post("/api/v1/auth/login", json={"user_id": "s2-user", "password": PASSWORD}).json()
    chain = fresh
    good = True
    for _ in range(3):
        resp = client.post("/api/v1/auth/refresh", json={"refresh_token": chain["refresh_token"]})
        good = good and resp.status_code == 200
        chain = resp.json() if resp.status_code == 200 else chain
    check("Oddiy foydalanishda ketma-ket yangilash ishlaydi", good)
    H = {"Authorization": f"Bearer {chain['access_token']}"}

    print("2. HR so'rovlari soni")
    check("Oddiy koordinator sonni ko'ra olmaydi (ro'yxat kabi 403)",
          client.get("/api/v1/hr/requests/count", headers=H).status_code == 403)
    check("Ro'yxat ham 403", client.get("/api/v1/hr/requests", headers=H).status_code == 403)
    hr = client.post("/api/v1/auth/login", json={"user_id": "s2-hr", "password": PASSWORD}).json()
    HR = {"Authorization": f"Bearer {hr['access_token']}"}
    check("HR sonni ko'radi", client.get("/api/v1/hr/requests/count", headers=HR).status_code == 200)

    print("3. Fayl mazmuni")
    r = client.post("/api/v1/files/upload", headers=H, files={"file": ("rasm.jpg", b"oddiy matn, rasm emas", "image/jpeg")})
    check("Matn .jpg nomi bilan rad etiladi", r.status_code == 400, r.text[:120])
    html = b"<html><script>alert(1)</script></html>"
    r = client.post("/api/v1/files/upload", headers=H, files={"file": ("x.png", html, "image/png")})
    check("HTML .png nomi bilan rad etiladi", r.status_code == 400)
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "red").save(buf, "JPEG")
    payload = buf.getvalue() + b"<script>alert(1)</script>"
    r = client.post("/api/v1/files/upload", headers=H, files={"file": ("rasm.jpg", payload, "image/jpeg")})
    check("Haqiqiy rasm qabul qilinadi", r.status_code == 201, r.text[:120])
    saved = (WORK / "uploads" / r.json()["filename"]).read_bytes() if r.status_code == 201 else b""
    check("Rasm oxiriga qo'shilgan skript olib tashlandi (qayta kodlangan)", b"<script>" not in saved and saved[:2] == b"\xff\xd8")
    r = client.post("/api/v1/files/upload", headers=H, files={"file": ("h.pdf", b"not a pdf", "application/pdf")})
    check("Soxta PDF rad etiladi", r.status_code == 400)
    r = client.post("/api/v1/files/upload", headers=H, files={"file": ("h.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")})
    check("Haqiqiy PDF qabul qilinadi", r.status_code == 201)
    r = client.post("/api/v1/files/upload", headers=H, files={"file": ("h.docx", b"PK\x03\x04garbage", "application/octet-stream")})
    check("Soxta DOCX rad etiladi", r.status_code == 400)
    doc = io.BytesIO()
    with zipfile.ZipFile(doc, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w:document/>")
    r = client.post("/api/v1/files/upload", headers=H, files={"file": ("h.docx", doc.getvalue(), "application/octet-stream")})
    check("Haqiqiy DOCX qabul qilinadi", r.status_code == 201, r.text[:120])
    r = client.post("/api/v1/files/upload", headers=H, files={"file": ("a.txt", b"\x00\x01binary", "text/plain")})
    check("Ikkilik fayl .txt bo'lib o'tmaydi", r.status_code == 400)
    db.close()

print(f"\n{ok} ta tekshiruv o'tdi, {len(fail)} ta xato")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
