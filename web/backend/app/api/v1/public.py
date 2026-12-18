"""Ochiq (avtorizatsiyasiz) API — sayt uchun."""
from __future__ import annotations

import secrets
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_

from app.api.deps import DbSession
from app.models import (
    Announcement,
    ContactMessage,
    Event,
    FrontOffice,
    Member,
    News,
    Page,
    Role,
    Slide,
    UsefulLink,
    User,
)
from app.schemas.cms import (
    AnnouncementOut,
    ContactCreate,
    LandingResponse,
    MenuOut,
    NewsDetail,
    NewsListItem,
    OfficeOut,
    PageOut,
)
from app.schemas.common import CoordinatorOut, Message, Page as PageSchema, RegionOut
from app.services import cms_service as svc, mail_service
from app.services import member_stats
from app.utils.regions import REGIONS, region_order


router = APIRouter(tags=["public"])

# A'zolar maqolalari alohida bo'limda ko'rsatiladi
ARTICLE_CATEGORY = "article"

Lang = Annotated[Literal["uz", "ru", "en"], Query(description="Kontent tili")]


@router.get("/landing", response_model=LandingResponse)
def landing(db: DbSession, lang: Lang = "uz"):
    """Bosh sahifa uchun barcha ma'lumot — bitta so'rovda."""
    published = News.is_published.is_(True)

    featured = (
        db.query(News)
        .filter(published, News.is_featured.is_(True), News.category != ARTICLE_CATEGORY)
        .order_by(News.published_at.desc()).limit(5).all()
    )
    latest = (
        db.query(News).filter(published, News.category == "news")
        .order_by(News.published_at.desc()).limit(9).all()
    )
    events = (
        db.query(News).filter(published, News.category == "events")
        .order_by(News.published_at.desc()).limit(4).all()
    )
    now = datetime.utcnow()
    announcements = (
        db.query(Announcement)
        .filter(
            Announcement.is_active.is_(True),
            Announcement.audience == "public",
            or_(Announcement.starts_at.is_(None), Announcement.starts_at <= now),
            or_(Announcement.ends_at.is_(None), Announcement.ends_at >= now),
        )
        .order_by(Announcement.created_at.desc()).limit(5).all()
    )
    slide_rows = (
        db.query(Slide).filter(Slide.is_active.is_(True))
        .order_by(Slide.sort_order, Slide.id).all()
    )
    link_rows = (
        db.query(UsefulLink).filter(UsefulLink.is_active.is_(True))
        .order_by(UsefulLink.sort_order, UsefulLink.id).all()
    )

    # --- a'zolar, maqolalar, tadbirlar va xarita ma'lumotlari ---
    leadership_rows = (
        db.query(Member)
        .filter(Member.is_active.is_(True), Member.group_type == "leadership")
        .order_by(Member.sort_order, Member.full_name)
        .limit(6)
        .all()
    )
    article_rows = (
        db.query(News)
        .filter(News.is_published.is_(True), News.category == "article")
        .order_by(News.published_at.desc())
        .limit(6)
        .all()
    )
    members_map = {
        row.id: row
        for row in db.query(Member)
        .filter(Member.id.in_([a.author_member_id for a in article_rows if a.author_member_id] or [0]))
        .all()
    }
    event_rows = (
        db.query(Event)
        .filter(Event.is_published.is_(True))
        .order_by(Event.starts_at.desc())
        .limit(12)
        .all()
    )

    # A'zolar — saytda va Telegram botda ro'yxatdan o'tgan yoshlar (koordinatorlar alohida)
    members_by_region = member_stats.members_by_region(db)
    employees_by_region = dict(
        db.query(User.district, func.count(User.id))
        .filter(User.role == "user", User.is_active.is_(True))
        .group_by(User.district)
        .all()
    )
    offices_by_region = dict(
        db.query(FrontOffice.region_code, func.count(FrontOffice.id))
        .filter(FrontOffice.is_active.is_(True))
        .group_by(FrontOffice.region_code)
        .all()
    )

    from app.utils.i18n import pick
    from app.utils.regions import REGIONS, region_order

    return LandingResponse(
        settings=svc.site_settings(db, lang),
        menu=svc.build_menu(db, lang),
        slides=[svc.slide_out(s, lang) for s in slide_rows],
        featured_news=[svc.news_item(n, lang) for n in featured],
        latest_news=[svc.news_item(n, lang) for n in latest],
        events=[svc.news_item(n, lang) for n in events],
        announcements=[svc.announcement_out(a, lang) for a in announcements],
        stats=svc.build_stats(db, lang),
        links=[svc.link_out(link) for link in link_rows],
        offices_count=db.query(func.count(FrontOffice.id))
        .filter(FrontOffice.is_active.is_(True)).scalar() or 0,
        members_count=db.query(func.count(User.id))
        .filter(
            User.role == Role.MEMBER,
            User.is_active.is_(True),
            or_(User.approval_status == "approved", User.approval_status.is_(None)),
        )
        .scalar()
        or 0,
        leadership=[
            {
                "id": row.id,
                "full_name": row.full_name,
                "photo": row.photo,
                "position": pick(row, "position", lang),
                "region_code": row.region_code,
            }
            for row in leadership_rows
        ],
        articles=[
            {
                "id": row.id,
                "slug": row.slug,
                "title": pick(row, "title", lang),
                "excerpt": pick(row, "excerpt", lang),
                "cover_image": row.cover_image,
                "published_at": row.published_at.isoformat() if row.published_at else None,
                "author_name": members_map[row.author_member_id].full_name
                if row.author_member_id in members_map
                else None,
                "author_photo": members_map[row.author_member_id].photo
                if row.author_member_id in members_map
                else None,
            }
            for row in article_rows
        ],
        upcoming_events=[
            {
                "id": row.id,
                "title": pick(row, "title", lang),
                "description": pick(row, "description", lang),
                "location": pick(row, "location", lang),
                "starts_at": row.starts_at.isoformat() if row.starts_at else None,
                "event_type": row.event_type,
            }
            for row in event_rows
        ],
        region_map=[
            {
                "code": region["code"],
                "name": region[lang],
                "members": int(members_by_region.get(region["code"], 0) or 0),
                "employees": int(employees_by_region.get(region["code"], 0) or 0),
                "offices": int(offices_by_region.get(region["code"], 0) or 0),
            }
            for region in REGIONS
        ],
    )


