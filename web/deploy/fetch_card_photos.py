#!/usr/bin/env python3
"""Guvohnomadagi 3×4 rasmlarni Telegramdan yuklab olish.

Bot rasmni Telegram serverida saqlaydi (`photo_file_id`). Saytda guvohnomani
chizish uchun rasm mahalliy diskda bo'lishi kerak — bu skript ularni bir marta
ko'chirib qo'yadi:

    static/uploads/cards/<card_id>.jpg

Ishlatish (serverda, bot tokeni bilan):

    export TELEGRAM_BOT_TOKEN=123456:ABC...
    export DATABASE_URL=postgresql://frontofis:...@localhost:5432/frontofis
    python deploy/fetch_card_photos.py

Skript faqat yetishmayotgan rasmlarni yuklaydi — qayta ishga tushirish xavfsiz.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import urllib.request
from pathlib import Path

try:
    import psycopg
except ImportError:  # pragma: no cover
    sys.exit("psycopg o'rnatilmagan:  pip install 'psycopg[binary]'")

API = "https://api.telegram.org"


def fetch(url: str, timeout: int = 30) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.read()


def file_path_of(token: str, file_id: str) -> str | None:
    """Telegram file_id dan yuklab olish yo'lini oladi."""
    import json

    try:
        raw = fetch(f"{API}/bot{token}/getFile?file_id={file_id}")
        data = json.loads(raw)
        if data.get("ok"):
            return data["result"]["file_path"]
        print(f"    ⚠️  getFile: {data.get('description')}")
    except Exception as exc:  # noqa: BLE001
        print(f"    ⚠️  getFile xatosi: {exc}")
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Guvohnoma rasmlarini yuklab olish")
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", ""))
    parser.add_argument("--token", default=os.getenv("TELEGRAM_BOT_TOKEN", ""))
    parser.add_argument("--out", default="static/uploads/cards", help="rasm papkasi")
    parser.add_argument("--limit", type=int, default=0, help="nechta rasm (0 = hammasi)")
    args = parser.parse_args()

    token = args.token.strip()
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN ko'rsatilmagan")

    dsn = args.database_url.replace("postgresql+psycopg://", "postgresql://")
    if not dsn:
        sys.exit("DATABASE_URL ko'rsatilmagan")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    with psycopg.connect(dsn) as pg:
        rows = pg.execute(
            "SELECT card_id, photo_file_id FROM bot.membership_cards "
            "WHERE photo_file_id IS NOT NULL AND photo_file_id <> '' ORDER BY created_at"
        ).fetchall()

    if args.limit:
        rows = rows[: args.limit]

    print(f"Guvohnomalar: {len(rows)}")
    saved = skipped = failed = 0

    for card_id, file_id in rows:
        target = out_dir / f"{card_id}.jpg"
        if target.exists():
            skipped += 1
            continue

        print(f"  → {card_id}")
        path = file_path_of(token, file_id)
        if not path:
            failed += 1
            continue

        try:
            data = fetch(f"{API}/file/bot{token}/{path}")
            target.write_bytes(data)
            saved += 1
            print(f"    ✅ {len(data) // 1024} KB")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"    ❌ {exc}")

        time.sleep(0.2)   # Telegram cheklovlariga hurmat

    print(f"\n✅ Yuklandi: {saved} · o'tkazib yuborildi: {skipped} · xato: {failed}")
    print(f"Papka: {out_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
