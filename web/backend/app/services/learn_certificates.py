"""Interaktiv kurslar sertifikatlari: 8 bosqich + barcha kurslarni yakunlash.

Shablon rasmlari `static/certificates/learn/kurs-N.png` (2400×1600) da turadi:
ism, sana, QR va sertifikat raqami o'rni bo'sh — ular dizaynga mos joyga
(shrift, oltin gradient, soya) chiziladi. Har bir shablonning ko'rinishi
admin paneldagi «Sertifikat tahrirchisi»da o'zgartiriladi — bu yerdagi
qiymatlar faqat boshlang'ich holat.

Kurslarga biriktirish **bir marta** bajariladi (`learn_cert_templates_v1`
sozlamasi) — keyin admin boshqa shablon tanlasa, qayta yozilmaydi.

9-shablon — yo'l oxiridagi **yakuniy (final) testdan** o'tganlarga beriladigan
umumiy sertifikat. Test barcha kurslarning sertifikati olingach ochiladi
(`learn_final`).
"""
from __future__ import annotations

import json
import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import CertificateTemplate, LearnCourse, Quiz, QuizAttempt, SiteSetting

log = logging.getLogger("learn_certificates")

ASSIGNED_KEY = "learn_cert_templates_v1"
GRADUATION_KEY = "learn_graduation_quiz_id"
GRADUATION_TITLE = "Huquqingni bil — yakuniy test (barcha kurslar)"

#: Ism — oltin gradient (chapdan: to'q oltin → och krem → oltin), yumshoq soya
GOLD = ["#FDAE29", "#FDD67F", "#FDE8B2", "#F9C75A", "#F2BD45"]

_NAME = {
    "enabled": True, "font_file": "Shrikhand-Regular.ttf", "fallback_font_file": "PlayfairDisplay-BlackItalic.ttf",
    "color": "#F9C75A", "gradient": GOLD, "shadow": True, "shadow_blur": 4, "shadow_offset": 0.06,
    "shadow_opacity": 0.6, "uppercase": False,
}
_OFF = {"enabled": False}

#: 1–8 bosqich (chapga tekislangan ism, lentada sana, o'ng pastda QR)
STAGE_LAYOUT: dict = {
    "name": {**_NAME, "x": 0.1125, "y": 0.495, "size": 0.079, "width": 0.67, "align": "left"},
    "title": dict(_OFF),
    "date": {
        "enabled": True, "x": 0.8604, "y": 0.0915, "size": 0.024, "width": 0.13, "align": "center",
        "color": "#F4C766", "font_file": "Poppins-Bold.ttf", "prefix": "",
    },
    "qr": {"enabled": True, "x": 0.8696, "y": 0.7581, "size": 0.155, "caption": ""},
    "code": {
        "enabled": True, "x": 0.8696, "y": 0.912, "size": 0.026, "width": 0.2, "align": "center",
        "color": "#FFFFFF", "font_file": "Poppins-BoldItalic.ttf", "prefix": "",
    },
    "note": {**_OFF, "text": ""},
    "hint": {**_OFF, "text": ""},
}

#: 9 — umumiy sertifikat (markazda ism, pastda QR, o'ng «pill»da raqam)
FINAL_LAYOUT: dict = {
    "name": {**_NAME, "x": 0.5, "y": 0.459, "size": 0.0775, "width": 0.8, "align": "center"},
    "title": dict(_OFF),
    "date": dict(_OFF),
    "qr": {"enabled": True, "x": 0.5113, "y": 0.8325, "size": 0.155, "caption": ""},
    # «SERTIFIKAT ID» yozuvi shablonda qoldi — raqam uning ostiga
    "code": {
        "enabled": True, "x": 0.7425, "y": 0.9165, "size": 0.021, "width": 0.24, "align": "center",
        "color": "#FFFFFF", "font_file": "Poppins-Bold.ttf", "prefix": "",
    },
    "note": {**_OFF, "text": ""},
    "hint": {**_OFF, "text": ""},
}

#: (fayl, kurs slug'i yoki None — umumiy, nomi)
PRESETS: list[tuple[str, str | None, str]] = [
    ("kurs-1.png", "yoshlar-va-davlat", "1-bosqich · Yoshlar va davlat"),
    ("kurs-2.png", "talim-huquqi", "2-bosqich · Ta'lim olish huquqi"),
    ("kurs-3.png", "mehnat-huquqlari", "3-bosqich · Mehnat huquqlari"),
    ("kurs-4.png", "oila-va-shaxs", "4-bosqich · Oila va shaxsiy huquqlar"),
    ("kurs-5.png", "giyohvandlikka-qarshi", "5-bosqich · Sog'lom hayot"),
    ("kurs-6.png", "raqamli-huquqlar", "6-bosqich · Raqamli huquqlar"),
    ("kurs-7.png", "fuqarolik-faolligi", "7-bosqich · Fuqarolik faolligi"),
    ("kurs-8.png", "ijtimoiy-himoya", "8-bosqich · Ijtimoiy himoya"),
    ("kurs-9.png", None, "Barcha kurslar yakuni (umumiy sertifikat)"),
]


