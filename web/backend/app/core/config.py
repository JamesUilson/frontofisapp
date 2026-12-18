"""Ilova konfiguratsiyasi — barcha sozlamalar .env faylidan o'qiladi."""
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]          # ishlab chiqishda .../backend, Docker'da /app

# Statik fayllar (rasm, xarita, yuklangan hujjatlar) qayerda turadi:
#   • ishlab chiqishda — .../web/static  (backend papkasining yonida)
#   • Docker konteynerida — /app/static  (image ichiga ko'chirilgan)
PROJECT_ROOT = BASE_DIR.parent if (BASE_DIR.parent / "static").is_dir() else BASE_DIR


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    PROJECT_NAME: str = "Yoshlar Front-Ofislari"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = True

    SECRET_KEY: str = "dev-secret-key-please-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    DATABASE_URL: str = f"sqlite:///{PROJECT_ROOT / 'database.db'}"

    # Vergul bilan ajratilgan ro'yxat (.env dan oson o'qiladi)
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    STATIC_DIR: Path = PROJECT_ROOT / "static"
    UPLOAD_DIR: Path = PROJECT_ROOT / "static" / "uploads"
    MAX_UPLOAD_MB: int = 25
    ALLOWED_EXTENSIONS: set[str] = {
        "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx",
        "jpg", "jpeg", "png", "webp", "gif", "zip", "rar", "txt", "csv",
    }

    # --- Telegram bot (WebApp orqali kirish uchun) ---
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_BOT_USERNAME: str = ""
    DOMAIN: str = ""
    #: Bot va sayt o'rtasidagi ichki API uchun maxfiy kalit
    INTERNAL_TOKEN: str = ""

    # --- Elektron pochta (murojaat bo'yicha xabarnomalar) ---
    # Sozlanmagan bo'lsa xat yuborilmaydi, sayt esa xatosiz ishlayveradi.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_FROM_NAME: str = "Yoshlar front-ofislari"
    SMTP_TLS: bool = True

    @property
    def mail_enabled(self) -> bool:
        return bool(self.SMTP_HOST and (self.SMTP_FROM or self.SMTP_USER))

    @property
    def public_url(self) -> str:
        """QR kodlar va havolalar uchun saytning ochiq manzili."""
        domain = (self.DOMAIN or "").strip().rstrip("/")
        if not domain:
            return "https://frontofis.uz"
        if domain.startswith("http"):
            return domain
        return f"https://{domain}"

    DEFAULT_LANG: str = "uz"
    LANGUAGES: List[str] = ["uz", "ru", "en"]

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    return settings


settings = get_settings()
