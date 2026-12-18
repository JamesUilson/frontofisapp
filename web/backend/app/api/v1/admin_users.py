"""Foydalanuvchilarni boshqarish (administrator)."""
from __future__ import annotations

from datetime import datetime
from io import BytesIO

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import case, func, or_

from app.api.deps import AdminUser, DbSession, PasswordAdmin, SuperAdminUser, UserViewer, client_ip
from app.api.scope import ensure_can_manage, in_scope, is_global, scope_users
from app.core.security import (
    create_access_token,
    create_refresh_token,
    generate_password,
    hash_password,
)
from app.schemas.auth import TokenResponse, UserOut
from app.models import REPUBLIC_CODE, Report, Role, User, UserTask
from app.schemas.admin import (
    AdminUserOut,
    PasswordResetOut,
    UserCreate,
    UserUpdate,
)
from app.schemas.common import Message, Page as PageSchema
from app.services import card_service, rotation_service, sector_service
from app.services.logging_service import log_action
from app.utils.regions import DISPLAY_ORDER, REGION_BY_CODE, region_name

router = APIRouter(prefix="/admin/users", tags=["admin:users"])

#: Respublika koordinatori o'ziga biriktirilgan viloyatlarda tayinlay oladigan
#: rollar: koordinator, viloyat bosh koordinatori (hudud administratori),
#: sektor bosh koordinatori va sektor koordinatori (hamda a'zoga tushirish)
REPUBLIC_ASSIGNABLE = (Role.USER, Role.ADMIN, Role.MEMBER, Role.SECTOR_CHIEF, Role.SECTOR_COORD)


def _may_assign(admin: User, role: str) -> bool:
    """Shu rolni tayinlash huquqi (hudud tekshiruvi alohida)."""
    if is_global(admin):
        return True
    return admin.role == Role.REPUBLIC and role in REPUBLIC_ASSIGNABLE


def _access_target(db, admin: User, user_id: str) -> User:
    """Parol/kirish amallari uchun foydalanuvchi.

    Raqamli tizimlar mas'uli bosh administrator va boshqa IT xodimining hisobiga
    tegolmaydi (huquqlarini oshirib olmasligi uchun). Adminlar — o'z doirasida.
    """
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    if admin.role == Role.IT:
        if user.role in (Role.SUPERADMIN, Role.IT) or user.user_id == admin.user_id:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Bosh administrator va raqamli tizimlar xodimlari hisobiga tegib bo'lmaydi",
            )
        return user
    ensure_can_manage(admin, user)
    return user


def _clean_regions(raw: str | list[str] | None) -> str | None:
    """«03, 5; 07» -> «03,05,07» ko'rinishiga keltiradi."""
    if raw is None:
        return None
    parts = raw if isinstance(raw, list) else str(raw).replace(";", ",").split(",")
    codes = []
    for part in parts:
        code = str(part).strip().zfill(2)
        if code in REGION_BY_CODE and code not in codes:
            codes.append(code)
    return ",".join(codes) or None


def _to_out(db, user: User) -> AdminUserOut:
    data = AdminUserOut.model_validate(user)
    # «00» — hududga biriktirilmagan respublika tarkibi
    data.district_name = (
        "Respublika tarkibi"
        if (user.district or "") == REPUBLIC_CODE
        else region_name(user.district) or user.district
    )
    if user.role in (Role.REPUBLIC, Role.SECTOR_HEAD):
        data.supervised_names = [
            region_name(code) or code for code in user.supervised_codes
        ]
    if user.unit_id:
        data.unit_name = sector_service.unit_name(sector_service.load_unit(db, user.unit_id))
    data.reports_count = db.query(func.count(Report.id)).filter(Report.user_id == user.user_id).scalar() or 0
    data.tasks_completed = (
        db.query(func.count(UserTask.id)).filter(UserTask.completed_by == user.user_id).scalar() or 0
    )
    return data


#: Hudud ichidagi tartib: rahbarlardan a'zolargacha
ROLE_ORDER = (
    Role.SUPERADMIN, Role.HR_HEAD, Role.IT, Role.REPUBLIC, Role.CONTENT, Role.CURATOR, Role.AGENCY,
    Role.ADMIN, Role.HR, Role.SECTOR_LEAD, Role.USER, Role.SECTOR_CHIEF, Role.SECTOR_COORD, Role.MEMBER,
)


def _split(raw: str | None) -> list[str]:
    return [part.strip() for part in (raw or "").split(",") if part.strip()]


