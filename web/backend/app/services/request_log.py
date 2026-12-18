"""So'rovlar jurnali: har bir API chaqiruvi — kim, qachon, qaysi manzil, natija.

Qanday ishlaydi:
  • `RequestLogMiddleware` har bir HTTP so'rov boshida mijoz ma'lumotini
    (IP, qurilma, joylashuv) `current()` ga yozadi — `log_action` shu yerdan
    o'qib, harakatlar jurnalini ham boyitadi.
  • So'rov tugagach natija kodi (200/201/400/401/404/429/500 …), davomiyligi
    va xato matni navbatga qo'yiladi; alohida oqim ularni bazaga to'plab yozadi
    (javob kechikmaydi).
  • Yoziladi: barcha yozuv amallari (POST/PUT/PATCH/DELETE), xato bilan
    tugagan har qanday so'rov (4xx/5xx) va fayl yuklab olishlar. Oddiy
    muvaffaqiyatli GET'lar (sahifa ma'lumotlari) yozilmaydi — jurnal shovqinga
    to'lmasin.
  • 90 kundan eski yozuvlar avtomatik o'chiriladi.

Joylashuv Cloudflare sarlavhalaridan olinadi: `CF-IPCountry` (doim bor) va
`CF-IPCity` / `CF-Region` (Cloudflare'da «Add visitor location headers»
yoqilganda).
"""
from __future__ import annotations

import contextvars
import logging
import queue
import re
import threading
import time
from datetime import datetime, timedelta

log = logging.getLogger("request_log")

RETENTION_DAYS = 90
FLUSH_SECONDS = 2.0
BATCH = 300

#: Yozilmaydigan manzillar (shovqin)
SKIP_PATHS = ("/api/v1/track", "/api/v1/health", "/api/health")
#: Muvaffaqiyatli GET bo'lsa ham yoziladigan (yuklab olish/eksport)
GET_KEEP = re.compile(r"(export|download|\.xlsx|\.pdf|\.docx|\.zip|/badges|/blank)", re.I)
#: So'rov satrida yashiriladigan maydonlar
SECRET_QUERY = re.compile(r"(password|token|secret|code)=[^&]*", re.I)

_meta: contextvars.ContextVar[dict | None] = contextvars.ContextVar("request_meta", default=None)
_queue: "queue.Queue[dict]" = queue.Queue(maxsize=20000)
_worker: threading.Thread | None = None
_lock = threading.Lock()
_last_cleanup = 0.0
#: Testlarda navbatni darhol yozish uchun
SYNC = False


# ------------------------------------------------------------------ qurilma
def parse_device(agent: str | None) -> str | None:
    """«Mozilla/5.0 (iPhone…) … Safari» → «iPhone · iOS · Safari»."""
    if not agent:
        return None
    ua = agent
    low = ua.lower()
    if "telegrambot" in low:
        return "Telegram bot"
    if "python" in low or "aiohttp" in low or "httpx" in low or "curl" in low:
        return "Skript / bot"

    os_name = None
    for pattern, name in (
        (r"iphone", "iPhone · iOS"), (r"ipad", "iPad · iOS"), (r"android", "Android"),
        (r"windows nt", "Windows"), (r"mac os x|macintosh", "macOS"), (r"cros", "ChromeOS"),
        (r"linux", "Linux"),
    ):
        if re.search(pattern, low):
            os_name = name
            break

    browser = None
    for pattern, name in (
        (r"telegram", "Telegram"), (r"yabrowser", "Yandex"), (r"edg/", "Edge"), (r"opr/|opera", "Opera"),
        (r"samsungbrowser", "Samsung"), (r"firefox|fxios", "Firefox"), (r"crios|chrome/", "Chrome"),
        (r"safari/", "Safari"),
    ):
        if re.search(pattern, low):
            browser = name
            break

    kind = "Mobil" if ("mobi" in low or "android" in low or "iphone" in low) else None
    parts = [part for part in (os_name, browser) if part]
    if kind and os_name not in ("iPhone · iOS", "Android"):
        parts.insert(0, kind)
    return " · ".join(parts)[:120] or ua[:60]


def _header(headers: dict[str, str], name: str) -> str | None:
    value = headers.get(name)
    return value.strip() if value else None


def meta_from_scope(scope) -> dict:
    headers = {key.decode("latin-1").lower(): value.decode("latin-1") for key, value in scope.get("headers") or []}
    ip = _header(headers, "x-real-ip")
    if not ip:
        forwarded = _header(headers, "x-forwarded-for")
        ip = forwarded.split(",")[0].strip() if forwarded else None
    if not ip and scope.get("client"):
        ip = scope["client"][0]
    agent = _header(headers, "user-agent")
    country = _header(headers, "cf-ipcountry")
    if country and country.upper() in ("XX", "T1"):
        country = None
    city = _header(headers, "cf-ipcity")
    region = _header(headers, "cf-region")
    if city and region and region not in city:
        city = f"{city}, {region}"
    elif not city and region:
        city = region
    return {
        "ip": (ip or "")[:64] or None,
        "user_agent": (agent or "")[:400] or None,
        "device": parse_device(agent),
        "country": (country or "")[:8].upper() or None,
        "city": (city or "")[:128] or None,
        "method": scope.get("method"),
        "path": scope.get("path"),
        "authorization": headers.get("authorization"),
        "webapp": "tgwebappdata" in (scope.get("query_string") or b"").decode("latin-1").lower()
        or "telegram" in (agent or "").lower(),
    }


