"""Foydalanuvchi va tizim loglari modellari."""
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, Text, Float
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


#: Respublika darajasidagi xodimlar hududga biriktirilmaydi — ularning kodi «00»
REPUBLIC_CODE = "00"


class Role:
    USER = "user"                    # hududiy koordinator
    MEMBER = "member"                # front-ofis a'zosi (yoshlar faoli)
    ADMIN = "admin"                  # hudud administratori
    REPUBLIC = "republic"            # respublika koordinatori (bir necha hududga mas'ul)
    CONTENT = "content"              # respublika koordinatori — sayt kontenti (matbuot)
    SUPERADMIN = "debugger"          # bosh administrator (eski bazadagi nom saqlanadi)
    #: Nazorat organi — Narkotik moddalar va o'qotar qurollar nazorati
    #: agentligi vakili: faqat ko'radi, hech narsani o'zgartirmaydi
    AGENCY = "agency"
    #: Sektorlar (A — OTMlar, B — tumanlar). Qaysi sektor ekani `User.sector` da
    SECTOR_HEAD = "sector_head"      # respublika: sektor bosh muvofiqlashtiruvchisi
    SECTOR_LEAD = "sector_lead"      # viloyat: sektor muvofiqlashtiruvchisi
    SECTOR_CHIEF = "sector_chief"    # OTM guruhi sardori / tuman koordinatori (birlikda bitta)
    SECTOR_COORD = "sector_coord"    # OTM yoki tuman koordinatori
    SECTOR_ROLES = (SECTOR_HEAD, SECTOR_LEAD, SECTOR_CHIEF, SECTOR_COORD)
    #: Kadrlar (HR): respublikada bitta bosh HR, viloyatlarda — viloyat HR.
    #: Viloyat HR almashtirish/tushirishdan oldin respublika HR ruxsatini oladi
    HR_HEAD = "hr_head"
    HR = "hr"
    #: Mas'ul xodim (kurator) — Yoshlar ishlari agentligining hududiy xodimi,
    #: o'z viloyatidagi front-ofislarga biriktiriladi: faoliyatni nazorat qiladi,
    #: ogohlantiradi va HR'ga taklif yuboradi
    CURATOR = "curator"
    #: Raqamli tizimlar mas'uli (dasturiy ta'minot mutaxassisi) — respublika
    #: tarkibi: tizim loglari, so'rovlar jurnali, baza holati va sozlamalarni
    #: ko'radi. Koordinatorlarni baholamaydi, kontentni o'zgartirmaydi.
    IT = "it"
    HR_ROLES = (HR_HEAD, HR)
    #: HR paneliga kira oladigan rollar (ko'rish darajasi rolga qarab)
    HR_PANEL_ROLES = (HR_HEAD, HR, CURATOR, SUPERADMIN, REPUBLIC, ADMIN)
    #: OTM yoki tumanga biriktiriladigan sektor rollari
    SECTOR_UNIT_ROLES = (SECTOR_CHIEF, SECTOR_COORD)
    #: Sektor panelini ochadigan (boshqaruvchi) rollar
    SECTOR_MANAGERS = (SECTOR_HEAD, SECTOR_LEAD, SECTOR_CHIEF)
    ALL = (
        USER, MEMBER, ADMIN, REPUBLIC, CONTENT, AGENCY, SUPERADMIN,
        SECTOR_HEAD, SECTOR_LEAD, SECTOR_CHIEF, SECTOR_COORD,
        HR_HEAD, HR, CURATOR, IT,
    )
    #: Koordinatorlarni baholay oladigan rollar
    STAFF_MANAGERS = (ADMIN, REPUBLIC, SUPERADMIN)
    #: Sayt kontentini boshqara oladigan rollar
    CONTENT_MANAGERS = (CONTENT, SUPERADMIN)
    #: Hududga biriktirilmaydigan (respublika) rollar
    REPUBLIC_ROLES = (REPUBLIC, CONTENT, AGENCY, SUPERADMIN, SECTOR_HEAD, HR_HEAD, IT)
    #: Faqat bosh administrator tayinlaydigan maxsus rollar
    SUPER_ASSIGNED = (HR_HEAD, HR, CURATOR, IT)
    #: A'zolarni boshqara oladigan rollar (koordinator ham kiradi)
    TEAM_MANAGERS = (USER, ADMIN, REPUBLIC, SUPERADMIN)
    #: Guvohnoma beriladigan rollar — matbuot xizmati ham kiradi
    CARD_ROLES = (USER, ADMIN, REPUBLIC, CONTENT, SUPERADMIN, *SECTOR_ROLES, HR_HEAD, HR, IT)
    #: Butun respublika ma'lumotini ko'ra oladigan rollar
    GLOBAL_VIEWERS = (AGENCY, SUPERADMIN)
    #: Saytda ochiq ko'rinadigan rollar. Kurator va nazorat organi ko'rinmaydi,
    #: HR esa ko'rinadi (respublika HR — respublika tarkibida, viloyat HR — hududda)
    PUBLIC_ROLES = (ADMIN, USER, REPUBLIC, CONTENT, HR_HEAD, HR)
    #: Tizim jurnallari va texnik holatni ko'radiganlar
    SYSTEM_VIEWERS = (SUPERADMIN, IT)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password: Mapped[str | None] = mapped_column(Text, nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(255))
    district: Mapped[str | None] = mapped_column(String(128), index=True)
    age: Mapped[int | None] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(32), default=Role.USER, index=True)
    rating: Mapped[float] = mapped_column(Float, default=0)
    joined_date: Mapped[str | None] = mapped_column(String(32))
    last_login: Mapped[datetime | None] = mapped_column(DateTime)
    phone: Mapped[str | None] = mapped_column(String(32))
    registered_date: Mapped[str | None] = mapped_column(String(32))

    # --- yangi ustunlar (init_db avtomatik qo'shadi) ---
    region_code: Mapped[str | None] = mapped_column(String(8), index=True)
    email: Mapped[str | None] = mapped_column(String(255))
    position: Mapped[str | None] = mapped_column(String(255))
    organization: Mapped[str | None] = mapped_column(String(255))
    telegram: Mapped[str | None] = mapped_column(String(128))
    avatar: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.utcnow)

    #: Respublika koordinatori mas'ul bo'lgan hudud kodlari, vergul bilan: "03,05"
    supervised_regions: Mapped[str | None] = mapped_column(String(128))

    #: Saytdagi ro'yxatda ko'rinish tartibi (kichik raqam — yuqorida)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)

    #: A'zo qaysi koordinatorga biriktirilgan (users.user_id)
    mentor_id: Mapped[str | None] = mapped_column(String(64), index=True)

    #: Telegram hisobi (bot ma'lumotlari bilan bog'lash uchun)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, index=True)

    #: A'zolik holati: pending — bosh koordinator tasdig'ini kutmoqda,
    #: approved — faol, rejected — rad etilgan
    approval_status: Mapped[str] = mapped_column(String(16), default="approved", index=True)
    approved_by: Mapped[str | None] = mapped_column(String(64))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)

    #: Passiv koordinator muzlatiladi: saytda ko'rinmaydi, maqolalari yopiladi
    is_frozen: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime)
    frozen_reason: Mapped[str | None] = mapped_column(Text)

    #: Saytda yashirilgan: ochiq ro'yxatlarda (a'zolar, reyting) ko'rinmaydi,
    #: lekin hisob to'liq ishlaydi — bu bloklash emas
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    #: O'chirilgan (arxiv): hisobotlari bor bo'lgani uchun bazadan o'chirilmaydi,
    #: lekin ro'yxatlarda ko'rinmaydi va tizimga kira olmaydi
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)

    #: Sektor xodimlari uchun: «A» (OTMlar) yoki «B» (tumanlar)
    sector: Mapped[str | None] = mapped_column(String(1), index=True)
    #: Respublika tarkibidagi yo'nalish darajasi (faqat `sector` berilganda):
    #:   None / "head" — sektor bosh muvofiqlashtiruvchisi
    #:   "deputy"      — loyiha rahbari o'rinbosari (A — birinchi o'rinbosar,
    #:                   B — o'rinbosar): shu sektor bosh muvofiqlashtiruvchisini
    #:                   nazorat qiladi, sektor paneli to'liq ochiq
    sector_level: Mapped[str | None] = mapped_column(String(16))
    #: Sektor koordinatori biriktirilgan OTM yoki tuman (sector_units.id)
    unit_id: Mapped[int | None] = mapped_column(Integer, index=True)
    #: Ro'yxatdan o'tishda qo'lda yozilgan OTM/tuman nomi (ro'yxatda bo'lmasa)
    unit_note: Mapped[str | None] = mapped_column(String(255))

    @property
    def supervised_codes(self) -> list[str]:
        """Mas'ul hududlar ro'yxati (faqat respublika koordinatori uchun ma'noli)."""
        raw = (self.supervised_regions or "").replace(";", ",")
        codes = [part.strip().zfill(2) for part in raw.split(",") if part.strip()]
        # takrorlanmasin, lekin tartib saqlansin
        return list(dict.fromkeys(codes))

    @property
    def is_admin(self) -> bool:
        return self.role in Role.STAFF_MANAGERS

    @property
    def is_member(self) -> bool:
        return self.role == Role.MEMBER

    @property
    def is_pending(self) -> bool:
        """Bosh koordinator tasdig'ini kutayotgan a'zo."""
        return (self.approval_status or "approved") == "pending"

    @property
    def is_public(self) -> bool:
        """Saytda ochiq ko'rsatiladimi.

        Hududlarda ishlaydiganlar (hudud administratori va koordinatorlar)
        hamda respublika tarkibi — faol va muzlatilmagan bo'lsa.
        """
        return (
            self.role in Role.PUBLIC_ROLES
            and bool(self.is_active)
            and not self.is_frozen
            and not self.is_hidden
            and (self.approval_status or "approved") == "approved"
        )

    @property
    def is_sector(self) -> bool:
        return self.role in Role.SECTOR_ROLES

    @property
    def is_republic(self) -> bool:
        return self.role == Role.REPUBLIC

    @property
    def is_content_manager(self) -> bool:
        return self.role in Role.CONTENT_MANAGERS

    @property
    def is_superadmin(self) -> bool:
        return self.role == Role.SUPERADMIN


