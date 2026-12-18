"""Sayt bo'limlari uchun ochiq API: hujjatlar, media, FAQ, a'zolar, tadbirlar, maqolalar."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_

from app.api.deps import DbSession, OptionalUser
from app.models import (
    Document,
    Promo,
    Event,
    Faq,
    FrontOffice,
    MediaItem,
    Member,
    News,
    Role,
    User,
)
from app.schemas.common import Page as PageSchema
from app.schemas.content import (
    ArticleOut,
    PromoOut,
    DocumentOut,
    EventOut,
    FaqOut,
    MediaOut,
    MemberOut,
    RegionMapItem,
)
from app.utils.i18n import pick
from app.services import member_stats
from app.utils.regions import REGIONS, region_name


router = APIRouter(tags=["public:content"])

Lang = Annotated[Literal["uz", "ru", "en"], Query(description="Kontent tili")]


def _json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        value = json.loads(raw)
        return [str(item) for item in value] if isinstance(value, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


# ------------------------------------------------------------------ hujjatlar
#: Rasm sifatida ko'rsatish mumkin bo'lgan kengaytmalar
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif")


def _document_cover(row) -> str | None:
    """Flayer muqovasi: alohida yuklangan rasm yoki faylning o'zi."""
    if getattr(row, "cover_image", None):
        return row.cover_image
    path = (row.file_path or "").lower()
    if path.endswith(IMAGE_EXTENSIONS):
        return row.file_path
    return None


@router.get("/documents", response_model=list[DocumentOut])
def documents(db: DbSession, lang: Lang = "uz", doc_type: str | None = None, q: str | None = None):
    query = db.query(Document).filter(Document.is_published.is_(True))
    if doc_type:
        query = query.filter(Document.doc_type == doc_type)
    else:
        # Tarqatma materiallar alohida bo'limda ko'rsatiladi
        query = query.filter(
            or_(Document.doc_type != "material", Document.doc_type.is_(None))
        )
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(Document.title_uz.ilike(like), Document.title_ru.ilike(like)))

    rows = query.order_by(Document.sort_order, Document.adopted_date.desc()).all()
    return [
        DocumentOut(
            id=row.id,
            doc_type=row.doc_type,
            number=row.number,
            adopted_date=row.adopted_date,
            title=pick(row, "title", lang),
            description=pick(row, "description", lang),
            file_path=row.file_path,
            external_url=row.external_url,
            cover_image=_document_cover(row),
        )
        for row in rows
    ]