@router.get("", response_model=PageSchema[AdminUserOut])
def list_users(
    admin: UserViewer,
    db: DbSession,
    q: str | None = None,
    district: str | None = None,
    role: str | None = None,
    sector: str | None = Query(None, pattern="^[ABab](,[ABab])*$"),
    is_active: bool | None = None,
    #: O'chirilganlarni (arxiv) ko'rsatish — faqat bosh administrator
    deleted: bool = False,
    sort: str = Query("region", pattern="^(region|rating|name|id|last_login|order)$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    query = scope_users(db.query(User), admin)
    if deleted and is_global(admin):
        query = query.filter(User.deleted_at.isnot(None))
    else:
        query = query.filter(User.deleted_at.is_(None))

    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(User.full_name.ilike(like), User.user_id.ilike(like), User.phone.ilike(like)))
    # Hudud filtri hamma uchun ishlaydi: `scope_users` allaqachon adminning
    # doirasini cheklab qo'ygan, shuning uchun begona hudud bo'sh qaytadi
    # Bir nechta qiymat vergul bilan: role=user,member · district=03,05 · sector=A,B
    districts = _split(district)
    if districts:
        query = query.filter(User.district.in_(districts))
    roles = _split(role)
    if roles:
        query = query.filter(User.role.in_(roles))
    sectors = [item.upper() for item in _split(sector)]
    if sectors:
        query = query.filter(User.sector.in_(sectors))
    if is_active is not None:
        query = query.filter(User.is_active.is_(is_active))

    # Hududlar saytdagi tartibda: respublika tarkibi, Toshkent shahri, Toshkent
    # viloyati, Farg'ona vodiysi ...; hudud ichida — rahbarlar, so'ng koordinatorlar, a'zolar
    region_rank = case(
        {code: index + 1 for index, code in enumerate(DISPLAY_ORDER)} | {REPUBLIC_CODE: 0},
        value=User.district,
        else_=99,
    )
    role_rank = case(
        {r: i for i, r in enumerate(ROLE_ORDER)},
        value=User.role,
        else_=len(ROLE_ORDER),
    )
    order = {
        "region": (region_rank, role_rank, User.full_name.asc()),
        "rating": (User.rating.desc(),),
        "name": (User.full_name.asc(),),
        "id": (User.user_id.asc(),),
        "last_login": (User.last_login.desc(),),
        # Saytdagi ro'yxat tartibi: raqam qo'yilganlar oldinda (0 — oxirida)
        "order": (
            case((User.sort_order > 0, User.sort_order), else_=9999),
            User.full_name.asc(),
        ),
    }[sort]

    total = query.count()
    rows = query.order_by(*order).offset((page - 1) * per_page).limit(per_page).all()

    return PageSchema[AdminUserOut](
        items=[_to_out(db, row) for row in rows],
        total=total,
        page=page,
        per_page=per_page,
        pages=max(1, -(-total // per_page)),
    )


@router.post("", response_model=PasswordResetOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, admin: AdminUser, db: DbSession, request: Request):
    if db.query(User).filter(User.user_id == payload.user_id).first():
        raise HTTPException(status.HTTP_409_CONFLICT, f"«{payload.user_id}» ID allaqachon band")

    if payload.role not in Role.ALL:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noma'lum rol")
    if payload.role in Role.SUPER_ASSIGNED and admin.role != Role.SUPERADMIN:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "HR va mas'ul xodim hisobini faqat bosh administrator ochadi"
        )

    # Sektor xodimlari: OTM/tuman koordinatorini hudud administratori ham qo'sha
    # oladi, muvofiqlashtiruvchi va rahbarni — faqat bosh administrator
    if payload.role in Role.SECTOR_ROLES:
        target_district = REPUBLIC_CODE if payload.role == Role.SECTOR_HEAD else (payload.district or admin.district)
        if not sector_service.can_manage(admin, payload.role, payload.sector, target_district):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Sektor muvofiqlashtiruvchisi va rahbarini faqat bosh administrator tayinlaydi",
            )

    # Koordinator va hudud administratori (viloyat bosh koordinatori) hisobini
    # bosh administrator yoki o'z viloyatlarida respublika koordinatori ochadi
    if payload.role in (Role.USER, Role.ADMIN) and not _may_assign(admin, payload.role):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Koordinator hisobini bosh administrator yoki respublika koordinatori ochadi",
        )

    district = payload.district or admin.district
    if payload.role in Role.REPUBLIC_ROLES:
        if not is_global(admin) and payload.role not in Role.SECTOR_ROLES:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Respublika darajasidagi hisobni faqat bosh administrator yarata oladi",
            )
        district = REPUBLIC_CODE
    elif not in_scope(admin, district):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hudud sizga biriktirilmagan")

    password = payload.password or generate_password()
    user = User(
        user_id=payload.user_id.strip(),
        full_name=payload.full_name.strip(),
        district=district,
        region_code=district,
        role=payload.role,
        password=hash_password(password),
        phone=payload.phone,
        email=payload.email,
        age=payload.age,
        position=payload.position,
        organization=payload.organization,
        sort_order=payload.sort_order or 0,
        avatar=payload.avatar,
        is_active=True,
        must_change_password=True,
        joined_date=datetime.utcnow().strftime("%Y-%m-%d"),
        approval_status="approved",
        approved_by=admin.user_id,
        approved_at=datetime.utcnow(),
    )
    if payload.role in (Role.REPUBLIC, Role.SECTOR_HEAD, Role.CURATOR):
        # Bosh muvofiqlashtiruvchi: bo'sh — sektorning barcha viloyatlari;
        # kurator: o'z viloyatidan tashqari qo'shimcha hududlar (ixtiyoriy)
        user.supervised_regions = _clean_regions(payload.supervised_regions)
    if payload.role in Role.SECTOR_ROLES and not is_global(admin):
        # Sektor xodimi lavozimini faqat bosh administrator va sektor rahbarlari kiritadi
        user.position = None
    user.sector = (payload.sector or "").upper() or None
    # O'rinbosar yo'nalishini faqat bosh administrator beradi
    user.sector_level = (payload.sector_level or None) if is_global(admin) else None
    user.unit_id = payload.unit_id
    sector_service.normalize(db, user)
    db.add(user)
    db.commit()

    # Koordinator bo'lsa — guvohnoma darhol rasmiylashtiriladi
    card_service.ensure_card(db, user)

    log_action(db, admin.user_id, "user_created", f"{user.user_id} ({user.role})", client_ip(request))
    return PasswordResetOut(
        user_id=user.user_id,
        password=password,
        detail="Foydalanuvchi yaratildi. Parolni unga yetkazing — birinchi kirishda almashtirish so'raladi.",
    )


@router.get("/{user_id}", response_model=AdminUserOut)
def user_detail(user_id: str, admin: UserViewer, db: DbSession):
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    if admin.role in (Role.HR_HEAD, Role.HR, Role.IT):
        # HR va raqamli tizimlar mas'uli faqat ko'radi — o'z doirasidagi hisoblar
        if not in_scope(admin, user.district):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu foydalanuvchi sizning hududingizda emas")
    else:
        ensure_can_manage(admin, user)
    return _to_out(db, user)


@router.put("/{user_id}", response_model=AdminUserOut)
def update_user(user_id: str, payload: UserUpdate, admin: AdminUser, db: DbSession, request: Request):
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    ensure_can_manage(admin, user)

    data = payload.model_dump(exclude_unset=True, exclude_none=True)
    reason = data.pop("reason", None)
    if "role" in data and data["role"] not in Role.ALL:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Noma'lum rol")
    if (
        admin.role != Role.SUPERADMIN
        and "role" in data
        and data["role"] != user.role
        and (data["role"] in Role.SUPER_ASSIGNED or user.role in Role.SUPER_ASSIGNED)
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "HR va mas'ul xodim rolini faqat bosh administrator beradi"
        )
    if "sector" in data:
        data["sector"] = data["sector"].upper()
    if "sector_level" in data:
        if is_global(admin):
            data["sector_level"] = data["sector_level"] or None
        else:
            data.pop("sector_level")

    # Sektor xodimini tahrirlash huquqi
    final_role = data.get("role", user.role)
    if not is_global(admin):
        new_ok = final_role not in Role.SECTOR_ROLES or sector_service.can_manage(
            admin, final_role, data.get("sector", user.sector), data.get("district", user.district)
        )
        old_ok = user.role not in Role.SECTOR_ROLES or sector_service.can_manage(
            admin, user.role, user.sector, user.district
        )
        if not (new_ok and old_ok):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Sektor muvofiqlashtiruvchisi va rahbarini faqat bosh administrator boshqaradi",
            )
    if "role" in data and data["role"] != user.role and not (
        _may_assign(admin, data["role"]) and _may_assign(admin, user.role)
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Rolni bosh administrator yoki (o'z viloyatlarida) respublika koordinatori o'zgartiradi",
        )
    if "district" in data and not is_global(admin) and not in_scope(admin, data["district"]):
        data.pop("district")
    if "position" in data and final_role in Role.SECTOR_ROLES and not is_global(admin):
        # Sektor xodimi lavozimi — bosh administrator va sektor paneli orqali
        data.pop("position")
    if "supervised_regions" in data:
        if not is_global(admin):
            data.pop("supervised_regions")
        else:
            data["supervised_regions"] = _clean_regions(data["supervised_regions"])
    if data.get("role") in Role.REPUBLIC_ROLES:
        data["district"] = REPUBLIC_CODE

    # A'zoga tushirish alohida oqim: muzlatish, guvohnoma, bildirishnoma
    new_role = data.pop("role", None)
    demoting = new_role == Role.MEMBER and user.role != Role.MEMBER
    if demoting and user.role not in rotation_service.DEMOTABLE_ROLES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu foydalanuvchini a'zoga tushirib bo'lmaydi")
    if demoting and user.user_id == admin.user_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "O'zingizni a'zoga tushira olmaysiz")

    for key, value in data.items():
        setattr(user, key, value)
    if data.get("district"):
        user.region_code = data["district"]
    user.updated_at = datetime.utcnow()

    if demoting:
        rotation_service.demote_to_member(db, user, admin, reason)
    elif new_role and new_role != user.role:
        # A'zodan boshqa rolga qaytarilsa — muzlatish olinadi
        if user.role == Role.MEMBER:
            rotation_service.unfreeze(db, user)
        user.role = new_role
        sector_service.normalize(db, user, exclude_id=user.id)
        db.commit()
        # Guvohnoma yangi lavozimga moslanadi (yoki muzlatiladi)
        card_service.ensure_card(db, user)
    else:
        if user.role in Role.SECTOR_ROLES or user.role == Role.REPUBLIC:
            sector_service.normalize(db, user, exclude_id=user.id)
        db.commit()
        if user.role in Role.SECTOR_ROLES:
            card_service.ensure_card(db, user)

    log_action(db, admin.user_id, "user_updated", user_id, client_ip(request))
    return _to_out(db, user)