def current() -> dict | None:
    """Joriy so'rov haqidagi ma'lumot (bo'lmasa — None)."""
    return _meta.get()


# ---------------------------------------------------------------- yozuvchi
def _identity(meta: dict) -> tuple[str | None, str | None]:
    auth = meta.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        return None, None
    try:
        from app.core.security import decode_token

        payload = decode_token(auth.split(" ", 1)[1].strip()) or {}
    except Exception:  # noqa: BLE001
        return None, None
    return payload.get("sub"), payload.get("role")


def _should_keep(method: str, path: str, status: int) -> bool:
    if not path.startswith("/api/"):
        return False
    if path in SKIP_PATHS:
        return False
    if status >= 400:
        return True
    if method in ("GET", "HEAD", "OPTIONS"):
        return bool(GET_KEEP.search(path))
    return True


def record(meta: dict, status: int, duration_ms: int, query: str = "", error: str | None = None) -> None:
    method = (meta.get("method") or "GET").upper()
    path = meta.get("path") or ""
    if not _should_keep(method, path, status):
        return
    user_id = meta.get("user_id")
    role = meta.get("role")
    if user_id is None:
        user_id, role = _identity(meta)
    row = {
        "timestamp": datetime.utcnow(),
        "method": method[:8],
        "path": path[:255],
        "query": SECRET_QUERY.sub(r"\1=***", query)[:500] or None,
        "status": int(status),
        "duration_ms": int(duration_ms),
        "user_id": (user_id or None) and str(user_id)[:64],
        "role": (role or None) and str(role)[:32],
        "ip_address": meta.get("ip"),
        "user_agent": meta.get("user_agent"),
        "device": meta.get("device"),
        "country": meta.get("country"),
        "city": meta.get("city"),
        "error": (error or None) and error[:1000],
    }
    if SYNC:
        _write([row])
        return
    try:
        _queue.put_nowait(row)
    except queue.Full:  # pragma: no cover — juda katta yuk
        return
    _ensure_worker()


def _write(rows: list[dict]) -> None:
    from app.db.session import SessionLocal
    from app.models import RequestLog

    db = SessionLocal()
    try:
        db.bulk_insert_mappings(RequestLog, rows)
        db.commit()
    except Exception:  # noqa: BLE001 — jurnal sayt ishiga xalaqit bermasin
        db.rollback()
        log.exception("So'rovlar jurnalini yozib bo'lmadi")
    finally:
        db.close()
    _cleanup()


def _cleanup() -> None:
    global _last_cleanup
    now = time.time()
    if now - _last_cleanup < 3600:
        return
    _last_cleanup = now
    from app.db.session import SessionLocal
    from app.models import RequestLog

    db = SessionLocal()
    try:
        limit = datetime.utcnow() - timedelta(days=RETENTION_DAYS)
        db.query(RequestLog).filter(RequestLog.timestamp < limit).delete(synchronize_session=False)
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()
    finally:
        db.close()


def _loop() -> None:
    while True:
        rows = [_queue.get()]
        deadline = time.time() + FLUSH_SECONDS
        while len(rows) < BATCH:
            left = deadline - time.time()
            if left <= 0:
                break
            try:
                rows.append(_queue.get(timeout=left))
            except queue.Empty:
                break
        _write(rows)


def _ensure_worker() -> None:
    global _worker
    if _worker is not None and _worker.is_alive():
        return
    with _lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_loop, name="request-log", daemon=True)
            _worker.start()


def flush() -> None:
    """Navbatdagini darhol yozish (testlar uchun)."""
    rows = []
    while True:
        try:
            rows.append(_queue.get_nowait())
        except queue.Empty:
            break
    if rows:
        _write(rows)


# -------------------------------------------------------------- middleware
class RequestLogMiddleware:
    """Sof ASGI middleware — WebSocket va oqimli javoblarga xalaqit bermaydi."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        meta = meta_from_scope(scope)
        token = _meta.set(meta)
        started = time.perf_counter()
        state = {"status": 500, "body": b""}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                state["status"] = message["status"]
            elif message["type"] == "http.response.body" and state["status"] >= 400 and len(state["body"]) < 1500:
                state["body"] += (message.get("body") or b"")[:1500]
            await send(message)

        error = None
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:  # noqa: BLE001
            state["status"] = 500
            error = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            _meta.reset(token)
            try:
                if error is None and state["status"] >= 400:
                    error = _error_text(state["body"])
                record(
                    meta,
                    state["status"],
                    int((time.perf_counter() - started) * 1000),
                    (scope.get("query_string") or b"").decode("latin-1"),
                    error,
                )
            except Exception:  # noqa: BLE001
                log.exception("So'rov jurnaliga yozilmadi")


def _error_text(body: bytes) -> str | None:
    if not body:
        return None
    text = body.decode("utf-8", "replace")
    try:
        import json

        data = json.loads(text)
        detail = data.get("detail") if isinstance(data, dict) else None
        if isinstance(detail, list):
            detail = "; ".join(
                str(item.get("msg") if isinstance(item, dict) else item) for item in detail[:5]
            )
        if detail:
            return str(detail)[:1000]
    except Exception:  # noqa: BLE001
        pass
    return text[:300]
