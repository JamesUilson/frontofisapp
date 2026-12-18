"""Sayt tashriflarini yozib borish va materiallarga reaksiya (like)."""
from __future__ import annotations

import hashlib
from datetime import datetime

from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.api.deps import DbSession, client_ip
from app.models import ContentLike, MediaItem, News, PageView

router = APIRouter(tags=["public:analytics"])

CONTENT_TYPES = ("news", "article", "media", "page")


def _visitor(visitor_id: str | None, request: Request) -> str:
    """Mehmon identifikatori: brauzerdagi ID yoki IP+User-Agent xeshi."""
    if visitor_id and 8 <= len(visitor_id) <= 64:
        return visitor_id
    raw = f"{client_ip(request)}|{request.headers.get('user-agent', '')}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def _device(user_agent: str) -> str:
    agent = user_agent.lower()
    if "mobi" in agent or "android" in agent or "iphone" in agent:
        return "mobile"
    if "ipad" in agent or "tablet" in agent:
        return "tablet"
    return "desktop"


class TrackPayload(BaseModel):
    path: str = Field(max_length=255)
    title: str | None = Field(None, max_length=255)
    content_type: str | None = None
    content_id: int | None = None
    referrer: str | None = Field(None, max_length=255)
    lang: str | None = Field(None, max_length=8)


@router.post("/track", status_code=status.HTTP_204_NO_CONTENT)
def track(
    payload: TrackPayload,
    request: Request,
    db: DbSession,
    x_visitor_id: str | None = Header(None, alias="X-Visitor-Id"),
):
    """Sahifa ochilishini qayd etish (frontend har marshrut o'zgarganda chaqiradi)."""
    now = datetime.utcnow()
    user_agent = request.headers.get("user-agent", "")

    db.add(
        PageView(
            path=payload.path[:255],
            title=(payload.title or "")[:255] or None,
            content_type=payload.content_type if payload.content_type in CONTENT_TYPES else None,
            content_id=payload.content_id,
            visitor_id=_visitor(x_visitor_id, request),
            ip_hash=hashlib.sha256(client_ip(request).encode()).hexdigest()[:32],
            referrer=(payload.referrer or "")[:255] or None,
            device=_device(user_agent),
            lang=payload.lang,
            day=now.strftime("%Y-%m-%d"),
            created_at=now,
        )
    )
    db.commit()
    return None


class LikeState(BaseModel):
    likes: int
    liked: bool


@router.post("/like/{content_type}/{content_id}", response_model=LikeState)
def toggle_like(
    content_type: str,
    content_id: int,
    request: Request,
    db: DbSession,
    x_visitor_id: str | None = Header(None, alias="X-Visitor-Id"),
):
    """Yoqtirishni qo'yish yoki olib tashlash."""
    if content_type not in ("news", "media"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noma'lum material turi")

    visitor = _visitor(x_visitor_id, request)
    existing = (
        db.query(ContentLike)
        .filter(
            ContentLike.content_type == content_type,
            ContentLike.content_id == content_id,
            ContentLike.visitor_id == visitor,
        )
        .first()
    )

    if existing:
        db.delete(existing)
        liked = False
    else:
        db.add(ContentLike(content_type=content_type, content_id=content_id, visitor_id=visitor))
        liked = True
    db.commit()

    likes = (
        db.query(ContentLike)
        .filter(ContentLike.content_type == content_type, ContentLike.content_id == content_id)
        .count()
    )

    if content_type == "news":
        row = db.query(News).filter(News.id == content_id).first()
        if row:
            row.likes = likes
            db.commit()
    elif content_type == "media":
        db.query(MediaItem).filter(MediaItem.id == content_id).first()

    return LikeState(likes=likes, liked=liked)


@router.get("/like/{content_type}/{content_id}", response_model=LikeState)
def like_state(
    content_type: str,
    content_id: int,
    request: Request,
    db: DbSession,
    x_visitor_id: str | None = Header(None, alias="X-Visitor-Id"),
):
    visitor = _visitor(x_visitor_id, request)
    base = db.query(ContentLike).filter(
        ContentLike.content_type == content_type, ContentLike.content_id == content_id
    )
    return LikeState(likes=base.count(), liked=base.filter(ContentLike.visitor_id == visitor).count() > 0)
