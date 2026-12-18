"""Hisobot muddati: qaysi oy uchun hisobot topshirish mumkin.

Qoida:
  • Joriy oy uchun hisobot istalgan vaqtda topshiriladi
  • O'tgan oy uchun — keyingi oyning {GRACE_DAYS}-kunigacha
  • Undan eski oylar yopiq: hisobot topshirilmagan bo'lsa, o'sha oy
    «topshirilmagan» bo'lib qoladi va reytingga jarima yoziladi

Jarima bir marta qo'yiladi (`rating_history` da `report_missed` yozuvi
bo'yicha tekshiriladi), shuning uchun sahifa necha marta ochilsa ham
reyting qayta pasaymaydi.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.orm import Session

from app.models import RatingHistory, Report, Role, User

#: O'tgan oy hisobotini topshirish mumkin bo'lgan oxirgi kun
GRACE_DAYS = 10

#: Sektor koordinatorlari hisobotni 2 kun oldinroq topshiradi — sektor bosh
#: koordinatori ularni ko'rib chiqib, o'z hisobotini muddatida topshirishi uchun
COORD_GRACE_DAYS = GRACE_DAYS - 2

#: Jamoa ijrosi: muddatda hisobot topshirmagan har koordinator uchun sektor
#: bosh koordinatoridan ayiriladigan ball va oylik eng ko'p jarima
TEAM_PENALTY = 1.0
TEAM_PENALTY_MAX = 5.0

#: Topshirilmagan oy uchun reytingdan ayiriladigan ball
MISSED_PENALTY = 2.0

#: Jarima va majburiyat necha oy ortga hisoblanadi
WINDOW_MONTHS = 6

#: Jarima qaysi oydan boshlab qo'llanadi. Muddat qoidasi joriy etilgunga qadar
#: bo'lgan oylar uchun ball ayirilmaydi. `site_settings` dagi
#: «report_penalty_from» kaliti orqali o'zgartirish mumkin.
DEFAULT_PENALTY_FROM = "2026-10"
PENALTY_FROM_KEY = "report_penalty_from"

#: Hisobot topshirishi shart bo'lgan rollar
REPORTING_ROLES = (Role.USER, Role.ADMIN, Role.REPUBLIC, *Role.SECTOR_ROLES)


def _shift(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def month_key(value: date | datetime) -> str:
    return f"{value.year:04d}-{value.month:02d}"


def grace_days(role: str | None) -> int:
    """Rol bo'yicha muddat kuni (keyingi oyning nechanchi kunigacha)."""
    return COORD_GRACE_DAYS if role == Role.SECTOR_COORD else GRACE_DAYS


def deadline_for(month: str, grace: int = GRACE_DAYS) -> date:
    """Shu oy hisobotini topshirish mumkin bo'lgan oxirgi kun."""
    year, mon = int(month[:4]), int(month[5:7])
    next_year, next_month = _shift(year, mon, 1)
    return date(next_year, next_month, grace)


def can_submit(month: str, today: date | None = None, grace: int = GRACE_DAYS) -> tuple[bool, str]:
    """Shu oy uchun hisobot topshirish mumkinmi va nega mumkin emasligi."""
    today = today or date.today()
    current = month_key(today)

    if month > current:
        return False, "Kelajakdagi oy uchun hisobot topshirib bo'lmaydi"
    if month == current:
        return True, ""

    deadline = deadline_for(month, grace)
    if today <= deadline:
        left = (deadline - today).days
        return True, f"Muddat: {deadline.strftime('%d.%m.%Y')} ({left} kun qoldi)"

    return False, (
        f"{month} oyi hisoboti muddati tugagan "
        f"({deadline.strftime('%d.%m.%Y')} gacha edi). Bu oyni qayta topshirib bo'lmaydi"
    )


def open_months(user: User, today: date | None = None, count: int = 12) -> list[str]:
    """Foydalanuvchi hozir topshira oladigan oylar (eng yangisi birinchi)."""
    today = today or date.today()
    result: list[str] = []
    year, month = today.year, today.month
    for _ in range(count):
        key = f"{year:04d}-{month:02d}"
        ok, _ = can_submit(key, today, grace_days(user.role))
        if ok and not _before_joining(user, key):
            result.append(key)
        year, month = _shift(year, month, -1)
    return result


def _before_joining(user: User, month: str) -> bool:
    """Hisob ochilishidan oldingi oy — hisobot talab qilinmaydi."""
    joined = str(user.joined_date or "")[:7]
    return bool(joined) and month < joined