class SystemLog(Base):
    __tablename__ = "system_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String(64), index=True)
    action: Mapped[str | None] = mapped_column(String(128), index=True)
    details: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    #: info | warning | danger — jurnalda rang bilan ajratiladi
    level: Mapped[str | None] = mapped_column(String(16), index=True)
    #: Qurilma va joylashuv (so'rov sarlavhalaridan, Cloudflare orqali)
    user_agent: Mapped[str | None] = mapped_column(String(400))
    device: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str | None] = mapped_column(String(8))
    city: Mapped[str | None] = mapped_column(String(128))
    #: Qaysi manzil (API) orqali: masalan «POST /api/v1/auth/login»
    endpoint: Mapped[str | None] = mapped_column(String(255))


class RequestLog(Base):
    """API so'rovlari jurnali: kim, qachon, qaysi manzil, natija kodi.

    Barcha yozuv amallari (POST/PUT/PATCH/DELETE) va xato bilan tugagan
    barcha so'rovlar (4xx/5xx) yoziladi. Muvaffaqiyatli GET'lar yozilmaydi —
    faqat yuklab olishlar (eksport). 90 kundan eski yozuvlar o'chiriladi.
    """
    __tablename__ = "request_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    method: Mapped[str] = mapped_column(String(8))
    path: Mapped[str] = mapped_column(String(255), index=True)
    query: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[int] = mapped_column(Integer, index=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    user_id: Mapped[str | None] = mapped_column(String(64), index=True)
    role: Mapped[str | None] = mapped_column(String(32))
    ip_address: Mapped[str | None] = mapped_column(String(64), index=True)
    user_agent: Mapped[str | None] = mapped_column(String(400))
    device: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str | None] = mapped_column(String(8))
    city: Mapped[str | None] = mapped_column(String(128))
    #: Xato bo'lsa — javobdagi izoh (qisqa)
    error: Mapped[str | None] = mapped_column(Text)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String(64), index=True)   # None => hammaga
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str | None] = mapped_column(Text)
    type: Mapped[str] = mapped_column(String(32), default="info")         # info/success/warning/danger
    link: Mapped[str | None] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
