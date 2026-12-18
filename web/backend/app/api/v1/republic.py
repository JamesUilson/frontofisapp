"""Respublika koordinatori uchun shaxsiy ko'rsatkichlar.

Respublika koordinatori kundalik ishni odatdagi administrator bo'limlarida
bajaradi (ular hudud doirasi bo'yicha avtomatik cheklangan), bu yerda esa
uning **o'z bahosi** va biriktirilgan hududlar holati ko'rsatiladi.
"""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession
from app.models import Report, ReportStatus, Role, TaskSubmission, User
from app.services import rating_service
from app.utils.regions import region_name

router = APIRouter(prefix="/republic", tags=["republic"])


class RegionSummary(BaseModel):
    code: str
    name: str
    staff: int
    avg_rating: float
    reports_pending: int = 0
    reports_total: int = 0
    submissions_pending: int = 0


class RepublicScorecard(BaseModel):
    is_republic: bool
    score: float
    level: str
    regions_avg: float
    timeliness: float          # foizda
    review: float              # foizda
    tasks: float               # foizda
    weights: dict[str, float]
    staff_count: int
    reports_total: int
    regions: list[RegionSummary]
    pending_reports: int = 0
    pending_submissions: int = 0


@router.get("/scorecard", response_model=RepublicScorecard)
def scorecard(user: CurrentUser, db: DbSession):
    """O'z bahosi va biriktirilgan hududlar kesimi."""
    if user.role != Role.REPUBLIC:
        return RepublicScorecard(
            is_republic=False, score=round(float(user.rating or 0), 2),
            level=rating_service.level_of(float(user.rating or 0)),
            regions_avg=0, timeliness=0, review=0, tasks=0,
            weights=rating_service.REPUBLIC_WEIGHTS, staff_count=0,
            reports_total=0, regions=[],
        )

    # Baho har safar yangilanadi — hududlar natijasi o'zgargan bo'lishi mumkin
    rating_service.recalc_republic(db, user)
    data = rating_service.republic_breakdown(db, user)

    codes = user.supervised_codes
    staff = (
        db.query(User)
        .filter(User.role == Role.USER, User.is_active.is_(True), User.district.in_(codes or [""]))
        .all()
    )
    ids_by_code: dict[str, list[str]] = {}
    for row in staff:
        ids_by_code.setdefault(row.district or "", []).append(row.user_id)

    all_ids = [row.user_id for row in staff] or [""]
    pending_by_user = dict(
        db.query(Report.user_id, func.count(Report.id))
        .filter(Report.user_id.in_(all_ids), Report.status == ReportStatus.PENDING)
        .group_by(Report.user_id)
        .all()
    )
    total_by_user = dict(
        db.query(Report.user_id, func.count(Report.id))
        .filter(Report.user_id.in_(all_ids))
        .group_by(Report.user_id)
        .all()
    )
    subs_by_user = dict(
        db.query(TaskSubmission.user_id, func.count(TaskSubmission.id))
        .filter(TaskSubmission.user_id.in_(all_ids), TaskSubmission.status == "submitted")
        .group_by(TaskSubmission.user_id)
        .all()
    )

    regions: list[RegionSummary] = []
    for detail in data["regions_detail"]:
        code = detail["code"]
        ids = ids_by_code.get(code, [])
        regions.append(
            RegionSummary(
                code=code,
                name=region_name(code) or code,
                staff=detail["staff"],
                avg_rating=detail["avg_rating"],
                reports_pending=sum(int(pending_by_user.get(uid, 0)) for uid in ids),
                reports_total=sum(int(total_by_user.get(uid, 0)) for uid in ids),
                submissions_pending=sum(int(subs_by_user.get(uid, 0)) for uid in ids),
            )
        )

    return RepublicScorecard(
        is_republic=True,
        score=data["score"],
        level=rating_service.level_of(data["score"]),
        regions_avg=data["regions"],
        timeliness=data["timeliness"],
        review=data["review"],
        tasks=data["tasks"],
        weights=rating_service.REPUBLIC_WEIGHTS,
        staff_count=data["staff_count"],
        reports_total=data["reports_total"],
        regions=regions,
        pending_reports=sum(row.reports_pending for row in regions),
        pending_submissions=sum(row.submissions_pending for row in regions),
    )
