"""Reyting: shaxsiy ko'rsatkichlar, tarix va reyting jadvali."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession
from app.models import RatingHistory, User
from app.schemas.dashboard import (
    LeaderboardItem,
    RatingHistoryItem,
    RatingOverview,
    TrendPoint,
)
from app.services import rating_service

router = APIRouter(prefix="/rating", tags=["rating"])

LEVEL_THRESHOLDS = {"low": 6.0, "average": 11.0, "good": 16.0, "excellent": None}
MONTHS_UZ = ["Yan", "Fev", "Mar", "Apr", "May", "Iyn", "Iyl", "Avg", "Sen", "Okt", "Noy", "Dek"]


@router.get("", response_model=RatingOverview)
def my_rating(user: CurrentUser, db: DbSession, months: int = Query(6, ge=3, le=12)):
    rating = round(user.rating or 0, 2)
    level = rating_service.level_of(rating)
    next_level_at = LEVEL_THRESHOLDS[level]

    rank, rank_total = rating_service.user_rank(db, user.user_id)
    district_rank, district_total = rating_service.user_rank(db, user.user_id, user.district)

    history_rows = (
        db.query(RatingHistory)
        .filter(RatingHistory.user_id == user.user_id)
        .order_by(RatingHistory.created_at.desc())
        .limit(50)
        .all()
    )
    history = [
        RatingHistoryItem(
            old_rating=round(row.old_rating or 0, 2),
            new_rating=round(row.new_rating or 0, 2),
            change=round((row.new_rating or 0) - (row.old_rating or 0), 2),
            points=round(row.points or 0, 2),
            source_type=row.source_type or "task",
            reason=row.reason,
            created_at=row.created_at,
            period=row.period,
        )
        for row in history_rows
    ]

    # Oylik dinamika
    today = date.today()
    keys: list[tuple[str, str]] = []
    year, month = today.year, today.month
    for _ in range(months):
        keys.append((f"{year:04d}-{month:02d}", MONTHS_UZ[month - 1]))
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    keys.reverse()

    ordered = sorted(history_rows, key=lambda r: r.created_at)
    trend: list[TrendPoint] = []
    for key, label in keys:
        rows = [r for r in ordered if r.created_at and r.created_at.strftime("%Y-%m") <= key]
        trend.append(TrendPoint(label=label, value=round(float(rows[-1].new_rating), 2) if rows else 0))
    if not ordered and trend:
        trend[-1] = TrendPoint(label=keys[-1][1], value=rating)

    # Ballar manbalari bo'yicha taqsimot
    breakdown_rows = (
        db.query(RatingHistory.source_type, func.coalesce(func.sum(RatingHistory.points), 0))
        .filter(RatingHistory.user_id == user.user_id, RatingHistory.points > 0)
        .group_by(RatingHistory.source_type)
        .all()
    )
    breakdown = {str(source or "task"): round(float(total), 2) for source, total in breakdown_rows}

    progress = 100.0
    if next_level_at:
        floor = {"low": 0.0, "average": 6.0, "good": 11.0}[level]
        progress = round((rating - floor) / (next_level_at - floor) * 100, 1)

    cap_info = rating_service.rating_cap(db, user)

    return RatingOverview(
        rating=rating,
        level=level,
        rank=rank,
        rank_total=rank_total,
        district_rank=district_rank,
        district_total=district_total,
        next_level_at=next_level_at,
        progress_percent=max(0.0, min(100.0, progress)),
        history=history,
        trend=trend,
        leaderboard=leaderboard(user=user, db=db, scope="all", limit=10),
        breakdown=breakdown,
        cap=cap_info["cap"],
        cap_hint=rating_service.cap_hint(cap_info),
        cap_report_bonus=cap_info["report_bonus"],
        cap_task_bonus=cap_info["task_bonus"],
    )


@router.get("/leaderboard", response_model=list[LeaderboardItem])
def leaderboard(
    user: CurrentUser,
    db: DbSession,
    scope: str = Query("all", pattern="^(all|district)$"),
    limit: int = Query(20, ge=5, le=100),
):
    query = db.query(User).filter(User.role == "user", User.is_active.is_(True), User.is_hidden.isnot(True))
    if scope == "district" and user.district:
        query = query.filter(User.district == user.district)

    rows = query.order_by(User.rating.desc(), User.full_name).limit(limit).all()

    from app.models import Report, UserTask
    from app.services import award_service

    merits = award_service.merit_map(db, [row.user_id for row in rows])

    return [
        LeaderboardItem(
            rank=index,
            user_id=row.user_id,
            full_name=row.full_name,
            district=row.district,
            rating=round(row.rating or 0, 2),
            tasks_completed=db.query(func.count(UserTask.id))
            .filter(UserTask.completed_by == row.user_id)
            .scalar()
            or 0,
            reports_submitted=db.query(func.count(Report.id))
            .filter(Report.user_id == row.user_id)
            .scalar()
            or 0,
            is_me=row.user_id == user.user_id,
            award_count=merits.get(row.user_id, (0, False))[0],
            crowned=merits.get(row.user_id, (0, False))[1],
        )
        for index, row in enumerate(rows, start=1)
    ]