class SetPasswordIn(BaseModel):
    password: str = Field(min_length=6, max_length=128)
    #: Birinchi kirishda almashtirish talab qilinsinmi
    must_change: bool = False


@router.post("/{user_id}/set-password", response_model=Message)
def set_password(
    user_id: str, payload: SetPasswordIn, admin: PasswordAdmin, db: DbSession, request: Request
):
    """Parolni administrator o'zi belgilaydi (tasodifiy parol o'rniga eslab qolinadigan)."""
    user = _access_target(db, admin, user_id)
    if user.role == Role.SUPERADMIN and user.user_id != admin.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bosh administrator parolini o'zgartirib bo'lmaydi")

    user.password = hash_password(payload.password)
    user.must_change_password = payload.must_change
    user.failed_attempts = 0
    user.locked_until = None
    user.updated_at = datetime.utcnow()
    db.commit()
    # Parol almashgach foydalanuvchining barcha seanslari yopiladi
    from app.services import session_service

    session_service.revoke_all(db, user.user_id, "admin")
    log_action(db, admin.user_id, "password_set", user_id, client_ip(request))
    return Message(detail="Yangi parol saqlandi")


@router.post("/{user_id}/impersonate", response_model=TokenResponse)
def impersonate(user_id: str, admin: SuperAdminUser, db: DbSession, request: Request):
    """Bosh administrator foydalanuvchi nomidan kiradi — parol o'zgarmaydi.

    Panelni tekshirish uchun: foydalanuvchi o'z parolidan foydalanishda davom
    etadi. Sessiya 2 soat amal qiladi va jurnalga yoziladi.
    """
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    if user.user_id == admin.user_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu sizning hisobingiz")
    if user.role == Role.SUPERADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Boshqa bosh administrator nomidan kirib bo'lmaydi")
    if user.is_active is False:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Hisob bloklangan — avval blokdan chiqaring")

    log_action(
        db, admin.user_id, "impersonate", f"{user.user_id} ({user.role}) nomidan kirildi", client_ip(request)
    )
    out = UserOut.model_validate(user)
    out.impersonated_by = admin.user_id
    return TokenResponse(
        access_token=create_access_token(user.user_id, user.role, admin.user_id),
        refresh_token=create_refresh_token(user.user_id, admin.user_id),
        user=out,
    )


