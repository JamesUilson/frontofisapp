"""Yoshlar Front-Ofislari — FastAPI backend."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import api_router
from app.core.config import settings
from app.db.init_db import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    try:
        from app.db.session import SessionLocal
        from app.services import session_service

        with SessionLocal() as db:
            removed = session_service.cleanup(db)
        if removed:
            log.info("Eski seanslar tozalandi: %s ta", removed)
    except Exception:  # noqa: BLE001 — tozalash ishga tushishga xalaqit bermasin
        log.exception("Seanslarni tozalashda xato")
    log.info("Baza tayyor. API manzili: %s", settings.API_V1_PREFIX)
    # Chat: boshqa workerlardagi hodisalarni tinglash (PostgreSQL LISTEN)
    from app.services import chat_bus

    chat_bus.start()
    yield
    await chat_bus.stop()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="2.0.0",
    description="Yoshlar front-ofislari yagona axborot tizimi API",
    lifespan=lifespan,
    # API hujjati faqat ishlab chiqish rejimida — production'da (DEBUG=false)
    # butun API xaritasi tashqariga ochilmaydi
    docs_url="/api/docs" if settings.DEBUG else None,
    redoc_url="/api/redoc" if settings.DEBUG else None,
    openapi_url="/api/openapi.json" if settings.DEBUG else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# So'rovlar jurnali: har bir API chaqiruvi natijasi (status, IP, qurilma, joylashuv)
from app.services.request_log import RequestLogMiddleware  # noqa: E402

app.add_middleware(RequestLogMiddleware)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)

# Statik fayllar: logotip, xarita, yuklangan hujjatlar
settings.STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=settings.STATIC_DIR), name="static")
log.info("Statik papka: %s", settings.STATIC_DIR)


#: Maydonlarning foydalanuvchiga tushunarli nomi
FIELD_LABELS = {
    "user_id": "Login",
    "full_name": "F.I.Sh.",
    "password": "Parol",
    "new_password": "Yangi parol",
    "phone": "Telefon",
    "email": "Elektron pochta",
    "age": "Yosh",
    "district": "Hudud",
    "position": "Lavozim",
    "organization": "Tashkilot",
    "role": "Rol",
    "code": "Kod",
    "title": "Sarlavha",
    "title_uz": "Sarlavha (uz)",
    "subject": "Mavzu",
    "message": "Murojaat matni",
    "answer": "Javob",
    "sort_order": "Tartib raqami",
}


def _readable(err: dict) -> str:
    """Pydantic xabarini o'zbekchaga o'giradi."""
    msg = err.get("msg", "")
    ctx = err.get("ctx") or {}
    kind = err.get("type", "")

    if kind == "string_too_short":
        return f"kamida {ctx.get('min_length', 1)} ta belgi bo'lishi kerak"
    if kind == "string_too_long":
        return f"ko'pi bilan {ctx.get('max_length', 0)} ta belgi bo'lishi mumkin"
    if kind == "missing":
        return "to'ldirilishi shart"
    if kind in ("greater_than_equal", "greater_than"):
        return f"{ctx.get('ge', ctx.get('gt'))} dan kichik bo'lmasligi kerak"
    if kind in ("less_than_equal", "less_than"):
        return f"{ctx.get('le', ctx.get('lt'))} dan katta bo'lmasligi kerak"
    if kind.startswith("int"):
        return "butun son bo'lishi kerak"
    if kind == "value_error":
        return str(ctx.get("error") or msg)
    return msg


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    """Validatsiya xatolarini o'zbekcha va tushunarli formatda qaytarish."""
    errors = []
    for err in exc.errors():
        field = ".".join(str(part) for part in err["loc"][1:])
        label = FIELD_LABELS.get(field.split(".")[-1], field)
        errors.append(
            {"field": field, "message": f"«{label}» {_readable(err)}" if label else _readable(err)}
        )
    return JSONResponse(
        status_code=422,
        content={"detail": "Kiritilgan ma'lumotlarda xatolik bor", "errors": errors},
    )


@app.get("/", include_in_schema=False)
def root():
    return {"name": settings.PROJECT_NAME, "docs": "/api/docs", "api": settings.API_V1_PREFIX}
