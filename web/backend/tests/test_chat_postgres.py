"""Chat: ikki alohida worker (jarayon) o'rtasida jonli xabar — PostgreSQL LISTEN/NOTIFY.

Serverda gunicorn bir nechta worker ishga tushiradi: foydalanuvchi A workerga
ulangan, xabar esa B workerda yoziladi. Hodisa `pg_notify` orqali A ga
yetib borishi kerak.

Ishga tushirish:  python backend/tests/test_chat_postgres.py
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import pgserver  # noqa: E402

WORK = Path(tempfile.mkdtemp(prefix="frontofis-chatpg-"))
server = pgserver.get_server(str(WORK / "pgdata"))
DB_URL = server.get_uri().replace("postgresql://", "postgresql+psycopg://")

ENV = {
    **os.environ,
    "DATABASE_URL": DB_URL,
    "SECRET_KEY": "test-secret-key-for-checks-only",
    "DEBUG": "true",
    "UPLOAD_DIR": str(WORK / "uploads"),
    "STATIC_DIR": str(ROOT / "static"),
    "CHAT_FILES_DIR": str(WORK / "chat_files"),
    "PYTHONPATH": str(ROOT / "backend"),
}
os.environ.update({k: v for k, v in ENV.items() if k != "PYTHONPATH"})

import httpx  # noqa: E402
import websockets  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import Role, User  # noqa: E402

PASSWORD = "Test!12345"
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


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


init_db()
with SessionLocal() as db:
    for uid, role in (("pg-a", Role.USER), ("pg-b", Role.USER)):
        db.add(User(user_id=uid, full_name=f"Sinov {uid}", role=role, district="03", region_code="03",
                    password=hash_password(PASSWORD), is_active=True, approval_status="approved",
                    joined_date="2024-01-01"))
    db.commit()

ports = [free_port(), free_port()]
procs = [
    subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT / "backend"), env=ENV,
    )
    for port in ports
]


async def main() -> None:
    a_url, b_url = (f"http://127.0.0.1:{p}/api/v1" for p in ports)
    async with httpx.AsyncClient(timeout=20) as client:
        for url in (a_url, b_url):
            for _ in range(60):
                try:
                    if (await client.get(f"{url}/health")).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(0.5)

        async def login(url, uid):
            r = await client.post(f"{url}/auth/login", json={"user_id": uid, "password": PASSWORD})
            return r.json()["access_token"]

        token_a = await login(a_url, "pg-a")
        token_b = await login(b_url, "pg-b")
        room = (await client.post(f"{b_url}/chat/direct", json={"user_id": "pg-a"},
                                  headers={"Authorization": f"Bearer {token_b}"})).json()["id"]

        ws_url = f"ws://127.0.0.1:{ports[0]}/api/v1/chat/ws?token={token_a}"
        async with websockets.connect(ws_url) as ws:
            hello = json.loads(await asyncio.wait_for(ws.recv(), 10))
            check("A workerga WebSocket ulandi", hello.get("type") == "hello")
            await asyncio.sleep(1.0)  # LISTEN tayyor bo'lsin
            r = await client.post(f"{b_url}/chat/rooms/{room}/messages", data={"body": "Boshqa workerdan salom"},
                                  headers={"Authorization": f"Bearer {token_b}"})
            check("B workerda xabar yozildi", r.status_code == 200, r.text)
            event = json.loads(await asyncio.wait_for(ws.recv(), 10))
            check("A workerdagi foydalanuvchiga jonli yetib keldi (pg_notify)",
                  event.get("type") == "message" and event["message"]["body"] == "Boshqa workerdan salom", str(event))

            # «Yozmoqda» ham workerlar orasida o'tadi
            async with websockets.connect(f"ws://127.0.0.1:{ports[1]}/api/v1/chat/ws?token={token_b}") as ws_b:
                await asyncio.wait_for(ws_b.recv(), 10)
                await ws_b.send(json.dumps({"type": "typing", "room_id": room}))
                typing = json.loads(await asyncio.wait_for(ws.recv(), 10))
                check("«yozmoqda» hodisasi boshqa workerga o'tdi", typing.get("type") == "typing" and typing["user_id"] == "pg-b", str(typing))

        r = await client.get(f"ws://127.0.0.1:{ports[0]}".replace("ws", "http") + "/api/v1/chat/ws")
        check("tokensiz WebSocket ulanmaydi (oddiy GET ham yopiq)", r.status_code in (400, 403, 404, 426))


try:
    asyncio.run(main())
finally:
    for proc in procs:
        proc.terminate()
    for proc in procs:
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
    server.cleanup()
    shutil.rmtree(WORK, ignore_errors=True)

print(f"\n{'✅' if not fail else '❌'} {ok} ta tekshiruv o'tdi" + (f", {len(fail)} ta xato:\n  - " + "\n  - ".join(fail) if fail else ""))
sys.exit(1 if fail else 0)
