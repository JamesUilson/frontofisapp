"""Umumiy FastAPI bog'liqliklari: joriy foydalanuvchi, rol tekshiruvi."""
from typing import Annotated, Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import get_db
from app.models import Role, User

bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def _unauthorized(detail: str = "Avtorizatsiya talab qilinadi") -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, {"WWW-Authenticate": "Bearer"})


def _check_session(db: Session, payload: dict, request: Request | None) -> bool:
    """Token biriktirilgan kirish seansi hali faolmi.

    `sid`siz tokenlar — eski (yangilanishdan oldingi) yoki «kuzatuv» tokenlari:
    ular muddati tugaguncha ishlaydi, refresh paytida seansga o'tkaziladi.
    """
    sid = payload.get("sid")
    if not sid:
        return True
    from app.services import session_service

    row = session_service.get_active(db, sid)
    if row is None or row.user_id != payload.get("sub"):
        return False
    session_service.touch(db, row, request)
    return True


def get_current_user(
    request: Request,
    db: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None,
) -> User:
    if creds is None:
        raise _unauthorized()
    payload = decode_token(creds.credentials)
    if not payload or payload.get("type") != "access":
        raise _unauthorized("Token yaroqsiz yoki muddati tugagan")
    if not _check_session(db, payload, request):
        raise _unauthorized("Seans yakunlangan. Qaytadan kiring")

    user = db.query(User).filter(User.user_id == payload.get("sub")).first()
    if not user:
        raise _unauthorized("Foydalanuvchi topilmadi")
    if user.is_active is False:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Hisob bloklangan")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_token_payload(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None,
) -> dict:
    """Joriy access tokenning ichidagi ma'lumot (masalan, `imp` — kim nomidan kirilgan)."""
    if creds is None:
        return {}
    return decode_token(creds.credentials) or {}


TokenPayload = Annotated[dict, Depends(get_token_payload)]


def get_optional_user(
    db: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None,
) -> User | None:
    if creds is None:
        return None
    payload = decode_token(creds.credentials)
    if not payload or payload.get("type") != "access":
        return None
    if not _check_session(db, payload, None):
        return None
    return db.query(User).filter(User.user_id == payload.get("sub")).first()


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_roles(*roles: str) -> Callable:
    def _dep(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu amal uchun ruxsat yo'q")
        return user

    return _dep


# Koordinatorlarni baholash: hudud admini, respublika koordinatori, bosh administrator
AdminUser = Annotated[User, Depends(require_roles(*Role.STAFF_MANAGERS))]

# Foydalanuvchilar ro'yxatini ko'rish: adminlar + HR va raqamli tizimlar mas'uli (o'zgartirish huquqisiz)
UserViewer = Annotated[User, Depends(require_roles(*Role.STAFF_MANAGERS, Role.HR_HEAD, Role.HR, Role.IT))]

# Parolni tiklash/belgilash, blokdan chiqarish, seanslarni yopish:
# adminlar (o'z doirasida) va raqamli tizimlar mas'uli (bosh administrator va
# boshqa IT xodimidan tashqari hammaga)
PasswordAdmin = Annotated[User, Depends(require_roles(*Role.STAFF_MANAGERS, Role.IT))]


def _content_user(request: Request, user: CurrentUser) -> User:
    """Sayt kontenti: matbuot va bosh administrator boshqaradi.

    Raqamli tizimlar mas'uli kontentni faqat **ko'radi** (GET) — o'zgartira olmaydi.
    """
    if user.role in Role.CONTENT_MANAGERS:
        return user
    if user.role == Role.IT and request.method in ("GET", "HEAD"):
        return user
    if user.role == Role.IT:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Raqamli tizimlar mas'uli kontentni faqat ko'radi — o'zgartirishni matbuot xizmati bajaradi",
        )
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu amal uchun ruxsat yo'q")


# Sayt kontenti: kontent (matbuot) koordinatori va bosh administrator (IT — faqat ko'rish)
ContentUser = Annotated[User, Depends(_content_user)]

# Sayt sozlamalari (kontaktlar, havolalar, texnik sozlamalar): kontent, bosh administrator va IT
SettingsEditor = Annotated[User, Depends(require_roles(*Role.CONTENT_MANAGERS, Role.IT))]

# Har qanday panelga kira oladigan foydalanuvchi
AnyStaffUser = Annotated[
    User, Depends(require_roles(Role.ADMIN, Role.REPUBLIC, Role.CONTENT, Role.SUPERADMIN))
]

# Respublika darajasidagi koordinator
RepublicUser = Annotated[User, Depends(require_roles(Role.REPUBLIC, Role.SUPERADMIN))]

SuperAdminUser = Annotated[User, Depends(require_roles(Role.SUPERADMIN))]


def client_ip(request: Request) -> str:
    """Mijoz IP manzili.

    Nginx haqiqiy IP'ni (Cloudflare'dan keyin) `X-Real-IP` ga yozadi — mijoz uni
    soxtalashtira olmaydi. `X-Forwarded-For` ning birinchi qiymatini esa mijozning
    o'zi yuborishi mumkin, shuning uchun u faqat zaxira sifatida olinadi.
    """
    real = request.headers.get("x-real-ip")
    if real:
        return real.strip()[:64]
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip()[:64] if fwd else (request.client.host if request.client else "-")