def preset_for(template: CertificateTemplate) -> dict | None:
    """Kurs shabloni bo'lsa — uning dizayndagi boshlang'ich ko'rinishi."""
    name = (template.file_path or "").replace("\\", "/").rsplit("/", 1)[-1]
    if "certificates/learn/" not in (template.file_path or "").replace("\\", "/"):
        return None
    if name == "kurs-9.png":
        return FINAL_LAYOUT
    return STAGE_LAYOUT if name.startswith("kurs-") else None


def _setting(db: Session, key: str) -> SiteSetting | None:
    return db.query(SiteSetting).filter(SiteSetting.key == key).first()


def _set(db: Session, key: str, value: str) -> None:
    row = _setting(db, key)
    if row is None:
        db.add(SiteSetting(key=key, value=value, group="learn"))
    else:
        row.value = value


def templates(db: Session) -> dict[str, CertificateTemplate]:
    """Fayl nomi → shablon (shu loyihaning `certificates/learn` papkasidagilar)."""
    rows = db.query(CertificateTemplate).filter(CertificateTemplate.file_path.like("%certificates/learn/kurs-%")).all()
    return {row.file_path.replace("\\", "/").rsplit("/", 1)[-1]: row for row in rows}


def seed(db: Session) -> int:
    """Shablonlarni kutubxonaga qo'shadi va (bir marta) kurslarga biriktiradi."""
    folder = settings.STATIC_DIR / "certificates" / "learn"
    existing = templates(db)
    added = 0
    for filename, slug, name in PRESETS:
        path = folder / filename
        if not path.exists():
            continue
        row = existing.get(filename)
        if row is None:
            row = CertificateTemplate(
                name=name, file_path=str(path), kind="test", source="site",
                description="Interaktiv kurslar sertifikati", created_by="system", is_active=True,
                layout=json.dumps(FINAL_LAYOUT if slug is None else STAGE_LAYOUT, ensure_ascii=False),
            )
            db.add(row)
            db.flush()
            existing[filename] = row
            added += 1
        elif row.file_path != str(path):
            # Server ko'chirilgan bo'lsa — yo'lni yangilash
            row.file_path = str(path)

    if _setting(db, ASSIGNED_KEY) is None and len(existing) >= len(PRESETS) - 1:
        from app.services import learn_service

        by_slug = {slug: existing.get(filename) for filename, slug, _ in PRESETS if slug}
        for course in db.query(LearnCourse).all():
            row = by_slug.get(course.slug)
            if row is not None:
                course.template_id = row.id
                course.has_certificate = True
                learn_service.ensure_shadow_quiz(db, course)
        _set(db, ASSIGNED_KEY, datetime.utcnow().isoformat())
    db.commit()
    if added:
        log.info("Kurs sertifikati shablonlari qo'shildi: %s ta", added)
    graduation_quiz(db)
    db.commit()
    return added


# ------------------------------------------------------------ yakuniy (final) test
FINAL_QUESTIONS = 30
FINAL_MINUTES = 40
FINAL_PASS = 80
FINAL_POINTS = 10
FINAL_DESCRIPTION = (
    "«Huquqingni bil» — barcha 8 bosqich bo'yicha yakuniy test. Barcha kurslarning sertifikatini olgach "
    "ochiladi; savollar har bir kursdan teng tanlanadi. O'tganlarga umumiy sertifikat beriladi. "
    "Bu testga o'z savollaringizni qo'shsangiz — faqat ular ishlatiladi."
)


def graduation_quiz(db: Session) -> Quiz | None:
    """Yakuniy (final) test — admin «Testlar» bo'limida sozlanadi, kurslar yo'lining oxirida topshiriladi."""
    row = _setting(db, GRADUATION_KEY)
    quiz = db.get(Quiz, int(row.value)) if row and (row.value or "").isdigit() else None
    final = templates(db).get("kurs-9.png")
    from app.services import learn_service

    if quiz is None:
        quiz = Quiz(
            title=GRADUATION_TITLE, description=FINAL_DESCRIPTION,
            direction_id=learn_service.learn_direction(db).id,
            is_active=True, has_certificate=True, template_id=final.id if final else None,
            question_count=FINAL_QUESTIONS, pass_percent=FINAL_PASS, time_limit=FINAL_MINUTES,
            max_attempts=0, points=FINAL_POINTS, created_by="system",
        )
        db.add(quiz)
        db.flush()
        _set(db, GRADUATION_KEY, str(quiz.id))
    elif not quiz.question_count:
        # Avvalgi versiyadagi «faqat sertifikat» testi — haqiqiy yakuniy testga aylantirish
        quiz.title, quiz.description = GRADUATION_TITLE, FINAL_DESCRIPTION
        quiz.is_active, quiz.question_count, quiz.pass_percent = True, FINAL_QUESTIONS, FINAL_PASS
        quiz.time_limit, quiz.points = FINAL_MINUTES, FINAL_POINTS
    if quiz.template_id is None and final is not None:
        quiz.template_id = final.id
    return quiz


def graduation_quiz_id(db: Session) -> int | None:
    row = _setting(db, GRADUATION_KEY)
    return int(row.value) if row and (row.value or "").isdigit() else None


def graduation_code(db: Session, user_id: str) -> str | None:
    quiz_id = graduation_quiz_id(db)
    if quiz_id is None:
        return None
    attempt = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.quiz_id == quiz_id, QuizAttempt.user_id == user_id, QuizAttempt.cert_code.isnot(None))
        .first()
    )
    return attempt.cert_code if attempt else None
