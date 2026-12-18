#!/usr/bin/env python3
"""SQLite bazasidagi ma'lumotlarni PostgreSQL'ga ko'chirish.

Ishlatish (server ustida, backend konteyneri ichida):

    docker compose cp database.db backend:/tmp/database.db
    docker compose exec backend python /app/deploy/migrate_sqlite_to_postgres.py \
        --sqlite /tmp/database.db

Skript avval PostgreSQL'da jadvallarni yaratadi (agar bo'lmasa), so'ng har bir
jadvalni ko'chiradi. Mavjud yozuvlar ustiga yozilmaydi — bo'sh jadvallargina
to'ldiriladi, shuning uchun skriptni bir necha marta ishga tushirish xavfsiz.
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

# Konteyner ichida kod /app da, lokal ishlatilganda esa backend/ papkasida
_root = Path(__file__).resolve().parents[1]
for candidate in (_root, _root / "backend"):
    if (candidate / "app").is_dir():
        sys.path.insert(0, str(candidate))
        break

from sqlalchemy import inspect, text  # noqa: E402

from app.db.session import Base, engine  # noqa: E402
from app.db.init_db import init_db  # noqa: E402

# Ko'chirish tartibi muhim emas (tashqi kalitlar yumshoq), lekin mantiqan shunday
TABLES = [
    "users",
    "reports",
    "ratings",
    "rating_history",
    "user_ratings",
    "user_tasks",
    "task_submissions",
    "system_logs",
    "notifications",
    "cms_news",
    "cms_slides",
    "cms_announcements",
    "cms_pages",
    "cms_menu",
    "cms_links",
    "cms_stats",
    "cms_settings",
    "cms_contact_messages",
    "cms_front_offices",
    "cms_documents",
    "cms_media",
    "cms_faq",
    "cms_members",
    "cms_events",
    "cms_promo",
    "analytics_views",
    "analytics_likes",
]

BOOLEAN_HINTS = (
    "is_active",
    "is_published",
    "is_featured",
    "is_read",
    "must_change_password",
    "open_in_new_tab",
)


def convert(column: str, value):
    """SQLite'dagi 0/1 qiymatlarni PostgreSQL boolean'iga aylantiradi."""
    if value is None:
        return None
    if column in BOOLEAN_HINTS or column.startswith("is_"):
        return bool(value)
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description="SQLite → PostgreSQL ko'chirish")
    parser.add_argument("--sqlite", required=True, help="SQLite fayl manzili")
    parser.add_argument("--force", action="store_true", help="Jadval bo'sh bo'lmasa ham qo'shish")
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Ko'chirishdan oldin PostgreSQL jadvallarini tozalash (to'liq almashtirish)",
    )
    args = parser.parse_args()

    source_path = Path(args.sqlite)
    if not source_path.exists():
        print(f"❌ Fayl topilmadi: {source_path}")
        return 1

    if engine.dialect.name != "postgresql":
        print(f"❌ DATABASE_URL PostgreSQL'ga qaratilmagan (hozir: {engine.dialect.name})")
        return 1

    print("→ PostgreSQL'da jadvallar tayyorlanmoqda...")
    Base.metadata.create_all(bind=engine)

    source = sqlite3.connect(str(source_path))
    source.row_factory = sqlite3.Row
    source_tables = {
        row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }

    inspector = inspect(engine)
    target_tables = set(inspector.get_table_names())

    if args.replace:
        print("→ Mavjud yozuvlar tozalanmoqda (--replace)...")
        with engine.begin() as connection:
            present = [table for table in TABLES if table in target_tables]
            if present:
                names = ", ".join(f'"{table}"' for table in present)
                connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
                print(f"   ✓ {len(present)} ta jadval tozalandi")

    total = 0
    with engine.begin() as connection:
        for table in TABLES:
            if table not in source_tables or table not in target_tables:
                continue

            existing = connection.execute(text(f'SELECT COUNT(*) FROM "{table}"')).scalar() or 0
            if existing and not args.force:
                print(f"   • {table}: {existing} ta yozuv bor — o'tkazib yuborildi")
                continue

            target_columns = {column["name"] for column in inspector.get_columns(table)}
            rows = source.execute(f'SELECT * FROM "{table}"').fetchall()
            if not rows:
                print(f"   • {table}: bo'sh")
                continue

            columns = [name for name in rows[0].keys() if name in target_columns]
            placeholders = ", ".join(f":{name}" for name in columns)
            column_list = ", ".join(f'"{name}"' for name in columns)
            statement = text(f'INSERT INTO "{table}" ({column_list}) VALUES ({placeholders})')

            payload = [
                {name: convert(name, row[name]) for name in columns} for row in rows
            ]
            connection.execute(statement, payload)

            # Avtomatik ID ketma-ketligini to'g'rilash
            if "id" in target_columns:
                connection.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                        f'COALESCE((SELECT MAX(id) FROM "{table}"), 1), true)'
                    )
                )

            total += len(payload)
            print(f"   ✓ {table}: {len(payload)} ta yozuv ko'chirildi")

    source.close()

    print("\n→ Boshlang'ich sozlamalar tekshirilmoqda...")
    init_db()

    print(f"\n✅ Tayyor. Jami {total} ta yozuv ko'chirildi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
