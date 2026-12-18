"""Sayt kontentini boshqarish — matbuot xizmati (content) va bosh administrator.

Barcha bo'limlar uchun bir xil CRUD naqshi ishlatiladi: ro'yxat, yaratish,
tahrirlash, o'chirish. Matnlar uch tilda (uz/ru/en) saqlanadi.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Sequence

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import or_
from pydantic import BaseModel
from slugify import slugify

from app.api.deps import ContentUser, DbSession, client_ip
from app.db.session import Base
from app.models import Document, Event, Faq, MediaItem, Member, News, Page, Promo, Slide, UsefulLink
from app.schemas.common import Message, Page as PageSchema
from app.schemas.cms import SlideUpsert
from app.schemas.content import (
    DocumentUpsert,
    LinkUpsert,
    PromoUpsert,
    EventUpsert,
    FaqUpsert,
    MediaUpsert,
    MemberUpsert,
    PageUpsert,
)
from app.services.logging_service import log_action

router = APIRouter(prefix="/admin/content", tags=["admin:content"])

JSON_FIELDS = {"images", "gallery", "tags"}


def _to_dict(row: Base) -> dict[str, Any]:
    data = {column.name: getattr(row, column.name) for column in row.__table__.columns}
    for field in JSON_FIELDS:
        if field in data and isinstance(data[field], str):
            try:
                data[field] = json.loads(data[field])
            except (json.JSONDecodeError, TypeError):
                data[field] = []
    return data


def _apply(row: Base, payload: BaseModel) -> None:
    for key, value in payload.model_dump(exclude_unset=True).items():
        if key in JSON_FIELDS and isinstance(value, list):
            value = json.dumps(value, ensure_ascii=False)
        setattr(row, key, value)


def crud(
    name: str,
    model: type,
    schema: type[BaseModel],
    order_by: Sequence[Any],
    search_fields: Sequence[Any] = (),
    fixed: dict | None = None,
    exclude: dict | None = None,
) -> None:
    """Bitta model uchun to'liq CRUD endpointlar to'plamini ro'yxatdan o'tkazadi.

    Marshrutlar `add_api_route` orqali qo'shiladi va annotatsiyalar qo'lda
    belgilanadi — shu tariqa `schema` yopilma (closure) o'zgaruvchisi bo'lsa ham
    FastAPI so'rov tanasini to'g'ri o'qiydi.
    """

    def _list(db, _, q=None, page=1, per_page=50):  # noqa: ANN001, ANN202
        query = db.query(model)
        # Bir jadvaldan bir nechta bo'lim yasash uchun (masalan hujjatlar va
        # tarqatma materiallar bitta `cms_documents` jadvalida turadi)
        for field, value in (fixed or {}).items():
            query = query.filter(getattr(model, field) == value)
        for field, value in (exclude or {}).items():
            column = getattr(model, field)
            query = query.filter(or_(column != value, column.is_(None)))
        if q and search_fields:
            like = f"%{q.strip()}%"
            query = query.filter(or_(*[field.ilike(like) for field in search_fields]))
        total = query.count()
        rows = query.order_by(*order_by).offset((page - 1) * per_page).limit(per_page).all()
        return PageSchema[dict](
            items=[_to_dict(row) for row in rows],
            total=total,
            page=page,
            per_page=per_page,
            pages=max(1, -(-total // per_page)),
        )

    _list.__annotations__ = {
        "db": DbSession,
        "_": ContentUser,
        "q": str | None,
        "page": int,
        "per_page": int,
    }

    def _create(payload, db, admin, request):  # noqa: ANN001, ANN202
        row = model()
        _apply(row, payload)
        for field, value in (fixed or {}).items():
            setattr(row, field, value)
        db.add(row)
        db.commit()
        db.refresh(row)
        log_action(db, admin.user_id, f"{name}_created", str(row.id), client_ip(request))
        return _to_dict(row)

    _create.__annotations__ = {"payload": schema, "db": DbSession, "admin": ContentUser, "request": Request}

    def _update(item_id, payload, db, admin, request):  # noqa: ANN001, ANN202
        row = db.query(model).filter(model.id == item_id).first()
        if not row:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Yozuv topilmadi")
        _apply(row, payload)
        for field, value in (fixed or {}).items():
            setattr(row, field, value)
        db.commit()
        db.refresh(row)
        log_action(db, admin.user_id, f"{name}_updated", str(item_id), client_ip(request))
        return _to_dict(row)

    _update.__annotations__ = {
        "item_id": int,
        "payload": schema,
        "db": DbSession,
        "admin": ContentUser,
        "request": Request,
    }

    def _delete(item_id, db, admin, request):  # noqa: ANN001, ANN202
        row = db.query(model).filter(model.id == item_id).first()
        if not row:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Yozuv topilmadi")
        db.delete(row)
        db.commit()
        log_action(db, admin.user_id, f"{name}_deleted", str(item_id), client_ip(request))
        return Message(detail="O'chirildi")

    _delete.__annotations__ = {"item_id": int, "db": DbSession, "admin": ContentUser, "request": Request}

    def _bulk(payload, db, admin, request):  # noqa: ANN001, ANN202
        ids = [int(item) for item in payload.get("ids", [])]
        action = str(payload.get("action", "delete"))
        rows = db.query(model).filter(model.id.in_(ids)).all()

        for row in rows:
            if action == "delete":
                db.delete(row)
            elif action in ("publish", "activate"):
                if hasattr(row, "is_published"):
                    row.is_published = True
                if hasattr(row, "is_active"):
                    row.is_active = True
            elif action in ("unpublish", "deactivate"):
                if hasattr(row, "is_published"):
                    row.is_published = False
                if hasattr(row, "is_active"):
                    row.is_active = False
        db.commit()
        log_action(db, admin.user_id, f"bulk_{name}_{action}", f"{len(rows)} ta", client_ip(request))
        return Message(detail=f"{len(rows)} ta yozuv o'zgartirildi")

    _bulk.__annotations__ = {"payload": dict, "db": DbSession, "admin": ContentUser, "request": Request}

    router.add_api_route(f"/{name}", _list, methods=["GET"], response_model=PageSchema[dict], name=f"list_{name}")
    router.add_api_route(
        f"/{name}", _create, methods=["POST"], response_model=dict,
        status_code=status.HTTP_201_CREATED, name=f"create_{name}",
    )
    router.add_api_route(f"/{name}/bulk", _bulk, methods=["POST"], response_model=Message, name=f"bulk_{name}")
    router.add_api_route(f"/{name}/{{item_id}}", _update, methods=["PUT"], response_model=dict, name=f"update_{name}")
    router.add_api_route(f"/{name}/{{item_id}}", _delete, methods=["DELETE"], response_model=Message, name=f"delete_{name}")


crud(
    "documents", Document, DocumentUpsert,
    (Document.sort_order, Document.id.desc()), (Document.title_uz,),
    exclude={"doc_type": "material"},          # tarqatma materiallar alohida bo'limda
)
crud(
    "materials", Document, DocumentUpsert,
    (Document.sort_order, Document.id.desc()), (Document.title_uz,),
    fixed={"doc_type": "material"},            # bo'limga tushgan har bir yozuv — material
)
crud("media", MediaItem, MediaUpsert, (MediaItem.published_at.desc(),), (MediaItem.title_uz,))
crud("faq", Faq, FaqUpsert, (Faq.sort_order, Faq.id), (Faq.question_uz,))
crud("members", Member, MemberUpsert, (Member.sort_order, Member.full_name), (Member.full_name,))
crud("events", Event, EventUpsert, (Event.starts_at.desc(),), (Event.title_uz,))
crud("pages", Page, PageUpsert, (Page.slug,), (Page.title_uz,))
crud("slides", Slide, SlideUpsert, (Slide.sort_order, Slide.id), (Slide.title_uz,))
crud("links", UsefulLink, LinkUpsert, (UsefulLink.sort_order, UsefulLink.id), (UsefulLink.title,))
crud("promo", Promo, PromoUpsert, (Promo.sort_order, Promo.id), (Promo.title_uz,))


# ------------------------------------------------------------ a'zo maqolalari
class ArticleUpsert(BaseModel):
    title_uz: str
    title_ru: str | None = None
    title_en: str | None = None
    excerpt_uz: str | None = None
    excerpt_ru: str | None = None
    excerpt_en: str | None = None
    body_uz: str | None = None
    body_ru: str | None = None
    body_en: str | None = None
    cover_image: str | None = None
    file_path: str | None = None
    file_name: str | None = None
    author_member_id: int | None = None
    #: Maqola muallifi — koordinator hisobi (users.user_id)
    author_user_id: str | None = None
    is_published: bool = True
    published_at: datetime | None = None


@router.get("/articles", response_model=PageSchema[dict])
def list_articles(db: DbSession, _: ContentUser, page: int = Query(1, ge=1), per_page: int = Query(50, ge=1, le=200)):
    query = db.query(News).filter(News.category == "article")
    total = query.count()
    rows = query.order_by(News.published_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    return PageSchema[dict](
        items=[_to_dict(row) for row in rows],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


@router.post("/articles", response_model=dict, status_code=status.HTTP_201_CREATED)
def create_article(payload: ArticleUpsert, db: DbSession, admin: ContentUser):
    base = slugify(payload.title_uz)[:200] or "maqola"
    slug, index = base, 2
    while db.query(News).filter(News.slug == slug).first():
        slug = f"{base}-{index}"
        index += 1

    row = News(
        **payload.model_dump(exclude={"published_at"}),
        slug=slug,
        category="article",
        published_at=payload.published_at or datetime.utcnow(),
        author_id=admin.user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_dict(row)


@router.put("/articles/{article_id}", response_model=dict)
def update_article(article_id: int, payload: ArticleUpsert, db: DbSession, _: ContentUser):
    row = db.query(News).filter(News.id == article_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Maqola topilmadi")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return _to_dict(row)


@router.delete("/articles/{article_id}", response_model=Message)
def delete_article(article_id: int, db: DbSession, _: ContentUser):
    row = db.query(News).filter(News.id == article_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Maqola topilmadi")
    db.delete(row)
    db.commit()
    return Message(detail="Maqola o'chirildi")
