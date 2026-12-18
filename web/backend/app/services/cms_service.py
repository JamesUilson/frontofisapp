"""CMS modellarini tanlangan tilga moslab chiqarish."""
from __future__ import annotations

import json

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import (
    Announcement,
    FrontOffice,
    MenuItem,
    News,
    Page,
    Report,
    SiteSetting,
    SiteStat,
    Slide,
    UsefulLink,
    User,
    UserTask,
)
from app.schemas.cms import (
    AnnouncementOut,
    LinkOut,
    MenuOut,
    NewsDetail,
    NewsListItem,
    OfficeOut,
    PageOut,
    SlideOut,
    StatOut,
)
from app.utils.i18n import pick
from app.utils.regions import region_name


def _json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        value = json.loads(raw)
        return [str(v) for v in value] if isinstance(value, list) else []
    except (json.JSONDecodeError, TypeError):
        return [part.strip() for part in raw.split(",") if part.strip()]


def news_item(item: News, lang: str) -> NewsListItem:
    return NewsListItem(
        id=item.id,
        slug=item.slug,
        category=item.category,
        title=pick(item, "title", lang),
        excerpt=pick(item, "excerpt", lang),
        cover_image=item.cover_image,
        published_at=item.published_at,
        views=item.views or 0,
        likes=item.likes or 0,
        is_featured=bool(item.is_featured),
        has_file=bool(item.file_path),
    )


def news_detail(item: News, lang: str) -> NewsDetail:
    return NewsDetail(
        **news_item(item, lang).model_dump(),
        body=pick(item, "body", lang),
        gallery=_json_list(item.gallery),
        video_url=item.video_url,
        tags=_json_list(item.tags),
        file_path=item.file_path,
        file_name=item.file_name,
    )


def slide_out(item: Slide, lang: str) -> SlideOut:
    return SlideOut(
        id=item.id,
        title=pick(item, "title", lang),
        subtitle=pick(item, "subtitle", lang),
        image=item.image,
        link=item.link,
        button_text=pick(item, "button_text", lang),
    )


def announcement_out(item: Announcement, lang: str) -> AnnouncementOut:
    return AnnouncementOut(
        id=item.id,
        title=pick(item, "title", lang),
        body=pick(item, "body", lang),
        type=item.type,
        file_path=item.file_path,
        created_at=item.created_at,
    )


def page_out(item: Page, lang: str) -> PageOut:
    return PageOut(
        slug=item.slug,
        title=pick(item, "title", lang),
        body=pick(item, "body", lang),
        cover_image=item.cover_image,
        updated_at=item.updated_at,
    )


def office_out(item: FrontOffice, lang: str) -> OfficeOut:
    return OfficeOut(
        id=item.id,
        name=pick(item, "name", lang),
        region_code=item.region_code,
        region_name=region_name(item.region_code, lang),
        district=item.district,
        address=item.address,
        phone=item.phone,
        email=item.email,
        head_name=item.head_name,
        lat=item.lat,
        lng=item.lng,
    )


def link_out(item: UsefulLink) -> LinkOut:
    return LinkOut(id=item.id, title=item.title, url=item.url, image=item.image)


def build_menu(db: Session, lang: str, location: str = "header") -> list[MenuOut]:
    items = (
        db.query(MenuItem)
        .filter(MenuItem.is_active.is_(True), MenuItem.location == location)
        .order_by(MenuItem.sort_order, MenuItem.id)
        .all()
    )
    by_parent: dict[int | None, list[MenuItem]] = {}
    for item in items:
        by_parent.setdefault(item.parent_id, []).append(item)

    def to_out(item: MenuItem) -> MenuOut:
        return MenuOut(
            id=item.id,
            title=pick(item, "title", lang),
            url=item.url,
            icon=item.icon,
            open_in_new_tab=bool(item.open_in_new_tab),
            children=[to_out(child) for child in by_parent.get(item.id, [])],
        )

    return [to_out(item) for item in by_parent.get(None, [])]


