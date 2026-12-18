"""Hisobotlari bor koordinatorni o'chirish (respublika koordinatori va bosh administrator).

Ilgari hisoboti bor hisob o'chmasdan faqat bloklanar va ro'yxatda qolib ketardi.
Endi u arxivga o'tadi: ro'yxatda ko'rinmaydi, kira olmaydi, hisobotlari saqlanadi.

Ishga tushirish:  python backend/tests/test_delete_archive.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
WORK = Path(tempfile.mkdtemp(prefix="frontofis-del-"))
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
from app.models import Report, Role, User  # noqa: E402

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
        ("dl-boss", Role.SUPERADMIN, "00", None), ("dl-rep", Role.REPUBLIC, "00", "07"),
        ("dl-1329", Role.USER, "07", None), ("dl-new", Role.USER, "07", None), ("dl-b1", Role.USER, "07", None),
        ("dl-b2", Role.USER, "07", None), ("dl-hr", Role.HR, "07", None), ("dl-other", Role.USER, "03", None),
    )
    for uid, role, district, sup in people:
        row = db.query(User).filter(User.user_id == uid).first() or User(user_id=uid)
        row.full_name, row.role, row.password, row.is_active = f"Sinov {uid}", role, hash_password(PASSWORD), True
        row.district, row.approval_status, row.must_change_password = district, "approved", False
        row.supervised_regions = sup
        db.add(row)
    db.commit()
    for uid in ("dl-1329", "dl-b1"):
        db.add(Report(user_id=uid, month_year="2026-05", status="approved"))
    db.commit()

    def login(uid):
        r = client.post("/api/v1/auth/login", json={"user_id": uid, "password": PASSWORD})
        return {"Authorization": "Bearer " + r.json()["access_token"]}

    rep = login("dl-rep")

    def listed(uid, headers=rep, **params):
        data = client.get("/api/v1/admin/users", params={"q": uid, **params}, headers=headers).json()
        return any(item["user_id"] == uid for item in data.get("items", []))

    print("1. Hisoboti bor koordinator")
    check("Respublika koordinatori ro'yxatda ko'radi", listed("dl-1329"))
    r = client.delete("/api/v1/admin/users/dl-1329", headers=rep)
    check("O'chirildi", r.status_code == 200 and "o'chirildi" in r.json()["detail"], r.text[:150])
    check("Ro'yxatda endi ko'rinmaydi", not listed("dl-1329"))
    db.expire_all()
    row = db.query(User).filter(User.user_id == "dl-1329").first()
    check("Bazada arxiv sifatida qoldi", row is not None and row.deleted_at is not None and row.is_active is False)
    check("Hisoboti saqlandi", db.query(Report).filter(Report.user_id == "dl-1329").count() == 1)
    check("Tizimga kira olmaydi", client.post("/api/v1/auth/login", json={"user_id": "dl-1329", "password": PASSWORD}).status_code == 401)
    boss = login("dl-boss")
    check("Bosh administrator arxivni ko'radi", listed("dl-1329", boss, deleted=True))

    print("2. Hisobotsiz koordinator")
    r = client.delete("/api/v1/admin/users/dl-new", headers=rep)
    db.expire_all()
    check("To'liq o'chirildi", r.status_code == 200 and db.query(User).filter(User.user_id == "dl-new").first() is None)

    print("3. Ommaviy o'chirish")
    r = client.post("/api/v1/admin/bulk/users", json={"ids": ["dl-b1", "dl-b2", "dl-hr", "dl-other"], "action": "delete"}, headers=rep)
    body = r.json()
    check("Ikkitasi o'chdi, HR va boshqa hudud o'tkazildi", body.get("affected") == 2 and body.get("skipped") == 2, str(body))
    check("Hisoboti borlar ham ro'yxatdan ketdi", not listed("dl-b1") and not listed("dl-b2"))
    db.expire_all()
    check("HR hisobi tegilmadi", db.query(User).filter(User.user_id == "dl-hr").first().deleted_at is None)
    db.close()

print(f"\n{ok} ta tekshiruv o'tdi, {len(fail)} ta xato")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