def penalty_from(db: Session) -> str:
    """Jarima qo'llanadigan birinchi oy («YYYY-MM»)."""
    from app.models import SiteSetting

    try:
        row = db.query(SiteSetting).filter(SiteSetting.key == PENALTY_FROM_KEY).first()
    except Exception:  # pragma: no cover
        row = None
    value = (row.value or "").strip() if row else ""
    if len(value) == 7 and value[4] == "-" and value[:4].isdigit() and value[5:].isdigit():
        return value
    return DEFAULT_PENALTY_FROM


def required_from(db: Session, user: User) -> str:
    """Foydalanuvchidan hisobot talab qilinadigan birinchi oy.

    Eng kechi olinadi: jarima qoidasi joriy etilgan oy, hisob ochilgan oy va
    lavozimga tasdiqlangan oy (a'zodan koordinatorga ko'tarilgan bo'lsa —
    ko'tarilgan oydan). Shu sababli oldingi oylar uchun ball ayirilmaydi.
    """
    months = [penalty_from(db)]
    joined = str(user.joined_date or "")[:7]
    if len(joined) == 7:
        months.append(joined)
    if user.approved_at:
        months.append(user.approved_at.strftime("%Y-%m"))
    return max(months)


def submitted_months(db: Session, user_id: str) -> set[str]:
    """Hisobot topshirilgan oylar: oddiy oylik hisobot yoki sektor hisoboti
    (rad etilgan sektor hisoboti hisobga olinmaydi)."""
    from app.models import SectorReport, SectorReportStatus

    months = {row[0] for row in db.query(Report.month_year).filter(Report.user_id == user_id).all()}
    months |= {
        row[0]
        for row in db.query(SectorReport.month_year)
        .filter(SectorReport.user_id == user_id, SectorReport.status != SectorReportStatus.REJECTED)
        .all()
    }
    return months


def missed_months(db: Session, user: User, today: date | None = None) -> list[str]:
    """Muddati o'tib ketgan, lekin hisobot topshirilmagan oylar."""
    if user.role not in REPORTING_ROLES or not user.is_active or user.is_frozen:
        return []
    start = required_from(db, user)

    today = today or date.today()
    submitted = submitted_months(db, user.user_id)
    grace = grace_days(user.role)

    result: list[str] = []
    year, month = _shift(today.year, today.month, -1)
    for _ in range(WINDOW_MONTHS):
        key = f"{year:04d}-{month:02d}"
        if _before_joining(user, key) or key < start:
            break
        if key not in submitted and today > deadline_for(key, grace):
            result.append(key)
        year, month = _shift(year, month, -1)
    return result


def apply_penalties(db: Session, user: User, today: date | None = None) -> list[str]:
    """Topshirilmagan oylar uchun reytingga jarima yozadi (har oy bir marta).

    Qaytaradigan qiymat — shu chaqiruvda jarimaga uchragan oylar.
    """
    from app.services import rating_service

    if user.role == Role.SECTOR_CHIEF:
        apply_team_penalties(db, user, today)

    months = missed_months(db, user, today)
    if not months:
        return []

    punished = {
        row[0]
        for row in db.query(RatingHistory.source_id)
        .filter(
            RatingHistory.user_id == user.user_id,
            RatingHistory.source_type == "report_missed",
        )
        .all()
    }

    applied: list[str] = []
    for month in months:
        if month in punished:
            continue
        rating_service.award(
            db,
            user.user_id,
            points=-MISSED_PENALTY,
            source_type="report_missed",
            source_id=month,
            reason=f"{month} oyi uchun hisobot topshirilmadi",
            # Jarima aynan o'sha oyga tegishli — keyingi oylar baliga ta'sir qilmaydi
            period=month,
        )
        applied.append(month)
    return applied


