"""Bot bazasi PostgreSQL'da xuddi SQLite'dagidek ishlashini tekshirish.

Tekshiriladigan zanjir:

  1. Bot bazasi (SQLite) PostgreSQL'ning `bot` sxemasiga ko'chiriladi
  2. Botning haqiqiy `Database` sinfi front.py dan olinadi (bot kodi
     o'zgartirilmaydi) va PostgreSQL ustida ishga tushiriladi
  3. Har bir metod ikkala bazada bir xil natija berishi solishtiriladi

Ishga tushirish:  python backend/tests/test_bot_postgres.py
"""
from __future__ import annotations

import ast
import random
import shutil
import sqlite3
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOT_DIR = Path.home() / "Desktop" / "frontofis-bot"
for candidate in (BOT_DIR, Path("/sessions/laughing-keen-ritchie/mnt/frontofis-bot")):
    if candidate.exists():
        BOT_DIR = candidate
        break

sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(BOT_DIR))
sys.path.insert(0, str(ROOT / "deploy"))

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


def load_database_class():
    """front.py dagi Database sinfini bot kodini ishga tushirmasdan oladi."""
    source = (BOT_DIR / "front.py").read_text()
    tree = ast.parse(source)
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Database")
    namespace: dict = {
        "sqlite3": sqlite3,
        "random": random,
        "uuid": uuid,
        "BASE_DIR": BOT_DIR,
        "CERTIFICATE_THRESHOLD": 0.6,
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<Database>", "exec"), namespace)
    return namespace["Database"]


WORK = Path(tempfile.mkdtemp(prefix="frontofis-botpg-"))
# Eng yangi nusxa tanlanadi (serverdan olingan snapshot bo'lsa — o'sha)
candidates = sorted(BOT_DIR.glob("yoshlar_fronti*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
if not candidates:
    sys.exit(f"Bot bazasi topilmadi: {BOT_DIR}")
SRC_DB = candidates[0]

SQLITE_DB = WORK / "bot.db"
shutil.copy(SRC_DB, SQLITE_DB)

Database = load_database_class()
print(f"\nBot bazasi: {SRC_DB.name}  ({SQLITE_DB.stat().st_size // 1024} KB)")

# ---------------------------------------------------------------- PostgreSQL
import pgserver  # noqa: E402

server = pgserver.get_server(str(WORK / "pgdata"))
DSN = server.get_uri()

print("\n=== 1. Ko'chirish (SQLite → PostgreSQL «bot» sxemasi) ===")
from migrate_bot_to_postgres import migrate  # noqa: E402

code = migrate(SQLITE_DB, DSN, replace=True, dry_run=False)
check("Ko'chirish xatosiz tugadi", code == 0)

import psycopg  # noqa: E402

lite = sqlite3.connect(SQLITE_DB)
lite.row_factory = sqlite3.Row

with psycopg.connect(DSN) as pg:
    for table in [
        "users", "front_members", "tests", "questions", "test_results",
        "volunteer_events", "volunteer_participants", "dynamic_admins",
        "question_answered", "password_resets", "broadcast_log",
    ]:
        expected = lite.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        actual = pg.execute(f"SELECT COUNT(*) FROM bot.{table}").fetchone()[0]
        check(f"{table}: {expected} qator ko'chdi", expected == actual, f"PG: {actual}")

# ------------------------------------------------------ ikkala baza ustida
print("\n=== 2. Botning Database sinfi PostgreSQL ustida ===")
import bot_pg  # noqa: E402

db_lite = Database.__new__(Database)
db_lite.conn = sqlite3.connect(str(SQLITE_DB), check_same_thread=False)
db_lite.conn.row_factory = sqlite3.Row
db_lite.cursor = db_lite.conn.cursor()

db_lite.create_tables()
db_lite.create_extra_tables()

db_pg = Database.__new__(Database)
db_pg.conn = bot_pg.connect(DSN)
db_pg.cursor = db_pg.conn.cursor()

try:
    db_pg.create_tables()
    check("create_tables() PostgreSQL'da ishladi", True)
except Exception as exc:  # noqa: BLE001
    check("create_tables() PostgreSQL'da ishladi", False, str(exc)[:200])

try:
    db_pg.create_extra_tables()
    check("create_extra_tables() ishladi (guvohnoma jadvallari)", True)
except Exception as exc:  # noqa: BLE001
    check("create_extra_tables() ishladi (guvohnoma jadvallari)", False, str(exc)[:200])

with psycopg.connect(DSN) as pg:
    rows = pg.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema='bot' ORDER BY 1"
    ).fetchall()
    names = {row[0] for row in rows}
    check("approved_members jadvali yaratildi", "approved_members" in names, str(sorted(names)))
    check("membership_cards jadvali yaratildi", "membership_cards" in names, str(sorted(names)))

print("\n=== 3. O'qish metodlari — natijalar bir xilmi? ===")


def compare(label: str, method: str, *args, key=None):
    """Bir metodni ikkala bazada chaqirib, natijani solishtiradi."""
    try:
        a = getattr(db_lite, method)(*args)
        b = getattr(db_pg, method)(*args)
    except Exception as exc:  # noqa: BLE001
        check(label, False, f"{type(exc).__name__}: {exc}"[:200])
        return

    def norm(value):
        if value is None:
            return None
        if isinstance(value, (int, float, str)):
            return value
        if isinstance(value, (list, tuple)):
            return [norm(item) for item in value]
        try:
            data = dict(value)
        except (TypeError, ValueError):
            return value
        return {k: (str(v) if hasattr(v, "isoformat") else v) for k, v in data.items()}

    left, right = norm(a), norm(b)
    if key:
        left, right = key(left), key(right)
    check(label, left == right, f"\n      sqlite={str(left)[:160]}\n      pg    ={str(right)[:160]}")


sample_user = lite.execute(
    "SELECT user_id FROM front_members WHERE user_id IS NOT NULL LIMIT 1"
).fetchone()[0]
sample_test = lite.execute("SELECT id FROM tests LIMIT 1").fetchone()[0]

compare("get_user_count()", "get_user_count")
compare("get_front_member_count()", "get_front_member_count")
compare("get_active_tests()", "get_active_tests")
compare("get_all_tests()", "get_all_tests")
compare("get_test(id)", "get_test", sample_test)
compare("get_question_count(test)", "get_question_count", sample_test)
compare("get_front_member(user)", "get_front_member", sample_user)
compare("is_front_member(user)", "is_front_member", sample_user)
compare("get_user_results(user)", "get_user_results", sample_user)
compare("get_front_member_stats()", "get_front_member_stats", key=lambda v: sorted(map(str, v or [])))
compare("get_kpi_stats()", "get_kpi_stats")
compare("get_per_test_kpi()", "get_per_test_kpi", key=lambda v: sorted(map(str, v or [])))
compare("get_top_users(5)", "get_top_users", 5)
compare("get_all_volunteer_events()", "get_all_volunteer_events")
compare("get_dynamic_admins()", "get_dynamic_admins", key=lambda v: sorted(map(str, v or [])))
compare("get_user_test_attempt_count()", "get_user_test_attempt_count", sample_user, sample_test)

print("\n=== 4. Yozish metodlari (faqat PostgreSQL) ===")
new_id = 999_000_001
try:
    db_pg.register_user(new_id, "sinov_user")
    row = db_pg.get_user(new_id)
    check("register_user() + get_user()", row is not None and row["id"] == new_id, str(row))
    check("is_registered()", db_pg.is_registered(new_id) is not None)

    db_pg.set_user_name(new_id, "Sinov Foydalanuvchi")
    check("set_user_name()", db_pg.get_user(new_id)["full_name"] == "Sinov Foydalanuvchi")

    db_pg.update_user_profile(new_id, phone="+998901234567", region="Andijon")
    row = db_pg.get_user(new_id)
    check("update_user_profile()", row["phone"] == "+998901234567" and row["region"] == "Andijon")

    # INSERT OR IGNORE — takror yozuv xato bermasligi kerak
    db_pg.register_user(new_id, "boshqa_username")
    check("INSERT OR IGNORE takrorlanmadi", db_pg.get_user_count() >= 1)
except Exception as exc:  # noqa: BLE001
    check("Foydalanuvchi metodlari", False, f"{type(exc).__name__}: {exc}"[:200])

try:
    test_id = db_pg.create_test("Sinov testi", "tavsif", 20, 5, 2)
    check("create_test() → lastrowid", isinstance(test_id, int) and test_id > 0, str(test_id))

    db_pg.add_question(test_id, "2+2=?", "3", "4", "5", "6", "B")
    check("add_question()", db_pg.get_question_count(test_id) == 1)

    questions = db_pg.get_questions(test_id)
    check("get_questions()", len(questions) == 1 and questions[0]["correct_answer"] == "B")

    db_pg.update_test(test_id, "Yangilangan", "yangi tavsif", 25, 6, 3)
    check("update_test()", db_pg.get_test(test_id)["title"] == "Yangilangan")

    db_pg.toggle_test(test_id)
    check("toggle_test()", db_pg.get_test(test_id)["is_active"] in (1, True))

    passed, code = db_pg.save_result(new_id, "Sinov Foydalanuvchi", test_id, 5, 5)
    check("save_result() sertifikat berdi", passed == 1 and bool(code), f"{passed} / {code}")
    if code:
        cert = db_pg.get_cert_by_code(code)
        check("get_cert_by_code()", cert is not None and cert["user_id"] == new_id)

    db_pg.delete_questions(test_id)
    db_pg.delete_test(test_id)
    check("delete_test()", db_pg.get_test(test_id) is None)
except Exception as exc:  # noqa: BLE001
    check("Test metodlari", False, f"{type(exc).__name__}: {exc}"[:200])

print("\n=== 5. Guvohnoma (INSERT OR REPLACE) ===")
cards_before = db_pg.get_card_count()
try:
    db_pg.upsert_approved_member(
        tg_id=new_id, phone_key="998901234567", phone="+998901234567",
        last_name="Sinovov", first_name="Sinov", middle_name="Sinovovich",
        region="Andijon", position="koordinator", added_by=1, card_no="1234",
    )
    found = db_pg.find_approved_by_tg(new_id)
    check("upsert_approved_member() + find_approved_by_tg()", found is not None, str(found))
    check("find_approved_by_phone()", db_pg.find_approved_by_phone("998901234567") is not None)
    check("get_approved_count()", db_pg.get_approved_count() >= 1)

    db_pg.save_membership_card(
        card_id="030001", user_id=new_id, last_name="Sinovov", first_name="Sinov",
        middle_name="Sinovovich", region="Andijon", region_code="03",
        position="koordinator", phone="+998901234567", photo_file_id=None,
        serial="0001", issued_date="14.08.2026", expires_date="31.08.2027",
    )
    card = db_pg.get_card_by_user(new_id)
    check("save_membership_card() + get_card_by_user()", card is not None and card["card_id"] == "030001", str(card))
    check("get_card_by_id()", db_pg.get_card_by_id("030001") is not None)
    check("card_id_exists()", db_pg.card_id_exists("030001") is True)

    # INSERT OR REPLACE — ikkinchi marta yozilsa yangilanadi, dublikat bo'lmaydi
    db_pg.save_membership_card(
        card_id="030001", user_id=new_id, last_name="Sinovov", first_name="Sinov",
        middle_name="Yangilangan", region="Andijon", region_code="03",
        position="rahbar", phone="+998901234567", photo_file_id=None,
        serial="0001", issued_date="14.08.2026", expires_date="31.08.2027",
    )
    card = db_pg.get_card_by_id("030001")
    check("INSERT OR REPLACE yangiladi", card["position"] == "rahbar", str(dict(card)))
    check(
        "Dublikat yaratilmadi",
        db_pg.get_card_count() == cards_before + 1,
        f"{db_pg.get_card_count()} (avval {cards_before})",
    )
except Exception as exc:  # noqa: BLE001
    check("Guvohnoma metodlari", False, f"{type(exc).__name__}: {exc}"[:200])

print("\n=== 6. Volontyorlik tadbirlari ===")
try:
    event_id, event_code = db_pg.create_volunteer_event("Sinov tadbiri", new_id, open_mode=True)
    check("create_volunteer_event()", isinstance(event_id, int) and len(event_code or "") >= 4, f"{event_id} / {event_code}")
    added = db_pg.add_volunteer_participants(
        event_id,
        [{"user_id": new_id, "full_name": "Sinov Foydalanuvchi", "phone": "+998901234567"}],
    )
    check("add_volunteer_participants()", added == 1, str(added))
    check("get_volunteer_participant_count()", db_pg.get_volunteer_participant_count(event_id) == 1)
    participant = db_pg.get_volunteer_participant(event_id, new_id)
    check("get_volunteer_participant()", participant is not None)
    if participant:
        db_pg.mark_volunteer_cert_issued(participant["id"], "VOL-TEST-1")
        check("mark_volunteer_cert_issued()", db_pg.get_volunteer_cert_by_code("VOL-TEST-1") is not None)
    check("get_volunteer_event_by_code()", db_pg.get_volunteer_event_by_code(event_code) is not None)
except Exception as exc:  # noqa: BLE001
    check("Volontyorlik metodlari", False, f"{type(exc).__name__}: {exc}"[:200])

print("\n=== 7. Sayt jadvallariga ta'sir qilmasligi ===")
with psycopg.connect(DSN) as pg:
    public_tables = pg.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public'"
    ).fetchone()[0]
    bot_tables = pg.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='bot'"
    ).fetchone()[0]
    check("Bot jadvallari faqat «bot» sxemasida", bot_tables >= 13, str(bot_tables))
    check("public sxemasi toza qoldi", public_tables == 0, str(public_tables))

print("\n" + "=" * 60)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)

db_pg.conn.close()
lite.close()
server.cleanup()
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