@router.post("/{user_id}/reset-password", response_model=PasswordResetOut)
def reset_password(user_id: str, admin: PasswordAdmin, db: DbSession, request: Request):
    user = _access_target(db, admin, user_id)
    if user.role == Role.SUPERADMIN and user.user_id != admin.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bosh administrator parolini tiklab bo'lmaydi")

    password = generate_password()
    user.password = hash_password(password)
    user.must_change_password = True
    user.failed_attempts = 0
    user.locked_until = None
    db.commit()
    # Parol almashgach foydalanuvchining barcha seanslari yopiladi
    from app.services import session_service

    session_service.revoke_all(db, user.user_id, "admin")

    log_action(db, admin.user_id, "password_reset", user_id, client_ip(request))
    return PasswordResetOut(user_id=user_id, password=password, detail="Yangi parol yaratildi")


@router.post("/{user_id}/unlock", response_model=Message)
def unlock_user(user_id: str, admin: PasswordAdmin, db: DbSession, request: Request):
    """Ko'p xato urinish sabab vaqtincha bloklangan hisobni ochadi (parol o'zgarmaydi)."""
    user = _access_target(db, admin, user_id)
    user.failed_attempts = 0
    user.locked_until = None
    db.commit()
    log_action(db, admin.user_id, "user_unlocked", user_id, client_ip(request))
    return Message(detail="Hisob blokdan chiqarildi — foydalanuvchi qayta kira oladi")


@router.post("/{user_id}/revoke-sessions", response_model=Message)
def revoke_user_sessions(user_id: str, admin: PasswordAdmin, db: DbSession, request: Request):
    """Foydalanuvchining barcha qurilmalardagi seanslarini yopadi (masalan, hisob o'g'irlanganda)."""
    user = _access_target(db, admin, user_id)
    from app.services import session_service

    count = session_service.revoke_all(db, user.user_id, "admin")
    log_action(db, admin.user_id, "sessions_revoked", f"{user_id}: {count} ta seans", client_ip(request))
    return Message(detail=f"{count} ta seans yopildi — foydalanuvchi qaytadan kiradi")


@router.post("/{user_id}/toggle-active", response_model=AdminUserOut)
def toggle_active(user_id: str, admin: AdminUser, db: DbSession, request: Request):
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    ensure_can_manage(admin, user)
    if user.user_id == admin.user_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "O'z hisobingizni bloklab bo'lmaydi")

    user.is_active = not bool(user.is_active)
    db.commit()
    log_action(db, admin.user_id, "user_toggle_active", f"{user_id} → {user.is_active}", client_ip(request))
    return _to_out(db, user)


@router.post("/{user_id}/toggle-hidden", response_model=AdminUserOut)
def toggle_hidden(user_id: str, admin: AdminUser, db: DbSession, request: Request):
    """Saytda yashirish / ko'rsatish. Bu bloklash emas: hisob ishlayveradi,
    faqat ochiq ro'yxatlarda (a'zolar, reyting) ko'rinmaydi."""
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    ensure_can_manage(admin, user)
    user.is_hidden = not bool(user.is_hidden)
    db.commit()
    log_action(
        db, admin.user_id, "user_hidden" if user.is_hidden else "user_shown", user_id, client_ip(request)
    )
    return _to_out(db, user)


@router.delete("/{user_id}", response_model=Message)
def delete_user(user_id: str, admin: AdminUser, db: DbSession, request: Request):
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    ensure_can_manage(admin, user)
    if user.user_id == admin.user_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "O'z hisobingizni o'chirib bo'lmaydi")

    from app.services import user_purge

    has_data = db.query(func.count(Report.id)).filter(Report.user_id == user_id).scalar() or 0
    if has_data:
        # Hisobotlar tarix va reyting uchun saqlanadi — hisob arxivga o'tadi:
        # ro'yxatda ko'rinmaydi, tizimga kira olmaydi
        user_purge.archive(db, user)
        db.commit()
        log_action(db, admin.user_id, "user_deleted", f"{user_id} (arxiv: {has_data} ta hisobot saqlandi)", client_ip(request))
        return Message(detail=f"Foydalanuvchi o'chirildi. Uning {has_data} ta hisoboti tarix uchun saqlanadi")

    # Login keyinchalik boshqa odamga berilsa, eski egasining testlari va
    # natijalari unga o'tib qolmasin
    user_purge.purge(db, user_id)
    db.delete(user)
    db.commit()
    log_action(db, admin.user_id, "user_deleted", user_id, client_ip(request))
    return Message(detail="Foydalanuvchi o'chirildi")


