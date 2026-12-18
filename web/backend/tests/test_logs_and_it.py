"""Jurnallar va «Raqamli tizimlar mas'uli» roli.

  1. Noto'g'ri login/parol jurnalda (mavjud bo'lmagan login ham), qizil daraja
  2. Bitta IP'dan ko'p xato urinish — 429 va «login_rate_limited»
  3. So'rovlar jurnali: status kodi, manzil, IP, qurilma, joylashuv (Cloudflare)
  4. Filtr va qidiruv; statistikada xatolar va shubhali IP
  5. `it` roli: jurnal va tizim holatini ko'radi, boshqaruvga kira olmaydi
  6. Tizim holatida maxfiy kalitlar ko'rinmaydi

Ishga tushirish:  python backend/tests/test_logs_and_it.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
WORK = Path(tempfile.mkdtemp(prefix="frontofis-logs-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")
os.environ["INTERNAL_TOKEN"] = "internal-secret-value-123456"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import RequestLog, Role, SystemLog, User  # noqa: E402
from app.services import request_log  # noqa: E402

request_log.SYNC = True
ok, fail = 0, []
PASSWORD = "Test!12345"


def check(name, cond, extra=""):
    global ok
    if cond:
        ok += 1
        print(f"  ✅ {name}")
    else:
        fail.append(name)
        print(f"  ❌ {name} {extra}")


def headers(ip: str, **extra) -> dict:
    base = {
        "X-Real-IP": ip,
        "CF-IPCountry": "UZ",
        "CF-IPCity": "Tashkent",
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1",
    }
    base.update(extra)
    return base


with TestClient(app) as client:
    init_db()
    db = SessionLocal()
    for uid, role in (("lg-boss", Role.SUPERADMIN), ("lg-it", Role.IT), ("lg-user", Role.USER)):
        row = db.query(User).filter(User.user_id == uid).first() or User(user_id=uid)
        row.full_name, row.role, row.password, row.is_active = f"Sinov {uid}", role, hash_password(PASSWORD), True
        row.district = "00" if role != Role.USER else "03"
        row.approval_status, row.must_change_password = "approved", False
        db.add(row)
    db.commit()

    def login(uid, ip="10.1.1.1", password=PASSWORD):
        res = client.post("/api/v1/auth/login", json={"user_id": uid, "password": password}, headers=headers(ip))
        return {"Authorization": "Bearer " + res.json()["access_token"]}

    boss = login("lg-boss")
    it = login("lg-it")

    print("1. Xato kirishlar jurnalda")
    r = client.post("/api/v1/auth/login", json={"user_id": "yoq-login", "password": "x"}, headers=headers("5.5.5.5"))
    check("Mavjud bo'lmagan login — 401", r.status_code == 401)
    r = client.post("/api/v1/auth/login", json={"user_id": "lg-user", "password": "xato"}, headers=headers("5.5.5.5"))
    db.expire_all()
    unknown = db.query(SystemLog).filter(SystemLog.action == "login_unknown_user", SystemLog.user_id == "yoq-login").first()
    check("Mavjud bo'lmagan login jurnalda", unknown is not None and unknown.level == "danger")
    wrong = db.query(SystemLog).filter(SystemLog.action == "login_failed", SystemLog.user_id == "lg-user").first()
    check("Noto'g'ri parol jurnalda, urinish soni bilan", wrong is not None and "(1/5)" in (wrong.details or ""), wrong and wrong.details)
    check("IP, mamlakat, shahar, qurilma yozildi", wrong is not None and wrong.ip_address == "5.5.5.5"
          and wrong.country == "UZ" and wrong.city == "Tashkent" and "iPhone" in (wrong.device or ""), wrong and wrong.device)
    check("Qaysi API orqali", wrong is not None and wrong.endpoint == "POST /api/v1/auth/login", wrong and wrong.endpoint)
    good = db.query(SystemLog).filter(SystemLog.action == "login", SystemLog.user_id == "lg-boss").first()
    check("Muvaffaqiyatli kirishda usul va kanal", good is not None and "usul: parol" in (good.details or ""), good and good.details)

    print("2. Rate-limit")
    codes = [
        client.post("/api/v1/auth/login", json={"user_id": f"brute{i}", "password": "x"}, headers=headers("6.6.6.6")).status_code
        for i in range(12)
    ]
    check("10 ta xatodan keyin 429", codes[:10] == [401] * 10 and codes[10] == 429, str(codes))
    db.expire_all()
    limited = db.query(SystemLog).filter(SystemLog.action == "login_rate_limited", SystemLog.ip_address == "6.6.6.6").count()
    check("Rate-limit jurnalda (qizil)", limited >= 1)
    check("Boshqa IP'dan kirish ishlaydi", client.post(
        "/api/v1/auth/login", json={"user_id": "lg-user", "password": PASSWORD}, headers=headers("7.7.7.7")).status_code == 200)

    print("3. So'rovlar jurnali")
    db.expire_all()
    rows = db.query(RequestLog).filter(RequestLog.ip_address == "6.6.6.6").all()
    check("Har bir urinish yozildi (401 va 429)", {r.status for r in rows} >= {401, 429}, str({r.status for r in rows}))
    row429 = next((r for r in rows if r.status == 429), None)
    check("Xato matni saqlandi", row429 is not None and "Juda ko'p urinish" in (row429.error or ""), row429 and row429.error)
    client.get("/api/v1/admin/users/yoq-odam", headers=boss)
    client.get("/api/v1/news", headers=boss)
    db.expire_all()
    nf = db.query(RequestLog).filter(RequestLog.status == 404, RequestLog.path == "/api/v1/admin/users/yoq-odam").first()
    check("404 yozildi, foydalanuvchi aniqlandi", nf is not None and nf.user_id == "lg-boss" and nf.role == "debugger", nf and nf.user_id)
    check("Muvaffaqiyatli GET yozilmaydi (shovqin yo'q)", db.query(RequestLog).filter(RequestLog.path == "/api/v1/news").count() == 0)
    created = db.query(RequestLog).filter(RequestLog.method == "POST", RequestLog.status == 200, RequestLog.path == "/api/v1/auth/login").first()
    check("Muvaffaqiyatli POST yozildi", created is not None)
    check("Parol so'rov satrida saqlanmaydi", request_log.SECRET_QUERY.sub(r"\1=***", "a=1&password=abc") == "a=1&password=***")

    print("4. Filtr, qidiruv, statistika")
    page = client.get("/api/v1/admin/logs", params={"level": "danger"}, headers=it).json()
    check("Qizil yozuvlar filtri", page["total"] >= 3 and all(i["level"] == "danger" for i in page["items"]), str(page.get("total")))
    page = client.get("/api/v1/admin/logs", params={"q": "yoq-login"}, headers=it).json()
    check("Qidiruv (login bo'yicha)", page["total"] >= 1 and page["items"][0]["user_id"] == "yoq-login")
    page = client.get("/api/v1/admin/logs", params={"action": "login_failed,login_rate_limited", "ip": "6.6.6.6"}, headers=it).json()
    check("Harakat + IP filtri", page["total"] >= 1 and all(i["ip_address"] == "6.6.6.6" for i in page["items"]))
    req = client.get("/api/v1/admin/logs/requests", params={"status": "4xx"}, headers=it).json()
    check("So'rovlar: 4xx filtri", req["total"] >= 10 and all(400 <= i["status"] < 500 for i in req["items"]))
    req = client.get("/api/v1/admin/logs/requests", params={"status": "429"}, headers=it).json()
    check("So'rovlar: aniq 429", req["total"] >= 1 and all(i["status"] == 429 for i in req["items"]))
    req = client.get("/api/v1/admin/logs/requests", params={"q": "yoq-odam"}, headers=it).json()
    check("So'rovlar: manzil bo'yicha qidiruv", req["total"] == 1 and req["items"][0]["full_name"] == "Sinov lg-boss")
    stats = client.get("/api/v1/admin/logs/stats", headers=it).json()
    check("Statistika: rate-limit va xato kirishlar", stats["rate_limited"] >= 1 and stats["failed_logins"] >= 12, str(stats)[:200])
    check("Statistika: shubhali IP birinchi", stats["suspicious_ips"] and stats["suspicious_ips"][0]["label"] == "6.6.6.6")
    check("Statistika: soatlar kesimi", len(stats["hourly"]) >= 1)
    acts = client.get("/api/v1/admin/logs/actions", headers=it).json()
    check("Harakat turlari ro'yxati", any(a["label"] == "login_failed" for a in acts))

    print("5. Raqamli tizimlar mas'uli")
    check("IT tizim holatini ko'radi", client.get("/api/v1/admin/system", headers=it).status_code == 200)
    check("IT foydalanuvchilar ro'yxatini ko'radi (butun respublika)",
          client.get("/api/v1/admin/users", params={"q": "lg-user"}, headers=it).json().get("total") == 1)
    check("IT foydalanuvchini tahrirlay olmaydi",
          client.put("/api/v1/admin/users/lg-user", json={"full_name": "Boshqa Ism"}, headers=it).status_code == 403)
    check("IT bloklay olmaydi", client.post("/api/v1/admin/users/lg-user/toggle-active", headers=it).status_code == 403)
    check("IT nomidan kira olmaydi", client.post("/api/v1/admin/users/lg-user/impersonate", headers=it).status_code == 403)
    r = client.post("/api/v1/admin/users/lg-user/reset-password", headers=it)
    check("IT parolni tiklaydi (tasodifiy)", r.status_code == 200 and len(r.json().get("password", "")) >= 8, r.text[:120])
    r = client.post("/api/v1/admin/users/lg-user/set-password", json={"password": "Yangi!2026", "must_change": True}, headers=it)
    check("IT yangi parol qo'yadi", r.status_code == 200, r.text[:120])
    check("Yangi parol bilan kirish ishlaydi", client.post(
        "/api/v1/auth/login", json={"user_id": "lg-user", "password": "Yangi!2026"}, headers=headers("9.9.9.1")).status_code == 200)
    db.expire_all()
    target = db.query(User).filter(User.user_id == "lg-user").first()
    from datetime import datetime as _dt, timedelta as _td

    target.locked_until = _dt.utcnow() + _td(minutes=9)
    db.commit()
    check("IT blokdan chiqaradi", client.post("/api/v1/admin/users/lg-user/unlock", headers=it).status_code == 200)
    db.expire_all()
    check("Blok olib tashlandi", db.query(User).filter(User.user_id == "lg-user").first().locked_until is None)
    check("IT seanslarni yopadi", client.post("/api/v1/admin/users/lg-user/revoke-sessions", headers=it).status_code == 200)
    check("IT bosh administrator parolini tiklay olmaydi",
          client.post("/api/v1/admin/users/lg-boss/reset-password", headers=it).status_code == 403)
    check("IT bosh administratorga parol qo'ya olmaydi", client.post(
        "/api/v1/admin/users/lg-boss/set-password", json={"password": "Xakker!2026", "must_change": False}, headers=it).status_code == 403)
    db.expire_all()
    check("Parol tiklash jurnalda (sariq)", db.query(SystemLog).filter(
        SystemLog.action == "password_reset", SystemLog.user_id == "lg-it", SystemLog.level == "warning").count() == 1)
    check("IT sayt kontentini ko'radi", client.get("/api/v1/admin/cms/settings", headers=it).status_code == 200)
    check("IT kontentni o'zgartira olmaydi", client.post(
        "/api/v1/admin/cms/announcements", json={"title_uz": "Sinov"}, headers=it).status_code == 403)
    check("IT sayt sozlamalarini saqlaydi", client.put(
        "/api/v1/admin/cms/settings", json={"it_test_key": "1"}, headers=it).status_code == 200)
    check("IT sayt tashriflarini ko'radi", client.get("/api/v1/admin/traffic", headers=it).status_code == 200)
    check("IT hisobotlarni baholay olmaydi", client.get("/api/v1/admin/reports", headers=it).status_code == 403)
    user_h = login("lg-user", "8.8.8.8", "Yangi!2026")
    check("Oddiy koordinator jurnalni ko'ra olmaydi", client.get("/api/v1/admin/logs", headers=user_h).status_code == 403)
    check("Oddiy koordinator tizim holatini ko'ra olmaydi", client.get("/api/v1/admin/system", headers=user_h).status_code == 403)
    me = client.get("/api/v1/auth/me", headers=it).json()
    check("IT — respublika tarkibi («00»)", me.get("role") == "it")

    print("6. Maxfiy kalitlar yopiq")
    system = client.get("/api/v1/admin/system", headers=boss).json()
    raw = str(system)
    check("INTERNAL_TOKEN qiymati ko'rinmaydi", "internal-secret-value-123456" not in raw)
    check("SECRET_KEY qiymati ko'rinmaydi", "test-secret-key-for-checks-only" not in raw)
    check("Faqat sozlangan/yo'q", system["secrets"]["INTERNAL_TOKEN"] is True)
    check("Jadval hajmlari", any(t["name"] == "request_logs" and (t["rows"] or 0) > 0 for t in system["database"]["tables"]))
    check("Ogohlantirish: zaif SECRET_KEY", any("SECRET_KEY" in w for w in system["warnings"]))
    db.close()

print(f"\n{ok} ta tekshiruv o'tdi, {len(fail)} ta xato")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