def refund_invalid_penalties(db: Session) -> int:
    """Noto'g'ri yozilgan jarimalarni qaytaradi (bir martalik, takrorlansa ham xavfsiz).

    Jarima qoidasi joriy etilishidan oldingi yoki hisob ochilishidan oldingi
    oylar uchun yozilgan jarimalar bekor qilinadi va ball qaytariladi.
    Qaytariladigan qiymat — qaytarilgan jarimalar soni.
    """
    from app.services import rating_service
    from app.services.logging_service import notify

    rows = db.query(RatingHistory).filter(RatingHistory.source_type == "report_missed").all()
    if not rows:
        return 0
    refunded = {
        (row.user_id, row.source_id)
        for row in db.query(RatingHistory.user_id, RatingHistory.source_id)
        .filter(RatingHistory.source_type == "report_missed_refund")
        .all()
    }
    users = {
        user.user_id: user
        for user in db.query(User).filter(User.user_id.in_({row.user_id for row in rows})).all()
    }

    count = 0
    touched: dict[str, list[str]] = {}
    for row in rows:
        user = users.get(row.user_id)
        month = row.source_id or ""
        if user is None or (row.user_id, month) in refunded:
            continue
        if month >= required_from(db, user):
            continue  # jarima to'g'ri — qoladi

        applied = float(row.new_rating or 0) - float(row.old_rating or 0)   # manfiy
        old = float(user.rating or 0)
        new = max(rating_service.MIN_RATING, min(rating_service.MAX_RATING, old - applied))
        user.rating = round(new, 2)
        db.add(
            RatingHistory(
                user_id=user.user_id,
                old_rating=round(old, 2),
                new_rating=round(new, 2),
                points=-float(row.points or 0),
                source_type="report_missed_refund",
                source_id=month,
                reason=f"{month} oyi uchun noto'g'ri yozilgan jarima qaytarildi",
                period=month,
            )
        )
        refunded.add((row.user_id, month))
        touched.setdefault(user.user_id, []).append(month)
        count += 1

    if count:
        db.commit()
        for user_id, months in touched.items():
            rating_service.sync_aggregate(db, user_id)
            notify(
                db,
                user_id,
                "Reytingingiz tiklandi",
                "Quyidagi oylar uchun noto'g'ri ayirilgan ball qaytarildi: " + ", ".join(sorted(months)),
                "success",
                "/cabinet/rating",
            )
    return count


# ------------------------------------------------------------ jamoa ijrosi
def team_members(db: Session, chief: User) -> list[User]:
    """Sektor bosh koordinatorining jamoasi — o'sha OTM/tumandagi koordinatorlar."""
    if not chief.unit_id:
        return []
    return (
        db.query(User)
        .filter(
            User.role == Role.SECTOR_COORD,
            User.unit_id == chief.unit_id,
            User.is_active.is_(True),
            User.is_frozen.isnot(True),
        )
        .order_by(User.full_name)
        .all()
    )


def team_progress(db: Session, chief: User, month: str) -> dict:
    """Jamoa ijrosi: shu oy uchun hisobot topshirganlar soni.

    Qaytaradi: {"month", "done", "total", "missing": [{"user_id", "full_name"}]}
    """
    members = [m for m in team_members(db, chief) if not _before_joining(m, month)]
    done, missing = 0, []
    for member in members:
        if month in submitted_months(db, member.user_id):
            done += 1
        else:
            missing.append({"user_id": member.user_id, "full_name": member.full_name})
    return {"month": month, "done": done, "total": len(members), "missing": missing}


def apply_team_penalties(db: Session, chief: User, today: date | None = None) -> list[str]:
    """Jamoasidagi koordinatorlar hisobotni muddatida topshirmagan oylar uchun
    sektor bosh koordinatori reytingidan ball ayiriladi: har koordinator uchun
    `TEAM_PENALTY`, oyiga ko'pi bilan `TEAM_PENALTY_MAX`. Har oy bir marta."""
    from app.services import rating_service

    if chief.role != Role.SECTOR_CHIEF or not chief.is_active or chief.is_frozen:
        return []
    today = today or date.today()
    start = required_from(db, chief)
    members = team_members(db, chief)
    if not members:
        return []
    punished = {
        row[0]
        for row in db.query(RatingHistory.source_id)
        .filter(RatingHistory.user_id == chief.user_id, RatingHistory.source_type == "team_missed")
        .all()
    }

    applied: list[str] = []
    year, month = _shift(today.year, today.month, -1)
    for _ in range(WINDOW_MONTHS):
        key = f"{year:04d}-{month:02d}"
        year, month = _shift(year, month, -1)
        if key < start or _before_joining(chief, key):
            break
        if key in punished or today <= deadline_for(key, GRACE_DAYS):
            continue
        missed = [m for m in members if key in missed_months(db, m, today)]
        if not missed:
            continue
        points = min(TEAM_PENALTY_MAX, TEAM_PENALTY * len(missed))
        rating_service.award(
            db,
            chief.user_id,
            points=-points,
            source_type="team_missed",
            source_id=key,
            reason=(
                f"{key}: jamoangizdan {len(missed)} nafar koordinator hisobot topshirmadi "
                f"({', '.join((m.full_name or m.user_id) for m in missed[:5])}"
                + (" va boshqalar" if len(missed) > 5 else "")
                + ")"
            ),
            period=key,
        )
        applied.append(key)
    return applied