# --------------------------------- Excel ---------------------------------
EXCEL_HEADERS = ["ID", "F.I.Sh.", "Hudud", "Rol", "Telefon", "Email", "Yosh", "Lavozim", "Reyting", "Holat"]


@router.get("/export/excel")
def export_users(admin: UserViewer, db: DbSession):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    rows = scope_users(db.query(User), admin).order_by(User.district, User.full_name).all()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Foydalanuvchilar"
    sheet.append(EXCEL_HEADERS)

    header_fill = PatternFill("solid", start_color="004387")
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for user in rows:
        sheet.append([
            user.user_id,
            user.full_name,
            region_name(user.district) or user.district,
            user.role,
            user.phone,
            user.email,
            user.age,
            user.position,
            round(user.rating or 0, 2),
            "Faol" if user.is_active else "Bloklangan",
        ])

    widths = [14, 34, 24, 12, 18, 26, 8, 22, 10, 14]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + index)].width = width
    sheet.freeze_panes = "A2"

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    filename = f"foydalanuvchilar_{datetime.now():%Y%m%d}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/import/template")
def import_template(_: AdminUser):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Namuna"
    headers = ["user_id", "full_name", "district", "role", "phone", "email", "age", "position"]
    sheet.append(headers)
    sheet.append(["FR-2026-101", "Aliyev Vali Aliyevich", "01", "user", "+998901234567", "vali@mail.uz", 24, "Mutaxassis"])

    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", start_color="004387")
    for index in range(1, len(headers) + 1):
        sheet.column_dimensions[chr(64 + index)].width = 20

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="import_namuna.xlsx"'},
    )


@router.post("/import/excel", response_model=dict)
async def import_users(admin: AdminUser, db: DbSession, request: Request, file: UploadFile = File(...)):
    """Excel fayldan foydalanuvchilarni ommaviy qo'shish. Har bir qatorga tasodifiy parol beriladi."""
    from openpyxl import load_workbook

    if not (file.filename or "").lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat .xlsx fayl qabul qilinadi")

    workbook = load_workbook(BytesIO(await file.read()), read_only=True, data_only=True)
    sheet = workbook.active

    created: list[dict] = []
    skipped: list[dict] = []

    header = [str(cell.value or "").strip().lower() for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    index_of = {name: header.index(name) for name in header}

    def value(row, name: str):
        position = index_of.get(name)
        if position is None or position >= len(row):
            return None
        cell = row[position]
        return str(cell).strip() if cell is not None and str(cell).strip() != "" else None

    if not is_global(admin):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Koordinatorlarni ro'yxatga faqat bosh koordinator qo'sha oladi",
        )

    for row_number, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        if not row or all(cell is None for cell in row):
            continue

        user_id = value(row, "user_id")
        full_name = value(row, "full_name")
        if not user_id or not full_name:
            skipped.append({"row": row_number, "reason": "user_id yoki full_name bo'sh"})
            continue
        if db.query(User).filter(User.user_id == user_id).first():
            skipped.append({"row": row_number, "reason": f"{user_id} allaqachon mavjud"})
            continue

        district = value(row, "district") or admin.district
        role = value(row, "role") or "user"
        if role not in (Role.USER, Role.ADMIN):
            role = Role.USER
        if not in_scope(admin, district):
            skipped.append({"row": row_number, "reason": f"«{district}» hududi sizga biriktirilmagan"})
            continue

        password = generate_password()
        age_raw = value(row, "age")
        db.add(
            User(
                user_id=user_id,
                full_name=full_name,
                district=district,
                region_code=district,
                role=role,
                password=hash_password(password),
                phone=value(row, "phone"),
                email=value(row, "email"),
                age=int(float(age_raw)) if age_raw and age_raw.replace(".", "").isdigit() else None,
                position=value(row, "position"),
                is_active=True,
                must_change_password=True,
                joined_date=datetime.utcnow().strftime("%Y-%m-%d"),
                approval_status="approved",
                approved_by=admin.user_id,
                approved_at=datetime.utcnow(),
            )
        )
        created.append({"user_id": user_id, "full_name": full_name, "password": password})

    db.commit()
    log_action(db, admin.user_id, "users_imported", f"{len(created)} ta qo'shildi", client_ip(request))

    return {
        "created_count": len(created),
        "skipped_count": len(skipped),
        "created": created,
        "skipped": skipped,
        "detail": f"{len(created)} ta foydalanuvchi qo'shildi, {len(skipped)} ta o'tkazib yuborildi",
    }
