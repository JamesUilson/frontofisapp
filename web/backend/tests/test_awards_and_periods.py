"""«Oyning eng faol koordinatori» sertifikati va ballning oyga tegishliligi.

  1. Matbuot xizmati e'lonni tasdiqlaydi — sertifikat beriladi, xabar boradi
  2. Qayta e'lon: chiqarilganlar o'chadi, qolganlarning kodi saqlanadi
  3. Kabinetda sertifikat ko'rinadi, «ko'rildi» belgilanadi; /verify da tekshiriladi
  4. Hisobot bali hisobot oyiga yoziladi (qachon baholanganidan qat'i nazar)
  5. Jarima qoidasi joriy etilishidan oldingi oylar uchun ball ayirilmaydi,
     noto'g'ri yozilgan jarimalar qaytariladi

Ishga tushirish:  python backend/tests/test_awards_and_periods.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-awards-"))
DB = WORK / "test.db"
shutil.copy(ROOT / "database.db", DB)

os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "test-secret-key-for-checks-only"
os.environ["DEBUG"] = "true"
os.environ["UPLOAD_DIR"] = str(WORK / "uploads")
os.environ["STATIC_DIR"] = str(ROOT / "static")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    Notification,
    RatingHistory,
    Report,
    ReportStatus,
    Role,
    SiteSetting,
    TopAward,
    User,
)
from app.services import report_window  # noqa: E402

client = TestClient(app)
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


def login(user_id: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_user(db, user_id: str, role: str, district: str | None, **extra) -> User:
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = extra.pop("full_name", f"Sinov {user_id}")
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = extra.pop("is_active", True)
    row.is_frozen = False
    row.approval_status = "approved"
    row.joined_date = extra.pop("joined_date", "2024-01-01")
    for key, value in extra.items():
        setattr(row, key, value)
    db.add(row)
    return row


init_db()
db = SessionLocal()
make_user(db, "aw_content", Role.CONTENT, "00")
make_user(db, "aw_super", Role.SUPERADMIN, "00")
make_user(db, "aw_admin", Role.ADMIN, "03")
for index in range(1, 5):
    make_user(db, f"aw_c{index}", Role.USER, "03", full_name=f"Faol Koordinator {index}", rating=10)
make_user(db, "aw_off", Role.USER, "03", is_active=False)
db.commit()
db.close()

content = login("aw_content")
boss = login("aw_super")
admin = login("aw_admin")
c1 = login("aw_c1")
c2 = login("aw_c2")

MONTH = "2026-09"


# --------------------------------------------------------------- 1. e'lon
print("1. E'lon qilish")

response = client.post(
    "/api/v1/admin/top-coordinators/announce",
    json={"month": MONTH, "user_ids": ["aw_c1", "aw_c2", "aw_c3"]},
    headers=content,
)
check("Matbuot xizmati e'lon qildi", response.status_code == 200, response.text[:150])
items = response.json().get("items", []) if response.status_code == 200 else []
check("3 ta sertifikat", len(items) == 3)
check("O'rinlar tartibda", [item["rank"] for item in items] == [1, 2, 3])
check("Kodlar «FK» bilan", all(item["code"].startswith("FK") and len(item["code"]) == 10 for item in items))
check("Hudud nomi yozildi", items and items[0]["region"] == "Andijon viloyati")
codes = {item["user_id"]: item["code"] for item in items}

db = SessionLocal()
told = db.query(Notification).filter(
    Notification.user_id == "aw_c1", Notification.title.like("Tabriklaymiz%")
).first()
db.close()
check("Koordinatorga xabar bordi (sertifikatga havola)", told is not None and (told.link or "").startswith("/cabinet?award="))

status = client.get("/api/v1/admin/top-coordinators/announced", params={"month": MONTH}, headers=content).json()
check("E'lon holati ko'rinadi", len(status.get("items", [])) == 3 and status.get("announced_at"))

check(
    "Takroriy ID rad etiladi",
    client.post(
        "/api/v1/admin/top-coordinators/announce",
        json={"month": MONTH, "user_ids": ["aw_c1", "aw_c1"]},
        headers=content,
    ).status_code == 400,
)
check(
    "Faol bo'lmagan hisob rad etiladi",
    client.post(
        "/api/v1/admin/top-coordinators/announce",
        json={"month": MONTH, "user_ids": ["aw_off"]},
        headers=content,
    ).status_code == 400,
)
check(
    "Hudud administratori e'lon qila olmaydi",
    client.post(
        "/api/v1/admin/top-coordinators/announce", json={"month": MONTH, "user_ids": ["aw_c1"]}, headers=admin
    ).status_code == 403,
)
check(
    "Koordinator e'lon qila olmaydi",
    client.post(
        "/api/v1/admin/top-coordinators/announce", json={"month": MONTH, "user_ids": ["aw_c1"]}, headers=c1
    ).status_code == 403,
)


# --------------------------------------------------------- 2. qayta e'lon
print("\n2. Qayta e'lon")

response = client.post(
    "/api/v1/admin/top-coordinators/announce",
    json={"month": MONTH, "user_ids": ["aw_c2", "aw_c1", "aw_c4"]},
    headers=content,
)
items = {item["user_id"]: item for item in response.json().get("items", [])}
check("Ro'yxatdan chiqarilgan o'chdi", "aw_c3" not in items)
check("Yangisi qo'shildi", "aw_c4" in items)
check("O'rinlar yangilandi", items.get("aw_c2", {}).get("rank") == 1 and items.get("aw_c1", {}).get("rank") == 2)
check("Eski kodlar saqlandi", items.get("aw_c1", {}).get("code") == codes["aw_c1"])
db = SessionLocal()
repeated = db.query(Notification).filter(
    Notification.user_id == "aw_c1", Notification.title.like("Tabriklaymiz%")
).count()
db.close()
check("Qayta e'londa eski egasiga xabar takrorlanmaydi", repeated == 1, str(repeated))


# ------------------------------------------------------------- 3. kabinet
print("\n3. Kabinetda sertifikat")

mine = client.get("/api/v1/my/awards", headers=c1).json()
check("Koordinator sertifikatini ko'radi", len(mine) == 1 and mine[0]["rank"] == 2 and mine[0]["seen"] is False)
check("Oy nomi o'zbekcha", mine and mine[0]["month_label"] == "2026-yil sentabr", str(mine[:1]))
award_id = mine[0]["id"] if mine else 0
check("Boshqa koordinator uni «ko'rildi» qila olmaydi", client.post(f"/api/v1/my/awards/{award_id}/seen", headers=c2).status_code == 404)
check("O'zi «ko'rildi» qiladi", client.post(f"/api/v1/my/awards/{award_id}/seen", headers=c1).status_code == 200)
check("Endi ko'rilgan", client.get("/api/v1/my/awards", headers=c1).json()[0]["seen"] is True)
after_seen = client.get("/api/v1/my/awards", headers=c1).json()
check(
    "Animatsiya yopilgandan keyin ham sertifikat saqlanib qoladi",
    len(after_seen) == 1 and after_seen[0]["code"] == mine[0]["code"] and after_seen[0]["id"] == award_id,
    str(after_seen),
)

verify = client.get(f"/api/v1/verify/{codes['aw_c1']}").json()
check("Kod bo'yicha tekshiriladi", verify.get("valid") is True and verify.get("kind") == "award")
check("Tekshiruvda toifa va oy (o'rinsiz)", "sentabr" in (verify.get("title") or "") and "o'rin" not in (verify.get("title") or ""), str(verify.get("title")))
check("Ism ko'rsatiladi", verify.get("full_name") == "Faol Koordinator 1")

# ----------------------------------------------- 3a. «Oy faoli» nishoni va toj
print("\n3a. «Oy faoli» nishoni va toj")

merit = client.get("/api/v1/my/awards/merit", headers=c1).json()
check("Nishon: 1 marta, tojli", merit.get("count") == 1 and merit.get("crowned") is True, str(merit))
check("Oxirgi oy nomi", merit.get("latest_month_label") == "2026-yil sentabr", str(merit))
check("G'olib bo'lmaganda nishon yo'q", client.get("/api/v1/my/awards/merit", headers=login("aw_c3")).json().get("count") == 0)
dash = client.get("/api/v1/dashboard", headers=c1).json().get("counters", {})
check("Bosh sahifada nishon va toj", dash.get("award_count") == 1 and dash.get("crowned") is True, str(dash))
board = {row["user_id"]: row for row in client.get("/api/v1/rating/leaderboard", headers=c1).json()}
check("Reytingda toj ko'rinadi", board.get("aw_c1", {}).get("crowned") is True, str(board.get("aw_c1")))
check("Reytingda g'olib bo'lmaganda toj yo'q", board.get("aw_c3", {}).get("crowned") is False, str(board.get("aw_c3")))
public_rows = {row["user_id"]: row for row in client.get("/api/v1/coordinators").json()}
check("Ochiq reytingda toj", public_rows.get("aw_c1", {}).get("crowned") is True, str(public_rows.get("aw_c1")))

# Keyingi oy e'lon qilinsa — toj yangi g'olibga o'tadi, nishon esa qoladi
from app.models.official import TopAward

db = SessionLocal()
db.add(TopAward(month="2026-10", user_id="aw_c2", rank=1, code="FK99999991", full_name="Faol Koordinator 2"))
db.commit()
db.close()
merit = client.get("/api/v1/my/awards/merit", headers=c1).json()
check("Yangi oy e'lonidan keyin toj o'tadi, nishon qoladi", merit.get("count") == 1 and merit.get("crowned") is False, str(merit))
merit2 = client.get("/api/v1/my/awards/merit", headers=c2).json()
check("Ikki marta g'olib — 2 ta nishon va toj", merit2.get("count") == 2 and merit2.get("crowned") is True, str(merit2))
db = SessionLocal()
db.query(TopAward).filter(TopAward.code == "FK99999991").delete()
db.commit()
db.close()

client.request("DELETE", "/api/v1/admin/top-coordinators/announce", params={"month": MONTH}, headers=content)
check("E'lon bekor qilindi", client.get("/api/v1/my/awards", headers=c1).json() == [])
check("Bekor qilingan kod tekshiruvdan o'tmaydi", client.get(f"/api/v1/verify/{codes['aw_c1']}").json().get("valid") is not True)


# ------------------------------------------------ 3b. sertifikat shabloni
print("\n3b. Sertifikat shabloni")

tpl = client.get("/api/v1/admin/top-coordinators/template", headers=content).json()
check("Standart shablon", tpl.get("title") == "Sertifikat" and "{month}" in tpl.get("body", ""))
check("Yangi standart matn (tilaklar bilan)", "yutuqlar tilaymiz" in tpl.get("body", ""), tpl.get("body", ""))
legacy_body = "{month} oyining eng faol koordinatorlari qatoriga kirgani va namunali faoliyati uchun taqdim etiladi."
response = client.put("/api/v1/admin/top-coordinators/template", json={**tpl, "body": legacy_body}, headers=content)
check(
    "Eski standart matn yangisiga almashadi",
    response.status_code == 200 and "yutuqlar tilaymiz" in response.json().get("body", ""),
    response.text[:200],
)
custom = {**tpl, "category": "Oyning eng faol volontyori", "title": "Faxriy yorliq"}
response = client.put("/api/v1/admin/top-coordinators/template", json=custom, headers=content)
check("Shablon saqlandi", response.status_code == 200 and response.json().get("category") == "Oyning eng faol volontyori")
check(
    "Bo'sh sarlavha rad etiladi",
    client.put("/api/v1/admin/top-coordinators/template", json={**custom, "title": ""}, headers=content).status_code == 422,
)
check(
    "Koordinator shablonni o'zgartira olmaydi",
    client.put("/api/v1/admin/top-coordinators/template", json=custom, headers=c1).status_code == 403,
)
client.post(
    "/api/v1/admin/top-coordinators/announce", json={"month": "2026-07", "user_ids": ["aw_c1"]}, headers=content
)
award = next((a for a in client.get("/api/v1/my/awards", headers=c1).json() if a["month"] == "2026-07"), {})
check("E'londa shablon nusxasi saqlandi", (award.get("template") or {}).get("title") == "Faxriy yorliq")
client.put("/api/v1/admin/top-coordinators/template", json={**custom, "title": "Boshqa sarlavha"}, headers=content)
award = next((a for a in client.get("/api/v1/my/awards", headers=c1).json() if a["month"] == "2026-07"), {})
check("Keyingi o'zgarish e'lon qilinganga ta'sir qilmaydi", (award.get("template") or {}).get("title") == "Faxriy yorliq")
verify7 = client.get(f"/api/v1/verify/{award.get('code')}").json()
check("Tekshiruvda yangi toifa", "volontyori" in (verify7.get("title") or ""), str(verify7.get("title")))
db = SessionLocal()
note = db.query(Notification).filter(Notification.user_id == "aw_c1", Notification.title.like("Tabriklaymiz%")).order_by(Notification.id.desc()).first()
db.close()
check("Xabarda o'rin aytilmaydi", note is not None and "o'rinda" not in (note.body or ""), note.body if note else "")


# ------------------------------------------- 3c. a'zolarni ommaviy tasdiqlash
print("\n3c. A'zolarni ommaviy tasdiqlash")

db = SessionLocal()
for index in range(1, 5):
    make_user(db, f"aw_m{index}", Role.MEMBER, "05", approval_status="pending")
db.commit()
for index in range(1, 5):
    db.query(User).filter(User.user_id == f"aw_m{index}").update({User.approval_status: "pending"})
db.commit()
db.close()
response = client.post(
    "/api/v1/admin/membership/bulk-decide",
    json={"user_ids": ["aw_m1", "aw_m2", "aw_m3", "aw_c1"], "approve": True},
    headers=boss,
)
body = response.json() if response.status_code == 200 else {}
check("3 ta ariza birdaniga tasdiqlandi", body.get("affected") == 3, str(body))
check("Ko'rib chiqilmaganlar o'tkazib yuborildi", body.get("skipped") == 1, str(body))
db = SessionLocal()
statuses = {row.user_id: row.approval_status for row in db.query(User).filter(User.user_id.like("aw_m%")).all()}
told = db.query(Notification).filter(Notification.user_id == "aw_m1", Notification.title == "A'zolik tasdiqlandi").count()
db.close()
check("Holatlar yangilandi", statuses.get("aw_m1") == "approved" and statuses.get("aw_m4") == "pending", str(statuses))
check("Tasdiqlanganga xabar bordi", told == 1)
response = client.post(
    "/api/v1/admin/membership/bulk-decide", json={"user_ids": ["aw_m4"], "approve": False}, headers=boss
)
check("Ommaviy rad etish", response.status_code == 200 and response.json().get("affected") == 1)
check(
    "Hudud administratori ommaviy tasdiqlay olmaydi",
    client.post("/api/v1/admin/membership/bulk-decide", json={"user_ids": ["aw_m4"], "approve": True}, headers=admin).status_code == 403,
)


# --------------------------------------------- 3d. sertifikat shablonlari kutubxonasi
print("\n3d. Shablonlar kutubxonasini tahrirlash")

templates = client.get("/api/v1/admin/certificate-templates", headers=boss).json()
if templates:
    tid = templates[0]["id"]
    response = client.patch(
        f"/api/v1/admin/certificate-templates/{tid}",
        json={"name": "Yangi nom", "kind": "volunteer", "description": "Izoh"},
        headers=boss,
    )
    check("Shablon nomi va toifasi tahrirlandi", response.status_code == 200 and response.json().get("name") == "Yangi nom" and response.json().get("kind") == "volunteer", response.text[:150])
    check(
        "Noto'g'ri toifa rad etiladi",
        client.patch(f"/api/v1/admin/certificate-templates/{tid}", json={"kind": "sport"}, headers=boss).status_code == 422,
    )
    check(
        "Hudud administratori tahrirlay olmaydi",
        client.patch(f"/api/v1/admin/certificate-templates/{tid}", json={"name": "Buzish"}, headers=admin).status_code == 403,
    )
else:
    check("Shablonlar kutubxonasi bor", False, "ro'yxat bo'sh")


# --------------------------------------------- 4. ball qaysi oyga tegishli
print("\n4. Ball oyga tegishli")

db = SessionLocal()
report = Report(user_id="aw_c1", month_year="2026-08", status=ReportStatus.PENDING, submitted_date=datetime(2026, 9, 5))
db.add(report)
db.commit()
report_id = report.id
db.close()

response = client.post(
    f"/api/v1/admin/reports/{report_id}/review",
    json={"faollik": 5, "tashabbus": 5, "intizom": 5, "tasir": 5, "comment": "A'lo"},
    headers=boss,
)
check("Avgust hisoboti hozir baholandi", response.status_code == 200, response.text[:150])
db = SessionLocal()
row = (
    db.query(RatingHistory)
    .filter(RatingHistory.user_id == "aw_c1", RatingHistory.source_type == "report")
    .order_by(RatingHistory.id.desc())
    .first()
)
db.close()
check("Ball avgustga yozildi", row is not None and row.period == "2026-08", str(row.period if row else None))

august = client.get("/api/v1/admin/top-coordinators", params={"month": "2026-08"}, headers=content).json()
current = client.get(
    "/api/v1/admin/top-coordinators", params={"month": date.today().strftime("%Y-%m")}, headers=content
).json()
aug_points = next((r["month_points"] for r in august["candidates"] if r["user_id"] == "aw_c1"), 0)
cur_points = next((r["month_points"] for r in current["candidates"] if r["user_id"] == "aw_c1"), 0)
check("Avgust reytingida hisobga olindi", aug_points > 0, str(aug_points))
check("Joriy oy reytingiga qo'shilmadi", cur_points == 0, str(cur_points))

history = client.get("/api/v1/rating", headers=c1).json()["history"]
check("Reyting tarixida oy ko'rsatiladi", any(item.get("period") == "2026-08" for item in history))


# ---------------------------------------------------------- 5. jarimalar
print("\n5. Jarimalar")

db = SessionLocal()
user = db.query(User).filter(User.user_id == "aw_c3").first()
check("Qoida boshlanishidan oldingi oylar talab qilinmaydi", report_window.missed_months(db, user) == [], str(report_window.missed_months(db, user)))
check("Boshlanish oyi", report_window.required_from(db, user) >= report_window.DEFAULT_PENALTY_FROM)
check("Jarima yozilmaydi", report_window.apply_penalties(db, user) == [])

# Ilgari noto'g'ri yozilgan jarima — qaytariladi
user.rating = 8.0
db.add(
    RatingHistory(
        user_id="aw_c3", old_rating=10.0, new_rating=8.0, points=-2.0,
        source_type="report_missed", source_id="2026-07", period="2026-07",
        reason="2026-07 oyi uchun hisobot topshirilmadi",
    )
)
db.commit()
refunded = report_window.refund_invalid_penalties(db)
db.refresh(user)
check("Noto'g'ri jarima qaytarildi", refunded == 1 and float(user.rating) == 10.0, f"{refunded}, {user.rating}")
check("Takroriy chaqiruvda qayta qaytarilmaydi", report_window.refund_invalid_penalties(db) == 0)
db.refresh(user)
check("Reyting ikki marta oshmadi", float(user.rating) == 10.0)
told = db.query(Notification).filter(Notification.user_id == "aw_c3", Notification.title == "Reytingingiz tiklandi").count()
check("Koordinatorga xabar bordi", told == 1)

# Qoida o'tmishdan qo'llansa — jarima aynan o'sha oyga yoziladi
setting = SiteSetting(key=report_window.PENALTY_FROM_KEY, value="2024-01")
db.add(setting)
db.commit()
applied = report_window.apply_penalties(db, user)
check("Jarima qo'llandi", len(applied) > 0, str(applied))
rows = (
    db.query(RatingHistory)
    .filter(RatingHistory.user_id == "aw_c3", RatingHistory.source_type == "report_missed", RatingHistory.source_id.in_(applied))
    .all()
)
check("Har jarima o'z oyiga yozildi", rows and all(row.period == row.source_id for row in rows))
db.close()


print(f"\nNatija: {ok} ta o'tdi, {len(fail)} ta xato")
for item in fail:
    print(f"  - {item}")
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
