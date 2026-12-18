"""Rotatsiya: passiv koordinator o'rniga eng faol a'zoni ko'tarish.

Qoida (bosh koordinator belgilagan tartib):

  • Har bir koordinator faoliyati **2 oylik o'rtacha ball** bo'yicha baholanadi.
  • O'rtacha ball chegaradan past bo'lsa — koordinator a'zolikka tushiriladi:
    hisobi «muzlatiladi» (saytda ko'rinmaydi, maqolalari yopiladi,
    guvohnomasi berilmaydi), lekin ma'lumotlari o'chirilmaydi.
  • Uning o'rniga shu hududdagi eng yaxshi a'zo koordinator etib tayinlanadi.
  • Muzlatilgan koordinator keyinchalik yana faollashsa — qaytarish mumkin
    (`restore`), barcha maqolalari va guvohnomasi tiklanadi.

Bir oylik ball 20 balllik shkalada hisoblanadi:

    ball = 0.7 × (oylik hisobot bahosi 0…20) + 0.3 × (bajarilgan topshiriqlar, 5 ta = 20)

Hisobot topshirilmagan oy — 0 ball. Shu sababli ikki oy ketma-ket ishlamagan
koordinator albatta chegaradan pastga tushadi.
"""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import News, Rating, Report, Role, User, UserTask
from app.services import card_service
from app.services.logging_service import log_action

#: Necha oylik o'rtacha olinadi (ketma-ket oylar qiyoslanadi)
PERIOD_MONTHS = 3

#: Shu balldan past o'rtacha — koordinator almashtiriladi
MIN_AVERAGE = 8.0

#: Ogohlantirish chegarasi (hali tushirilmaydi, lekin diqqatda)
WARN_AVERAGE = 12.0

#: Topshiriqlar bo'yicha to'liq ball uchun kerakli soni (bir oyda)
TASKS_FOR_FULL = 5

REPORT_WEIGHT = 0.7
TASK_WEIGHT = 0.3


def recent_months(count: int = PERIOD_MONTHS, today: datetime | None = None) -> list[str]:
    """Oxirgi `count` ta **tugagan** oy: ["2026-06", "2026-07"] ko'rinishida."""
    now = today or datetime.utcnow()
    year, month = now.year, now.month
    months: list[str] = []
    for _ in range(count):
        month -= 1
        if month == 0:
            month, year = 12, year - 1
        months.append(f"{year:04d}-{month:02d}")
    return list(reversed(months))


def month_score(db: Session, user_id: str, month: str) -> dict:
    """Bir oylik ball: hisobot bahosi + bajarilgan topshiriqlar."""
    report = (
        db.query(Report)
        .filter(Report.user_id == user_id, Report.month_year == month)
        .order_by(Report.id.desc())
        .first()
    )
    report_score = 0.0
    if report:
        rating = db.query(Rating).filter(Rating.report_id == report.id).first()
        if rating:
            report_score = float(rating.total or 0)
        elif (report.status or "") in ("submitted", "pending", "reviewed", "approved"):
            # Hisobot topshirilgan, lekin hali baholanmagan — yarim ball
            report_score = 10.0
    else:
        from app.models import SectorReport, SectorReportStatus

        sector_report = (
            db.query(SectorReport)
            .filter(
                SectorReport.user_id == user_id,
                SectorReport.month_year == month,
                SectorReport.status != SectorReportStatus.REJECTED,
            )
            .order_by(SectorReport.id.desc())
            .first()
        )
        if sector_report is not None:
            report_score = float(sector_report.score) if sector_report.score is not None else 10.0

    start = datetime.strptime(f"{month}-01", "%Y-%m-%d")
    end = datetime(start.year + (start.month == 12), (start.month % 12) + 1, 1)
    tasks = (
        db.query(func.count(UserTask.id))
        .filter(
            UserTask.completed_by == user_id,
            UserTask.status == "completed",
            UserTask.completed_at >= start,
            UserTask.completed_at < end,
        )
        .scalar()
        or 0
    )
    task_score = min(float(tasks), TASKS_FOR_FULL) / TASKS_FOR_FULL * 20.0

    return {
        "month": month,
        "has_report": bool(report),
        "report_score": round(report_score, 2),
        "tasks": int(tasks),
        "task_score": round(task_score, 2),
        "score": round(REPORT_WEIGHT * report_score + TASK_WEIGHT * task_score, 2),
    }


def average_score(db: Session, user_id: str, months: Iterable[str] | None = None) -> dict:
    """2 oylik o'rtacha ball va oylar kesimi."""
    month_list = list(months or recent_months())
    rows = [month_score(db, user_id, month) for month in month_list]
    average = round(sum(row["score"] for row in rows) / max(1, len(rows)), 2)
    return {"months": rows, "average": average}


