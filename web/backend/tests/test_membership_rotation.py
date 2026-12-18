"""A'zolikni tasdiqlash, koordinator hisobi va rotatsiya bo'yicha tekshiruv.

Ishga tushirish (loyiha ildizidan):
    python backend/tests/test_membership_rotation.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-rotation-"))
SRC_DB = ROOT / "database.db"
DB = WORK / "test.db"
shutil.copy(SRC_DB, DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["TELEGRAM_BOT_TOKEN"] = "123456:TEST-TOKEN-FOR-CHECKS"

import hashlib  # noqa: E402
import hmac  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from urllib.parse import urlencode  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import News, Rating, Report, ReportStatus, Role, User, UserTask  # noqa: E402
from app.services import rotation_service  # noqa: E402

client = TestClient(app)

PASSWORD = "Test!12345"
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
ok_count = 0
fail: list[str] = []


def check(name: str, condition: bool, extra: str = "") -> None:
    global ok_count
    if condition:
        ok_count += 1
        print(f"  ✅ {name}")
    else:
        fail.append(f"{name} {extra}".strip())
        print(f"  ❌ {name} {extra}")


def make_user(db, user_id: str, role: str, district: str | None, **kwargs) -> User:
    row = db.query(User).filter(User.user_id == user_id).first()
    if not row:
        row = User(user_id=user_id)
        db.add(row)
    row.full_name = f"Test {user_id}"
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.must_change_password = False
    row.failed_attempts = 0
    row.locked_until = None
    row.approval_status = "approved"
    row.is_frozen = False
    for key, value in kwargs.items():
        setattr(row, key, value)
    db.commit()
    return row


def login(user_id: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert res.status_code == 200, f"{user_id}: {res.status_code} {res.text[:200]}"
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def init_data(telegram_id: int, first_name: str = "Yangi") -> str:
    """Haqiqiy imzo bilan initData yasaydi."""
    payload = {
        "auth_date": str(int(time.time())),
        "query_id": "AAtest",
        "user": json.dumps({"id": telegram_id, "first_name": first_name}, separators=(",", ":")),
    }
    check_string = "\n".join(f"{key}={payload[key]}" for key in sorted(payload))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    payload["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(payload)


def add_month_data(db, user_id: str, month: str, score: int | None, tasks: int) -> None:
    """Berilgan oy uchun hisobot bahosi va bajarilgan topshiriqlar."""
    if score is not None:
        report = Report(
            user_id=user_id,
            month_year=month,
            status=ReportStatus.APPROVED if hasattr(ReportStatus, "APPROVED") else "approved",
        )
        db.add(report)
        db.flush()
        db.add(Rating(report_id=report.id, total=score))
    done_at = datetime.strptime(f"{month}-15", "%Y-%m-%d")
    for index in range(tasks):
        db.add(
            UserTask(
                title=f"{month} topshiriq {index}",
                assigned_to=user_id,
                completed_by=user_id,
                status="completed",
                completed_at=done_at,
            )
        )
    db.commit()


print("\n=== Tayyorgarlik ===")
init_db()
db = SessionLocal()
make_user(db, "r_super", Role.SUPERADMIN, "01")
make_user(db, "r_admin03", Role.ADMIN, "03")
weak = make_user(db, "r_weak03", Role.USER, "03")          # passiv koordinator
strong = make_user(db, "r_strong03", Role.USER, "03")      # faol koordinator
best = make_user(db, "r_best_member", Role.MEMBER, "03", rating=17.5)
make_user(db, "r_low_member", Role.MEMBER, "03", rating=4.0)

months = rotation_service.recent_months()
add_month_data(db, strong.user_id, months[0], 18, 5)
add_month_data(db, strong.user_id, months[1], 19, 5)
add_month_data(db, weak.user_id, months[0], None, 0)
add_month_data(db, weak.user_id, months[1], 4, 1)

# Passiv koordinatorning maqolasi (rotatsiyada yopilishi kerak)
article = News(
    slug="rotation-test-maqola",
    title_uz="Rotatsiya sinov maqolasi",
    category="article",
    is_published=True,
    author_user_id=weak.user_id,
    published_at=datetime.utcnow(),
)
db.add(article)
db.commit()
article_id = article.id
db.close()
print(f"  Test bazasi: {DB}")
print(f"  Baholanayotgan oylar: {months}")

super_h = login("r_super")
admin_h = login("r_admin03")

print("\n=== 1. Landing «A'zolar» — koordinatorlar ===")
res = client.get("/api/v1/members", params={"region_code": "03"})
check("A'zolar ro'yxati ochiq", res.status_code == 200, res.text[:150])
ids = {row["full_name"] for row in res.json()}
check("Koordinator ro'yxatda", "Test r_weak03" in ids, str(list(ids)[:5]))
check("A'zo (member) ro'yxatda yo'q", "Test r_best_member" not in ids)
check(
    "Kartochkada hudud bor",
    all(row["region_code"] == "03" for row in res.json()),
)
check(
    "Telefon avtorizatsiyasiz yopiq",
    all(row["phone"] is None for row in res.json()),
)

res = client.get("/api/v1/members", params={"group_type": "leadership"})
check("Rahbariyat alohida ishlaydi", res.status_code == 200, res.text[:120])

print("\n=== 2. Maqolalar koordinatorga bog'landi ===")
db = SessionLocal()
weak_row = db.query(User).filter(User.user_id == "r_weak03").first()
weak_pk = weak_row.id
db.close()
res = client.get(f"/api/v1/members/{weak_pk}")
check("Koordinator sahifasi ochildi", res.status_code == 200, res.text[:150])
check("Maqolalar soni ko'rsatildi", res.status_code == 200 and res.json()["articles_count"] == 1,
      res.text[:150])
res = client.get("/api/v1/articles", params={"member_id": weak_pk})
check("Maqolalar ro'yxati koordinator bo'yicha", res.status_code == 200 and res.json()["total"] == 1,
      res.text[:150])

print("\n=== 3. Koordinator hisobini faqat bosh koordinator ochadi ===")
payload = {"user_id": "r_new_coord", "full_name": "Yangi koordinator", "role": "user", "district": "03"}
res = client.post("/api/v1/admin/users", headers=admin_h, json=payload)
check("Hudud admini koordinator ocholmaydi (403)", res.status_code == 403, str(res.status_code))
res = client.post("/api/v1/admin/users", headers=super_h, json=payload)
check("Bosh koordinator ochdi (201)", res.status_code == 201, res.text[:150])
db = SessionLocal()
created = db.query(User).filter(User.user_id == "r_new_coord").first()
check("Yangi koordinator darhol tasdiqlangan", created is not None and created.approval_status == "approved")
db.close()

print("\n=== 4. Telegram orqali a'zo: tasdiqsiz kira olmaydi ===")
res = client.post("/api/v1/auth/telegram", json={"init_data": init_data(987654321)})
check("Tasdiqsiz kirish rad etildi (403)", res.status_code == 403, res.text[:150])
db = SessionLocal()
pending_row = db.query(User).filter(User.telegram_id == 987654321).first()
check("Ariza pending holatda saqlandi", pending_row is not None and pending_row.approval_status == "pending")
check("Telegram orqali koordinator yaratilmadi", pending_row is not None and pending_row.role == Role.MEMBER)
pending_id = pending_row.user_id if pending_row else ""
db.close()

res = client.get("/api/v1/admin/membership/pending", headers=super_h)
check("Kutayotgan arizalar ro'yxati", res.status_code == 200, res.text[:150])
check("Yangi ariza ro'yxatda", any(row["user_id"] == pending_id for row in res.json()))

res = client.get("/api/v1/admin/membership/pending", headers=admin_h)
check("Hudud admini arizalarni ko'rmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.post(
    f"/api/v1/admin/membership/{pending_id}/decide",
    headers=admin_h,
    json={"approve": True},
)
check("Hudud admini tasdiqlay olmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.post(
    f"/api/v1/admin/membership/{pending_id}/decide",
    headers=super_h,
    json={"approve": True, "district": "03"},
)
check("Bosh koordinator tasdiqladi", res.status_code == 200, res.text[:150])

res = client.post("/api/v1/auth/telegram", json={"init_data": init_data(987654321)})
check("Tasdiqdan keyin kirish ochildi", res.status_code == 200, res.text[:150])
check(
    "Kirgan foydalanuvchi — a'zo",
    res.status_code == 200 and res.json()["user"]["role"] == Role.MEMBER,
    res.text[:150],
)

res = client.post(
    f"/api/v1/admin/membership/{pending_id}/decide",
    headers=super_h,
    json={"approve": True},
)
check("Ikkinchi marta tasdiqlash rad etildi (409)", res.status_code == 409, str(res.status_code))

# rad etish
res = client.post("/api/v1/auth/telegram", json={"init_data": init_data(555000111)})
check("Ikkinchi ariza ham pending (403)", res.status_code == 403, str(res.status_code))
res = client.post(
    "/api/v1/admin/membership/tg555000111/decide",
    headers=super_h,
    json={"approve": False, "comment": "Ma'lumotlar to'liq emas"},
)
check("Ariza rad etildi", res.status_code == 200, res.text[:150])
res = client.post("/api/v1/auth/telegram", json={"init_data": init_data(555000111)})
check("Rad etilgan a'zo kira olmaydi (403)", res.status_code == 403, str(res.status_code))

print("\n=== 5. Rotatsiya hisobi ===")
db = SessionLocal()
weak_stats = rotation_service.average_score(db, "r_weak03")
strong_stats = rotation_service.average_score(db, "r_strong03")
db.close()
check("Passiv koordinator o'rtachasi past", weak_stats["average"] < rotation_service.MIN_AVERAGE,
      str(weak_stats["average"]))
check("Faol koordinator o'rtachasi yuqori", strong_stats["average"] >= rotation_service.WARN_AVERAGE,
      str(strong_stats["average"]))
check("Ikki oy hisoblandi", len(weak_stats["months"]) == rotation_service.PERIOD_MONTHS)

res = client.get("/api/v1/admin/rotation", headers=super_h, params={"region_code": "03"})
check("Rotatsiya jadvali ochildi", res.status_code == 200, res.text[:150])
rows = {row["user_id"]: row for row in res.json()} if res.status_code == 200 else {}
check("Passivga «demote» tavsiyasi", rows.get("r_weak03", {}).get("status") == "demote",
      str(rows.get("r_weak03", {}).get("status")))
check("Faolga «ok»", rows.get("r_strong03", {}).get("status") == "ok",
      str(rows.get("r_strong03", {}).get("status")))
check(
    "Eng yaxshi a'zo nomzod sifatida taklif qilindi",
    (rows.get("r_weak03", {}).get("candidate") or {}).get("user_id") == "r_best_member",
    str(rows.get("r_weak03", {}).get("candidate")),
)

print("\n=== 6. Almashinuv ===")
res = client.post("/api/v1/admin/rotation/r_weak03/rotate", headers=admin_h, json={})
check("Hudud admini rotatsiya qila olmaydi (403)", res.status_code == 403, str(res.status_code))

res = client.post("/api/v1/admin/rotation/r_weak03/rotate", headers=super_h, json={})
check("Rotatsiya bajarildi", res.status_code == 200, res.text[:200])

db = SessionLocal()
weak_row = db.query(User).filter(User.user_id == "r_weak03").first()
best_row = db.query(User).filter(User.user_id == "r_best_member").first()
art = db.query(News).filter(News.id == article_id).first()
db.close()
check("Passiv koordinator a'zoga tushdi", weak_row.role == Role.MEMBER, weak_row.role)
check("Hisob muzlatildi", bool(weak_row.is_frozen))
check("Muzlatish sababi yozildi", bool(weak_row.frozen_reason))
check("Maqolasi yopildi", art is not None and not art.is_published)
check("Eng yaxshi a'zo koordinator bo'ldi", best_row.role == Role.USER, best_row.role)
check("Yangi koordinator hududi saqlandi", best_row.district == "03", str(best_row.district))

res = client.get("/api/v1/members", params={"region_code": "03"})
names = {row["full_name"] for row in res.json()}
check("Muzlatilgan koordinator saytdan yo'qoldi", "Test r_weak03" not in names)
check("Yangi koordinator saytda paydo bo'ldi", "Test r_best_member" in names)

res = client.get("/api/v1/articles", params={"member_id": weak_pk})
check("Muzlatilgan maqola ochiq API'da yo'q", res.status_code == 200 and res.json()["total"] == 0,
      res.text[:120])

print("\n=== 7. Guvohnoma muzlatilishi ===")
weak_h = login("r_weak03")
res = client.get("/api/v1/me/bot-profile", headers=weak_h)
check("Profil «frozen» belgisini qaytardi",
      res.status_code == 200 and res.json().get("frozen") is True, res.text[:150])
res = client.get("/api/v1/me/card/front.png", headers=weak_h)
check("Guvohnoma rasmi yopiq (403)", res.status_code == 403, str(res.status_code))

print("\n=== 8. Qaytarish ===")
res = client.get("/api/v1/admin/rotation/frozen", headers=super_h)
check("Muzlatilganlar ro'yxati", res.status_code == 200 and
      any(row["user_id"] == "r_weak03" for row in res.json()), res.text[:150])

res = client.post("/api/v1/admin/rotation/r_weak03/restore", headers=super_h)
check("Qaytarish bajarildi", res.status_code == 200, res.text[:150])
db = SessionLocal()
weak_row = db.query(User).filter(User.user_id == "r_weak03").first()
art = db.query(News).filter(News.id == article_id).first()
db.close()
check("Rol koordinatorga qaytdi", weak_row.role == Role.USER, weak_row.role)
check("Muzlatish olib tashlandi", not weak_row.is_frozen)
check("Maqola qayta ochildi", art is not None and bool(art.is_published))

res = client.get("/api/v1/me/card/front.png", headers=login("r_weak03"))
check("Guvohnoma yana ochildi (403 emas)", res.status_code != 403, str(res.status_code))

print("\n=== 9. Chegaraviy holatlar ===")
db = SessionLocal()
try:
    rotation_service.demote(db, db.query(User).filter(User.user_id == "r_low_member").first(),
                            db.query(User).filter(User.user_id == "r_super").first())
    demote_member_ok = False
except ValueError:
    demote_member_ok = True
db.close()
check("A'zoni «tushirib» bo'lmaydi", demote_member_ok)

res = client.post("/api/v1/admin/rotation/yoq-bunday/rotate", headers=super_h, json={})
check("Mavjud bo'lmagan koordinator (404)", res.status_code == 404, str(res.status_code))

res = client.post(
    "/api/v1/admin/rotation/r_strong03/rotate",
    headers=super_h,
    json={"candidate_id": "yoq-bunday-azo"},
)
check("Noto'g'ri nomzod rad etildi (400)", res.status_code == 400, str(res.status_code))

months_check = rotation_service.recent_months(2, datetime(2026, 1, 10))
check("Yil chegarasi to'g'ri hisoblandi", months_check == ["2025-11", "2025-12"], str(months_check))

print("\n" + "=" * 60)
print(f"Natija: {ok_count} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print("  ✗", item)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
