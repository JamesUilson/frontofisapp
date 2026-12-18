"""HR (kadrlar), mas'ul xodim va chat.

  1. Rollar: HR/mas'ul xodim hisobini faqat bosh administrator ochadi
  2. Ko'rish doirasi: respublika HR — hammasi, viloyat HR va admin — o'z hududi,
     respublika koordinatori — biriktirilgan hududlari
  3. Holat ranglari: ishlamagan — qizil, yangi qo'shilgan — «yangi»
  4. Ogohlantirish: HR va mas'ul xodim beradi, respublika koordinatori bermaydi
  5. Oqim: taklif → viloyat HR ma'qullaydi → respublika HR tasdiqlaydi → bajariladi
  6. Almashtirish (nomzod o'ringa keladi) va tiklash (avvalgi lavozimga)
  7. Peshtaxta: e'lon, ochiq sahifada sektor xodimlari yashirin
  8. Chat: ruxsatlar, shaxsiy suhbat, guruh, avtomatik hudud guruhi,
     o'qilmaganlar, jonli WebSocket hodisasi

Ishga tushirish:  python backend/tests/test_hr_and_chat.py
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

WORK = Path(tempfile.mkdtemp(prefix="frontofis-hr-"))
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
from app.models import ChatRoom, HrRequest, Notification, Role, SectorKind, SectorUnit, User  # noqa: E402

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

    print("1. Rollar va hisob ochish")
    r = client.post("/api/v1/admin/users", headers=ADM, json={"user_id": "t-x-hr", "full_name": "Yangi HR", "role": "hr", "district": "03"})
    check("hudud admini HR hisobini ocha olmaydi", r.status_code == 403, r.text)
    r = client.post("/api/v1/admin/users", headers=S, json={"user_id": "t-x-cur", "full_name": "Mas'ul Xodim", "role": "curator", "district": "03", "supervised_regions": "05"})
    check("bosh administrator hududiy kurator ochadi", r.status_code == 201, r.text)
    db.expire_all()
    cur2 = db.query(User).filter(User.user_id == "t-x-cur").first()
    cur2.password = hash_password(PASSWORD)
    cur2.must_change_password = False
    db.commit()
    check("kurator o'z viloyatiga biriktirildi (+ qo'shimcha hudud)", cur2.district == "03" and cur2.supervised_regions == "05")
    check("kurator ikki hududni ko'radi", client.get("/api/v1/hr/me", headers=login("t-x-cur")).json()["codes"] == ["03", "05"])

    print("2. Ko'rish doirasi")
    me = client.get("/api/v1/hr/me", headers=HH).json()
    check("respublika HR — barcha hududlar, to'g'ridan-to'g'ri amal", me["codes"] is None and me["can_act"])
    me = client.get("/api/v1/hr/me", headers=HR).json()
    check("viloyat HR — o'z viloyati, ruxsat so'raydi", me["codes"] == ["03"] and me["can_request"] and not me["can_act"])
    me = client.get("/api/v1/hr/me", headers=REP).json()
    check("respublika koordinatori — biriktirilgan hudud, faqat taklif", me["codes"] == ["03"] and me["can_propose"] and not me["can_warn"])
    me = client.get("/api/v1/hr/me", headers=REP0).json()
    check("hududi biriktirilmagan respublika koordinatori — hech narsa ko'rmaydi", me["codes"] == [])
    check("nazorat organi HR paneliga kirmaydi", client.get("/api/v1/hr/me", headers=login("t-agency")).status_code == 403)
    check("oddiy koordinator HR paneliga kirmaydi", client.get("/api/v1/hr/me", headers=login("t-c03")).status_code == 403)

    people = client.get("/api/v1/hr/people", headers=HR).json()
    ids = {row["user_id"]: row for row in people["items"]}
    check("viloyat HR faqat 03 ni ko'radi", "t-c03" in ids and "t-c05" not in ids and all(r["district"] == "03" for r in people["items"]))
    check("sektor xodimi ham nazoratda (Sektor B)", ids.get("t-sc03", {}).get("track") == "B")
    check("a'zolar nazorat ro'yxatida yo'q", "t-m03" not in ids)
    check("ishlamagan koordinator — qizil", ids["t-c03"]["status"] == "demote", str(ids["t-c03"]["status"]))
    check("yangi qo'shilgan — «yangi»", ids["t-new03"]["status"] == "new")
    check("hududlar analitikasi", any(r["code"] == "03" and r["total"] >= 4 for r in people["summary"]["regions"]))
    allp = client.get("/api/v1/hr/people", headers=HH).json()
    check("respublika HR barcha hududlarni ko'radi", any(r["user_id"] == "t-c05" for r in allp["items"]))

    print("3. Ogohlantirish")
    r = client.post("/api/v1/hr/warnings", headers=REP, json={"user_ids": ["t-c03"], "level": 1, "reason": "Hisobot topshirilmadi"})
    check("respublika koordinatori ogohlantira olmaydi", r.status_code == 403)
    r = client.post("/api/v1/hr/warnings", headers=HR, json={"user_ids": ["t-c03", "t-c05"], "level": 2, "reason": "Ikki oy hisobot yo'q"})
    check("viloyat HR o'z hududidagini ogohlantiradi, begonani o'tkazib yuboradi",
          r.status_code == 200 and r.json()["sent"] == 1 and r.json()["skipped"] == ["t-c05"], r.text)
    r = client.post("/api/v1/hr/warnings", headers=CUR, json={"user_ids": ["t-c05"], "level": 1, "reason": "Faollik past"})
    check("mas'ul xodim ogohlantiradi", r.status_code == 200 and r.json()["sent"] == 1)
    db.expire_all()
    check("koordinatorga xabar bordi", db.query(Notification).filter(Notification.user_id == "t-c03", Notification.title.like("Qattiq%")).count() == 1)
    mine = client.get("/api/v1/me/warnings", headers=login("t-c03")).json()
    check("kabinetda ogohlantirish ko'rinadi", len(mine) == 1 and mine[0]["level"] == 2)

    print("4. Taklif → viloyat HR → respublika HR")
    r = client.post("/api/v1/hr/requests", headers=REP, json={"kind": "demote", "target_id": "t-c03", "reason": "3 oy ishlamadi"})
    check("respublika koordinatori taklif yuboradi", r.status_code == 200 and r.json()["stage"] == "hr_review", r.text)
    req_id = r.json()["id"]
    r = client.post("/api/v1/hr/requests", headers=CUR, json={"kind": "demote", "target_id": "t-c03", "reason": "takror"})
    check("bitta xodimga ikkita ochiq so'rov bo'lmaydi", r.status_code == 409)
    r = client.post(f"/api/v1/hr/requests/{req_id}/decide", headers=HR, json={"action": "approve"})
    check("viloyat HR o'zi tasdiqlay olmaydi", r.status_code == 403)
    r = client.post(f"/api/v1/hr/requests/{req_id}/decide", headers=HR, json={"action": "forward", "comment": "Ma'qul"})
    check("viloyat HR ma'qullab yuboradi", r.status_code == 200 and r.json()["stage"] == "head_review")
    r = client.post(f"/api/v1/hr/requests/{req_id}/decide", headers=HH, json={"action": "approve"})
    check("respublika HR tasdiqlaydi → bajariladi", r.status_code == 200 and r.json()["stage"] == "done", r.text)
    db.expire_all()
    c03 = db.query(User).filter(User.user_id == "t-c03").first()
    check("koordinator a'zoga tushdi va muzlatildi", c03.role == Role.MEMBER and c03.is_frozen)

    print("5. Almashtirish va tiklash")
    r = client.post("/api/v1/hr/requests", headers=HR, json={"kind": "replace", "target_id": "t-sc03", "candidate_id": "t-m03", "reason": "Faol a'zo bilan almashtirish"})
    check("viloyat HR so'rovi respublika HR ruxsatini kutadi", r.status_code == 200 and r.json()["stage"] == "head_review", r.text)
    rid = r.json()["id"]
    r = client.post(f"/api/v1/hr/requests/{rid}/decide", headers=HH, json={"action": "approve", "comment": "Roziman"})
    check("almashtirish bajarildi", r.status_code == 200 and r.json()["stage"] == "done", r.text)
    db.expire_all()
    m03 = db.query(User).filter(User.user_id == "t-m03").first()
    sc03 = db.query(User).filter(User.user_id == "t-sc03").first()
    check("nomzod o'sha lavozimga (Sektor B, tuman) keldi",
          m03.role == Role.SECTOR_COORD and m03.sector == "B" and m03.unit_id == unit.id and not m03.is_frozen)
    check("almashtirilgan xodim a'zo bo'ldi", sc03.role == Role.MEMBER and sc03.is_frozen)
    r = client.post("/api/v1/hr/requests", headers=HH, json={"kind": "restore", "target_id": "t-c03", "reason": "Faollashdi"})
    check("respublika HR to'g'ridan-to'g'ri tiklaydi", r.status_code == 200 and r.json()["stage"] == "done", r.text)
    db.expire_all()
    c03 = db.query(User).filter(User.user_id == "t-c03").first()
    check("avvalgi lavozim qaytdi", c03.role == Role.USER and not c03.is_frozen)
    r = client.post("/api/v1/hr/requests", headers=S, json={"kind": "demote", "target_id": "t-c05", "reason": "Bosh administrator qarori"})
    check("bosh administrator ham to'g'ridan-to'g'ri bajaradi", r.status_code == 200 and r.json()["stage"] == "done")
    r = client.post("/api/v1/hr/requests", headers=HR, json={"kind": "demote", "target_id": "t-c03b", "reason": "sinov"})
    rid = r.json()["id"]
    r = client.post(f"/api/v1/hr/requests/{rid}/decide", headers=HH, json={"action": "reject"})
    check("rad etishda sabab shart", r.status_code == 400)
    r = client.post(f"/api/v1/hr/requests/{rid}/decide", headers=HH, json={"action": "reject", "comment": "Hali erta"})
    check("rad etildi", r.status_code == 200 and r.json()["stage"] == "rejected")
    frozen = client.get("/api/v1/hr/frozen", headers=HR).json()
    check("muzlatilganlar: avvalgi lavozimi bilan", any(f["user_id"] == "t-sc03" and f["previous_role"] == "sector_coord" for f in frozen))
    cands = client.get("/api/v1/hr/candidates?region=03", headers=HR).json()
    check("nomzodlar — hududdagi a'zolar", any(c["user_id"] == "t-m03b" for c in cands))
    check("begona hudud nomzodlari yopiq", client.get("/api/v1/hr/candidates?region=05", headers=HR).status_code == 403)

    print("6. Faollar peshtaxtasi")
    month = datetime.utcnow().strftime("%Y-%m")
    r = client.post("/api/v1/hr/honors", headers=HR, json={"month": month, "scope_code": "03", "entries": [{"user_id": "t-c03b", "score": 15}, {"user_id": "t-m03", "score": 14}]})
    check("viloyat HR o'z hududi peshtaxtasini e'lon qiladi", r.status_code == 200 and r.json()["announced"] == 2, r.text)
    r = client.post("/api/v1/hr/honors", headers=HR, json={"month": month, "scope_code": "00", "entries": [{"user_id": "t-c03b"}]})
    check("respublika peshtaxtasini viloyat HR e'lon qilmaydi", r.status_code == 403)
    public = client.get("/api/v1/honor-board?scope_code=03").json()
    check("ochiq sahifada sektor xodimi ko'rinmaydi", [i["user_id"] for i in public["items"]] == ["t-c03b"])
    inner = client.get("/api/v1/honor-board?scope_code=03", headers=login("t-c03b")).json()
    check("kabinetda hammasi ko'rinadi", len(inner["items"]) == 2)

    print("7. Chat")
    MEM = login("t-m03b")
    C03 = login("t-c03b")
    AG = login("t-agency")
    check("nazorat organi chatga kirmaydi", client.get("/api/v1/chat/rooms", headers=AG).status_code == 403)
    rooms = client.get("/api/v1/chat/rooms", headers=C03).json()
    check("koordinator hudud jamoasi guruhiga avtomatik qo'shildi",
          any(r["kind"] == "region" and r["region_code"] == "03" for r in rooms["rooms"]))
    contacts = {c["user_id"] for c in client.get("/api/v1/chat/contacts", headers=MEM).json()}
    check("a'zo o'z hududi xodimlariga yoza oladi", "t-c03b" in contacts and "t-adm03" in contacts)
    check("a'zo boshqa hudud va a'zolarga yoza olmaydi", "t-c05" not in contacts and "t-sc03" not in contacts and "t-hrhead" not in contacts)
    r = client.post("/api/v1/chat/direct", headers=MEM, json={"user_id": "t-hrhead"})
    check("a'zo respublika HR ga to'g'ridan-to'g'ri yoza olmaydi", r.status_code == 403)
    r = client.post("/api/v1/chat/groups", headers=MEM, json={"title": "Guruh", "member_ids": []})
    check("a'zo guruh ocha olmaydi", r.status_code == 403)

    room_id = client.post("/api/v1/chat/direct", headers=MEM, json={"user_id": "t-c03b"}).json()["id"]
    again = client.post("/api/v1/chat/direct", headers=C03, json={"user_id": "t-m03b"}).json()["id"]
    check("bir juftlik uchun bitta suhbat", room_id == again)

    with client.websocket_connect(f"/api/v1/chat/ws?token={C03['Authorization'][7:]}") as ws:
        hello = ws.receive_json()
        check("WebSocket ulandi", hello.get("type") == "hello")
        r = client.post(f"/api/v1/chat/rooms/{room_id}/messages", headers=MEM, data={"body": "Assalomu alaykum!"})
        check("xabar yuborildi", r.status_code == 200 and r.json()["body"] == "Assalomu alaykum!", r.text)
        event = ws.receive_json()
        check("jonli hodisa keldi", event.get("type") == "message" and event["message"]["body"] == "Assalomu alaykum!", str(event))
    msg_id = r.json()["id"]
    rooms = client.get("/api/v1/chat/rooms", headers=C03).json()["rooms"]
    direct = next(x for x in rooms if x["id"] == room_id)
    check("o'qilmagan: 1", direct["unread"] == 1 and direct["partner"]["user_id"] == "t-m03b")
    check("umumiy o'qilmaganlar soni", client.get("/api/v1/chat/unread", headers=C03).json()["count"] >= 1)
    client.post(f"/api/v1/chat/rooms/{room_id}/read", headers=C03, json={"last_id": msg_id})
    rooms = client.get("/api/v1/chat/rooms", headers=C03).json()["rooms"]
    check("o'qilgandan so'ng 0", next(x for x in rooms if x["id"] == room_id)["unread"] == 0)
    r = client.post(f"/api/v1/chat/rooms/{room_id}/messages", headers=C03, data={"body": "Javob", "reply_to_id": str(msg_id)},
                    files={"file": ("hisobot.pdf", b"%PDF-1.4 test", "application/pdf")})
    check("fayl va javob bilan xabar", r.status_code == 200 and r.json()["attachment"]["name"] == "hisobot.pdf" and r.json()["reply_to"]["id"] == msg_id, r.text)
    url = r.json()["attachment"]["url"]
    check("fayl suhbat a'zosiga ochiq", client.get(url, headers=MEM).status_code == 200)
    check("fayl begonaga yopiq", client.get(url, headers=login("t-c05")).status_code == 404)
    r = client.post(f"/api/v1/chat/rooms/{room_id}/messages", headers=C03, files={"file": ("virus.exe", b"MZ", "application/octet-stream")})
    check("ruxsat etilmagan fayl turi", r.status_code == 400)
    r = client.patch(f"/api/v1/chat/messages/{msg_id}", headers=C03, json={"body": "o'zgartirish"})
    check("begona xabarni tahrirlab bo'lmaydi", r.status_code == 403)
    r = client.patch(f"/api/v1/chat/messages/{msg_id}", headers=MEM, json={"body": "Assalomu alaykum, ustoz!"})
    check("o'z xabarini tahrirlaydi", r.status_code == 200 and r.json()["edited_at"])
    msgs = client.get(f"/api/v1/chat/rooms/{room_id}/messages", headers=MEM).json()
    check("xabarlar tarixi", len(msgs["items"]) == 2 and msgs["items"][0]["body"] == "Assalomu alaykum, ustoz!")
    check("after_id bilan yangilari", len(client.get(f"/api/v1/chat/rooms/{room_id}/messages?after_id={msg_id}", headers=MEM).json()["items"]) == 1)

    r = client.post("/api/v1/chat/groups", headers=ADM, json={"title": "Andijon faollari", "member_ids": ["t-c03b", "t-m03b", "t-c05"]})
    check("hudud admini guruh ochadi (begona hudud qo'shilmaydi)", r.status_code == 200 and set(r.json()["added"]) == {"t-c03b", "t-m03b"}, r.text)
    gid = r.json()["id"]
    detail = client.get(f"/api/v1/chat/rooms/{gid}", headers=ADM).json()
    check("guruh egasi boshqaradi", detail["can_manage"] and detail["my_role"] == "owner" and len(detail["members"]) == 3)
    r = client.post(f"/api/v1/chat/rooms/{gid}/members", headers=C03, json={"user_ids": ["t-m03"]})
    check("oddiy a'zo guruhga odam qo'sha olmaydi", r.status_code == 403)
    r = client.patch(f"/api/v1/chat/rooms/{gid}", headers=ADM, json={"admins_only": True})
    r = client.post(f"/api/v1/chat/rooms/{gid}/messages", headers=MEM, data={"body": "salom"})
    check("«faqat adminlar yozadi» rejimi", r.status_code == 403)
    r = client.delete(f"/api/v1/chat/rooms/{gid}/members/t-m03b", headers=MEM)
    check("guruhdan chiqish", r.status_code == 200)
    check("chiqqan a'zo guruhni ko'rmaydi", client.get(f"/api/v1/chat/rooms/{gid}", headers=MEM).status_code == 404)

    # Hududi o'zgarsa — eski hudud guruhidan chiqariladi
    db.expire_all()
    user = db.query(User).filter(User.user_id == "t-c03b").first()
    user.district = "05"
    db.commit()
    rooms = client.get("/api/v1/chat/rooms", headers=C03).json()["rooms"]
    codes = {r["region_code"] for r in rooms if r["kind"] == "region"}
    check("hudud o'zgarganda guruh ham almashadi", "05" in codes and "03" not in codes, str(codes))
    
    print("8. Chat bildirishnomalari")
    db.expire_all()
    before = db.query(Notification).filter(Notification.user_id == "t-m03b", Notification.link == f"/cabinet/chat?room={room_id}").count()
    client.post(f"/api/v1/chat/rooms/{room_id}/messages", headers=C03, data={"body": "Birinchi"})
    client.post(f"/api/v1/chat/rooms/{room_id}/messages", headers=C03, data={"body": "Ikkinchi"})
    db.expire_all()
    notes = db.query(Notification).filter(Notification.user_id == "t-m03b", Notification.link == f"/cabinet/chat?room={room_id}", Notification.is_read.is_(False)).all()
    check("chat xabari bildirishnomaga keldi (bitta yig'ma)", len(notes) == 1 and "Ikkinchi" in notes[0].body and "o'qilmagan" in notes[0].body, str([(n.title, n.body) for n in notes]))
    last = client.get(f"/api/v1/chat/rooms/{room_id}/messages", headers=MEM).json()["items"][-1]["id"]
    client.post(f"/api/v1/chat/rooms/{room_id}/read", headers=MEM, json={"last_id": last})
    db.expire_all()
    check("suhbat o'qilganda bildirishnoma yopiladi", db.query(Notification).filter(Notification.user_id == "t-m03b", Notification.link == f"/cabinet/chat?room={room_id}", Notification.is_read.is_(False)).count() == 0)
    client.post(f"/api/v1/chat/rooms/{room_id}/mute", headers=MEM, json={"muted": True})
    client.post(f"/api/v1/chat/rooms/{room_id}/messages", headers=C03, data={"body": "Ovozsiz"})
    db.expire_all()
    check("ovozsiz suhbat bildirishnoma bermaydi", db.query(Notification).filter(Notification.user_id == "t-m03b", Notification.link == f"/cabinet/chat?room={room_id}", Notification.is_read.is_(False)).count() == 0)
    check("o'z xabari uchun bildirishnoma yo'q", not any("Ikkinchi" in (n.body or "") or "Ovozsiz" in (n.body or "") for n in db.query(Notification).filter(Notification.user_id == "t-c03b").all()))

    print("9. Kurator paneli")
    CUR03 = login("t-x-cur")
    ov = client.get("/api/v1/curator/overview", headers=CUR03)
    check("kurator paneli ochiladi", ov.status_code == 200, ov.text[:200])
    ov = ov.json()
    check("reyting faqat kurator hududlaridan", ov["ranking"] and all(r["district"] in ("03", "05") for r in ov["ranking"]))
    check("hisobot ijrosi hududlar kesimida", {c["code"] for c in ov["compliance"]} == {"03", "05"})
    check("qamrov: a'zolar va OTM/tumanlar", any(c["district_total"] > 0 for c in ov["coverage"]))
    units = ov.get("units") or []
    check("tumanlar/OTMlar kesimi — faqat kurator hududlari", units and all(u["code"] in ("03", "05") for u in units), str(units[:2]))
    check("tuman qatorida xodimlar soni va bosh koordinator",
          any(u["kind"] == "district" and u["staff"] >= 1 for u in units)
          and all({"staff", "active_pct", "report_pct", "members", "chief"} <= set(u) for u in units))
    check("HR paneliga kurator ham taklif bera oladi", client.get("/api/v1/hr/me", headers=CUR03).json()["can_propose"])
    check("oddiy koordinator kurator paneliga kirmaydi", client.get("/api/v1/curator/overview", headers=C03).status_code == 403)

    print("10. HR kadrlar hisoboti")
    month = datetime.utcnow().strftime("%Y-%m")
    d = client.get(f"/api/v1/hr/reports/draft?month={month}", headers=HR).json()
    check("hisobotda shu oydagi almashtirish avtomatik chiqadi",
          any(c["kind"] == "replace" and c["target_id"] == "t-sc03" and c["candidate_id"] == "t-m03" for c in d["changes"]), str(d["changes"])[:300])
    check("viloyat HR hisobotida begona hudud yo'q", all(c["region_name"] == "Andijon viloyati" for c in d["changes"]))
    check("statistika: ogohlantirishlar", d["stats"]["warnings"] >= 1 and d["stats"]["replaced"] >= 1)
    r = client.post("/api/v1/hr/reports", headers=HR, json={"month": month, "summary": "Oy davomida kadrlar bilan ishlandi", "suggestions": "Ko'proq trening"})
    check("viloyat HR hisobot topshiradi", r.status_code == 200 and r.json()["status"] == "submitted", r.text[:200])
    rid = r.json()["id"]
    inbox = client.get("/api/v1/hr/reports/inbox", headers=HH).json()
    check("respublika HR viloyat hisobotini ko'radi", any(x["id"] == rid for x in inbox))
    check("oddiy koordinator hisobot topshira olmaydi", client.post("/api/v1/hr/reports", headers=C03, json={"month": month, "summary": "xxxxxxxxxxxx"}).status_code == 403)
    r = client.post(f"/api/v1/hr/reports/{rid}/review", headers=HH, json={"action": "return"})
    check("qaytarishda sabab shart", r.status_code == 400)
    r = client.post(f"/api/v1/hr/reports/{rid}/review", headers=HH, json={"action": "return", "comment": "Batafsilroq"})
    check("respublika HR qaytaradi", r.json()["status"] == "returned")
    r = client.post("/api/v1/hr/reports", headers=HR, json={"month": month, "summary": "Batafsil: 1 almashtirish, 2 ogohlantirish"})
    check("qayta yuborilganda yana ko'rib chiqishga tushadi", r.json()["status"] == "submitted" and r.json()["id"] == rid)
    r = client.post(f"/api/v1/hr/reports/{rid}/review", headers=S, json={"action": "accept"})
    check("bosh administrator qabul qiladi", r.json()["status"] == "accepted")
    r = client.post("/api/v1/hr/reports", headers=HR, json={"month": month, "summary": "O'zgartirishga urinish"})
    check("qabul qilingan hisobot o'zgarmaydi", r.status_code == 400)
    r = client.post("/api/v1/hr/reports", headers=HH, json={"month": month, "summary": "Respublika bo'yicha kadrlar hisoboti"})
    check("respublika HR ham hisobot topshiradi (respublika doirasi)", r.status_code == 200 and r.json()["scope_code"] == "00")

    print("11. HR topshiriq va guvohnoma")
    r = client.post("/api/v1/admin/tasks", headers=S, json={"title": "HR uchun topshiriq", "description": "Kadrlar ro'yxatini yangilang", "assigned_to": "role:hr", "deadline": (datetime.utcnow()).strftime("%Y-%m-%d"), "points": 5})
    check("HR'ga rol bo'yicha topshiriq beriladi", r.status_code in (200, 201), r.text[:200])
    tasks = client.get("/api/v1/tasks", headers=HR)
    check("viloyat HR topshiriqni ko'radi", tasks.status_code == 200 and "HR uchun topshiriq" in tasks.text, tasks.text[:200])
    from app.services import card_service  # noqa: E402
    db.expire_all()
    hr_user = db.query(User).filter(User.user_id == "t-hr03").first()
    check("HR guvohnoma oladi", card_service.eligible(hr_user) and "kadrlar" in card_service.position_of(hr_user))

    print("12. Foydalanuvchilar ro'yxati")
    r = client.get("/api/v1/admin/users?role=user,member&district=03&per_page=100", headers=S).json()
    roles = {row["role"] for row in r["items"]}
    check("bir nechta rol bo'yicha filtr (koordinator + a'zo)", roles <= {"user", "member"} and {"user", "member"} <= roles, str(roles))
    r = client.get("/api/v1/admin/users?district=03,05&per_page=100", headers=S).json()
    check("bir nechta hudud bo'yicha filtr", {row["district"] for row in r["items"]} <= {"03", "05"} and r["total"] > 0)
    r = client.get("/api/v1/admin/users?per_page=100", headers=S).json()
    from app.utils.regions import DISPLAY_ORDER  # noqa: E402
    order = [({"00": -1} | {c: i for i, c in enumerate(DISPLAY_ORDER)}).get(row["district"] or "", 99) for row in r["items"]]
    check("standart tartib — hududlar ketma-ketligi", order == sorted(order))
    db.close()

shutil.rmtree(WORK, ignore_errors=True)
print(f"\n{'✅' if not fail else '❌'} {ok} ta tekshiruv o'tdi" + (f", {len(fail)} ta xato:\n  - " + "\n  - ".join(fail) if fail else ""))
sys.exit(1 if fail else 0)