def status_of(average: float) -> str:
    """`ok` | `warn` | `demote`"""
    if average < MIN_AVERAGE:
        return "demote"
    if average < WARN_AVERAGE:
        return "warn"
    return "ok"


def best_candidate(db: Session, district: str | None, exclude: str | None = None) -> User | None:
    """Hududdagi eng yaxshi a'zo — koordinatorlikka nomzod."""
    if not district:
        return None
    query = db.query(User).filter(
        User.role == Role.MEMBER,
        User.district == district,
        User.is_active.is_(True),
        User.approval_status == "approved",
    )
    if exclude:
        query = query.filter(User.user_id != exclude)
    return query.order_by(User.rating.desc(), User.full_name).first()


def outperforms(db: Session, member: User, coordinator: User,
                months: Iterable[str] | None = None) -> dict:
    """A'zo koordinatordan **har bir oyda** yuqori ball olganmi?

    Rotatsiya qoidasi: a'zo {PERIOD_MONTHS} oy ketma-ket koordinatordan
    baland ball to'plasa — koordinatorlikka ko'tariladi.
    """
    month_list = list(months or recent_months())
    rows = []
    wins = 0
    for month in month_list:
        mine = month_score(db, member.user_id, month)["score"]
        theirs = month_score(db, coordinator.user_id, month)["score"]
        better = mine > theirs
        wins += 1 if better else 0
        rows.append({"month": month, "member": mine, "coordinator": theirs, "better": better})
    return {
        "months": rows,
        "wins": wins,
        "streak": wins == len(month_list) and bool(month_list),
    }


def promotion_candidates(db: Session, district: str, months: Iterable[str] | None = None) -> list[dict]:
    """Hududda koordinatordan ustun kelayotgan a'zolar ro'yxati."""
    month_list = list(months or recent_months())
    coordinators = (
        db.query(User)
        .filter(User.role == Role.USER, User.district == district, User.is_active.is_(True))
        .all()
    )
    if not coordinators:
        return []

    members = (
        db.query(User)
        .filter(
            User.role == Role.MEMBER,
            User.district == district,
            User.is_active.is_(True),
            User.approval_status == "approved",
        )
        .all()
    )

    result: list[dict] = []
    for member in members:
        for coordinator in coordinators:
            verdict = outperforms(db, member, coordinator, month_list)
            if verdict["streak"]:
                result.append(
                    {
                        "member_id": member.user_id,
                        "member_name": member.full_name,
                        "coordinator_id": coordinator.user_id,
                        "coordinator_name": coordinator.full_name,
                        "months": verdict["months"],
                    }
                )
                break
    return result


def review(db: Session, codes: list[str] | None = None, today: datetime | None = None) -> list[dict]:
    """Koordinatorlar bo'yicha rotatsiya jadvali."""
    months = recent_months(today=today)
    query = db.query(User).filter(User.role == Role.USER, User.is_active.is_(True))
    if codes is not None:
        query = query.filter(User.district.in_(codes or [""]))

    result: list[dict] = []
    for user in query.order_by(User.district, User.full_name).all():
        stats = average_score(db, user.user_id, months)
        candidate = (
            best_candidate(db, user.district)
            if status_of(stats["average"]) == "demote"
            else None
        )
        result.append(
            {
                "user_id": user.user_id,
                "full_name": user.full_name,
                "district": user.district,
                "rating": round(float(user.rating or 0), 2),
                "average": stats["average"],
                "months": stats["months"],
                "status": status_of(stats["average"]),
                "candidate": (
                    {
                        "user_id": candidate.user_id,
                        "full_name": candidate.full_name,
                        "rating": round(float(candidate.rating or 0), 2),
                    }
                    if candidate
                    else None
                ),
            }
        )
    return result


def freeze_articles(db: Session, user_id: str, frozen: bool) -> int:
    """Koordinator maqolalarini yopish yoki qayta ochish."""
    rows = db.query(News).filter(News.author_user_id == user_id).all()
    for row in rows:
        row.is_published = not frozen
    return len(rows)


def demote(db: Session, user: User, actor: User, reason: str | None = None) -> dict:
    """Koordinatorni a'zolikka tushirish va hisobini muzlatish."""
    if user.role != Role.USER:
        raise ValueError("Faqat koordinatorni a'zolikka tushirish mumkin")

    user.role = Role.MEMBER
    user.is_frozen = True
    user.frozen_at = datetime.utcnow()
    user.frozen_reason = reason or f"{PERIOD_MONTHS} oy ketma-ket ball chegaradan past"
    articles = freeze_articles(db, user.user_id, True)
    db.commit()
    # Guvohnoma ham muzlatiladi (o'chirilmaydi — qaytarish mumkin)
    card_service.ensure_card(db, user)

    log_action(
        db,
        actor.user_id,
        "coordinator_demoted",
        f"{user.user_id}: {user.frozen_reason}",
    )
    return {"user_id": user.user_id, "articles_frozen": articles}


