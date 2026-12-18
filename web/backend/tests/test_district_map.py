"""Tumanlar xaritasi: shakllarni tumanlarga bog'lash va ochiq API.

  1. Barcha 184 shakl boshlang'ich tumanlar ro'yxatiga bog'lanadi
     (yozilishdagi farqlar: Jalolquduq/Jalaquduq, Boʻz → Boʻston va h.k.)
  2. API: tuman jamoasi, bosh koordinator birinchi, telefon chiqmaydi
  3. Qayta nomlangan tuman ham topiladi; xaritada yo'q tuman ro'yxatda qoladi

Ishga tushirish:  python backend/tests/test_district_map.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-dmap-"))
DB = WORK / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, SectorKind, SectorUnit, User  # noqa: E402
from app.services import district_map  # noqa: E402
from app.utils.districts import DISTRICTS  # noqa: E402

client = TestClient(app)
ok = 0


def check(condition: bool, label: str) -> None:
    global ok
    if not condition:
        print(f"  ✗ {label}")
        raise SystemExit(1)
    ok += 1
    print(f"  ✓ {label}")


class Unit:
    def __init__(self, name: str):
        self.name_uz = name


print("1. Shakllar va boshlang'ich tumanlar")
total = 0
for code, names in DISTRICTS.items():
    pairs = district_map.match(code, [Unit(n) for n in names])
    total += len(pairs)
    check(all(unit is not None for _, unit in pairs), f"{code}: {len(pairs)} ta shaklning hammasi tumanga bog'landi")
    used = [unit.name_uz for _, unit in pairs]
    check(len(used) == len(set(used)), f"{code}: bitta tuman ikki shaklga berilmagan")
check(total == 184, "jami 184 shakl")
names = {shape["name"]: unit.name_uz for shape, unit in district_map.match("03", [Unit(n) for n in DISTRICTS["03"]])}
check(names["Boʻz tumani"] == "Boʻston tumani", "Boʻz tumani → Boʻston tumani")
check(names["Jalolquduq tumani"] == "Jalaquduq tumani", "Jalolquduq → Jalaquduq")
check(names["Andijon shahri"] == "Andijon shahri" and names["Andijon tumani"] == "Andijon tumani",
      "shahar va tuman aralashmaydi")

print("2. Ochiq API")
init_db()
db = SessionLocal()
units = {u.name_uz: u for u in db.query(SectorUnit).filter(
    SectorUnit.kind == SectorKind.DISTRICT, SectorUnit.region_code == "09").all()}
boysun = units["Boysun tumani"]


def person(uid: str, name: str, role: str, position: str, unit: SectorUnit) -> None:
    db.add(User(user_id=uid, full_name=name, password="x", role=role, sector="B", unit_id=unit.id,
                district="09", region_code="09", position=position, phone="+998901112233", is_active=True))


person("dm-1", "Targʻibotchi Ali", Role.SECTOR_COORD, "Targʻibot koordinatori", boysun)
person("dm-2", "Boshliq Vali", Role.SECTOR_CHIEF, "Bosh koordinator", boysun)
person("dm-3", "Monitor Sobir", Role.SECTOR_COORD, "Monitoring qilish boʻyicha koordinator", boysun)
db.add(User(user_id="dm-4", full_name="Muzlatilgan", password="x", role=Role.SECTOR_COORD, sector="B",
            unit_id=boysun.id, district="09", region_code="09", is_active=True, is_frozen=True))
# Qayta nomlangan tuman ham xaritada topilishi kerak
units["Muzrabot tumani"].name_uz = "Muzrabod tumani"
db.commit()

response = client.get("/api/v1/sectors/regions/09/districts")
check(response.status_code == 200, "GET /sectors/regions/09/districts → 200")
data = response.json()
check(data["view_box"] == "0 0 919 659", "viewBox bor")
rows = {row["name"]: row for row in data["districts"]}
row = rows["Boysun tumani"]
check(row["path"] and row["unit_id"] == boysun.id, "Boysun xaritada va bazadagi tumanga bog'langan")
check([m["full_name"] for m in row["members"]] == ["Boshliq Vali", "Monitor Sobir", "Targʻibotchi Ali"],
      "tartib: bosh koordinator, so'ng lavozim bo'yicha; muzlatilgan ko'rinmaydi")
check(row["chief"]["full_name"] == "Boshliq Vali" and row["chief"]["is_chief"], "bosh koordinator ajratilgan")
check("phone" not in response.text and "+99890" not in response.text, "telefon raqamlari chiqmaydi")
check(rows["Muzrabod tumani"]["path"] is not None, "qayta nomlangan tuman ham xaritada")
check(rows["Shoʻrchi tumani"]["path"] is None and rows["Shoʻrchi tumani"]["unit_id"], "xaritada yo'q tuman ro'yxatda qoladi")
check(all(not r["members"] for name, r in rows.items() if name != "Boysun tumani"), "boshqa tumanlarda jamoa yo'q")
check(client.get("/api/v1/sectors/regions/99/districts").status_code == 404, "noma'lum viloyat → 404")
check(client.get("/api/v1/sectors/regions/01/districts").json()["view_box"] == "0 0 1000 1000", "Toshkent shahri")
db.close()
shutil.rmtree(WORK, ignore_errors=True)
print(f"\n✅ {ok} ta tekshiruv o'tdi")
