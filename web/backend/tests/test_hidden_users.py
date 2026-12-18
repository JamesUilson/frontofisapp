"""Saytda yashirish (bloklash emas) va HR'ning saytda ko'rinishi.

Ishga tushirish:  python backend/tests/test_hidden_users.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
WORK = Path(tempfile.mkdtemp(prefix="frontofis-hidden-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, User  # noqa: E402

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
    people = (
        ("hd-boss", Role.SUPERADMIN, "00"), ("hd-coord", Role.USER, "07"), ("hd-hr", Role.HR, "07"),
        ("hd-hrhead", Role.HR_HEAD, "00"), ("hd-cur", Role.CURATOR, "07"), ("hd-agency", Role.AGENCY, "00"),
    )
    for uid, role, district in people:
        row = db.query(User).filter(User.user_id == uid).first() or User(user_id=uid)
        row.full_name, row.role, row.password, row.is_active = f"Sinov {uid}", role, hash_password(PASSWORD), True
        row.district, row.approval_status, row.must_change_password = district, "approved", False
        db.add(row)
    db.commit()
    boss = {"Authorization": "Bearer " + client.post(
        "/api/v1/auth/login", json={"user_id": "hd-boss", "password": PASSWORD}).json()["access_token"]}

    def regional():
        return {m["full_name"] for m in client.get("/api/v1/members", params={"region_code": "07"}).json()}

    def republic():
        return {m["full_name"] for m in client.get("/api/v1/members", params={"group_type": "republic"}).json()}

    print("1. Kim ko'rinadi")
    check("Koordinator hududda ko'rinadi", "Sinov hd-coord" in regional())
    check("Viloyat HR hududda ko'rinadi", "Sinov hd-hr" in regional())
    check("Respublika HR respublika tarkibida ko'rinadi", "Sinov hd-hrhead" in republic())
    check("Kurator ko'rinmaydi", "Sinov hd-cur" not in regional() | republic())
    check("Nazorat organi ko'rinmaydi", "Sinov hd-agency" not in regional() | republic())

    print("2. Yashirish")
    r = client.post("/api/v1/admin/users/hd-coord/toggle-hidden", headers=boss)
    check("Yashirildi", r.status_code == 200 and r.json()["is_hidden"] is True, r.text[:120])
    check("Hududiy ro'yxatda ko'rinmaydi", "Sinov hd-coord" not in regional())
    coord_id = db.query(User.id).filter(User.user_id == "hd-coord").scalar()
    check("Shaxsiy sahifasi ham yopiq", client.get(f"/api/v1/members/{coord_id}").status_code == 404)
    login = client.post("/api/v1/auth/login", json={"user_id": "hd-coord", "password": PASSWORD})
    check("Hisob ishlayveradi (kira oladi)", login.status_code == 200)
    check("Admin ro'yxatida ko'rinadi (belgi bilan)",
          client.get("/api/v1/admin/users", params={"q": "hd-coord"}, headers=boss).json()["items"][0]["is_hidden"] is True)
    client.post("/api/v1/admin/users/hd-hrhead/toggle-hidden", headers=boss)
    check("HR ham yashiriladi", "Sinov hd-hrhead" not in republic())
    r = client.post("/api/v1/admin/users/hd-coord/toggle-hidden", headers=boss)
    check("Qayta ko'rsatildi", r.json()["is_hidden"] is False and "Sinov hd-coord" in regional())
    hr = {"Authorization": "Bearer " + client.post(
        "/api/v1/auth/login", json={"user_id": "hd-hr", "password": PASSWORD}).json()["access_token"]}
    check("HR yashira olmaydi (faqat ko'radi)", client.post("/api/v1/admin/users/hd-coord/toggle-hidden", headers=hr).status_code == 403)
    db.close()

print(f"\n{ok} ta tekshiruv o'tdi, {len(fail)} ta xato")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
