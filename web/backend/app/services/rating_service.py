"""Progressiv reyting tizimi.

Qoidalar:
  • Reyting oralig'i: 0 … 20
  • **Uch bosqich:** 0–10 oson, 10–15 qiyin, 15–20 juda qiyin.
    Har bosqichda ball kamayuvchi omil bilan qo'shiladi.
  • **Shift (ruxsat etilgan yuqori chegara).** Faqat test yechib yoki
    tadbirlarga qatnashib 20 ballga chiqib bo'lmaydi: yuqori chegara
    hisobot topshirilgani va topshiriqlar bajarilganiga qarab ochiladi.
        10 ball — har qanday faollik bilan
        +5 ball — oylik hisobotlar o'z vaqtida topshirilsa
        +5 ball — biriktirilgan topshiriqlar bajarilsa
  • Reyting qanchalik yuqori bo'lsa, jarima shunchalik og'ir
  • Har bir o'zgarish `rating_history` jadvaliga yoziladi — tarix shaffof
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import RatingHistory, Report, User, UserRating, UserTask

MAX_RATING = 20.0
MIN_RATING = 0.0

#: Manbaga qarab ball og'irligi. Test va davomat — qo'shimcha faollik,
#: shuning uchun ularning hissasi kichik; asosiy ball hisobot va topshiriqdan.
SOURCE_MULTIPLIER = {
    "report": 1.2,
    "sector_report": 1.2,
    "task": 1.0,
    "manual": 1.0,
    "quiz": 0.4,
    "attendance": 0.5,
}

#: Har qanday faollik bilan yetib boriladigan chegara
BASE_CAP = 10.0
#: Hisobotlar uchun ochiladigan qo'shimcha chegara
REPORT_CAP = 5.0
#: Topshiriqlar uchun ochiladigan qo'shimcha chegara
TASK_CAP = 5.0
#: Chegara hisoblanadigan oylar soni
CAP_MONTHS = 6


@dataclass
class RatingChange:
    old_rating: float
    new_rating: float
    change: float
    raw_points: float
    applied_points: float
    factor: float


def progressive_factor(current: float) -> float:
    """Ball qo'shishda qo'llanadigan omil — reyting o'sgani sari kamayadi.

    0–10 oson, 10–15 sezilarli qiyin, 15–20 juda qiyin: oxirgi bosqichda
    bir ball ko'tarilish uchun o'nlab marta yaxshi natija kerak bo'ladi.
    """
    if current < 5:
        return 1.5          # boshlang'ich — tez o'sadi
    if current < 10:
        return 1.0          # oson bosqich
    if current < 15:
        return 0.45         # qiyin bosqich
    if current < 18:
        return 0.18         # juda qiyin
    if current < 19:
        return 0.07
    return 0.03             # 19+ — deyarli faqat mukammal ish bilan


def decrease_factor(current: float) -> float:
    """Jarima (manfiy ball) omili — reyting o'sgani sari og'irlashadi."""
    if current < 5:
        return 0.2
    if current < 10:
        return 0.3
    if current < 15:
        return 0.5
    return 0.7


def required_months(user: User, months: int = CAP_MONTHS) -> list[str]:
    """Foydalanuvchidan talab qilinadigan oylar ro'yxati («2026-08» ko'rinishida).

    Joriy oy hisobga olinmaydi — uning muddati hali tugamagan.
    Hisob ochilgan oydan oldingi oylar ham talab qilinmaydi.
    """
    from datetime import date

    today = date.today()
    joined = None
    if user.joined_date:
        try:
            joined = str(user.joined_date)[:7]
        except Exception:                                   # pragma: no cover
            joined = None

    result: list[str] = []
    year, month = today.year, today.month
    for _ in range(months):
        month -= 1
        if month == 0:
            month = 12
            year -= 1
        key = f"{year:04d}-{month:02d}"
        if joined and key < joined:
            break
        result.append(key)
    return result


def rating_cap(db: Session, user: User) -> dict:
    """Foydalanuvchining joriy yuqori chegarasi va uning tarkibi.

    Chegara — reyting qanchagacha ko'tarilishi mumkinligini bildiradi.
    Testlarni yechib yoki tadbirlarga borib 10 ballga chiqish mumkin,
    undan yuqorisi faqat hisobot va topshiriq bilan ochiladi.
    """
    months = required_months(user)
    report_ratio = 1.0
    if months:
        from app.services.report_window import submitted_months

        # Oddiy oylik hisobot ham, sektor hisoboti ham hisobga olinadi
        submitted = submitted_months(db, user.user_id) & set(months)
        report_ratio = len(submitted) / len(months)

    # Topshiriqlar: biriktirilganlarning qanchasi bajarilgan
    assigned = (
        db.query(func.count(UserTask.id))
        .filter(UserTask.assigned_to == user.user_id)
        .scalar()
        or 0
    )
    done = 0
    if assigned:
        done = (
            db.query(func.count(UserTask.id))
            .filter(
                UserTask.assigned_to == user.user_id,
                UserTask.status == "completed",
            )
            .scalar()
            or 0
        )
    # Topshiriq umuman berilmagan bo'lsa ham bonus berilmaydi: yuqori ball
    # bajarilgan ish bilan ochiladi, test yechish bilan emas
    task_ratio = (done / assigned) if assigned else 0.0

    cap = BASE_CAP + REPORT_CAP * report_ratio + TASK_CAP * task_ratio
    return {
        "cap": round(min(MAX_RATING, cap), 2),
        "base": BASE_CAP,
        "report_ratio": round(report_ratio, 2),
        "task_ratio": round(task_ratio, 2),
        "report_bonus": round(REPORT_CAP * report_ratio, 2),
        "task_bonus": round(TASK_CAP * task_ratio, 2),
        "months": months,
    }


def cap_hint(info: dict) -> str:
    """Chegara nega shunday ekanini bir qatorda tushuntiradi."""
    parts = [f"Asos {info['base']:.0f}"]
    if info["report_bonus"]:
        parts.append(f"hisobot +{info['report_bonus']:g}")
    if info["task_bonus"]:
        parts.append(f"topshiriq +{info['task_bonus']:g}")
    missing = []
    if info["report_ratio"] < 1:
        missing.append("topshirilmagan hisobotlar bor")
    if info["task_ratio"] < 1:
        missing.append("bajarilmagan topshiriqlar bor")
    text = f"Yuqori chegara: {info['cap']:g} ({', '.join(parts)})"
    if missing:
        text += " — " + ", ".join(missing)
    return text


def calculate(old_rating: float, points: float, source_type: str = "task") -> RatingChange:
    """Yangi reytingni hisoblaydi (bazaga yozmaydi — sof funksiya)."""
    old = max(MIN_RATING, min(MAX_RATING, float(old_rating or 0)))

    if points <= 0:
        factor = decrease_factor(old)
        applied = points * factor
    else:
        factor = progressive_factor(old) * SOURCE_MULTIPLIER.get(source_type, 1.0)
        applied = points * factor

    new = max(MIN_RATING, min(MAX_RATING, old + applied))
    return RatingChange(
        old_rating=round(old, 2),
        new_rating=round(new, 2),
        change=round(new - old, 2),
        raw_points=round(float(points), 2),
        applied_points=round(applied, 2),
        factor=round(factor, 2),
    )


def award(
    db: Session,
    user_id: str,
    points: float,
    source_type: str = "task",
    source_id: str | None = None,
    reason: str | None = None,
    changed_by: str | None = None,
    period: str | None = None,
) -> RatingChange | None:
    """Reytingni hisoblaydi, saqlaydi va tarixga yozadi.

    `period` — ball qaysi oyga tegishli («2026-09»). Ko'rsatilmasa — joriy oy.
    """
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        return None

    result = calculate(user.rating or 0, points, source_type)

    # Yuqori chegara: hisobot topshirilmagan yoki topshiriq bajarilmagan
    # bo'lsa, faqat test/tadbir bilan 20 ballga chiqib bo'lmaydi
    if result.new_rating > result.old_rating:
        limit = rating_cap(db, user)["cap"]
        if result.new_rating > limit:
            capped = max(result.old_rating, limit)
            result = RatingChange(
                old_rating=result.old_rating,
                new_rating=round(capped, 2),
                change=round(capped - result.old_rating, 2),
                raw_points=result.raw_points,
                applied_points=round(capped - result.old_rating, 2),
                factor=result.factor,
            )

    user.rating = result.new_rating
    user.updated_at = datetime.utcnow()

    db.add(
        RatingHistory(
            user_id=user_id,
            old_rating=result.old_rating,
            new_rating=result.new_rating,
            points=result.raw_points,
            source_type=source_type,
            source_id=str(source_id) if source_id is not None else None,
            reason=reason,
            changed_by=changed_by,
            period=period or datetime.utcnow().strftime("%Y-%m"),
        )
    )
    db.commit()

    sync_aggregate(db, user_id)
    return result


def revoke(
    db: Session,
    user_id: str,
    source_type: str,
    source_id: str | None,
    changed_by: str | None = None,
    reason: str | None = None,
) -> float:
    """Avval berilgan ballni bekor qiladi (qayta baholashdan oldin).

    Tarixdagi oxirgi yozuv topiladi va reytingga qo'shilgan o'zgarish
    aynan shuncha miqdorda qaytariladi — shunday qilib bosh administrator
    bahoni tuzatganda reyting ikki marta qo'shilib ketmaydi.
    Qaytaradigan qiymat — bekor qilingan o'zgarish.
    """
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        return 0.0

    row = (
        db.query(RatingHistory)
        .filter(
            RatingHistory.user_id == user_id,
            RatingHistory.source_type == source_type,
            RatingHistory.source_id == (str(source_id) if source_id is not None else None),
        )
        .order_by(RatingHistory.id.desc())
        .first()
    )
    if not row:
        return 0.0

    applied = float(row.new_rating or 0) - float(row.old_rating or 0)
    if not applied:
        return 0.0

    old = float(user.rating or 0)
    new = max(MIN_RATING, min(MAX_RATING, old - applied))
    user.rating = round(new, 2)
    user.updated_at = datetime.utcnow()

    db.add(
        RatingHistory(
            user_id=user_id,
            old_rating=round(old, 2),
            new_rating=round(new, 2),
            points=-float(row.points or 0),
            source_type=source_type,
            source_id=str(source_id) if source_id is not None else None,
            reason=reason or "Baho qayta ko'rib chiqildi — oldingi ball bekor qilindi",
            changed_by=changed_by,
            # Bekor qilish asl ball tegishli bo'lgan oyga yoziladi
            period=row.period or (row.created_at.strftime("%Y-%m") if row.created_at else None),
        )
    )
    db.commit()
    sync_aggregate(db, user_id)
    return round(applied, 2)


def sync_aggregate(db: Session, user_id: str) -> None:
    """`user_ratings` jamlanma jadvalini yangilab turadi (reyting jadvali uchun)."""
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        return

    tasks_completed = (
        db.query(func.count(UserTask.id))
        .filter(UserTask.completed_by == user_id, UserTask.status == "completed")
        .scalar()
        or 0
    )
    from app.models import SectorReport, SectorReportStatus

    reports_submitted = (
        db.query(func.count(Report.id)).filter(Report.user_id == user_id).scalar() or 0
    ) + (
        db.query(func.count(SectorReport.id))
        .filter(SectorReport.user_id == user_id, SectorReport.status != SectorReportStatus.REJECTED)
        .scalar()
        or 0
    )
    total_points = (
        db.query(func.coalesce(func.sum(RatingHistory.points), 0))
        .filter(RatingHistory.user_id == user_id)
        .scalar()
        or 0
    )

    row = db.query(UserRating).filter(UserRating.user_id == user_id).first()
    if not row:
        row = UserRating(user_id=user_id)
        db.add(row)

    row.full_name = user.full_name
    row.district = user.district
    row.last_week_rating = row.current_rating or 0
    row.current_rating = user.rating or 0
    row.monthly_change = round((user.rating or 0) - (row.last_week_rating or 0), 2)
    row.total_points = round(float(total_points), 2)
    row.tasks_completed = tasks_completed
    row.reports_submitted = reports_submitted
    row.updated_at = datetime.utcnow()
    db.commit()


#: Reyting jadvalida kim kim bilan solishtiriladi
PEER_GROUPS = {
    "user": ("user", "admin"),
    "admin": ("user", "admin"),
    "member": ("member",),
    "republic": ("republic",),
    "content": ("content",),
    # Sektor xodimlari o'z darajasidagilar bilan solishtiriladi
    "sector_coord": ("sector_coord",),
    "sector_chief": ("sector_chief",),
    "sector_lead": ("sector_lead",),
    "sector_head": ("sector_head",),
}


def user_rank(db: Session, user_id: str, district: str | None = None) -> tuple[int, int]:
    """(o'rin, jami ishtirokchi) — reyting bo'yicha.

    Foydalanuvchi o'z toifasidagilar bilan solishtiriladi: koordinatorlar
    hudud administratorlari bilan bitta jadvalda, a'zolar esa a'zolar bilan.
    Ilgari faqat `role == "user"` olingan edi, shuning uchun a'zo yoki
    administrator o'z sahifasida «0-o'rin» ko'rardi.
    """
    person = db.query(User).filter(User.user_id == user_id).first()
    roles = PEER_GROUPS.get(person.role if person else "user", ("user", "admin"))

    query = db.query(User).filter(User.role.in_(roles), User.is_active.is_(True))
    if district:
        query = query.filter(User.district == district)

    rows = query.order_by(User.rating.desc(), User.full_name).all()
    total = len(rows)
    for index, row in enumerate(rows, start=1):
        if row.user_id == user_id:
            return index, total
    # Ro'yxatga tushmasa — oxirgi o'rin deb ko'rsatamiz, 0 emas
    return (total + 1, total + 1) if person else (0, total)


# ============================================================================
#  Respublika koordinatori reytingi
#  «Biriktirilgan hududlar yaxshi ishlasa — koordinator bahosi ham yaxshi»
# ============================================================================

#: Yig'ma bahodagi ulushlar
REPUBLIC_WEIGHTS = {
    "regions": 0.45,      # hududlardagi koordinatorlar o'rtacha reytingi
    "timeliness": 0.20,   # hisobotlar o'z vaqtida topshirilgani
    "review": 0.25,       # koordinatorning o'zi hisobotlarni o'z vaqtida baholagani
    "tasks": 0.10,        # topshiriqlar yopilgani
}

#: Hisobot qamragan oydan keyingi necha kun ichida topshirilsa «o'z vaqtida»
REPORT_GRACE_DAYS = 10
#: Hisobot topshirilgandan keyin necha kun ichida baholansa «o'z vaqtida»
REVIEW_SLA_DAYS = 7


def _share(good: int, total: int) -> float:
    return round(good / total, 4) if total else 0.0


def republic_breakdown(db: Session, user: User, months: int = 6) -> dict:
    """Respublika koordinatori bahosining tarkibi (0…20 shkalada)."""
    from datetime import timedelta

    from app.models import Report, ReportStatus, TaskSubmission

    codes = user.supervised_codes
    empty = {
        "regions": 0.0, "timeliness": 0.0, "review": 0.0, "tasks": 0.0,
        "score": 0.0, "staff_count": 0, "reports_total": 0, "regions_detail": [],
    }
    if not codes:
        return empty

    staff = (
        db.query(User)
        .filter(User.role == "user", User.is_active.is_(True), User.district.in_(codes))
        .all()
    )
    if not staff:
        return empty

    staff_ids = [row.user_id for row in staff]

    # 1) Hududlardagi o'rtacha reyting (0…20)
    regions_avg = sum(float(row.rating or 0) for row in staff) / len(staff)

    # Oxirgi `months` oy uchun hisobotlar
    today = datetime.utcnow()
    year, month = today.year, today.month
    period_keys = []
    for _ in range(months):
        period_keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month, year = 12, year - 1

    reports = (
        db.query(Report)
        .filter(Report.user_id.in_(staff_ids), Report.month_year.in_(period_keys))
        .all()
    )

    # 2) O'z vaqtida topshirilgan hisobotlar ulushi
    on_time = 0
    for report in reports:
        try:
            r_year, r_month = (int(part) for part in str(report.month_year).split("-")[:2])
        except (ValueError, TypeError):
            continue
        deadline_month = r_month + 1
        deadline_year = r_year
        if deadline_month > 12:
            deadline_month, deadline_year = 1, r_year + 1
        deadline = datetime(deadline_year, deadline_month, 1) + timedelta(days=REPORT_GRACE_DAYS)
        if report.submitted_date and report.submitted_date <= deadline:
            on_time += 1
    timeliness = _share(on_time, len(reports))

    # 3) Koordinatorning baholash intizomi: hisobot topshirilgach 7 kun ichida ko'rilganmi
    reviewed_in_time = 0
    for report in reports:
        if report.status not in ReportStatus.DONE and report.status != ReportStatus.REJECTED:
            continue
        if not report.reviewed_at or not report.submitted_date:
            continue
        if (report.reviewed_at - report.submitted_date).days <= REVIEW_SLA_DAYS:
            reviewed_in_time += 1
    review = _share(reviewed_in_time, len(reports))

    # 4) Koordinator bergan topshiriqlar bo'yicha yopilgan javoblar ulushi
    submissions = (
        db.query(TaskSubmission)
        .filter(TaskSubmission.user_id.in_(staff_ids))
        .all()
    )
    closed = sum(1 for row in submissions if row.status in ("approved", "rejected"))
    tasks_share = _share(closed, len(submissions))

    score = (
        regions_avg * REPUBLIC_WEIGHTS["regions"]
        + timeliness * MAX_RATING * REPUBLIC_WEIGHTS["timeliness"]
        + review * MAX_RATING * REPUBLIC_WEIGHTS["review"]
        + tasks_share * MAX_RATING * REPUBLIC_WEIGHTS["tasks"]
    )

    from app.utils.regions import region_name

    regions_detail = []
    for code in codes:
        members = [row for row in staff if row.district == code]
        regions_detail.append(
            {
                "code": code,
                "name": region_name(code) or code,
                "staff": len(members),
                "avg_rating": round(
                    sum(float(m.rating or 0) for m in members) / len(members), 2
                ) if members else 0.0,
            }
        )

    return {
        "regions": round(regions_avg, 2),
        "timeliness": round(timeliness * 100, 1),
        "review": round(review * 100, 1),
        "tasks": round(tasks_share * 100, 1),
        "score": round(max(MIN_RATING, min(MAX_RATING, score)), 2),
        "staff_count": len(staff),
        "reports_total": len(reports),
        "regions_detail": regions_detail,
    }


def recalc_republic(db: Session, user: User) -> float:
    """Respublika koordinatori reytingini qayta hisoblab, bazaga yozadi."""
    data = republic_breakdown(db, user)
    new_rating = float(data["score"])
    old_rating = float(user.rating or 0)

    if abs(new_rating - old_rating) >= 0.01:
        user.rating = new_rating
        user.updated_at = datetime.utcnow()
        db.add(
            RatingHistory(
                user_id=user.user_id,
                old_rating=round(old_rating, 2),
                new_rating=round(new_rating, 2),
                points=round(new_rating - old_rating, 2),
                source_type="republic",
                reason="Biriktirilgan hududlar natijasi bo'yicha qayta hisoblandi",
                changed_by="system",
            )
        )
        db.commit()
        sync_aggregate(db, user.user_id)
    return new_rating


def recalc_republics_for_region(db: Session, region_code: str | None) -> None:
    """Hududda o'zgarish bo'lganda — o'sha hududga mas'ul koordinatorlarni yangilash."""
    if not region_code:
        return
    from app.models import Role

    for user in db.query(User).filter(User.role == Role.REPUBLIC, User.is_active.is_(True)).all():
        if region_code in user.supervised_codes:
            try:
                recalc_republic(db, user)
            except Exception:  # pragma: no cover — reyting xatosi asosiy amalni to'xtatmasin
                db.rollback()


def level_of(rating: float) -> str:
    """Reyting darajasi — interfeysda rang va nom uchun."""
    if rating >= 16:
        return "excellent"
    if rating >= 11:
        return "good"
    if rating >= 6:
        return "average"
    return "low"
