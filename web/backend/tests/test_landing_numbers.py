"""Bosh sahifadagi ko'rsatkichlar aniqligi.

  0. Raqamlar bloki «Koordinatorlar tizimi» tuzilmasi bo'yicha (6 ta, qo'lda)
  1. Koordinatorlar (avtomatik hisob funksiyasi) — barcha koordinatorlik lavozimlari (sektor ham), bloklangan,
     muzlatilgan va tasdiqlanmaganlarsiz
  2. Volontyorlar — qo'lda kiritilgan 25 000+ o'zgarmaydi
  3. Qabul qilingan hisobotlar — tasdiqlangan va baholangan barchasi
  4. Bajarilgan topshiriqlar — har bir ijrochining qabul qilingan javobi alohida

Ishga tushirish:  python backend/tests/test_landing_numbers.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-numbers-"))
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
from app.models import Report, Role, SectorKind, SectorUnit, TaskSubmission, User, UserTask  # noqa: E402

client = TestClient(app)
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


def landing_stats() -> dict[str, str]:
    data = client.get("/api/v1/landing", params={"lang": "uz"}).json()
    return {row["key"]: row["value"] for row in data["stats"]}


def stats() -> dict[str, str]:
    """Avtomatik hisoblanadigan raqamlar (admin panelda auto_source tanlansa ishlatiladi)."""
    from app.services import site_numbers

    db = SessionLocal()
    try:
        return {
            "employees": str(site_numbers.coordinators(db)),
            "reports": str(site_numbers.accepted_reports(db)),
            "tasks": str(site_numbers.completed_tasks(db)),
        }
    finally:
        db.close()


def add_user(db, user_id: str, role: str, district: str = "03", **extra) -> None:
    row = User(
        user_id=user_id,
        full_name=f"Sinov {user_id}",
        role=role,
        district=district,
        region_code=district,
        password=hash_password("Test!12345"),
        is_active=extra.pop("is_active", True),
        approval_status=extra.pop("approval_status", "approved"),
        joined_date="2024-01-01",
        **extra,
    )
    db.add(row)


init_db()
print("0. Raqamlar bloki")
shown = client.get("/api/v1/landing", params={"lang": "uz"}).json()["stats"]
check("Tuzilma bo'yicha 6 ta ko'rsatkich", [row["key"] for row in shown] ==
      ["regions", "otm", "districts", "employees", "volunteers", "network"], str([row["key"] for row in shown]))
values = {row["key"]: (row["value"], row.get("suffix")) for row in shown}
check("Qiymatlar: 14 · 205 · 208 · 4280 · 28000+ · 32280+",
      values == {"regions": ("14", None), "otm": ("205", None), "districts": ("208", None),
                 "employees": ("4280", None), "volunteers": ("28000", "+"), "network": ("32280", "+")}, str(values))
check("Eski hisobot/topshiriq ko'rsatkichlari yashirildi", "reports" not in values and "tasks" not in values)
before = stats()
print("Boshlang'ich:", before)


# ----------------------------------------------------------- 1. koordinatorlar
print("1. Koordinatorlar")

db = SessionLocal()
unit = db.query(SectorUnit).filter(SectorUnit.kind == SectorKind.DISTRICT, SectorUnit.region_code == "03").first()
add_user(db, "ln_user", Role.USER)
add_user(db, "ln_admin", Role.ADMIN)
add_user(db, "ln_rep", Role.REPUBLIC, "00")
add_user(db, "ln_lead", Role.SECTOR_LEAD, sector="B")
add_user(db, "ln_sector", Role.SECTOR_COORD, sector="B", unit_id=unit.id)
# Bular sanalmaydi
add_user(db, "ln_member", Role.MEMBER)
add_user(db, "ln_blocked", Role.USER, is_active=False)
add_user(db, "ln_frozen", Role.USER, is_frozen=True)
add_user(db, "ln_pending", Role.USER, approval_status="pending")
db.commit()
db.close()

after = stats()
check(
    "5 ta yangi koordinator qo'shildi (sektor ham)",
    int(after["employees"]) == int(before["employees"]) + 5,
    f"{before['employees']} → {after['employees']}",
)
check("Saytdagi qo'lda kiritilgan raqam o'zgarmaydi", landing_stats().get("employees") == "4280")


# ------------------------------------------------------------- 2. hisobotlar
print("\n2. Qabul qilingan hisobotlar")

db = SessionLocal()
for status in ("approved", "rated", "pending", "rejected"):
    db.add(Report(user_id="ln_user", month_year=f"2026-0{len(status) % 9 + 1}", status=status))
db.commit()
db.close()
after_reports = stats()
check(
    "Tasdiqlangan va baholangan hisoblandi (2 ta)",
    int(after_reports["reports"]) == int(before["reports"]) + 2,
    f"{before['reports']} → {after_reports['reports']}",
)


# ------------------------------------------------------------- 3. topshiriqlar
print("\n3. Bajarilgan topshiriqlar")

db = SessionLocal()
db.add(UserTask(task_id="LN-ALL", title="Hamma hududlarga", assigned_to="all", status="pending", points=5))
for index, district in enumerate(("01", "03", "05", "08"), start=1):
    db.add(TaskSubmission(task_id="LN-ALL", user_id=f"ln_ijrochi{index}", status="approved"))
db.add(TaskSubmission(task_id="LN-ALL", user_id="ln_kutilmoqda", status="submitted"))
db.add(TaskSubmission(task_id="LN-ALL", user_id="ln_rad", status="rejected"))
# Eski tizim: javobsiz bajarilgan shaxsiy topshiriq
db.add(UserTask(task_id="LN-OLD", title="Eski", assigned_to="ln_user", status="completed", completed_by="ln_user", points=5))
db.commit()
db.close()

after_tasks = stats()
check(
    "Bitta topshiriqni 4 hududdan 4 kishi bajardi — 4 ta (+1 eski)",
    int(after_tasks["tasks"]) == int(before["tasks"]) + 5,
    f"{before['tasks']} → {after_tasks['tasks']}",
)

# Takror hisoblanmaydi: shaxsiy topshiriq ham javob bilan qabul qilingan bo'lsa
db = SessionLocal()
db.add(TaskSubmission(task_id="LN-OLD", user_id="ln_user", status="approved"))
db.commit()
db.close()
check("Bir ish ikki marta sanalmaydi", stats()["tasks"] == after_tasks["tasks"])


print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  - {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
