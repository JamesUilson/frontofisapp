"""O'chirilgan foydalanuvchining shaxsiy faoliyati — login qayta berilganda yangi egaga o'tmasligi uchun.

Login (user_id) qayta ishlatiladi: koordinator almashtirilganda eski hisob
o'chirilib, xuddi shu raqam bilan yangi odamga hisob ochiladi. Ilgari faqat
`users` qatori o'chirilar edi — testlar, kurs natijalari, reyting tarixi,
davomat va bildirishnomalar login bo'yicha bog'langani uchun yangi egasining
profilida «yechilgan test» bo'lib chiqib qolardi.

Tarix uchun kerak bo'lganlar (tizim jurnali, rasmiy hujjatlar, kadr so'rovlari,
hisobotlar) saqlanadi.
"""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import (
    AttendanceRecord,
    ChatMember,
    EventApplication,
    HrHonor,
    HrWarning,
    LearnAttempt,
    LearnExam,
    LearnProfile,
    LearnProgress,
    MemberCard,
    Notification,
    QuizAttempt,
    RatingHistory,
    SiteSetting,
    SystemLog,
    TaskSubmission,
    TopAward,
    UserRating,
    UserSession,
)

log = logging.getLogger("user_purge")

#: (model, vaqt ustuni) — vaqt ustuni qayta tiklashda «yangi hisobdan oldingi»larni ajratish uchun
PERSONAL = (
    (QuizAttempt, "started_at"),
    (LearnExam, "started_at"),
    (LearnAttempt, "created_at"),
    (LearnProgress, "updated_at"),
    (LearnProfile, "updated_at"),
    (RatingHistory, "created_at"),
    (UserRating, "created_at"),
    (AttendanceRecord, "created_at"),
    (TaskSubmission, "created_at"),
    (EventApplication, "created_at"),
    (Notification, "created_at"),
    (UserSession, "created_at"),
    (MemberCard, "created_at"),
    (HrWarning, "created_at"),
    (HrHonor, "created_at"),
    (TopAward, "created_at"),
    (ChatMember, "joined_at"),
)

REPAIR_KEY = "reused_login_purge_v1"


def archive(db: Session, user) -> None:
    """Hisobotlari bor foydalanuvchini «o'chirish»: bazada qoladi (tarix uchun),
    lekin ro'yxatlarda, saytda va reytinglarda ko'rinmaydi, tizimga kira olmaydi."""
    from app.services import session_service

    user.is_active = False
    user.is_hidden = True
    user.deleted_at = datetime.utcnow()
    card = db.query(MemberCard).filter(MemberCard.user_id == user.user_id).first()
    if card is not None:
        card.is_active = False
        card.revoked_reason = "Hisob o'chirilgan"
    db.flush()
    session_service.revoke_all(db, user.user_id, "admin")


def purge(db: Session, user_id: str, before: datetime | None = None) -> int:
    """Foydalanuvchining shaxsiy faoliyatini o'chirish (`before` — faqat shu vaqtdan oldingilar)."""
    removed = 0
    for model, stamp in PERSONAL:
        query = db.query(model).filter(model.user_id == user_id)
        if before is not None:
            column = getattr(model, stamp)
            query = query.filter(column.isnot(None), column < before)
        removed += query.delete(synchronize_session=False)
    return removed


def _restore_quiz_points(db: Session, login: str) -> None:
    """Eski egasining natijasi sabab berilmay qolgan test ballari (birinchi o'tish — yangi egasiniki)."""
    from app.models import Quiz
    from app.services import rating_service

    passed = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == login, QuizAttempt.passed.is_(True), QuizAttempt.finished_at.isnot(None))
        .order_by(QuizAttempt.finished_at)
        .all()
    )
    seen: set[int] = set()
    for attempt in passed:
        if attempt.quiz_id in seen:
            continue
        seen.add(attempt.quiz_id)
        quiz = db.get(Quiz, attempt.quiz_id)
        if not quiz or not quiz.points:
            continue
        already = db.query(RatingHistory).filter(
            RatingHistory.user_id == login, RatingHistory.source_id == f"quiz-{quiz.id}"
        ).first()
        if already:
            continue
        rating_service.award(
            db, login, points=quiz.points, source_type="task", source_id=f"quiz-{quiz.id}",
            reason=f"«{quiz.title}» testi topshirildi", period=attempt.finished_at.strftime("%Y-%m"),
        )


def repair_reused_logins(db: Session) -> int:
    """Bir marta: o'chirilib, keyin qayta ochilgan loginlardagi eski egasining izlari.

    Jurnalda «user_deleted» va undan keyingi «user_created» bo'lgan har bir login
    uchun — yangi hisob ochilgan vaqtdan oldingi shaxsiy yozuvlar o'chiriladi.
    """
    if db.query(SiteSetting).filter(SiteSetting.key == REPAIR_KEY).first():
        return 0
    deleted = db.query(SystemLog).filter(SystemLog.action == "user_deleted").all()
    total = 0
    for row in deleted:
        login = (row.details or "").strip().split(" ")[0]
        if not login:
            continue
        created = (
            db.query(SystemLog)
            .filter(SystemLog.action == "user_created", SystemLog.timestamp >= row.timestamp,
                    SystemLog.details.like(f"{login} %"))
            .order_by(SystemLog.timestamp.desc())
            .first()
        )
        if created is None:
            # Login qayta berilmagan — eski egasining qoldiqlari baribir keraksiz
            from app.models import User

            if db.query(User).filter(User.user_id == login).first() is None:
                total += purge(db, login)
            continue
        total += purge(db, login, before=created.timestamp)
        db.flush()
        _restore_quiz_points(db, login)
    db.add(SiteSetting(key=REPAIR_KEY, value=str(total), group="system"))
    db.commit()
    if total:
        log.info("Qayta berilgan loginlardagi eski egasining yozuvlari o'chirildi: %s ta", total)
    return total