def _active_coordinators(db: Session) -> int:
    """Haqiqatda ishlayotgan koordinatorlar soni.

    Bloklangan, muzlatilgan va tasdiqlanmagan hisoblar hisobga olinmaydi —
    aks holda bosh sahifada haqiqatdan katta raqam chiqadi.
    """
    return (
        db.query(func.count(User.id))
        .filter(
            User.role.in_(("user", "admin")),
            User.is_active.is_(True),
            or_(User.is_frozen.is_(False), User.is_frozen.is_(None)),
            or_(User.approval_status == "approved", User.approval_status.is_(None)),
        )
        .scalar()
        or 0
    )


def _site_numbers():
    from app.services import site_numbers

    return site_numbers


AUTO_SOURCES = {
    #: Barcha koordinatorlik lavozimlari + botdagi tasdiqlangan koordinatorlar
    "users": lambda db: _site_numbers().coordinators(db),
    #: «Qabul qilingan hisobotlar» — tasdiqlangan va baholangan barchasi
    "reports": lambda db: _site_numbers().accepted_reports(db),
    "reports_all": lambda db: db.query(func.count(Report.id)).scalar() or 0,
    #: Har bir ijrochining qabul qilingan javobi alohida sanaladi
    "tasks_completed": lambda db: _site_numbers().completed_tasks(db),
    "offices": lambda db: db.query(func.count(FrontOffice.id))
    .filter(FrontOffice.is_active.is_(True)).scalar() or 0,
    "members": lambda db: db.query(func.count(User.id))
    .filter(
        User.role == "member",
        User.is_active.is_(True),
        or_(User.approval_status == "approved", User.approval_status.is_(None)),
    )
    .scalar()
    or 0,
}


def build_stats(db: Session, lang: str) -> list[StatOut]:
    rows = (
        db.query(SiteStat)
        .filter(SiteStat.is_active.is_(True))
        .order_by(SiteStat.sort_order, SiteStat.id)
        .all()
    )
    result: list[StatOut] = []
    for row in rows:
        value = row.value
        source = AUTO_SOURCES.get(row.auto_source or "")
        if source:
            try:
                # Hisoblangan qiymat 0 bo'lsa ham o'shani ko'rsatamiz —
                # eski saqlangan raqamga qaytish chalg'itadi
                value = str(source(db))
            except Exception:                                  # pragma: no cover
                value = row.value
        result.append(
            StatOut(
                key=row.key,
                label=pick(row, "label", lang),
                value=value,
                suffix=row.suffix,
                icon=row.icon,
            )
        )
    return result


_INTERNAL_PREFIXES = ("learn_", "page_structure_", "quiz_", "reused_login_", "site_stats_", "it_test_")


def _internal_key(key: str) -> bool:
    return key.startswith(_INTERNAL_PREFIXES) or key.endswith(("_v1", "_v2", "_v3"))


def site_settings(db: Session, lang: str) -> dict[str, str | None]:
    """Sozlamalarni lug'at ko'rinishida qaytaradi; *_uz/_ru/_en kalitlar til bo'yicha tanlanadi."""
    rows = db.query(SiteSetting).all()
    # Ichki (texnik) belgilar ochiq API'ga chiqmaydi: bir martalik migratsiya
    # kalitlari, test identifikatorlari va «system» guruhidagi yozuvlar
    raw = {
        row.key: row.value
        for row in rows
        if (row.group or "general") != "system" and not _internal_key(row.key)
    }
    result: dict[str, str | None] = {}
    for key, value in raw.items():
        if key.endswith(("_uz", "_ru", "_en")):
            base = key[:-3]
            if base in result:
                continue
            for code in (lang, "uz", "ru", "en"):
                candidate = raw.get(f"{base}_{code}")
                if candidate:
                    result[base] = candidate
                    break
        else:
            result[key] = value
    return result