#: Administrator qo'lda a'zoga tushira oladigan rollar
DEMOTABLE_ROLES = (Role.USER, Role.ADMIN, Role.REPUBLIC, Role.CONTENT, *Role.SECTOR_ROLES)

#: Sabab ko'rsatilmaganda foydalanuvchiga yuboriladigan matn
MANUAL_REASON = "Administrator qarori bilan hisobingiz a'zo maqomiga o'tkazildi"


def demote_to_member(
    db: Session, user: User, actor: User, reason: str | None = None, *, commit: bool = True
) -> None:
    """Koordinatorni (yoki boshqa xodimni) qo'lda a'zoga tushirish.

    Rotatsiyadagi kabi: hisob muzlatiladi, guvohnoma va maqolalar yopiladi,
    «Muzlatilgan hisoblar» ro'yxatidan qayta tiklash mumkin. Foydalanuvchiga
    bildirishnoma yuboriladi.
    """
    from app.services.logging_service import notify

    if user.user_id == actor.user_id:
        raise ValueError("O'zingizni a'zoga tushira olmaysiz")
    if user.role not in DEMOTABLE_ROLES:
        raise ValueError("Bu foydalanuvchini a'zoga tushirib bo'lmaydi")

    previous = user.role
    text = (reason or "").strip() or MANUAL_REASON
    user.role = Role.MEMBER
    user.supervised_regions = None
    # Sektor biriktiruvi bo'shatiladi — OTM/tuman yangi koordinatorga ochiladi
    user.sector = None
    user.unit_id = None
    user.is_frozen = True
    user.frozen_at = datetime.utcnow()
    user.frozen_reason = text[:1000]
    user.updated_at = datetime.utcnow()
    freeze_articles(db, user.user_id, True)
    if commit:
        db.commit()
    # Guvohnoma muzlatiladi (o'chirilmaydi — qaytarish mumkin)
    card_service.ensure_card(db, user)

    notify(
        db,
        user.user_id,
        "A'zoga tushirildingiz",
        f"{text}. Guvohnomangiz va maqolalaringiz vaqtincha yopildi; a'zo sifatida "
        "tadbirlar va testlarda qatnashishda davom etishingiz mumkin.",
        "warning",
        "/cabinet",
    )
    log_action(db, actor.user_id, "member_demoted", f"{user.user_id} ({previous}): {text}")


def unfreeze(db: Session, user: User) -> None:
    """Muzlatilgan hisobni (a'zodan boshqa rolga qaytarilganda) ochish."""
    if not user.is_frozen:
        return
    user.is_frozen = False
    user.frozen_at = None
    user.frozen_reason = None
    freeze_articles(db, user.user_id, False)


def promote(db: Session, member: User, actor: User, district: str | None = None) -> dict:
    """A'zoni koordinator etib tayinlash (muzlatilgan hisob ham tiklanadi)."""
    if member.role not in (Role.MEMBER, Role.USER):
        raise ValueError("Bu foydalanuvchini koordinator qilib bo'lmaydi")

    member.role = Role.USER
    member.district = district or member.district
    member.region_code = member.district
    member.is_frozen = False
    member.frozen_at = None
    member.frozen_reason = None
    member.approval_status = "approved"
    member.approved_by = actor.user_id
    member.approved_at = datetime.utcnow()
    articles = freeze_articles(db, member.user_id, False)
    db.commit()
    # Yangi koordinatorga guvohnoma avtomatik rasmiylashtiriladi
    card_service.ensure_card(db, member)

    log_action(db, actor.user_id, "coordinator_promoted", f"{member.user_id} ({member.district})")
    return {"user_id": member.user_id, "articles_restored": articles}


def rotate(db: Session, user: User, actor: User, candidate_id: str | None = None) -> dict:
    """Bir amalda: koordinatorni tushirish va o'rniga a'zoni ko'tarish."""
    district = user.district
    candidate: User | None = None
    if candidate_id:
        candidate = db.query(User).filter(User.user_id == candidate_id).first()
        if not candidate:
            raise ValueError("Nomzod topilmadi")
    else:
        candidate = best_candidate(db, district, exclude=user.user_id)

    demoted = demote(db, user, actor)
    promoted = promote(db, candidate, actor, district) if candidate else None
    return {"demoted": demoted, "promoted": promoted}
