"""HR qo'shimchalari: foydalanuvchilar (faqat ko'rish), joriy oy bali, tuzilma daraxti,
HR arizasi (QR), eng faollar e'loni → yangiliklar.

Ishga tushirish:  python backend/tests/test_hr_extras.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-hrx-"))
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
from app.models import HrRequest, News, OfficialDocument, Role, SectorKind, SectorUnit, User  # noqa: E402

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


def make_user(db, user_id: str, role: str, district: str | None, **extra) -> User:
    row = db.query(User).filter(User.user_id == user_id).first() or User(user_id=user_id)
    row.full_name = extra.pop("full_name", f"Sinov {user_id}")
    row.role = role
    row.district = district
    row.region_code = district
    row.password = hash_password(PASSWORD)
    row.is_active = True
    row.is_frozen = False
    row.approval_status = "approved"
    row.joined_date = extra.pop("joined_date", "2024-01-01")
    row.registered_date = None
    row.approved_at = extra.pop("approved_at", None)
    row.must_change_password = False
    for key, value in extra.items():
        setattr(row, key, value)
    db.add(row)
    return row


with TestClient(app) as client:
    init_db()

    def login(user_id: str) -> dict[str, str]:
        response = client.post("/api/v1/auth/login", json={"user_id": user_id, "password": PASSWORD})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    db = SessionLocal()
    unit = db.query(SectorUnit).filter(SectorUnit.kind == SectorKind.DISTRICT, SectorUnit.region_code == "03").first()
    make_user(db, "t-super", Role.SUPERADMIN, "00")
    make_user(db, "t-hrhead", Role.HR_HEAD, "00")
    make_user(db, "t-hr03", Role.HR, "03")
    make_user(db, "t-cur", Role.CURATOR, "00", supervised_regions=None)
    make_user(db, "t-rep", Role.REPUBLIC, "00", supervised_regions="03")
    make_user(db, "t-rep0", Role.REPUBLIC, "00", supervised_regions=None)
    make_user(db, "t-adm03", Role.ADMIN, "03")
    make_user(db, "t-c03", Role.USER, "03", full_name="Passiv Koordinator")
    make_user(db, "t-c03b", Role.USER, "03", full_name="Ikkinchi Koordinator")
    make_user(db, "t-new03", Role.USER, "03", joined_date=datetime.utcnow().strftime("%Y-%m-%d"))
    make_user(db, "t-c05", Role.USER, "05")
    make_user(db, "t-m03", Role.MEMBER, "03", full_name="Faol A'zo")
    make_user(db, "t-m03b", Role.MEMBER, "03")
    make_user(db, "t-sc03", Role.SECTOR_COORD, "03", sector="B", unit_id=unit.id)
    make_user(db, "t-agency", Role.AGENCY, "00")
    db.commit()

    S, HH, HR, CUR, REP, REP0, ADM = (login(u) for u in ("t-super", "t-hrhead", "t-hr03", "t-cur", "t-rep", "t-rep0", "t-adm03"))

    print("1. HR foydalanuvchilarni ko'radi (faqat ko'rish)")
    r = client.get("/api/v1/admin/users?per_page=100", headers=HH)
    check("respublika HR ro'yxatni ko'radi (barcha hududlar)", r.status_code == 200 and r.json()["total"] > 10, r.text[:150])
    r = client.get("/api/v1/admin/users?per_page=100", headers=HR)
    districts = {u["district"] for u in r.json()["items"]}
    check("viloyat HR faqat o'z hududini ko'radi", r.status_code == 200 and districts == {"03"}, str(districts))
    check("HR foydalanuvchi kartasini ko'radi", client.get("/api/v1/admin/users/t-c03", headers=HR).status_code == 200)
    check("viloyat HR boshqa hudud kartasini ko'rmaydi", client.get("/api/v1/admin/users/t-c05", headers=HR).status_code == 403)
    check("HR tahrirlay olmaydi", client.put("/api/v1/admin/users/t-c03", headers=HR, json={"full_name": "X Y Z"}).status_code == 403)
    check("HR o'chira olmaydi", client.delete("/api/v1/admin/users/t-c03", headers=HH).status_code == 403)
    check("HR Excel yuklab oladi", client.get("/api/v1/admin/users/export/excel", headers=HH).status_code == 200)

    print("2. Nazorat: joriy oy bali")
    people = client.get("/api/v1/hr/people", headers=HH).json()
    row = next(p for p in people["items"] if p["user_id"] == "t-c03")
    check("joriy oy bali qaytadi", "current" in row and row["current"] is not None and "score" in row["current"], str(row.get("current")))

    print("3. Tuzilma daraxti")
    r = client.get("/api/v1/hr/structure/03", headers=HR)
    tree = r.json()
    check("hudud daraxti ochiladi", r.status_code == 200 and tree["region"]["code"] == "03", r.text[:150])
    check("viloyat bosh koordinatori o'rnida hudud admini", any(p["user_id"] == "t-adm03" for p in tree["head"]["people"]))
    staff = {p["user_id"] for s in tree["apparatus"] for p in s["people"]}
    check("koordinatorlar apparatda", {"t-c03", "t-c03b"} <= staff, str(staff))
    sector_b = next(s for s in tree["sectors"] if s["sector"] == "B")
    in_unit = {p["user_id"] for u in sector_b["units"] for s in u["slots"] for p in s["people"]}
    check("sektor B koordinatori o'z tumanida", "t-sc03" in in_unit)
    check("viloyat HR boshqa hudud daraxtini ko'rmaydi", client.get("/api/v1/hr/structure/05", headers=HR).status_code == 403)
    check("hududlar ro'yxati", len(client.get("/api/v1/hr/structure", headers=HH).json()) == 14)
    vacant = next(s for s in tree["apparatus"] if not s["people"] and not s["multi"])
    # mavjud koordinatorni bo'sh lavozimga o'tkazish (rol o'zgarmaydi — viloyat HR ham)
    r = client.post("/api/v1/hr/structure/assign", headers=HR, json={**vacant["slot"], "user_id": "t-c03b"})
    check("koordinator bo'sh lavozimga o'tkazildi", r.status_code == 200 and r.json()["mode"] == "moved", r.text[:150])
    db.expire_all()
    check("lavozim nomi yozildi", db.query(User).filter(User.user_id == "t-c03b").first().position == vacant["slot"]["position"])
    tree2 = client.get("/api/v1/hr/structure/03", headers=HR).json()
    moved = next(s for s in tree2["apparatus"] if s["key"] == vacant["key"])
    check("daraxtda yangi o'rnida", any(p["user_id"] == "t-c03b" for p in moved["people"]))
    # a'zoni tayinlash: viloyat HR → so'rov, respublika HR → darhol
    r = client.post("/api/v1/hr/structure/assign", headers=HR, json={**tree2["apparatus"][-1]["slot"], "user_id": "t-m03"})
    check("viloyat HR a'zoni tayinlasa — so'rov yaratiladi", r.status_code == 200 and r.json()["mode"] == "request" and not r.json()["done"], r.text[:150])
    r = client.post("/api/v1/hr/structure/assign", headers=HH, json={**tree2["apparatus"][-1]["slot"], "user_id": "t-m03b"})
    check("respublika HR a'zoni darhol tayinlaydi", r.status_code == 200 and r.json()["done"], r.text[:150])
    db.expire_all()
    check("a'zo koordinator bo'ldi", db.query(User).filter(User.user_id == "t-m03b").first().role == Role.USER)
    head_slot = tree2["head"]["slot"]
    r = client.post("/api/v1/hr/structure/assign", headers=HR, json={**head_slot, "user_id": "t-c03"})
    check("viloyat HR rolni o'zgartira olmaydi", r.status_code == 403)
    check("mas'ul xodim tayinlay olmaydi", client.post("/api/v1/hr/structure/assign", headers=CUR, json={**head_slot, "user_id": "t-c03"}).status_code == 403)

    print("4. HR arizasi (almashtirish taklifi)")
    r = client.get("/api/v1/hr/proposals/draft", headers=HR)
    draft = r.json()
    check("qoralama tayyor", r.status_code == 200 and len(draft["content"]["regions"]) == 1 and draft["reviewer_role"] == Role.HR_HEAD, r.text[:200])
    check("blankada agentlik yo'q", draft["letterhead"]["org_top"] == "")
    check("ism qisqartmalari", draft["content"]["signer_name"].endswith("hr03") or "." in draft["content"]["signer_name"])
    content = draft["content"]
    content["regions"][0]["demote"] = [{"user_id": "t-c03", "name": "Passiv Koordinator"}]
    content["regions"][0]["promote"] = [{"user_id": "t-m03", "name": "Faol A'zo"}, {"name": "Qo'lda Yozilgan Nomzod"}]
    r = client.post("/api/v1/hr/proposals", headers=HR, json={"month": draft["month"], "content": content})
    prop = r.json()
    check("viloyat HR arizani yuboradi", r.status_code == 200 and prop["status"] == "pending", r.text[:200])
    empty = {**content, "regions": [{**content["regions"][0], "demote": [], "promote": []}]}
    check("bo'sh ariza yuborilmaydi", client.post("/api/v1/hr/proposals", headers=HR, json={"month": draft["month"], "content": empty}).status_code == 400)
    check("respublika HR kirish qutisida", any(p["id"] == prop["id"] for p in client.get("/api/v1/hr/proposals/inbox", headers=HH).json()))
    r = client.post(f"/api/v1/hr/proposals/{prop['id']}/review", headers=HH, json={"action": "return", "comment": "Sababini yozing"})
    check("qaytarildi", r.json()["status"] == "returned")
    r = client.put(f"/api/v1/hr/proposals/{prop['id']}", headers=HR, json={"month": draft["month"], "content": content})
    check("tuzatib qayta yuborildi", r.json()["status"] == "pending")
    r = client.post(f"/api/v1/hr/proposals/{prop['id']}/review", headers=HH, json={"action": "approve"})
    res = r.json()
    check("tasdiqlandi — raqam va QR kodi", res["status"] == "approved" and res["doc_number"] and res["verify_code"], r.text[:200])
    doc = client.get(f"/api/v1/official/{res['verify_code']}").json()
    check("ochiq hujjat sahifasi (QR) — mazmun va logotipli blanka", doc["kind"] == "kadr" and doc["content"]["regions"][0]["demote"][0]["name"] == "Passiv Koordinator" and doc["letterhead"]["org_top"] == "", str(doc)[:200])
    r = client.get("/api/v1/hr/proposals/draft", headers=HH)
    check("respublika HR arizasi loyiha rahbariga boradi", r.json()["reviewer_role"] == Role.SUPERADMIN and len(r.json()["content"]["regions"]) == 14)
    check("a'zo ariza yubora olmaydi", client.get("/api/v1/hr/proposals/draft", headers=ADM).status_code == 403)

    print("5. E'lonlar → yangiliklar")
    honor = client.post("/api/v1/hr/honors", headers=HH, json={"month": "2026-11", "scope_code": "00", "entries": [{"user_id": "t-c03", "score": 18}, {"user_id": "t-c05", "score": 17}]})
    check("peshtaxta e'lon qilindi", honor.status_code == 200, honor.text[:150])
    news = db.query(News).filter(News.slug == "faollar-peshtaxtasi-2026-11-00").first()
    check("peshtaxta yangiliklarga chiqdi", news is not None and news.is_published and "Passiv Koordinator" in (news.body_uz or ""))
    r = client.post("/api/v1/admin/top-coordinators/announce", headers=HH, json={"month": "2026-11", "user_ids": ["t-c03", "t-c05"], "image": "/static/uploads/x.jpg"})
    check("respublika HR eng faollarni e'lon qiladi", r.status_code == 200, r.text[:150])
    db.expire_all()
    news = db.query(News).filter(News.slug == "eng-faol-koordinatorlar-2026-11").first()
    check("e'lon yangiliklarga rasmi bilan chiqdi", news is not None and news.cover_image == "/static/uploads/x.jpg" and news.is_published)
    client.post("/api/v1/admin/top-coordinators/announce", headers=HH, json={"month": "2026-11", "user_ids": ["t-c03"]})
    check("qayta e'londa yangi yangilik yaratilmaydi", db.query(News).filter(News.slug.like("eng-faol-koordinatorlar-2026-11%")).count() == 1)
    check("viloyat HR e'lon qila olmaydi", client.post("/api/v1/admin/top-coordinators/announce", headers=HR, json={"month": "2026-11", "user_ids": ["t-c03"]}).status_code == 403)
    client.delete("/api/v1/admin/top-coordinators/announce?month=2026-11", headers=HH)
    db.expire_all()
    check("e'lon bekor qilinsa yangilik yashiriladi", not db.query(News).filter(News.slug == "eng-faol-koordinatorlar-2026-11").first().is_published)
    db.close()

shutil.rmtree(WORK, ignore_errors=True)
print(f"\n{'✅' if not fail else '❌'} {ok} ta tekshiruv o'tdi" + (f", {len(fail)} ta xato:\n  - " + "\n  - ".join(fail) if fail else ""))
sys.exit(1 if fail else 0)
