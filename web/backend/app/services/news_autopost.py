"""E'lonlarni saytning «Yangiliklar» bo'limiga avtomatik chiqarish.

Bir xil e'lon (masalan, bir oyning eng faol koordinatorlari) qayta e'lon
qilinsa — yangi yangilik yaratilmaydi, mavjudi yangilanadi (slug bo'yicha).
"""
from __future__ import annotations

import html
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import News


def upsert(
    db: Session,
    *,
    slug: str,
    title: str,
    excerpt: str,
    body_html: str,
    author_id: str | None,
    cover_image: str | None = None,
    region_code: str | None = None,
    tags: str = "e'lon",
) -> News:
    row = db.query(News).filter(News.slug == slug).first()
    if row is None:
        row = News(slug=slug, category="news", published_at=datetime.utcnow(), author_id=author_id)
        db.add(row)
    row.title_uz = title[:500]
    row.excerpt_uz = excerpt
    row.body_uz = body_html
    if cover_image:
        row.cover_image = cover_image
    row.region_code = region_code
    row.tags = tags
    row.is_published = True
    db.commit()
    db.refresh(row)
    return row


def unpublish(db: Session, slug: str) -> None:
    row = db.query(News).filter(News.slug == slug).first()
    if row is not None:
        row.is_published = False
        db.commit()


def people_list_html(intro: str, people: list[tuple[str, str | None]], outro: str = "") -> str:
    """Kirish matni + tartiblangan ro'yxat (ism — hudud) + yakun."""
    items = "".join(
        f"<li><strong>{html.escape(name)}</strong>{(' — ' + html.escape(region)) if region else ''}</li>"
        for name, region in people
    )
    parts = [f"<p>{html.escape(intro)}</p>", f"<ol>{items}</ol>"]
    if outro:
        parts.append(f"<p>{html.escape(outro)}</p>")
    return "".join(parts)