# ---------------------------------------------------------------------- media
@router.get("/media", response_model=PageSchema[MediaOut])
def media(
    db: DbSession,
    lang: Lang = "uz",
    kind: str = Query("photo", pattern="^(photo|video)$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(12, ge=1, le=48),
):
    query = db.query(MediaItem).filter(MediaItem.is_published.is_(True), MediaItem.kind == kind)
    total = query.count()
    rows = (
        query.order_by(MediaItem.published_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return PageSchema[MediaOut](
        items=[
            MediaOut(
                id=row.id,
                kind=row.kind,
                title=pick(row, "title", lang),
                cover=row.cover,
                images=_json_list(row.images),
                video_url=row.video_url,
                published_at=row.published_at,
                views=row.views or 0,
            )
            for row in rows
        ],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


@router.get("/media/{media_id}", response_model=MediaOut)
def media_detail(media_id: int, db: DbSession, lang: Lang = "uz"):
    row = db.query(MediaItem).filter(MediaItem.id == media_id, MediaItem.is_published.is_(True)).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Material topilmadi")
    row.views = (row.views or 0) + 1
    db.commit()
    return MediaOut(
        id=row.id,
        kind=row.kind,
        title=pick(row, "title", lang),
        cover=row.cover,
        images=_json_list(row.images),
        video_url=row.video_url,
        published_at=row.published_at,
        views=row.views,
    )


# ------------------------------------------------------------------------ FAQ
@router.get("/faq", response_model=list[FaqOut])
def faq(db: DbSession, lang: Lang = "uz", category: str | None = None):
    query = db.query(Faq).filter(Faq.is_published.is_(True))
    if category:
        query = query.filter(Faq.category == category)
    rows = query.order_by(Faq.sort_order, Faq.id).all()
    return [
        FaqOut(
            id=row.id,
            category=row.category,
            question=pick(row, "question", lang),
            answer=pick(row, "answer", lang),
        )
        for row in rows
    ]


# --------------------------------------------------------------------- a'zolar
def can_see_phone(viewer, member: Member) -> bool:
    """A'zoning telefon raqami kimga ko'rinadi.

      • bosh administrator — hammaga
      • respublika koordinatori — o'ziga biriktirilgan hududlardagi a'zolarga
      • hudud administratori va hududiy koordinator — o'z hududidagi a'zolarga
    """
    if member.phone_public:
        return True          # rahbariyat kabi ochiq ko'rsatiladigan raqamlar
    if viewer is None:
        return False
    if viewer.role == Role.SUPERADMIN:
        return True
    if not member.region_code:
        return False
    if viewer.role == Role.REPUBLIC:
        return member.region_code in viewer.supervised_codes
    if viewer.role in (Role.ADMIN, Role.USER):
        return bool(viewer.district) and viewer.district == member.region_code
    return False


def _member_out(row: Member, lang: str, viewer=None, articles_count: int = 0) -> MemberOut:
    return MemberOut(
        id=row.id,
        full_name=row.full_name,
        photo=row.photo,
        position=pick(row, "position", lang),
        bio=pick(row, "bio", lang),
        region_code=row.region_code,
        region_name=region_name(row.region_code, lang),
        committee=row.committee,
        faction=row.faction,
        group_type=row.group_type,
        email=row.email,
        phone=row.phone if can_see_phone(viewer, row) else None,
        phone_visible=bool(row.phone) and can_see_phone(viewer, row),
        phone_public=bool(row.phone_public),
        telegram=row.telegram,
        reception_hours=row.reception_hours_uz,
        articles_count=articles_count,
    )


@router.get("/members", response_model=list[MemberOut])
def members(
    db: DbSession,
    viewer: OptionalUser = None,
    lang: Lang = "uz",
    region_code: str | None = None,
    group_type: str | None = None,
    faction: str | None = None,
    committee: str | None = None,
    q: str | None = None,
):
    """Saytdagi a'zolar bo'limi — **koordinatorlar** ro'yxati.

    Bu yerda hududlarda rasman ishlayotgan koordinatorlar ko'rsatiladi.
    Telegram orqali ro'yxatdan o'tgan a'zolar bu ro'yxatga tushmaydi —
    ular a'zo sifatida ishlaydi va reytingi orqali koordinatorlikka
    ko'tarilgandagina saytda paydo bo'ladi.
    """
    if group_type == "leadership":
        return _cms_members(db, viewer, lang, region_code, group_type, faction, committee, q)

    if group_type == "republic":
        # Respublika tarkibi — hududga biriktirilmagan («00») koordinatorlar
        rows = (
            db.query(User)
            .filter(
                # Nazorat organi vakili va kurator ommaviy ro'yxatda ko'rinmaydi;
                # respublika HR ko'rinadi
                User.role.in_((Role.REPUBLIC, Role.CONTENT, Role.SUPERADMIN, Role.HR_HEAD)),
                User.is_active.is_(True),
                or_(User.is_hidden.is_(False), User.is_hidden.is_(None)),
                or_(User.is_frozen.is_(False), User.is_frozen.is_(None)),
                or_(User.approval_status == "approved", User.approval_status.is_(None)),
            )
            .order_by(_order_rank(), User.role, User.full_name)
            .all()
        )
        if q:
            needle = q.strip().lower()
            rows = [row for row in rows if needle in (row.full_name or "").lower()]

        counts = dict(
            db.query(News.author_user_id, func.count(News.id))
            .filter(
                News.author_user_id.in_([row.user_id for row in rows] or [""]),
                News.is_published.is_(True),
            )
            .group_by(News.author_user_id)
            .all()
        )
        return [
            _coordinator_out(row, lang, viewer, int(counts.get(row.user_id, 0) or 0))
            for row in rows
        ]

    # Hududlarda ishlaydiganlar: hudud administratori (bosh koordinator) va
    # koordinatorlar. Ro'yxat boshida hudud administratori turadi.
    query = db.query(User).filter(
        # Viloyat HR ham hudud ro'yxatida ko'rinadi
        User.role.in_((Role.ADMIN, Role.USER, Role.HR)),
        User.is_active.is_(True),
        or_(User.is_hidden.is_(False), User.is_hidden.is_(None)),
        or_(User.is_frozen.is_(False), User.is_frozen.is_(None)),
        or_(User.approval_status == "approved", User.approval_status.is_(None)),
    )
    if region_code:
        query = query.filter(User.district == region_code)
    if q:
        query = query.filter(User.full_name.ilike(f"%{q.strip()}%"))

    # Tartib raqami — admin paneldan qo'yiladi (0 bo'lsa reyting bo'yicha)
    rows = query.order_by(_role_rank(), _order_rank(), User.rating.desc(), User.full_name).all()
    counts = dict(
        db.query(News.author_user_id, func.count(News.id))
        .filter(
            News.author_user_id.in_([row.user_id for row in rows] or [""]),
            News.is_published.is_(True),
        )
        .group_by(News.author_user_id)
        .all()
    )
    return [
        _coordinator_out(row, lang, viewer, int(counts.get(row.user_id, 0) or 0)) for row in rows
    ]


@router.get("/members/{member_id}", response_model=MemberOut)
def member_detail(member_id: int, db: DbSession, viewer: OptionalUser = None, lang: Lang = "uz"):
    """Koordinator sahifasi (a'zolar bo'limidagi kartochka ichi)."""
    # Respublika tarkibi (respublika koordinatori, matbuot xizmati) ham
    # shu yerdan ochiladi — ilgari ular «ma'lumot yo'q» berardi
    row = (
        db.query(User)
        .filter(
            User.id == member_id,
            User.role.in_(
                (Role.ADMIN, Role.USER, Role.REPUBLIC, Role.CONTENT, Role.SUPERADMIN, Role.HR_HEAD, Role.HR)
            ),
        )
        .first()
    )
    if row and row.is_public:
        count = (
            db.query(func.count(News.id))
            .filter(News.author_user_id == row.user_id, News.is_published.is_(True))
            .scalar()
            or 0
        )
        return _coordinator_out(row, lang, viewer, int(count))

    # Rahbariyat kartochkalari CMS jadvalidan olinadi
    member = db.query(Member).filter(Member.id == member_id, Member.is_active.is_(True)).first()
    if not member:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topilmadi")
    count = (
        db.query(func.count(News.id))
        .filter(News.author_member_id == member.id, News.is_published.is_(True))
        .scalar()
        or 0
    )
    return _member_out(member, lang, viewer, int(count))


def _cms_members(db, viewer, lang, region_code, group_type, faction, committee, q):
    """Rahbariyat va CMS orqali kiritilgan kartochkalar."""
    query = db.query(Member).filter(Member.is_active.is_(True))
    if region_code:
        query = query.filter(Member.region_code == region_code)
    if group_type:
        query = query.filter(Member.group_type == group_type)
    if faction:
        query = query.filter(Member.faction == faction)
    if committee:
        query = query.filter(Member.committee == committee)
    if q:
        query = query.filter(Member.full_name.ilike(f"%{q.strip()}%"))

    rows = query.order_by(Member.sort_order, Member.full_name).all()
    counts = dict(
        db.query(News.author_member_id, func.count(News.id))
        .filter(
            News.author_member_id.in_([row.id for row in rows] or [0]),
            News.is_published.is_(True),
        )
        .group_by(News.author_member_id)
        .all()
    )
    return [_member_out(row, lang, viewer, int(counts.get(row.id, 0) or 0)) for row in rows]


def _role_rank():
    """Rol bo'yicha saralash: hudud administratori ro'yxat boshida turadi."""
    from sqlalchemy import case

    return case((User.role == Role.ADMIN, 0), (User.role == Role.HR, 1), else_=2)


def _order_rank():
    """Tartib raqami bo'yicha saralash.

    0 (yoki bo'sh) — «tartib qo'yilmagan» degani, ular ro'yxat oxirida
    turadi. 1 — birinchi o'rin.
    """
    from sqlalchemy import case

    return case((User.sort_order > 0, User.sort_order), else_=9999)


def _coordinator_out(row: User, lang: str, viewer=None, articles_count: int = 0) -> MemberOut:
    """Koordinator hisobidan ochiq kartochka yasaydi."""
    show_phone = bool(viewer) and (
        viewer.role == Role.SUPERADMIN
        or (viewer.role == Role.REPUBLIC and row.district in viewer.supervised_codes)
        or (viewer.role in (Role.ADMIN, Role.USER) and viewer.district == row.district)
    )
    #: Respublika koordinatori qaysi hududlarga mas'ul
    supervised = [region_name(code, lang) for code in row.supervised_codes] if row.supervised_regions else []

    default_position = {
        Role.REPUBLIC: "Respublika koordinatori",
        Role.CONTENT: "Matbuot xizmati koordinatori",
        Role.SUPERADMIN: "Bosh koordinator",
        Role.ADMIN: "Hudud administratori",
        Role.HR_HEAD: "Kadrlar bo'yicha mutaxassis (HR)",
        Role.HR: "Viloyat kadrlar mutaxassisi (HR)",
    }.get(row.role, "Koordinator")

    return MemberOut(
        id=row.id,
        full_name=row.full_name or row.user_id,
        photo=row.avatar,
        position=row.position or default_position,
        supervised=supervised,
        bio=None,
        region_code=row.district,
        region_name=region_name(row.district, lang),
        committee=row.organization,
        faction=None,
        group_type="republic" if row.role in Role.REPUBLIC_ROLES else "coordinator",
        # Shaxsiy email va Telegram ham telefon kabi faqat mas'ul
        # koordinatorlarga ko'rinadi — ochiq ro'yxatdan yig'ib olinmasin
        email=row.email if show_phone else None,
        phone=row.phone if show_phone else None,
        phone_visible=bool(row.phone) and show_phone,
        phone_public=False,
        telegram=row.telegram if show_phone else None,
        reception_hours=None,
        articles_count=articles_count,
    )


@router.get("/regions/map", response_model=list[RegionMapItem])
def region_map(db: DbSession, lang: Lang = "uz"):
    """Interaktiv xarita uchun hududlar kesimidagi raqamlar."""
    # A'zolar — saytda va Telegram botda ro'yxatdan o'tgan yoshlar (koordinatorlar alohida)
    members_by_region = member_stats.members_by_region(db)
    offices_by_region = dict(
        db.query(FrontOffice.region_code, func.count(FrontOffice.id))
        .filter(FrontOffice.is_active.is_(True))
        .group_by(FrontOffice.region_code)
        .all()
    )
    employees_by_region = dict(
        db.query(User.district, func.count(User.id))
        .filter(User.role == "user", User.is_active.is_(True))
        .group_by(User.district)
        .all()
    )

    return [
        RegionMapItem(
            code=region["code"],
            name=region[lang],
            members=int(members_by_region.get(region["code"], 0) or 0),
            offices=int(offices_by_region.get(region["code"], 0) or 0),
            employees=int(employees_by_region.get(region["code"], 0) or 0),
        )
        for region in REGIONS
    ]


# ------------------------------------------------------------------- tadbirlar
def _event_out(row: Event, lang: str) -> EventOut:
    return EventOut(
        id=row.id,
        title=pick(row, "title", lang),
        description=pick(row, "description", lang),
        location=pick(row, "location", lang),
        starts_at=row.starts_at,
        ends_at=row.ends_at,
        cover=row.cover,
        region_code=row.region_code,
        event_type=row.event_type,
    )


@router.get("/events", response_model=list[EventOut])
def events(
    db: DbSession,
    lang: Lang = "uz",
    month: str | None = Query(None, description="YYYY-MM"),
    upcoming: bool = False,
    limit: int = Query(30, ge=1, le=200),
):
    query = db.query(Event).filter(Event.is_published.is_(True))
    if month:
        # Oy bo'yicha filtr — sana oralig'i orqali (SQLite va PostgreSQL'da bir xil ishlaydi)
        try:
            year, month_number = (int(part) for part in month.split("-"))
            start = datetime(year, month_number, 1)
            end = datetime(year + (month_number == 12), (month_number % 12) + 1, 1)
            query = query.filter(Event.starts_at >= start, Event.starts_at < end)
        except (ValueError, TypeError):
            pass
    if upcoming:
        query = query.filter(Event.starts_at >= datetime.utcnow())

    rows = query.order_by(Event.starts_at.desc() if not upcoming else Event.starts_at).limit(limit).all()
    from app.api.v1.event_registration import registration_flags

    flags = registration_flags(db, [row.id for row in rows])
    out = []
    for row in rows:
        item = _event_out(row, lang)
        item.registration_open = flags.get(row.id, False)
        out.append(item)
    return out


@router.get("/events/{event_id}", response_model=EventOut)
def event_detail(event_id: int, db: DbSession, lang: Lang = "uz"):
    row = db.query(Event).filter(Event.id == event_id, Event.is_published.is_(True)).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    from app.api.v1.event_registration import registration_flags

    item = _event_out(row, lang)
    item.registration_open = registration_flags(db, [row.id]).get(row.id, False)
    return item


# -------------------------------------------------------------- a'zo maqolalari
@router.get("/articles", response_model=PageSchema[ArticleOut])
def articles(
    db: DbSession,
    lang: Lang = "uz",
    member_id: int | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(9, ge=1, le=48),
):
    query = db.query(News).filter(News.is_published.is_(True), News.category == "article")
    if member_id:
        # `member_id` — kartochka identifikatori: koordinator hisobi yoki CMS a'zosi
        coordinator = (
            db.query(User)
            .filter(User.id == member_id, User.role.in_((Role.ADMIN, Role.USER)))
            .first()
        )
        if coordinator:
            query = query.filter(News.author_user_id == coordinator.user_id)
        else:
            query = query.filter(News.author_member_id == member_id)

    total = query.count()
    rows = (
        query.order_by(News.published_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    )
    authors = {
        row.id: row
        for row in db.query(Member)
        .filter(Member.id.in_([r.author_member_id for r in rows if r.author_member_id] or [0]))
        .all()
    }
    # Koordinator-mualliflar (users jadvali)
    coord_authors = {
        row.user_id: row
        for row in db.query(User)
        .filter(User.user_id.in_([r.author_user_id for r in rows if r.author_user_id] or [""]))
        .all()
    }

    def _author(row: News) -> tuple[str | None, str | None, str | None]:
        """Maqola muallifi: avval koordinator hisobi, keyin CMS kartochkasi."""
        coord = coord_authors.get(row.author_user_id or "")
        if coord and not coord.is_frozen:
            return coord.full_name, coord.avatar, coord.position or "Koordinator"
        card = authors.get(row.author_member_id)
        if card:
            return card.full_name, card.photo, pick(card, "position", lang)
        return None, None, None

    return PageSchema[ArticleOut](
        items=[
            ArticleOut(
                id=row.id,
                slug=row.slug,
                title=pick(row, "title", lang),
                excerpt=pick(row, "excerpt", lang),
                cover_image=row.cover_image,
                published_at=row.published_at,
                views=row.views or 0,
                likes=row.likes or 0,
                has_file=bool(row.file_path),
                author_name=_author(row)[0],
                author_photo=_author(row)[1],
                author_position=_author(row)[2],
            )
            for row in rows
        ],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


# --------------------------------------------------------------- reklama oynasi
@router.get("/promo", response_model=PromoOut | None)
def promo(db: DbSession, lang: Lang = "uz"):
    """Saytga kirganda ko'rsatiladigan faol e'lon (bo'lmasa — null)."""
    now = datetime.utcnow()
    row = (
        db.query(Promo)
        .filter(
            Promo.is_active.is_(True),
            or_(Promo.starts_at.is_(None), Promo.starts_at <= now),
            or_(Promo.ends_at.is_(None), Promo.ends_at >= now),
        )
        .order_by(Promo.sort_order, Promo.id.desc())
        .first()
    )
    if not row:
        return None

    return PromoOut(
        id=row.id,
        title=pick(row, "title", lang),
        body=pick(row, "body", lang),
        image=row.image,
        button_text=pick(row, "button_text", lang),
        button_url=row.button_url,
        frequency_days=row.frequency_days or 7,
        delay_seconds=row.delay_seconds or 2,
    )
