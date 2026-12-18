"""Hudud bo'yicha kirish cheklovi.

  • `debugger` (bosh administrator) — barcha hududlarni ko'radi
  • `republic` (respublika koordinatori) — o'ziga biriktirilgan bir nechta hudud
  • `admin` (hudud administratori) — faqat o'z hududi

Barcha joyda hudud sifatida `users.district` ustunidagi **kod** ishlatiladi
(«01» … «14»), respublika xodimlarida esa u «00» bo'ladi.
"""
from fastapi import HTTPException, status
from sqlalchemy import false
from sqlalchemy.orm import Query

from app.models import Role, User


def is_global(admin: User) -> bool:
    """Butun respublika ma'lumotini ko'ra oladigan rol.

    Bosh administrator va nazorat organi vakili — ikkalasi ham hududga
    bog'lanmagan. Nazorat organi faqat **ko'radi**: o'zgartiruvchi
    endpointlar `AdminUser` bog'liqligi bilan himoyalangan va u rol
    `STAFF_MANAGERS` ro'yxatiga kirmaydi.
    """
    return admin.role in Role.GLOBAL_VIEWERS


def scoped_codes(admin: User) -> list[str] | None:
    """Adminga ruxsat etilgan hudud kodlari. `None` — cheklov yo'q."""
    if is_global(admin):
        return None
    # Respublika HR — barcha hududlarni ko'radi (faqat ko'rish endpointlarida)
    if admin.role in (Role.HR_HEAD, Role.IT):
        return None
    if admin.role == Role.REPUBLIC:
        from app.services import sector_service

        if sector_service.is_sector_deputy(admin) and (admin.sector or "").upper() == "A":
            # Loyiha rahbarining birinchi o'rinbosari — hududiy tarmoq (barcha
            # viloyat bosh koordinatorlari) unga bo'ysunadi
            return list(sector_service.ALL_CODES)
        return admin.supervised_codes
    return [admin.district] if admin.district else []


def in_scope(admin: User, code: str | None) -> bool:
    """Berilgan hudud admin doirasiga kiradimi?"""
    codes = scoped_codes(admin)
    if codes is None:
        return True
    return bool(code) and code in codes


def scope_column(query: Query, column, admin: User) -> Query:
    """So'rovga hudud shartini qo'shadi (ixtiyoriy ustun bo'yicha)."""
    codes = scoped_codes(admin)
    if codes is None:
        return query
    if not codes:
        return query.filter(false())
    if len(codes) == 1:
        return query.filter(column == codes[0])
    return query.filter(column.in_(codes))


def scope_users(query: Query, admin: User) -> Query:
    """Foydalanuvchilar so'roviga hudud shartini qo'shadi."""
    return scope_column(query, User.district, admin)


def ensure_can_manage(admin: User, target: User) -> None:
    """Admin o'z doirasidan tashqaridagi foydalanuvchini o'zgartira olmaydi."""
    if is_global(admin):
        return
    from app.services import sector_service

    # Sektor bosh muvofiqlashtiruvchisi (respublika koordinatori + yo'nalish)
    # o'z sektori xodimlarini boshqaradi
    if sector_service.can_manage_user(admin, target):
        return
    if not in_scope(admin, target.district):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Faqat o'zingizga biriktirilgan hududlardagi koordinatorlar bilan ishlashingiz mumkin",
        )
    if target.role == Role.SUPERADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bosh administrator hisobini o'zgartirib bo'lmaydi")
    if target.role in Role.SUPER_ASSIGNED:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "HR va mas'ul xodim hisoblarini faqat bosh administrator boshqaradi",
        )
    if target.role in (Role.SECTOR_HEAD, Role.SECTOR_LEAD):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Sektor muvofiqlashtiruvchilari hisobini bosh administrator yoki sektor paneli orqali "
            "bosh muvofiqlashtiruvchi boshqaradi",
        )
    if target.user_id != admin.user_id and target.role in (Role.REPUBLIC, Role.CONTENT):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Respublika xodimlari hisobini faqat bosh administrator boshqaradi",
        )


def visible_user_ids(db, admin: User) -> list[str] | None:
    """Adminga ko'rinadigan foydalanuvchi ID lari (cheklov bo'lmasa — None)."""
    if is_global(admin):
        return None
    rows = scope_users(db.query(User.user_id), admin).all()
    return [row[0] for row in rows]


def scope_label(admin: User, lang: str = "uz") -> str:
    """Panel sarlavhasi uchun hudud(lar) nomi."""
    from app.utils.regions import region_name

    codes = scoped_codes(admin)
    if codes is None:
        return "Respublika bo'yicha"
    names = [region_name(code, lang) or code for code in codes]
    return ", ".join(names) if names else "—"
