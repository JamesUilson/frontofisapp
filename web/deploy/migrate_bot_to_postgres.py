#!/usr/bin/env python3
"""Telegram bot bazasini (SQLite) sayt bazasiga (PostgreSQL) ko'chirish.

Bot jadvallari alohida `bot` sxemasiga tushadi — sayt jadvallari bilan
nomi to'qnashmaydi va bot SQL so'rovlarini o'zgartirmasdan ishlayveradi.

Ishlatish:

    # 1) Avval quruq yurish — nima ko'chishini ko'rsatadi, bazaga tegmaydi
    python deploy/migrate_bot_to_postgres.py --sqlite yoshlar_fronti.db --dry-run

    # 2) Haqiqiy ko'chirish
    python deploy/migrate_bot_to_postgres.py --sqlite yoshlar_fronti.db

    # 3) Qayta ko'chirish (bot sxemasidagi ma'lumot almashtiriladi)
    python deploy/migrate_bot_to_postgres.py --sqlite yoshlar_fronti.db --replace

DATABASE_URL muhit o'zgaruvchisi yoki --database-url orqali beriladi.
Sayt jadvallariga (public sxemasi) umuman tegilmaydi.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

try:
    import psycopg
except ImportError:  # pragma: no cover
    sys.exit("psycopg o'rnatilmagan:  pip install 'psycopg[binary]'")

SCHEMA = "bot"

#: SQLite turlarini PostgreSQL turlariga moslash
TYPE_MAP = {
    "INTEGER": "BIGINT",
    "INT": "BIGINT",
    "BIGINT": "BIGINT",
    "TEXT": "TEXT",
    "VARCHAR": "TEXT",
    "CHAR": "TEXT",
    "CLOB": "TEXT",
    "REAL": "DOUBLE PRECISION",
    "FLOAT": "DOUBLE PRECISION",
    "DOUBLE": "DOUBLE PRECISION",
    "NUMERIC": "NUMERIC",
    "DECIMAL": "NUMERIC",
    "BOOLEAN": "BOOLEAN",
    "TIMESTAMP": "TIMESTAMP",
    "DATETIME": "TIMESTAMP",
    "DATE": "DATE",
    "BLOB": "BYTEA",
}


def pg_type(sqlite_type: str) -> str:
    base = (sqlite_type or "TEXT").upper().split("(")[0].strip()
    return TYPE_MAP.get(base, "TEXT")


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


class Table:
    def __init__(self, con: sqlite3.Connection, name: str, create_sql: str):
        self.name = name
        self.create_sql = create_sql or ""
        self.columns = con.execute(f'PRAGMA table_info("{name}")').fetchall()
        self.autoincrement = "AUTOINCREMENT" in self.create_sql.upper()
        self.unique_groups: list[list[str]] = []

        for index in con.execute(f'PRAGMA index_list("{name}")').fetchall():
            if not index["unique"]:
                continue
            columns = [
                row["name"]
                for row in con.execute(f'PRAGMA index_info("{index["name"]}")').fetchall()
            ]
            pk_columns = [row["name"] for row in self.columns if row["pk"]]
            if columns and columns != pk_columns:
                self.unique_groups.append(columns)

    @property
    def pk_columns(self) -> list[str]:
        return [row["name"] for row in self.columns if row["pk"]]

    def _type_of(self, column_name: str) -> str:
        for row in self.columns:
            if row["name"] == column_name:
                return row["type"]
        return "TEXT"

    def ddl(self) -> str:
        parts = []
        pk = self.pk_columns
        serial_column = (
            pk[0]
            if len(pk) == 1 and self.autoincrement and pg_type(self._type_of(pk[0])) == "BIGINT"
            else None
        )

        for column in self.columns:
            name, ctype, notnull, default = (
                column["name"], column["type"], column["notnull"], column["dflt_value"],
            )

            # Avtomatik o'suvchi kalit (id INTEGER PRIMARY KEY AUTOINCREMENT)
            if name == serial_column:
                parts.append(f"{quote(name)} BIGSERIAL PRIMARY KEY")
                continue

            piece = f"{quote(name)} {pg_type(ctype)}"
            if notnull:
                piece += " NOT NULL"
            if default is not None:
                piece += f" DEFAULT {default}"
            parts.append(piece)

        # Birlamchi kalit — matnli ustun bo'lsa ham saqlanadi (card_id TEXT PRIMARY KEY)
        if pk and not serial_column:
            parts.append("PRIMARY KEY (" + ", ".join(quote(c) for c in pk) + ")")
        for group in self.unique_groups:
            parts.append("UNIQUE (" + ", ".join(quote(c) for c in group) + ")")

        body = ",\n    ".join(parts)
        return f"CREATE TABLE IF NOT EXISTS {SCHEMA}.{quote(self.name)} (\n    {body}\n)"


def migrate(sqlite_path: Path, dsn: str, replace: bool, dry_run: bool) -> int:
    con = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row

    tables = [
        Table(con, row["name"], row["sql"])
        for row in con.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    ]

    print(f"Manba: {sqlite_path}")
    print(f"Jadvallar: {len(tables)}\n")

    total_rows = 0
    plan: list[tuple[Table, int]] = []
    for table in tables:
        count = con.execute(f'SELECT COUNT(*) FROM "{table.name}"').fetchone()[0]
        total_rows += count
        plan.append((table, count))
        print(f"  {table.name:<26} {count:>7} qator   ({len(table.columns)} ustun)")

    print(f"\nJami: {total_rows} qator")

    if dry_run:
        print("\n--dry-run: bazaga hech nima yozilmadi.")
        print("\nNamuna DDL:\n")
        print(plan[0][0].ddl())
        return 0

    with psycopg.connect(dsn) as pg:
        with pg.cursor() as cur:
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
        pg.commit()
        print(f"\n✅ «{SCHEMA}» sxemasi tayyor")

        for table, count in plan:
            with pg.cursor() as cur:
                cur.execute(table.ddl())
                pg.commit()

                cur.execute(
                    "SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema = %s AND table_name = %s",
                    (SCHEMA, table.name.lower()),
                )
                cur.execute(f"SELECT COUNT(*) FROM {SCHEMA}.{quote(table.name)}")
                existing = cur.fetchone()[0]

                if existing and not replace:
                    print(f"  ⏭  {table.name}: {existing} qator bor — o'tkazib yuborildi "
                          f"(almashtirish uchun --replace)")
                    continue
                if existing and replace:
                    cur.execute(f"TRUNCATE {SCHEMA}.{quote(table.name)} RESTART IDENTITY CASCADE")

                columns = [row["name"] for row in table.columns]
                if count:
                    column_list = ", ".join(quote(c) for c in columns)
                    with cur.copy(
                        f"COPY {SCHEMA}.{quote(table.name)} ({column_list}) FROM STDIN"
                    ) as copy:
                        for row in con.execute(f'SELECT * FROM "{table.name}"'):
                            copy.write_row(tuple(row))
                pg.commit()
                print(f"  ✅ {table.name}: {count} qator ko'chirildi")

        # BIGSERIAL ketma-ketliklarini to'g'rilash
        with pg.cursor() as cur:
            for table, _ in plan:
                if not table.autoincrement:
                    continue
                pk = table.pk_columns
                if len(pk) != 1:
                    continue
                cur.execute(
                    f"SELECT setval(pg_get_serial_sequence('{SCHEMA}.{table.name}', '{pk[0]}'), "
                    f"COALESCE((SELECT MAX({quote(pk[0])}) FROM {SCHEMA}.{quote(table.name)}), 1), true)"
                )
            pg.commit()
        print("\n✅ Ketma-ketliklar (ID hisoblagichlari) to'g'rilandi")

    con.close()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Bot bazasini PostgreSQL'ga ko'chirish")
    parser.add_argument("--sqlite", required=True, help="yoshlar_fronti.db fayli")
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", ""))
    parser.add_argument("--replace", action="store_true", help="mavjud ma'lumotni almashtirish")
    parser.add_argument("--dry-run", action="store_true", help="faqat ko'rsatish")
    args = parser.parse_args()

    path = Path(args.sqlite).expanduser()
    if not path.exists():
        sys.exit(f"Fayl topilmadi: {path}")

    dsn = args.database_url.replace("postgresql+psycopg://", "postgresql://")
    if not dsn and not args.dry_run:
        sys.exit("DATABASE_URL ko'rsatilmagan (--database-url yoki muhit o'zgaruvchisi)")

    return migrate(path, dsn, args.replace, args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
