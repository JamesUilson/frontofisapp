"""Sayt kontentini boshqarish — faqat admin va superadmin uchun."""
from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, status
from slugify import slugify

from app.api.deps import ContentUser, DbSession, SettingsEditor, client_ip
from app.models import Announcement, MenuItem, News, SiteSetting, Slide, UsefulLink
from app.schemas.cms import AnnouncementUpsert, NewsUpsert, SlideUpsert
from app.schemas.common import Message, Page as PageSchema
from app.services.logging_service import log_action

router = APIRouter(prefix="/admin/cms", tags=["admin:cms"])

# DIQQAT: ushbu moduldagi endpointlar SAYT KONTENTI administratori (matbuot
# xizmati) va bosh administrator uchun. Hudud administratorlari sayt kontentini
# o'zgartira olmaydi — ular faqat o'z hududidagi xodimlar bilan ishlaydi.


def _unique_slug(db, base: str, current_id: int | None = None) -> str:
    slug = slugify(base)[:200] or "yangilik"
    candidate, index = slug, 2
    while True:
        query = db.query(News).filter(News.slug == candidate)
        if current_id:
            query = query.filter(News.id != current_id)
        if not query.first():
            return candidate
        candidate = f"{slug}-{index}"
        index += 1


# ------------------------------ YANGILIKLAR ------------------------------
@router.get("/news", response_model=PageSchema[dict])
def list_news(db: DbSession, _: ContentUser, page: int = 1, per_page: int = 20, q: str | None = None):
    # Maqolalar «A'zolar maqolalari» bo'limida boshqariladi
    query = db.query(News).filter(News.category != "article")
    if q:
        query = query.filter(News.title_uz.ilike(f"%{q}%"))
    total = query.count()
    rows = query.order_by(News.published_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    items = [
        {
            "id": r.id, "slug": r.slug, "category": r.category, "title_uz": r.title_uz,
            "title_ru": r.title_ru, "title_en": r.title_en, "cover_image": r.cover_image,
            "is_published": r.is_published, "is_featured": r.is_featured, "views": r.views,
            "published_at": r.published_at,
        }
        for r in rows
    ]
    return PageSchema[dict](items=items, total=total, page=page, per_page=per_page,
                            pages=max(1, -(-total // per_page)))


@router.get("/news/{news_id}", response_model=dict)
def news_detail(news_id: int, db: DbSession, _: ContentUser):
    """Tahrirlash uchun to'liq yozuv — uchala tildagi matnlar bilan.

    Ro'yxat faqat qisqa ma'lumot qaytaradi; tahrirlashda esa sarlavha,
    qisqacha matn va to'liq matnning uz/ru/en variantlari kerak bo'ladi.
    """
    item = db.query(News).get(news_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Yangilik topilmadi")

    data = {column.name: getattr(item, column.name) for column in News.__table__.columns}
    for key in ("gallery", "tags"):
        raw = data.get(key)
        try:
            data[key] = json.loads(raw) if raw else []
        except (TypeError, ValueError):
            data[key] = []
    return data


@router.post("/news", response_model=dict, status_code=status.HTTP_201_CREATED)
def create_news(payload: NewsUpsert, db: DbSession, admin: ContentUser):
    data = payload.model_dump()
    gallery, tags = data.pop("gallery", []), data.pop("tags", [])
    if data.get("category") == "article":
        data["category"] = "news"   # maqola bu bo'limda yaratilmaydi
    data["slug"] = _unique_slug(db, payload.slug or payload.title_uz)
    data["published_at"] = payload.published_at or datetime.utcnow()
    item = News(**data, gallery=json.dumps(gallery, ensure_ascii=False),
                tags=json.dumps(tags, ensure_ascii=False), author_id=admin.user_id)
    db.add(item)
    db.commit()
    return {"id": item.id, "slug": item.slug}


@router.put("/news/{news_id}", response_model=Message)
def update_news(news_id: int, payload: NewsUpsert, db: DbSession, _: ContentUser):
    item = db.query(News).get(news_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Yangilik topilmadi")
    data = payload.model_dump(exclude_unset=True)
    if "gallery" in data:
        data["gallery"] = json.dumps(data["gallery"], ensure_ascii=False)
    if "tags" in data:
        data["tags"] = json.dumps(data["tags"], ensure_ascii=False)
    if data.get("slug"):
        data["slug"] = _unique_slug(db, data["slug"], news_id)
    for key, value in data.items():
        setattr(item, key, value)
    db.commit()
    return Message(detail="Yangilik yangilandi")


@router.delete("/news/{news_id}", response_model=Message)
def delete_news(news_id: int, db: DbSession, _: ContentUser):
    item = db.query(News).get(news_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Yangilik topilmadi")
    db.delete(item)
    db.commit()
    return Message(detail="Yangilik o'chirildi")


# ------------------------------ SLAYDLAR ------------------------------
@router.get("/slides", response_model=list[dict])
def list_slides(db: DbSession, _: ContentUser):
    rows = db.query(Slide).order_by(Slide.sort_order, Slide.id).all()
    return [
        {c.name: getattr(r, c.name) for c in Slide.__table__.columns} for r in rows
    ]


@router.post("/slides", response_model=dict, status_code=status.HTTP_201_CREATED)
def create_slide(payload: SlideUpsert, db: DbSession, _: ContentUser):
    item = Slide(**payload.model_dump())
    db.add(item)
    db.commit()
    return {"id": item.id}


@router.put("/slides/{slide_id}", response_model=Message)
def update_slide(slide_id: int, payload: SlideUpsert, db: DbSession, _: ContentUser):
    item = db.query(Slide).get(slide_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Slayd topilmadi")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    return Message(detail="Slayd yangilandi")


@router.delete("/slides/{slide_id}", response_model=Message)
def delete_slide(slide_id: int, db: DbSession, _: ContentUser):
    item = db.query(Slide).get(slide_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Slayd topilmadi")
    db.delete(item)
    db.commit()
    return Message(detail="Slayd o'chirildi")


# ------------------------------ E'LONLAR ------------------------------
@router.get("/announcements", response_model=list[dict])
def list_announcements(db: DbSession, _: ContentUser):
    rows = db.query(Announcement).order_by(Announcement.created_at.desc()).all()
    return [{c.name: getattr(r, c.name) for c in Announcement.__table__.columns} for r in rows]


@router.post("/announcements", response_model=dict, status_code=status.HTTP_201_CREATED)
def create_announcement(payload: AnnouncementUpsert, db: DbSession, admin: ContentUser):
    item = Announcement(**payload.model_dump(), author_id=admin.user_id)
    db.add(item)
    db.commit()
    return {"id": item.id}


@router.put("/announcements/{item_id}", response_model=Message)
def update_announcement(item_id: int, payload: AnnouncementUpsert, db: DbSession, _: ContentUser):
    item = db.query(Announcement).get(item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "E'lon topilmadi")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    return Message(detail="E'lon yangilandi")


@router.delete("/announcements/{item_id}", response_model=Message)
def delete_announcement(item_id: int, db: DbSession, _: ContentUser):
    item = db.query(Announcement).get(item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "E'lon topilmadi")
    db.delete(item)
    db.commit()
    return Message(detail="E'lon o'chirildi")


# ------------------------------ SOZLAMALAR ------------------------------
@router.get("/settings", response_model=dict)
def get_settings(db: DbSession, _: ContentUser):
    return {row.key: row.value for row in db.query(SiteSetting).all()}


@router.put("/settings", response_model=Message)
def update_settings(payload: dict[str, str | None], db: DbSession, editor: SettingsEditor, request: Request):
    existing = {row.key: row for row in db.query(SiteSetting).all()}
    for key, value in payload.items():
        if key in existing:
            existing[key].value = value
        else:
            db.add(SiteSetting(key=key, value=value))
    db.commit()
    log_action(db, editor.user_id, "settings_updated", ", ".join(sorted(payload))[:500], client_ip(request))
    return Message(detail="Sozlamalar saqlandi")


# ------------------------------ MENYU ------------------------------
@router.get("/menu", response_model=list[dict])
def list_menu(db: DbSession, _: ContentUser):
    rows = db.query(MenuItem).order_by(MenuItem.sort_order, MenuItem.id).all()
    return [{c.name: getattr(r, c.name) for c in MenuItem.__table__.columns} for r in rows]


@router.post("/menu", response_model=dict, status_code=status.HTTP_201_CREATED)
def create_menu(payload: dict, db: DbSession, _: ContentUser):
    allowed = {c.name for c in MenuItem.__table__.columns} - {"id", "created_at", "updated_at"}
    item = MenuItem(**{k: v for k, v in payload.items() if k in allowed})
    db.add(item)
    db.commit()
    return {"id": item.id}


@router.put("/menu/{item_id}", response_model=Message)
def update_menu(item_id: int, payload: dict, db: DbSession, _: ContentUser):
    item = db.query(MenuItem).get(item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Menyu bandi topilmadi")
    allowed = {c.name for c in MenuItem.__table__.columns} - {"id", "created_at", "updated_at"}
    for key, value in payload.items():
        if key in allowed:
            setattr(item, key, value)
    db.commit()
    return Message(detail="Menyu yangilandi")


@router.delete("/menu/{item_id}", response_model=Message)
def delete_menu(item_id: int, db: DbSession, _: ContentUser):
    item = db.query(MenuItem).get(item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Menyu bandi topilmadi")
    db.query(MenuItem).filter(MenuItem.parent_id == item_id).delete()
    db.delete(item)
    db.commit()
    return Message(detail="Menyu bandi o'chirildi")


# ------------------------------ FOYDALI HAVOLALAR ------------------------------
@router.get("/links", response_model=list[dict])
def list_links(db: DbSession, _: ContentUser):
    rows = db.query(UsefulLink).order_by(UsefulLink.sort_order, UsefulLink.id).all()
    return [{c.name: getattr(r, c.name) for c in UsefulLink.__table__.columns} for r in rows]


@router.post("/links", response_model=dict, status_code=status.HTTP_201_CREATED)
def create_link(payload: dict, db: DbSession, _: ContentUser):
    item = UsefulLink(
        title=payload.get("title", ""), url=payload.get("url", "#"),
        image=payload.get("image"), sort_order=payload.get("sort_order", 0),
        is_active=payload.get("is_active", True),
    )
    db.add(item)
    db.commit()
    return {"id": item.id}


@router.delete("/links/{item_id}", response_model=Message)
def delete_link(item_id: int, db: DbSession, _: ContentUser):
    item = db.query(UsefulLink).get(item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Havola topilmadi")
    db.delete(item)
    db.commit()
    return Message(detail="Havola o'chirildi")
