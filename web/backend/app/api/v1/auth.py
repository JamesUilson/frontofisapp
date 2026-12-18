"""Autentifikatsiya: ro'yxatdan o'tish, kirish, token yangilash, profil, parol."""
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession, TokenPayload, client_ip
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import Role, SystemLog, User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserOut,
)
from app.schemas.common import Message
from app.services import session_service
from app.services.logging_service import log_action, notify
from app.utils.regions import REGIONS

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 10

#: Saytdan ro'yxatdan o'tgan a'zolarga beriladigan ID shu raqamdan boshlanadi —
#: koordinatorlarning ID'lari (1234…) bilan chalkashmasligi uchun
MEMBER_ID_START = 50000


class RegisterRequest(BaseModel):
    """Saytdan a'zo bo'lib ro'yxatdan o'tish arizasi."""

    full_name: str = Field(min_length=5, max_length=120)
    phone: str = Field(min_length=7, max_length=32)
    district: str = Field(min_length=2, max_length=8)
    password: str = Field(min_length=6, max_length=128)
    email: str | None = Field(default=None, max_length=120)
    age: int | None = Field(default=None, ge=10, le=100)
    #: Yo'nalish: «A» — OTM talabalari, «B» — tuman (mahalla) yoshlari
    sector: str = Field(pattern="^[ABab]$")
    #: Ixtiyoriy: o'qiyotgan OTM yoki yashaydigan tuman
    unit_id: int | None = None
    #: Ro'yxatda yo'q bo'lsa — OTM/tuman nomi qo'lda yoziladi
    unit_note: str | None = Field(default=None, max_length=255)

    @field_validator("full_name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value.split()) < 2:
            raise ValueError("Familiya va ismni to'liq kiriting")
        return value

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        digits = "".join(char for char in value if char.isdigit())
        if len(digits) < 9:
            raise ValueError("Telefon raqami to'liq emas")
        return value.strip()


class RegisterOut(BaseModel):
    user_id: str
    detail: str


def _next_member_id(db) -> str:
    """Bo'sh raqamli ID topadi (guvohnoma ID = login bo'lgani uchun raqamli)."""
    rows = db.query(User.user_id).all()
    used = {row[0] for row in rows}
    numbers = [int(value) for (value,) in rows if str(value).isdigit()]
    candidate = max([MEMBER_ID_START, *[n + 1 for n in numbers if n >= MEMBER_ID_START]])
    while str(candidate) in used:
        candidate += 1
    return str(candidate)


@router.post("/register", response_model=RegisterOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: DbSession):
    """A'zolikka ariza: hisob ochiladi, bosh koordinator tasdiqlagach to'liq faollashadi.

    Ariza ko'rib chiqilayotgan paytda ham foydalanuvchi kabinetga kirib
    **testlarni ishlay oladi** — sertifikat olish uchun profil kerak.
    """
    district = payload.district.strip()
    if district not in {item["code"] for item in REGIONS}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Hudud noto'g'ri tanlandi")

    digits = "".join(char for char in payload.phone if char.isdigit())[-9:]
    for row in db.query(User).filter(User.phone.isnot(None)).all():
        if "".join(char for char in (row.phone or "") if char.isdigit())[-9:] == digits:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Bu telefon raqami bilan hisob allaqachon ochilgan",
            )

    if payload.email:
        exists = (
            db.query(User)
            .filter(func.lower(User.email) == payload.email.strip().lower())
            .first()
        )
        if exists:
            raise HTTPException(status.HTTP_409_CONFLICT, "Bu e-pochta allaqachon ro'yxatda")

    sector = payload.sector.upper()
    unit_id = payload.unit_id
    unit_note = " ".join((payload.unit_note or "").split()) or None
    if unit_id is None and sector == "A" and (unit_note is None or len(unit_note) < 3):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "OTMni ro'yxatdan tanlang yoki ro'yxatda bo'lmasa nomini yozing",
        )
    if unit_id is not None:
        unit_note = None
    if unit_id is not None:
        from app.models import SectorUnit
        from app.services.sector_service import unit_kind

        unit = db.query(SectorUnit).filter(SectorUnit.id == unit_id, SectorUnit.is_active.is_(True)).first()
        if unit is None or unit.region_code != district or unit.kind != unit_kind(sector):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Tanlangan OTM yoki tuman hudud va yo'nalishga mos emas",
            )

    user = User(
        user_id=_next_member_id(db),
        full_name=payload.full_name,
        role=Role.MEMBER,
        sector=sector,
        unit_id=unit_id,
        unit_note=unit_note,
        district=district,
        region_code=district,
        phone=payload.phone,
        email=(payload.email or "").strip() or None,
        age=payload.age,
        password=hash_password(payload.password),
        is_active=True,
        must_change_password=False,
        rating=0,
        joined_date=datetime.utcnow().strftime("%Y-%m-%d"),
        approval_status="pending",
    )
    db.add(user)
    db.commit()

    # Bosh koordinatorlarga xabar — «A'zolar» bo'limida tasdiqlashadi
    for admin in db.query(User).filter(User.role == Role.SUPERADMIN, User.is_active.is_(True)).all():
        notify(
            db,
            admin.user_id,
            "Yangi a'zolik arizasi",
            f"{user.full_name} saytdan ro'yxatdan o'tdi. ID: {user.user_id}",
            type_="info",
            link="/admin/membership",
        )
    db.commit()

    log_action(
        db, user.user_id, "register", f"Saytdan a'zolik arizasi ({district}, sektor {sector})", client_ip(request)
    )
    return RegisterOut(
        user_id=user.user_id,
        detail=(
            f"Arizangiz qabul qilindi. Login ID: {user.user_id}. "
            "Tasdiqlanishini kutib turing — shu payt ham testlarni ishlashingiz mumkin."
        ),
    )


