"""Menyu butunligi: takroriy bo'limlar va bir vaqtda ishga tushish.

Backend bir necha jarayonda (worker) ishga tushadi. Ilgari ularning hammasi
bir vaqtda menyuni to'ldirib, bo'limlar ikki marta paydo bo'lgan edi.
Bu test ikkala himoyani ham tekshiradi:

  1. Mavjud dublikatlar tozalanadi
  2. 4 ta jarayon bir vaqtda ishga tushsa ham dublikat paydo bo'lmaydi

Ishga tushirish:  python backend/tests/test_menu_integrity.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from multiprocessing import Process
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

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


def _worker(db_url: str) -> None:
    """Alohida jarayonda init_db() ni chaqiradi (worker'ni taqlid qiladi)."""
    os.environ["DATABASE_URL"] = db_url
    os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
    for module in [m for m in list(sys.modules) if m.startswith("app.")]:
        del sys.modules[module]
    from app.db.init_db import init_db

    init_db()


# ======================================================================
#  1-qism: SQLite — mavjud dublikatlarni tozalash
# ======================================================================
WORK = Path(tempfile.mkdtemp(prefix="frontofis-menu-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"

from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import MenuItem  # noqa: E402

print("\n=== 1. Takroriy bo'limlarni tozalash (SQLite) ===")
init_db()

db = SessionLocal()
parent = db.query(MenuItem).filter(MenuItem.url == "/offices", MenuItem.parent_id.is_(None)).first()
original = db.query(MenuItem).filter(MenuItem.parent_id == parent.id).all()
before = len(original)

# Ataylab dublikat yaratamiz (eski xatoni takrorlaymiz)
for row in original:
    db.add(
        MenuItem(
            parent_id=row.parent_id, title_uz=row.title_uz, title_ru=row.title_ru,
            title_en=row.title_en, url=row.url, sort_order=row.sort_order, is_active=True,
        )
    )
db.commit()
duplicated = db.query(MenuItem).filter(MenuItem.parent_id == parent.id).count()
check("Dublikatlar yaratildi (sinov uchun)", duplicated == before * 2, f"{duplicated} != {before * 2}")
db.close()

init_db()   # tozalash shu yerda bo'ladi

db = SessionLocal()
after_rows = db.query(MenuItem).filter(MenuItem.parent_id == parent.id).all()
urls = [row.url for row in after_rows]
check("Takroriy bo'limlar o'chirildi", len(after_rows) == before, f"{len(after_rows)} != {before}")
check("Havolalar takrorlanmaydi", len(urls) == len(set(urls)), str(urls))

all_rows = db.query(MenuItem).all()
keys = [(row.parent_id, row.url, row.location) for row in all_rows]
check("Butun menyuda dublikat yo'q", len(keys) == len(set(keys)), str(len(keys) - len(set(keys))))
check("«A'zolar» bo'limi bitta", sum(1 for row in all_rows if row.url == "/members") == 1)
check("«Interaktiv xarita» bitta", sum(1 for row in all_rows if row.url == "/map") == 1)
db.close()

# ======================================================================
#  2-qism: PostgreSQL — bir vaqtda 4 ta jarayon
# ======================================================================
print("\n=== 2. Bir vaqtda ishga tushirish (PostgreSQL, 4 worker) ===")
try:
    import pgserver

    server = pgserver.get_server(str(WORK / "pgdata"))
    db_url = server.get_uri().replace("postgresql://", "postgresql+psycopg://")

    processes = [Process(target=_worker, args=(db_url,)) for _ in range(4)]
    for process in processes:
        process.start()
    for process in processes:
        process.join()

    codes = [process.exitcode for process in processes]
    check("Barcha worker'lar xatosiz tugadi", all(code == 0 for code in codes), str(codes))

    import psycopg

    with psycopg.connect(server.get_uri()) as conn:
        rows = conn.execute(
            "SELECT parent_id, url, location, COUNT(*) FROM cms_menu "
            "GROUP BY parent_id, url, location HAVING COUNT(*) > 1"
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM cms_menu").fetchone()[0]
        slides = conn.execute("SELECT COUNT(*) FROM cms_slides").fetchone()[0]
        offices = conn.execute("SELECT COUNT(*) FROM cms_front_offices").fetchone()[0]

    check("Menyuda dublikat yo'q", not rows, str(rows))
    check("Menyu bo'limlari to'liq", total >= 20, str(total))
    check("Slaydlar takrorlanmagan", slides == 3, str(slides))
    check("Front-ofislar takrorlanmagan", offices == 14, str(offices))

    server.cleanup()
except ImportError:  # pragma: no cover
    print("  ⚠️  pgserver o'rnatilmagan — PostgreSQL qismi o'tkazib yuborildi")

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
