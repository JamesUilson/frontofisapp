"""Chat hodisalarini jonli (WebSocket) yetkazish.

Serverda bir nechta gunicorn worker ishlaydi: foydalanuvchi bitta workerga
ulangan, xabar esa boshqasida yozilishi mumkin. Shuning uchun hodisa
PostgreSQL `NOTIFY chat_events` orqali **barcha** workerlarga tarqatiladi,
har bir worker esa o'ziga ulangan foydalanuvchilarga yuboradi.

SQLite (lokal ishlab chiqish, testlar) — bitta jarayon: hodisa to'g'ridan-to'g'ri
shu jarayondagi ulanishlarga beriladi.

Hodisa (JSON):  {"type": "message"|"message_update"|"typing"|"read"|"room",
                 "room_id": 12, ...}
Xabar matni NOTIFY ichida yuborilmaydi (8 KB cheklovi) — har bir worker uni
bazadan o'qiydi.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket
from sqlalchemy import text

from app.core.config import settings

log = logging.getLogger("chat")

CHANNEL = "chat_events"

#: user_id → shu jarayondagi WebSocket ulanishlari (bir nechta tab)
_sockets: dict[str, set[WebSocket]] = defaultdict(set)
_loop: asyncio.AbstractEventLoop | None = None
_listener: asyncio.Task | None = None


def is_postgres() -> bool:
    return settings.DATABASE_URL.startswith("postgresql")


# ------------------------------------------------------------------ ulanishlar
def register(user_id: str, ws: WebSocket) -> None:
    global _loop
    _loop = asyncio.get_running_loop()
    _sockets[user_id].add(ws)


def unregister(user_id: str, ws: WebSocket) -> None:
    sockets = _sockets.get(user_id)
    if sockets is not None:
        sockets.discard(ws)
        if not sockets:
            _sockets.pop(user_id, None)


def online_here() -> set[str]:
    return set(_sockets)


async def send_to(user_ids, payload: dict) -> None:
    data = json.dumps(payload, ensure_ascii=False, default=str)
    for uid in set(user_ids):
        for ws in list(_sockets.get(uid, ())):
            try:
                await ws.send_text(data)
            except Exception:  # noqa: BLE001 — uzilgan ulanish
                unregister(uid, ws)


# ------------------------------------------------------------------ tarqatish
async def _dispatch(event: dict) -> None:
    """Hodisani shu jarayondagi tegishli foydalanuvchilarga yetkazish."""
    if not _sockets:
        return
    from app.services import chat_service

    try:
        recipients, payload = await asyncio.to_thread(chat_service.resolve_event, event, online_here())
    except Exception:  # noqa: BLE001
        log.exception("Chat hodisasini tayyorlashda xato")
        return
    if recipients and payload:
        await send_to(recipients, payload)


def publish(event: dict[str, Any]) -> None:
    """Hodisani barcha workerlarga yuborish (sinxron koddan chaqiriladi)."""
    raw = json.dumps(event, ensure_ascii=False, default=str)
    if is_postgres():
        try:
            from app.db.session import engine

            with engine.connect() as conn:
                conn.execute(text("SELECT pg_notify(:channel, :payload)"), {"channel": CHANNEL, "payload": raw})
                conn.commit()
            return
        except Exception:  # noqa: BLE001 — jonli yetkazish ishlamasa, mijoz so'rov bilan oladi
            log.exception("pg_notify xatosi")
    loop = _loop
    if loop is not None and loop.is_running():
        try:
            asyncio.run_coroutine_threadsafe(_dispatch(event), loop)
        except RuntimeError:
            pass


async def publish_async(event: dict[str, Any]) -> None:
    """WebSocket ichidan (async) — masalan, «yozmoqda» hodisasi."""
    if is_postgres():
        await asyncio.to_thread(publish, event)
    else:
        await _dispatch(event)


# ------------------------------------------------------------------ LISTEN
async def _listen_forever() -> None:
    import psycopg

    dsn = settings.DATABASE_URL.replace("postgresql+psycopg://", "postgresql://")
    delay = 1
    while True:
        try:
            async with await psycopg.AsyncConnection.connect(dsn, autocommit=True) as conn:
                await conn.execute(f"LISTEN {CHANNEL}")
                log.info("Chat: LISTEN %s", CHANNEL)
                delay = 1
                async for note in conn.notifies():
                    try:
                        event = json.loads(note.payload)
                    except ValueError:
                        continue
                    asyncio.create_task(_dispatch(event))
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.warning("Chat LISTEN uzildi, %s s dan keyin qayta ulanadi", delay)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)


def start() -> None:
    """Ilova ishga tushganda (lifespan) chaqiriladi."""
    global _loop, _listener
    _loop = asyncio.get_running_loop()
    if is_postgres() and _listener is None:
        _listener = asyncio.create_task(_listen_forever())


async def stop() -> None:
    global _listener
    if _listener is not None:
        _listener.cancel()
        try:
            await _listener
        except (asyncio.CancelledError, Exception):  # noqa: BLE001
            pass
        _listener = None