#: Bitta IP manzildan shu vaqt ichida shuncha xato urinish bo'lsa — 429
IP_WINDOW_MINUTES = 10
IP_MAX_FAILURES = 10
_FAIL_ACTIONS = ("login_failed", "login_unknown_user")


def _channel(request: Request) -> str:
    """Qayerdan kirdi: Telegram ichidagi sayt yoki oddiy brauzer."""
    agent = (request.headers.get("user-agent") or "").lower()
    return "Telegram WebApp" if "telegram" in agent else "brauzer"


def _ip_failures(db, ip: str) -> int:
    since = datetime.utcnow() - timedelta(minutes=IP_WINDOW_MINUTES)
    return (
        db.query(SystemLog)
        .filter(
            SystemLog.action.in_(_FAIL_ACTIONS),
            SystemLog.ip_address == ip,
            SystemLog.timestamp >= since,
        )
        .count()
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: DbSession):
    login_id = payload.user_id.strip()
    ip = client_ip(request)

    # Bir IP'dan ko'p xato urinish — parol terib ko'rish (brute-force) belgisi
    if ip and ip != "-" and _ip_failures(db, ip) >= IP_MAX_FAILURES:
        log_action(
            db, login_id or None, "login_rate_limited",
            f"{IP_WINDOW_MINUTES} daqiqada {IP_MAX_FAILURES}+ xato urinish — vaqtincha to'xtatildi", ip,
        )
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Juda ko'p urinish. {IP_WINDOW_MINUTES} daqiqadan so'ng qayta urinib ko'ring",
            headers={"Retry-After": str(IP_WINDOW_MINUTES * 60)},
        )

    user = db.query(User).filter(User.user_id == login_id).first()
    if user is not None and user.deleted_at is not None:
        # O'chirilgan (arxivdagi) hisob — mavjud bo'lmagan login kabi
        user = None

    if not user:
        log_action(db, login_id or None, "login_unknown_user", "Bunday login topilmadi", ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "ID yoki parol noto'g'ri")

    if user.locked_until and user.locked_until > datetime.utcnow():
        left = int((user.locked_until - datetime.utcnow()).total_seconds() // 60) + 1
        log_action(db, user.user_id, "login_locked", f"Hisob bloklangan, yana {left} daqiqa", ip)
        raise HTTPException(status.HTTP_423_LOCKED, f"Hisob vaqtincha bloklangan. {left} daqiqadan so'ng urinib ko'ring")

    if not verify_password(payload.password, user.password):
        user.failed_attempts = (user.failed_attempts or 0) + 1
        attempt = user.failed_attempts
        locked = attempt >= MAX_FAILED_ATTEMPTS
        if locked:
            user.locked_until = datetime.utcnow() + timedelta(minutes=LOCK_MINUTES)
            user.failed_attempts = 0
        db.commit()
        log_action(
            db, user.user_id, "login_failed",
            f"Noto'g'ri parol ({attempt}/{MAX_FAILED_ATTEMPTS})"
            + (f" — hisob {LOCK_MINUTES} daqiqaga bloklandi" if locked else ""),
            ip,
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "ID yoki parol noto'g'ri")

    if user.is_active is False:
        log_action(db, user.user_id, "login_blocked_account", "Hisob faol emas (bloklangan)", ip)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Hisob faol emas. Administrator bilan bog'laning")

    user.failed_attempts = 0
    user.locked_until = None
    user.last_login = datetime.utcnow()
    db.commit()
    db.refresh(user)

    log_action(db, user.user_id, "login", f"Rol: {user.role} · usul: parol · {_channel(request)}", ip)

    session = session_service.start(db, user.user_id, request, "password")
    return TokenResponse(
        access_token=create_access_token(user.user_id, user.role, sid=session.sid),
        refresh_token=create_refresh_token(
            user.user_id, sid=session.sid, jti=session_service.new_refresh_jti(db, session)
        ),
        user=UserOut.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, request: Request, db: DbSession):
    data = decode_token(payload.refresh_token)
    if not data or data.get("type") != "refresh":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token yaroqsiz")

    user = db.query(User).filter(User.user_id == data.get("sub")).first()
    if not user or user.is_active is False:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Foydalanuvchi topilmadi")

    impersonator = data.get("imp")
    out = UserOut.model_validate(user)
    if impersonator:
        # Kuzatuv sessiyasi (bosh administrator, 2 soat) uzaytirilmaydi
        out.impersonated_by = impersonator
        return TokenResponse(
            access_token=create_access_token(user.user_id, user.role, impersonator),
            refresh_token=payload.refresh_token,
            user=out,
        )

    # Refresh token bir martalik: har yangilanishda yangisi beriladi, eskisi
    # qayta kelsa — token o'g'irlangan deb hisoblanadi va seans yopiladi
    session = session_service.get_active(db, data.get("sid"))
    if session is None or session.user_id != user.user_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Seans yakunlangan. Qaytadan kiring")

    if session.refresh_jti and data.get("jti") != session.refresh_jti:
        session_service.revoke(db, session, "reuse")
        log_action(
            db, user.user_id, "refresh_token_reuse",
            "Eski refresh token qayta ishlatildi — seans xavfsizlik uchun yopildi",
            client_ip(request),
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Seans yakunlangan. Qaytadan kiring")

    jti = session_service.rotate_refresh_jti(db, session, session.refresh_jti)
    if jti is None:
        # Shu token bilan parallel so'rov allaqachon yangilab bo'ldi
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token allaqachon yangilangan. Qaytadan urinib ko'ring")
    session_service.touch(db, session, request, extend=True)
    return TokenResponse(
        access_token=create_access_token(user.user_id, user.role, sid=session.sid),
        refresh_token=create_refresh_token(user.user_id, sid=session.sid, jti=jti),
        user=out,
    )


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser, token: TokenPayload):
    out = UserOut.model_validate(user)
    out.impersonated_by = token.get("imp")
    return out


@router.post("/change-password", response_model=Message)
def change_password(
    payload: ChangePasswordRequest, user: CurrentUser, token: TokenPayload, db: DbSession, request: Request
):
    if not verify_password(payload.current_password, user.password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Joriy parol noto'g'ri")
    if payload.current_password == payload.new_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Yangi parol eskisidan farq qilishi kerak")

    user.password = hash_password(payload.new_password)
    user.must_change_password = False
    user.updated_at = datetime.utcnow()
    db.commit()
    log_action(db, user.user_id, "password_changed", "", client_ip(request))
    # Parol o'zgargach boshqa qurilmalardagi seanslar yopiladi
    closed = session_service.revoke_all(db, user.user_id, "password", except_sid=token.get("sid"))
    detail = "Parol muvaffaqiyatli o'zgartirildi"
    if closed:
        detail += f". Boshqa qurilmalardagi {closed} ta seans yakunlandi"
    return Message(detail=detail)


@router.post("/logout", response_model=Message)
def logout(user: CurrentUser, token: TokenPayload, db: DbSession, request: Request):
    session = session_service.get_active(db, token.get("sid"))
    if session is not None:
        session_service.revoke(db, session, "logout")
    log_action(db, user.user_id, "logout", "", client_ip(request))
    return Message(detail="Tizimdan chiqdingiz")


# ------------------------------------------------------------ faol seanslar
class SessionOut(BaseModel):
    id: int
    current: bool
    browser: str | None = None
    os: str | None = None
    model: str | None = None
    #: desktop | mobile | tablet | unknown
    kind: str
    #: password | telegram
    method: str | None = None
    ip: str | None = None
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime


class SessionsOut(BaseModel):
    items: list[SessionOut]
    #: Joriy token seansga bog'lanmagan (eski token) — sahifani yangilash kifoya
    current_known: bool


def _session_out(row, current_sid: str | None) -> SessionOut:
    info = session_service.describe(row.user_agent)
    return SessionOut(
        id=row.id,
        current=bool(current_sid) and row.sid == current_sid,
        browser=info["browser"],
        os=info["os"],
        model=info["model"],
        kind=info["kind"],
        method=row.method,
        ip=row.ip,
        created_at=row.created_at,
        last_seen_at=row.last_seen_at,
        expires_at=row.expires_at,
    )


@router.get("/sessions", response_model=SessionsOut)
def my_sessions(user: CurrentUser, token: TokenPayload, db: DbSession):
    if token.get("imp"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Kuzatuv rejimida seanslar ko'rsatilmaydi")
    current_sid = token.get("sid")
    rows = session_service.active_for(db, user.user_id)
    items = [_session_out(row, current_sid) for row in rows]
    # Joriy seans doim birinchi
    items.sort(key=lambda item: (not item.current, -item.last_seen_at.timestamp()))
    return SessionsOut(items=items, current_known=any(item.current for item in items))


@router.delete("/sessions/{session_id}", response_model=Message)
def end_session(session_id: int, user: CurrentUser, token: TokenPayload, db: DbSession, request: Request):
    if token.get("imp"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Kuzatuv rejimida seanslarni boshqarib bo'lmaydi")
    from app.models import UserSession

    row = (
        db.query(UserSession)
        .filter(UserSession.id == session_id, UserSession.user_id == user.user_id)
        .first()
    )
    if row is None or session_service.get_active(db, row.sid) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Seans topilmadi yoki allaqachon yakunlangan")
    session_service.revoke(db, row, "revoked")
    info = session_service.describe(row.user_agent)
    log_action(
        db, user.user_id, "session_revoked",
        f"{info['browser'] or '?'} · {info['os'] or '?'} · {row.ip or '-'}", client_ip(request),
    )
    return Message(detail="Seans yakunlandi")


@router.post("/sessions/revoke-others", response_model=Message)
def end_other_sessions(user: CurrentUser, token: TokenPayload, db: DbSession, request: Request):
    if token.get("imp"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Kuzatuv rejimida seanslarni boshqarib bo'lmaydi")
    sid = token.get("sid")
    if not sid or session_service.get_active(db, sid) is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Joriy seans aniqlanmadi — sahifani yangilab, qayta urinib ko'ring",
        )
    count = session_service.revoke_all(db, user.user_id, "revoked", except_sid=sid)
    log_action(db, user.user_id, "sessions_revoked", f"{count} ta", client_ip(request))
    return Message(detail=f"{count} ta seans yakunlandi")
