"""Sayt tashriflari statistikasi — admin panel uchun."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func

from app.api.deps import DbSession, require_roles
from app.models import ContentLike, MediaItem, News, PageView, Role, User

#: Sayt tashriflari: panel xodimlari va raqamli tizimlar mas'uli
TrafficViewer = Annotated[
    User, Depends(require_roles(Role.ADMIN, Role.REPUBLIC, Role.CONTENT, Role.SUPERADMIN, Role.IT))
]

router = APIRouter(prefix="/admin/traffic", tags=["admin:traffic"])

PATH_TITLES = {
    "/": "Bosh sahifa",
    "/news": "Yangiliklar",
    "/articles": "A'zolar maqolalari",
    "/events": "Tadbirlar",
    "/members": "A'zolar",
    "/gallery": "Foto galereya",
    "/video": "Video",
    "/documents": "Normativ hujjatlar",
    "/reception": "Virtual qabulxona",
    "/faq": "Savol-javob",
    "/offices": "Front-ofislar",
    "/statistics": "Statistika",
    "/contact": "Bog'lanish",
    "/login": "Kirish",
}


@router.get("", response_model=dict)
def traffic(_: TrafficViewer, db: DbSession, days: int = Query(30, ge=7, le=180)):
    since = datetime.utcnow() - timedelta(days=days)
    rows = db.query(PageView).filter(PageView.created_at >= since).all()

    # --- kunlik dinamika ---
    by_day: dict[str, dict[str, set | int]] = {}
    start = date.today() - timedelta(days=days - 1)
    for offset in range(days):
        key = (start + timedelta(days=offset)).isoformat()
        by_day[key] = {"views": 0, "visitors": set()}

    for row in rows:
        bucket = by_day.get(row.day)
        if bucket is None:
            continue
        bucket["views"] = int(bucket["views"]) + 1
        bucket["visitors"].add(row.visitor_id)  # type: ignore[union-attr]

    daily = [
        {
            "day": key,
            "label": key[8:10] + "." + key[5:7],
            "views": int(value["views"]),
            "visitors": len(value["visitors"]),  # type: ignore[arg-type]
        }
        for key, value in by_day.items()
    ]

    # --- sahifalar kesimi ---
    page_counter: dict[str, dict[str, set | int]] = defaultdict(lambda: {"views": 0, "visitors": set()})
    for row in rows:
        key = row.path or "/"
        page_counter[key]["views"] = int(page_counter[key]["views"]) + 1
        page_counter[key]["visitors"].add(row.visitor_id)  # type: ignore[union-attr]

    top_pages = sorted(
        (
            {
                "path": path,
                "title": PATH_TITLES.get(path) or path,
                "views": int(value["views"]),
                "visitors": len(value["visitors"]),  # type: ignore[arg-type]
            }
            for path, value in page_counter.items()
        ),
        key=lambda item: item["views"],
        reverse=True,
    )[:15]

    # --- qurilmalar, tillar, manbalar ---
    def group(field: str) -> list[dict]:
        counter: dict[str, int] = defaultdict(int)
        for row in rows:
            counter[getattr(row, field) or "—"] += 1
        return [
            {"label": key, "value": value}
            for key, value in sorted(counter.items(), key=lambda item: item[1], reverse=True)[:6]
        ]

    # --- eng ko'p o'qilgan materiallar ---
    news_views: dict[int, int] = defaultdict(int)
    for row in rows:
        if row.content_type in ("news", "article") and row.content_id:
            news_views[row.content_id] += 1

    news_rows = db.query(News).filter(News.id.in_(list(news_views.keys()) or [0])).all()
    likes_map = dict(
        db.query(ContentLike.content_id, func.count(ContentLike.id))
        .filter(ContentLike.content_type == "news")
        .group_by(ContentLike.content_id)
        .all()
    )
    top_content = sorted(
        (
            {
                "id": row.id,
                "slug": row.slug,
                "title": row.title_uz,
                "category": row.category,
                "views": news_views.get(row.id, 0),
                "total_views": row.views or 0,
                "likes": int(likes_map.get(row.id, 0)),
            }
            for row in news_rows
        ),
        key=lambda item: item["views"],
        reverse=True,
    )[:10]

    visitors_total = len({row.visitor_id for row in rows})
    today_key = date.today().isoformat()
    today_rows = [row for row in rows if row.day == today_key]
    week_rows = [row for row in rows if row.day >= (date.today() - timedelta(days=6)).isoformat()]

    return {
        "period_days": days,
        "totals": {
            "views": len(rows),
            "visitors": visitors_total,
            "today_views": len(today_rows),
            "today_visitors": len({row.visitor_id for row in today_rows}),
            "week_views": len(week_rows),
            "week_visitors": len({row.visitor_id for row in week_rows}),
            "avg_daily": round(len(rows) / days, 1),
            "likes": db.query(func.count(ContentLike.id)).scalar() or 0,
        },
        "daily": daily,
        "top_pages": top_pages,
        "devices": group("device"),
        "languages": group("lang"),
        "referrers": group("referrer"),
        "top_content": top_content,
        "media_count": db.query(func.count(MediaItem.id)).scalar() or 0,
    }
