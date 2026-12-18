from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    full_name: str | None = None
    district: str | None = None
    region_code: str | None = None
    role: str
    rating: float = 0
    phone: str | None = None
    email: str | None = None
    position: str | None = None
    organization: str | None = None
    telegram: str | None = None
    avatar: str | None = None
    age: int | None = None
    is_active: bool = True
    must_change_password: bool = False
    joined_date: str | None = None
    last_login: datetime | None = None
    supervised_regions: str | None = None
    #: Sektor (A/B). Respublika koordinatorida — «yo'nalish»: sektor bosh muvofiqlashtiruvchisi
    sector: str | None = None
    #: Yo'nalish darajasi: head | deputy (loyiha rahbari o'rinbosari)
    sector_level: str | None = None
    telegram_id: int | None = None
    #: pending — ariza ko'rib chiqilmoqda, approved — tasdiqlangan
    approval_status: str = "approved"
    #: Bosh administrator shu foydalanuvchi nomidan kirgan bo'lsa — uning ID si
    impersonated_by: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut
