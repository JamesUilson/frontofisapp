"""Interaktiv kurslar sertifikatlari (8 bosqich + umumiy).

  1. 9 ta shablon kutubxonada, har bir kurs o'z shabloniga biriktirilgan
  2. Har bir shablon chiziladi: ism (oltin gradient), sana, QR, kod; kirill ism ham
  3. Tahrirchi: ko'rinish saqlanadi, «Standart ko'rinish» dizayndagi holatga qaytaradi
  4. Yakuniy (final) test: barcha kurs sertifikatlari bilan ochiladi, 30 savol
     har bir kursdan, o'tganga umumiy sertifikat (bir marta), QR tekshiruvi
  5. Qayta ishga tushirishda admin tanlovi qayta yozilmaydi

Ishga tushirish:  python backend/tests/test_learn_certificates.py
"""
from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

WORK = Path(tempfile.mkdtemp(prefix="frontofis-lcert-"))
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
from app.models import CertificateTemplate, LearnCourse, LearnExam, Quiz, QuizAttempt, QuizQuestion, Role, User  # noqa: E402
from app.services import event_certificate, learn_certificates, template_layout  # noqa: E402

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


with TestClient(app) as client:
    init_db()
    db = SessionLocal()
    for uid, role in (("lc-member", Role.MEMBER), ("lc-super", Role.SUPERADMIN)):
        row = db.query(User).filter(User.user_id == uid).first() or User(user_id=uid)
        row.full_name = "Bahodirov Baxtiyorjon" if uid == "lc-member" else "Sinov admin"
        row.role = role
        row.district = "03"
        row.password = hash_password(PASSWORD)
        row.is_active = True
        row.approval_status = "approved"
        row.must_change_password = False
        db.add(row)
    db.commit()

    def login(uid: str) -> dict[str, str]:
        r = client.post("/api/v1/auth/login", json={"user_id": uid, "password": PASSWORD})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    M = login("lc-member")
    S = login("lc-super")

    # ------------------------------------------------------------------ 1
    print("1. Shablonlar va kurslar")
    templates = learn_certificates.templates(db)
    check("9 ta shablon kutubxonada", len(templates) == 9, str(sorted(templates)))
    by_slug = {slug: templates.get(f) for f, slug, _ in learn_certificates.PRESETS if slug}
    courses = db.query(LearnCourse).all()
    check("har bir kurs o'z shablonida",
          all(by_slug.get(c.slug) and c.template_id == by_slug[c.slug].id for c in courses if c.slug in by_slug),
          str([(c.slug, c.template_id) for c in courses]))
    check("kursning yakuniy testi ham shu shablonda",
          all(db.get(Quiz, c.quiz_id).template_id == c.template_id for c in courses if c.quiz_id))
    check("shablonlar ro'yxatida ko'rinadi (tahrirchi uchun)",
          sum(1 for t in client.get("/api/v1/admin/certificate-templates", headers=S).json()
              if "kurs-" in (t.get("file_path") or t.get("name") or "") or t["id"] in {r.id for r in templates.values()}) >= 9)

    # ------------------------------------------------------------------ 2
    print("2. Chizish")
    from PIL import Image

    for filename, row in sorted(templates.items()):
        for name in ("Abdurahmonova Muxlisaxon Shuhrat qizi", "Иванов Сергей"):
            png = event_certificate.render(
                row.file_path, full_name=name, event_title="", date_text="03.12.2026", code="A1B2-C3D4",
                layout=template_layout.load_for_template(db, row),
            )
            if not png:
                break
        image = Image.open(io.BytesIO(png)) if png else None
        check(f"{filename} chiziladi", image is not None and image.size == (2400, 1600))
    layout = template_layout.load_for_template(db, templates["kurs-1.png"])
    check("ism — oltin gradient va Shrikhand shrifti",
          layout["name"]["gradient"] and layout["name"]["font_file"] == "Shrikhand-Regular.ttf")
    check("kirill harflar uchun zaxira shrift",
          not template_layout.font_supports("Shrikhand-Regular.ttf", "Иванов")
          and template_layout.font_supports("Shrikhand-Regular.ttf", "O‘g‘iloy"))

    # ------------------------------------------------------------------ 3
    print("3. Tahrirchi")
    tid = templates["kurs-2.png"].id
    info = client.get(f"/api/v1/admin/certificate-templates/{tid}/layout", headers=S).json()
    check("ko'rinish ochiladi", info["layout"]["name"]["x"] == 0.1125, str(info["layout"]["name"]))
    changed = dict(info["layout"])
    changed["name"] = {**changed["name"], "x": 0.2, "gradient": ["#FF0000", "#00FF00"]}
    r = client.put(f"/api/v1/admin/certificate-templates/{tid}/layout", headers=S, json={"layout": changed})
    check("saqlanadi", r.status_code == 200 and r.json()["layout"]["name"]["x"] == 0.2, r.text[:200])
    r = client.post(f"/api/v1/admin/certificate-templates/{tid}/render.png", headers=S, json={"layout": changed})
    check("jonli natija chiziladi", r.status_code == 200 and r.headers["content-type"] == "image/png", str(r.status_code))
    r = client.post(f"/api/v1/admin/certificate-templates/{tid}/layout/reset", headers=S)
    check("«Standart ko'rinish» — dizayndagi joyga qaytadi",
          r.status_code == 200 and r.json()["layout"]["name"]["x"] == 0.1125
          and r.json()["layout"]["name"]["gradient"] == learn_certificates.GOLD, r.text[:200])
    r = client.get(f"/api/v1/admin/certificate-templates/{tid}/layout", headers=M)
    check("a'zo tahrirchini ocholmaydi", r.status_code in (401, 403))

    # ------------------------------------------------------------------ 4
    print("4. Yakuniy (final) test")
    member = db.query(User).filter(User.user_id == "lc-member").first()
    active = [c for c in courses if c.is_active]
    info = client.get("/api/v1/learn/final", headers=M).json()
    check("final test yopiq (kurslar tugamagan)", info["unlocked"] is False and info["total"] == len(active), str(info)[:200])
    check("30 savol, vaqt va o'tish foizi", info["questions"] == 30 and info["minutes"] > 0 and info["pass_percent"] == 80, str(info)[:200])
    r = client.post("/api/v1/learn/final/exam", headers=M)
    check("yopiq testni boshlab bo'lmaydi", r.status_code == 400, r.text[:120])
    guest = client.get("/api/v1/learn/final").json()
    check("mehmon ham ko'radi (yopiq)", guest["unlocked"] is False and guest["cert_code"] is None)

    def certify(course):
        db.add(QuizAttempt(quiz_id=course.quiz_id, user_id=member.user_id, question_ids="[]", answers="{}",
                           started_at=datetime.utcnow(), finished_at=datetime.utcnow(), score=30, total=30,
                           percent=100, passed=True, cert_code=f"T{course.id:03d}-0000", cert_issued_at=datetime.utcnow()))
        db.commit()

    certify(active[-1])
    info = client.get("/api/v1/learn/final", headers=M).json()
    check("faqat oxirgi bo'lim tugasa — yopiq", info["unlocked"] is False and info["done"] == 1, str(info)[:160])
    check("bosh administrator uchun ham yopiq", client.get("/api/v1/learn/final", headers=S).json()["unlocked"] is False)
    check("admin ham yopiq testni boshlay olmaydi", client.post("/api/v1/learn/final/exam", headers=S).status_code == 400)
    db.query(QuizAttempt).filter(QuizAttempt.user_id == member.user_id).delete()
    db.commit()
    for course in active[:-1]:
        certify(course)
    check("bitta kurs qolsa ham yopiq", client.get("/api/v1/learn/final", headers=M).json()["unlocked"] is False)
    certify(active[-1])
    info = client.get("/api/v1/learn/final", headers=M).json()
    check("barcha kurs sertifikati bilan ochiladi", info["unlocked"] and info["done"] == info["total"], str(info)[:200])

    start = client.post("/api/v1/learn/final/exam", headers=M).json()
    ids = [int(item["key"].split(":")[1]) for item in start["items"]]
    rows = db.query(QuizQuestion).filter(QuizQuestion.id.in_(ids)).all()
    by_quiz = {}
    for q in rows:
        by_quiz[q.quiz_id] = by_quiz.get(q.quiz_id, 0) + 1
    check("30 savol, test rejimi", len(ids) == 30 and start["mode"] == "test" and start["time_limit"] > 0)
    check("savollar har bir kursdan (3–4 tadan)", len(by_quiz) == len(active) and min(by_quiz.values()) >= 3, str(by_quiz))
    check("javoblar yashirin", all("answer" not in item and "correct" not in item for item in start["items"]))

    # Yiqilish
    r = client.post(f"/api/v1/learn/exams/{start['exam_id']}/finish", headers=M, json={"answers": {}}).json()
    check("noto'g'ri javoblar — o'tmaydi, sertifikat yo'q", r["passed"] is False and r["cert_code"] is None, str(r)[:160])

    # O'tish
    start = client.post("/api/v1/learn/final/exam", headers=M).json()
    ids = [int(item["key"].split(":")[1]) for item in start["items"]]
    right = {q.id: "ABCD".index(q.correct_answer) for q in db.query(QuizQuestion).filter(QuizQuestion.id.in_(ids))}
    r = client.post(f"/api/v1/learn/exams/{start['exam_id']}/finish", headers=M,
                    json={"answers": {f"q:{qid}": right[qid] for qid in ids}}).json()
    code = r.get("cert_code")
    check("100% — umumiy sertifikat beriladi", r["passed"] and bool(code) and r.get("final") is True, str(r)[:200])
    check("XP va rasm havolasi", r["xp"] >= 100 and (r.get("image_url") or "").endswith(f"{code}.png"))
    info = client.get(f"/api/v1/certificates/{code}").json()
    check("QR tekshiruvi — egasi va nomi", info.get("full_name") == "Bahodirov Baxtiyorjon"
          and "yakuniy" in (info.get("title") or "").lower(), str(info)[:200])
    r = client.get(f"/api/v1/certificates/{code}.png")
    check("umumiy sertifikat rasmi (9-shablon)", r.status_code == 200 and r.headers["content-type"] == "image/png")
    start = client.post("/api/v1/learn/final/exam", headers=M).json()
    r = client.post(f"/api/v1/learn/exams/{start['exam_id']}/finish", headers=M,
                    json={"answers": {item["key"]: right.get(int(item["key"].split(":")[1]), 0) for item in start["items"]}}).json()
    check("qayta topshirilsa — o'sha sertifikat", r.get("cert_code") in (code, None) and
          learn_certificates.graduation_code(db, member.user_id) == code)
    me = client.get("/api/v1/learn/me", headers=M).json()
    check("kabinetda umumiy sertifikat kodi", me.get("graduation_code") == code, str(me.get("graduation_code")))
    final_quiz = learn_certificates.graduation_quiz(db)
    check("final test oddiy testlar ro'yxatida chiqmaydi",
          all(q["id"] != final_quiz.id for q in client.get("/api/v1/quizzes", headers=M).json()) if client.get("/api/v1/quizzes", headers=M).status_code == 200 else True)
    r = client.post(f"/api/v1/quizzes/{final_quiz.id}/start", headers=M)
    check("final testni oddiy test sifatida boshlab bo'lmaydi", r.status_code in (404, 409), str(r.status_code))
    check("admin «Testlar»da sozlanadi (faol, shablon 9)", final_quiz.is_active and
          final_quiz.template_id == templates["kurs-9.png"].id)

    # ------------------------------------------------------------------ 5
    print("5. Qayta ishga tushirish")
    other = db.query(CertificateTemplate).filter(~CertificateTemplate.file_path.like("%certificates/learn/%")).first()
    first = db.query(LearnCourse).filter(LearnCourse.slug == "yoshlar-va-davlat").first()
    if other:
        first.template_id = other.id
        db.commit()
    learn_certificates.seed(db)
    db.refresh(first)
    check("admin tanlagan shablon saqlanib qoladi", other is None or first.template_id == other.id)
    check("shablonlar ikki marta qo'shilmaydi", len(learn_certificates.templates(db)) == 9)
    db.close()

print(f"\n{'✅' if not fail else '❌'} {ok} ta tekshiruv o'tdi" + (f", {len(fail)} ta xato" if fail else ""))
for item in fail:
    print("   -", item)
sys.exit(1 if fail else 0)