@router.get("/menu", response_model=list[MenuOut])
def menu(db: DbSession, lang: Lang = "uz", location: str = "header"):
    return svc.build_menu(db, lang, location)


@router.get("/news", response_model=PageSchema[NewsListItem])
def news_list(
    db: DbSession,
    lang: Lang = "uz",
    category: str | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(12, ge=1, le=50),
):
    """Yangiliklar ro'yxati.

    A'zolar maqolalari alohida bo'lim (`/articles`) bo'lgani uchun bu yerda
    ko'rsatilmaydi — turkum aniq so'ralgan holatdan tashqari.
    """
    query = db.query(News).filter(News.is_published.is_(True))
    if category:
        query = query.filter(News.category == category)
    else:
        query = query.filter(News.category != ARTICLE_CATEGORY)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(News.title_uz.ilike(like), News.title_ru.ilike(like), News.title_en.ilike(like),
                News.body_uz.ilike(like))
        )
    total = query.count()
    rows = (
        query.order_by(News.published_at.desc())
        .offset((page - 1) * per_page).limit(per_page).all()
    )
    return PageSchema[NewsListItem](
        items=[svc.news_item(n, lang) for n in rows],
        total=total, page=page, per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


@router.get("/news/{slug}", response_model=NewsDetail)
def news_detail(slug: str, db: DbSession, lang: Lang = "uz"):
    item = db.query(News).filter(News.slug == slug, News.is_published.is_(True)).first()
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Yangilik topilmadi")
    item.views = (item.views or 0) + 1
    db.commit()
    return svc.news_detail(item, lang)


@router.get("/announcements", response_model=list[AnnouncementOut])
def announcements(db: DbSession, lang: Lang = "uz", limit: int = Query(20, ge=1, le=100)):
    rows = (
        db.query(Announcement)
        .filter(Announcement.is_active.is_(True), Announcement.audience == "public")
        .order_by(Announcement.created_at.desc()).limit(limit).all()
    )
    return [svc.announcement_out(a, lang) for a in rows]


@router.get("/offices", response_model=list[OfficeOut])
def offices(db: DbSession, lang: Lang = "uz", region_code: str | None = None):
    query = db.query(FrontOffice).filter(FrontOffice.is_active.is_(True))
    if region_code:
        query = query.filter(FrontOffice.region_code == region_code)
    rows = query.order_by(FrontOffice.region_code).all()
    rows.sort(key=lambda row: region_order(row.region_code))
    return [svc.office_out(o, lang) for o in rows]


@router.get("/pages/{slug:path}", response_model=PageOut)
def page_detail(slug: str, db: DbSession, lang: Lang = "uz"):
    item = db.query(Page).filter(Page.slug == slug, Page.is_published.is_(True)).first()
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sahifa topilmadi")
    return svc.page_out(item, lang)


@router.get("/regions", response_model=list[RegionOut])
def regions(lang: Lang = "uz"):
    return [RegionOut(code=r["code"], name=r[lang]) for r in REGIONS]


@router.get("/coordinators", response_model=list[CoordinatorOut])
def coordinators(
    db: DbSession,
    lang: Lang = "uz",
    region_code: str | None = None,
    limit: int = Query(100, ge=1, le=300),
):
    """Koordinatorlar reytingi — ochiq ma'lumot (telefon va pochta ko'rsatilmaydi)."""
    from app.models import Report, Role, UserTask
    from app.services import rating_service
    from app.utils.regions import region_name

    query = db.query(User).filter(
        User.role == Role.USER,
        User.is_active.is_(True),
        # Saytda yashirilganlar ochiq reytingda ko'rinmaydi
        User.is_hidden.isnot(True),
    )
    if region_code:
        query = query.filter(User.district == region_code)
    rows = query.order_by(User.rating.desc(), User.full_name).limit(limit).all()

    ids = [row.user_id for row in rows] or [""]
    reports = dict(
        db.query(Report.user_id, func.count(Report.id))
        .filter(Report.user_id.in_(ids))
        .group_by(Report.user_id)
        .all()
    )
    tasks = dict(
        db.query(UserTask.completed_by, func.count(UserTask.id))
        .filter(UserTask.completed_by.in_(ids), UserTask.status == "completed")
        .group_by(UserTask.completed_by)
        .all()
    )
    from app.services import award_service

    merits = award_service.merit_map(db, ids)

    return [
        CoordinatorOut(
            rank=index,
            user_id=row.user_id,
            full_name=row.full_name or row.user_id,
            position=row.position,
            avatar=row.avatar,
            region_code=row.district,
            region_name=region_name(row.district, lang),
            rating=round(float(row.rating or 0), 2),
            level=rating_service.level_of(float(row.rating or 0)),
            reports_count=int(reports.get(row.user_id, 0) or 0),
            tasks_completed=int(tasks.get(row.user_id, 0) or 0),
            award_count=merits.get(row.user_id, (0, False))[0],
            crowned=merits.get(row.user_id, (0, False))[1],
        )
        for index, row in enumerate(rows, start=1)
    ]


# Murojaatga javob berish muddati (kun)
RECEPTION_SLA_DAYS = 15


@router.post("/reception", response_model=dict, status_code=status.HTTP_201_CREATED)
def create_contact_message(payload: ContactCreate, db: DbSession):
    """Virtual qabulxona — murojaat yuborish.

    Murojaat kelishi bilan tegishli hudud administratorlariga bildirishnoma
    yuboriladi va javob berish muddati belgilanadi — shu tariqa murojaat
    javobsiz qolmaydi.
    """
    from datetime import timedelta

    from app.models import Member, Notification, Role, User

    data = payload.model_dump()
    member_id = data.get("member_id")

    # Koordinator tanlangan bo'lsa, hududni undan aniqlaymiz.
    # Saytdagi «A'zolar» ro'yxati koordinator hisoblaridan yig'iladi, shu
    # sababli avval koordinatorni qidiramiz, keyin rahbariyat kartochkasini.
    coordinator = db.query(User).filter(User.id == member_id).first() if member_id else None
    member = (
        db.query(Member).filter(Member.id == member_id).first()
        if member_id and not coordinator
        else None
    )
    target_name = (coordinator.full_name if coordinator else None) or (
        member.full_name if member else None
    )
    region_code = (
        data.get("region_code")
        or (coordinator.district if coordinator else None)
        or (member.region_code if member else None)
    )
    data["region_code"] = region_code

    ticket = f"M-{datetime.utcnow():%Y%m%d}-{secrets.token_hex(3).upper()}"
    message = ContactMessage(
        ticket=ticket,
        **data,
        # Murojaat aynan shu koordinatorga biriktiriladi — kabinetida ko'radi
        assigned_to=coordinator.user_id if coordinator else None,
        due_at=datetime.utcnow() + timedelta(days=RECEPTION_SLA_DAYS),
    )
    db.add(message)
    db.commit()

    # Kimga xabar ketadi:
    #   • aniq koordinator tanlangan bo'lsa — faqat o'shanga (u javob beradi)
    #   • tanlanmagan bo'lsa — matbuot (kontent) koordinatori va bosh
    #     administratorga; barcha hudud administratorlariga tarqatilmaydi
    if coordinator:
        recipients: list[User] = [coordinator]
    else:
        recipients = (
            db.query(User)
            .filter(
                User.role.in_((Role.CONTENT, Role.SUPERADMIN)),
                User.is_active.is_(True),
            )
            .all()
        )
    if not recipients:
        recipients = db.query(User).filter(User.role == Role.SUPERADMIN).all()

    seen: set[str] = set()
    for person in recipients:
        if person.user_id in seen:
            continue
        seen.add(person.user_id)
        # Koordinator kabinetdagi bo'limga, administrator — admin panelga tushadi
        link = (
            "/cabinet/reception"
            if person.role in (Role.USER, Role.MEMBER)
            else "/admin/reception"
        )
        db.add(
            Notification(
                user_id=person.user_id,
                title="Yangi murojaat",
                body=f"{ticket} · {payload.subject[:80]}"
                + (f" · {target_name}ga" if target_name else ""),
                type="warning",
                link=link,
            )
        )
    db.commit()

    # Fuqaroga «qabul qilindi» xati (pochta ko'rsatilgan va SMTP sozlangan bo'lsa)
    mail_service.reception_received(payload.email, payload.full_name, ticket, payload.subject)

    return {
        "ticket": ticket,
        "detail": f"Murojaatingiz qabul qilindi. Javob {RECEPTION_SLA_DAYS} kun ichida beriladi.",
    }


@router.get("/reception/{ticket}", response_model=dict)
def track_contact_message(ticket: str, db: DbSession):
    item = db.query(ContactMessage).filter(ContactMessage.ticket == ticket.strip().upper()).first()
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Murojaat topilmadi")
    return {
        "ticket": item.ticket,
        "status": item.status,
        "subject": item.subject,
        "answer": item.answer,
        "created_at": item.created_at,
        "answered_at": item.answered_at,
    }


@router.get("/health", response_model=Message)
def health():
    return Message(detail="ok")
