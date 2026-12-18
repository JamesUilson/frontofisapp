"""«Oyning eng faol koordinatorlari» — matbuot xizmati uchun e'lon shabloni.

Tanlangan oy bo'yicha hududiy koordinatorlar faolligi hisoblanadi:

  1. O'sha oyda reytingga qo'shilgan ballar yig'indisi (hisobot, topshiriq,
     davomat, test va hokazo — barchasi `rating_history` da qayd etiladi)
  2. Teng bo'lsa — o'sha oy hisobotiga qo'yilgan eng yuqori baho
  3. Yana teng bo'lsa — umumiy reyting

Birinchi 10 nafari shablonga tushadi, qolganlari esa almashtirish uchun
nomzodlar ro'yxatida qaytariladi. Rasmi yo'q koordinatorlar alohida
belgilanadi — matbuot koordinatori ularga eslatma yuborishi mumkin.
"""
from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import and_, func, or_

from typing import Annotated

from fastapi import Depends

from app.api.deps import CurrentUser, DbSession, client_ip, require_roles
from app.core.config import settings
from app.models import MemberCard, Rating, RatingHistory, Report, Role, User
from app.models.report import ReportStatus
from app.services import news_autopost
from app.services.logging_service import log_action, notify
from app.utils.regions import region_name

router = APIRouter(prefix="/admin/top-coordinators", tags=["content:top"])

#: E'lonni matbuot xizmati, respublika HR va bosh administrator tayyorlaydi
ContentUser = Annotated[User, Depends(require_roles(*Role.CONTENT_MANAGERS, Role.HR_HEAD))]

#: Shablondagi joylar soni (2 qator × 5)
SLOTS = 10

MONTHS_UZ = [
    "yanvar", "fevral", "mart", "aprel", "may", "iyun",
    "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
]


class TopCoordinator(BaseModel):
    user_id: str
    full_name: str
    region_code: str | None = None
    region: str | None = None
    photo_url: str | None = None
    month_points: float = 0
    report_score: int | None = None
    report_done: bool = False
    rating: float = 0
    rank: int = 0


class TopOut(BaseModel):
    month: str
    month_label: str
    items: list[TopCoordinator]
    candidates: list[TopCoordinator]
    missing_photos: int = 0


class RemindIn(BaseModel):
    user_ids: list[str] = Field(min_length=1, max_length=50)


# ------------------------------------------------------------------ yordamchi
def _month_bounds(key: str) -> tuple[datetime, datetime]:
    try:
        year, month = (int(part) for part in key.split("-"))
        start = datetime(year, month, 1)
    except (ValueError, TypeError):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Oy «YYYY-MM» ko'rinishida bo'lsin") from None
    end = datetime(year + (month == 12), month % 12 + 1, 1)
    return start, end


def _previous_month() -> str:
    today = date.today()
    year, month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    return f"{year:04d}-{month:02d}"


def _static_exists(url: str | None) -> bool:
    """`/static/...` manzilidagi fayl diskda bormi."""
    if not url or not url.startswith("/static/"):
        return False
    relative = url.split("?", 1)[0][len("/static/"):]
    path = (settings.STATIC_DIR / relative).resolve()
    try:
        path.relative_to(settings.STATIC_DIR.resolve())
    except ValueError:
        return False
    return path.is_file()


def photo_url(user: User, card_id: str | None) -> str | None:
    """Koordinatorning rasmi: sayt profilidagi 3×4, avatar yoki guvohnoma rasmi."""
    photo = settings.UPLOAD_DIR / "photos" / f"{user.user_id}.jpg"
    if photo.is_file():
        return f"/static/uploads/photos/{user.user_id}.jpg?v={int(photo.stat().st_mtime)}"
    if _static_exists(user.avatar):
        return user.avatar
    if card_id:
        for suffix in (".jpg", ".jpeg", ".png"):
            path = settings.UPLOAD_DIR / "cards" / f"{card_id}{suffix}"
            if path.is_file():
                return f"/static/uploads/cards/{card_id}{suffix}?v={int(path.stat().st_mtime)}"
    return None


def ranking(db, month: str) -> list[TopCoordinator]:
    """Oy bo'yicha barcha faol hududiy koordinatorlar — eng faolidan boshlab."""
    start, end = _month_bounds(month)

    users = (
        db.query(User)
        .filter(
            User.role == Role.USER,
            User.is_active.is_(True),
            User.approval_status == "approved",
            User.is_frozen.isnot(True),
        )
        .all()
    )
    if not users:
        return []
    ids = [user.user_id for user in users]

    # Ball tegishli bo'lgan oy bo'yicha (masalan, sentabr hisoboti oktabrda
    # baholansa ham sentabrga); eski yozuvlarda — yozilgan sana bo'yicha
    points = dict(
        db.query(RatingHistory.user_id, func.coalesce(func.sum(RatingHistory.points), 0))
        .filter(
            RatingHistory.user_id.in_(ids),
            or_(
                RatingHistory.period == month,
                and_(
                    RatingHistory.period.is_(None),
                    RatingHistory.created_at >= start,
                    RatingHistory.created_at < end,
                ),
            ),
        )
        .group_by(RatingHistory.user_id)
        .all()
    )

    done: dict[str, int | None] = {}
    rows = (
        db.query(Report.user_id, func.max(Rating.total))
        .outerjoin(Rating, Rating.report_id == Report.id)
        .filter(
            Report.user_id.in_(ids),
            Report.month_year == month,
            Report.status.in_(ReportStatus.DONE),
        )
        .group_by(Report.user_id)
        .all()
    )
    for user_id, score in rows:
        done[user_id] = int(score) if score is not None else None

    cards = dict(
        db.query(MemberCard.user_id, MemberCard.card_id)
        .filter(MemberCard.user_id.in_(ids))
        .all()
    )

    result = [
        TopCoordinator(
            user_id=user.user_id,
            full_name=(user.full_name or user.user_id).strip(),
            region_code=user.district,
            region=region_name(user.district),
            photo_url=photo_url(user, cards.get(user.user_id)),
            month_points=round(float(points.get(user.user_id) or 0), 2),
            report_score=done.get(user.user_id),
            report_done=user.user_id in done,
            rating=round(float(user.rating or 0), 2),
        )
        for user in users
    ]
    result.sort(
        key=lambda row: (row.month_points, row.report_score or 0, row.report_done, row.rating),
        reverse=True,
    )
    for index, row in enumerate(result, start=1):
        row.rank = index
    return result


# ------------------------------------------------------------------ endpointlar
@router.get("", response_model=TopOut)
def top_coordinators(
    _: ContentUser,
    db: DbSession,
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
):
    """Shablon uchun 10 nafar eng faol koordinator va almashtirish uchun nomzodlar."""
    key = month or _previous_month()
    rows = ranking(db, key)
    items = rows[:SLOTS]
    return TopOut(
        month=key,
        month_label=MONTHS_UZ[int(key[5:7]) - 1],
        items=items,
        candidates=rows,
        missing_photos=sum(1 for row in items if not row.photo_url),
    )


@router.post("/remind-photo", response_model=dict)
def remind_photo(payload: RemindIn, editor: ContentUser, db: DbSession, request: Request):
    """Rasmi yo'q koordinatorlarga profilga 3×4 rasm yuklash haqida eslatma."""
    users = (
        db.query(User)
        .filter(User.user_id.in_(payload.user_ids), User.is_active.is_(True))
        .all()
    )
    for user in users:
        notify(
            db,
            user.user_id,
            "Profilingizga rasm yuklang",
            "Siz oyning eng faol koordinatorlari qatoridasiz. E'londa chiqishi uchun "
            "profilingizga talablarga mos 3×4 rasm yuklang.",
            "warning",
            "/cabinet/profile",
        )
    log_action(
        db, editor.user_id, "top_photo_reminder", f"{len(users)} ta koordinator", client_ip(request)
    )
    return {"sent": len(users)}


# ------------------------------------------------------------- e'lon qilish
class AnnounceIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    #: Shablondagi tartibda (1-o'rindan boshlab), ko'pi bilan 10 ta
    user_ids: list[str] = Field(min_length=1, max_length=SLOTS)
    #: Tayyor e'lon rasmi (yangilik muqovasi) — /static/uploads/...
    image: str | None = Field(default=None, max_length=500)


LEGACY_AWARD_BODY = (
    "{month} oyining eng faol koordinatorlari qatoriga kirgani va namunali faoliyati uchun taqdim etiladi."
)
DEFAULT_AWARD_BODY = (
    "{month} oyining eng faol koordinatorlari qatoridan o'rin egallaganingiz uchun taqdim etildi. "
    "Kelgusidagi faoliyatingizda ulkan muvaffaqiyatlar, yangi zafarlar va ezgu tashabbuslaringizda "
    "bardavom yutuqlar tilaymiz!"
)


class AwardTemplate(BaseModel):
    """Sertifikat matnlari. `body` da {month}, {name}, {region} o'rniga qiymat qo'yiladi."""

    title: str = Field("Sertifikat", min_length=1, max_length=40)
    organization: str = Field("Yoshlar Front-Ofisi", min_length=1, max_length=80)
    category: str = Field("Oyning eng faol koordinatori", max_length=80)
    presented: str = Field("Ushbu sertifikat", max_length=80)
    body: str = Field(DEFAULT_AWARD_BODY, min_length=5, max_length=400)
    issued_label: str = Field("Berilgan sana", max_length=40)
    verify_label: str = Field("Tekshirish kodi", max_length=40)
    footer: str = Field("frontofis.uz", max_length=60)

    @model_validator(mode="after")
    def _upgrade_legacy_body(self) -> "AwardTemplate":
        # Avvalgi standart matn saqlangan bo'lsa — yangi standart matnga almashadi
        if self.body.strip() == LEGACY_AWARD_BODY:
            self.body = DEFAULT_AWARD_BODY
        return self


AWARD_TEMPLATE_KEY = "award_template"


def load_template(db) -> AwardTemplate:
    import json

    from app.models import SiteSetting

    row = db.query(SiteSetting).filter(SiteSetting.key == AWARD_TEMPLATE_KEY).first()
    if row and row.value:
        try:
            return AwardTemplate(**json.loads(row.value))
        except Exception:  # noqa: BLE001 — buzilgan qiymat bo'lsa standart
            pass
    return AwardTemplate()


def _snapshot(row) -> AwardTemplate | None:
    import json

    if not getattr(row, "template", None):
        return None
    try:
        return AwardTemplate(**json.loads(row.template))
    except Exception:  # noqa: BLE001
        return None


class AwardOut(BaseModel):
    id: int
    month: str
    month_label: str
    user_id: str
    #: Ichki tartib (sertifikatda ko'rsatilmaydi — o'nlikdagi hamma teng)
    rank: int
    code: str
    full_name: str | None = None
    region: str | None = None
    created_at: datetime
    seen: bool = False
    template: AwardTemplate | None = None


class AnnouncedOut(BaseModel):
    month: str
    announced_at: datetime | None = None
    items: list[AwardOut] = []


def _period_label(month: str) -> str:
    """«2026-10» → «2026-yil oktabr»"""
    try:
        return f"{month[:4]}-yil {MONTHS_UZ[int(month[5:7]) - 1]}"
    except (ValueError, IndexError):
        return month


def _award_out(row) -> AwardOut:
    return AwardOut(
        id=row.id,
        month=row.month,
        month_label=_period_label(row.month),
        user_id=row.user_id,
        rank=row.rank,
        code=row.code,
        full_name=row.full_name,
        region=row.region,
        created_at=row.created_at,
        seen=row.seen_at is not None,
        template=_snapshot(row),
    )


def _new_award_code(db) -> str:
    import secrets

    from app.models import TopAward

    while True:
        code = f"FK{secrets.randbelow(10**8):08d}"
        if not db.query(TopAward.id).filter(TopAward.code == code).first():
            return code


@router.get("/template", response_model=AwardTemplate)
def get_template(_: ContentUser, db: DbSession):
    """Sertifikat matnlari (tahrirlash uchun)."""
    return load_template(db)


@router.put("/template", response_model=AwardTemplate)
def save_template(payload: AwardTemplate, editor: ContentUser, db: DbSession, request: Request):
    """Sertifikat matnlarini saqlash. Keyingi e'londa (yoki qayta e'londa) qo'llanadi."""
    from app.models import SiteSetting

    row = db.query(SiteSetting).filter(SiteSetting.key == AWARD_TEMPLATE_KEY).first()
    if row is None:
        row = SiteSetting(key=AWARD_TEMPLATE_KEY, group="awards")
        db.add(row)
    row.value = payload.model_dump_json()
    db.commit()
    log_action(db, editor.user_id, "award_template_saved", payload.category, client_ip(request))
    return payload


@router.get("/announced", response_model=AnnouncedOut)
def announced(_: ContentUser, db: DbSession, month: str = Query(pattern=r"^\d{4}-\d{2}$")):
    """Shu oy uchun e'lon qilinganmi va kimlar kirgan."""
    from app.models import TopAward

    rows = db.query(TopAward).filter(TopAward.month == month).order_by(TopAward.rank).all()
    return AnnouncedOut(
        month=month,
        announced_at=min((row.created_at for row in rows), default=None),
        items=[_award_out(row) for row in rows],
    )


@router.post("/announce", response_model=AnnouncedOut)
def announce(payload: AnnounceIn, editor: ContentUser, db: DbSession, request: Request):
    """E'lonni tasdiqlash: ro'yxatdagilarga «eng faol koordinator» sertifikati beriladi.

    Qayta e'lon qilinsa — ro'yxatdan chiqarilganlarning sertifikati bekor
    qilinadi, qolganlarniki (kodi bilan) saqlanib, o'rni yangilanadi.
    """
    from app.models import TopAward

    _month_bounds(payload.month)  # oy formatini tekshiradi
    ids = [uid.strip() for uid in payload.user_ids if uid and uid.strip()]
    if len(ids) != len(set(ids)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bir koordinator ro'yxatda ikki marta turibdi")

    users = {row.user_id: row for row in db.query(User).filter(User.user_id.in_(ids)).all()}
    missing = [uid for uid in ids if uid not in users or not users[uid].is_active]
    if missing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Topilmadi yoki faol emas: {', '.join(missing)}")

    template_json = load_template(db).model_dump_json()
    existing = {row.user_id: row for row in db.query(TopAward).filter(TopAward.month == payload.month).all()}
    for user_id, row in existing.items():
        if user_id not in ids:
            db.delete(row)

    newcomers: list[TopAward] = []
    for rank, user_id in enumerate(ids, start=1):
        person = users[user_id]
        row = existing.get(user_id)
        if row is None:
            row = TopAward(
                month=payload.month,
                user_id=user_id,
                code=_new_award_code(db),
                announced_by=editor.user_id,
                created_at=datetime.utcnow(),
            )
            db.add(row)
            newcomers.append(row)
        row.rank = rank
        row.full_name = person.full_name or user_id
        row.region = region_name(person.district)
        # E'lon paytidagi shablon matnlari sertifikatga «muhrlanadi»
        row.template = template_json
    db.commit()

    label = _period_label(payload.month)
    for row in newcomers:
        db.refresh(row)
        notify(
            db,
            row.user_id,
            "Tabriklaymiz! Siz eng faol koordinatorlar qatoridasiz",
            f"{label} oyining eng faol koordinatorlari e'lon qilindi — siz ham shu qatordasiz. "
            "Sertifikatingiz kabinetda.",
            "success",
            f"/cabinet?award={row.id}",
        )
    # Saytdagi «Yangiliklar» bo'limiga avtomatik chiqadi (qayta e'londa yangilanadi)
    news_autopost.upsert(
        db,
        slug=f"eng-faol-koordinatorlar-{payload.month}",
        title=f"{label} oyining eng faol koordinatorlari e'lon qilindi",
        excerpt=f"Yoshlar Front Ofisi {label} oyi yakunlari bo'yicha eng faol {len(ids)} nafar koordinatorni e'lon qiladi.",
        body_html=news_autopost.people_list_html(
            f"Yoshlar Front Ofisi {label} oyi yakunlari bo'yicha faollik reytingida yuqori natija ko'rsatgan "
            f"koordinatorlarni e'lon qiladi. Ularning barchasiga «Oyning eng faol koordinatori» sertifikati topshirildi.",
            [(users[uid].full_name or uid, region_name(users[uid].district)) for uid in ids],
            "Koordinatorlarimizni tabriklaymiz va kelgusi faoliyatlarida muvaffaqiyatlar tilaymiz!",
        ),
        author_id=editor.user_id,
        cover_image=payload.image,
        tags="eng faol koordinatorlar, e'lon",
    )
    log_action(
        db, editor.user_id, "top_announced", f"{payload.month}: {', '.join(ids)}", client_ip(request)
    )
    return announced(_=editor, db=db, month=payload.month)


@router.delete("/announce", response_model=dict)
def cancel_announcement(
    editor: ContentUser, db: DbSession, request: Request, month: str = Query(pattern=r"^\d{4}-\d{2}$")
):
    """E'lonni bekor qilish — shu oyning sertifikatlari o'chiriladi."""
    from app.models import TopAward

    removed = db.query(TopAward).filter(TopAward.month == month).delete()
    db.commit()
    news_autopost.unpublish(db, f"eng-faol-koordinatorlar-{month}")
    log_action(db, editor.user_id, "top_announcement_cancelled", f"{month} ({removed})", client_ip(request))
    return {"removed": removed}


# --------------------------------------------------------- kabinet: yutuqlar
my_router = APIRouter(prefix="/my/awards", tags=["cabinet:awards"])


@my_router.get("", response_model=list[AwardOut])
def my_awards(user: CurrentUser, db: DbSession):
    from app.models import TopAward

    rows = (
        db.query(TopAward)
        .filter(TopAward.user_id == user.user_id)
        .order_by(TopAward.month.desc(), TopAward.rank)
        .all()
    )
    return [_award_out(row) for row in rows]


class MeritMonth(BaseModel):
    month: str
    label: str


class MeritOut(BaseModel):
    """«Oy faoli» nishoni: necha marta g'olib bo'lgani va toj (oxirgi oy g'olibi)."""

    count: int = 0
    crowned: bool = False
    latest_month: str | None = None
    latest_month_label: str | None = None
    months: list[MeritMonth] = []


@my_router.get("/merit", response_model=MeritOut)
def my_merit(user: CurrentUser, db: DbSession):
    from app.services import award_service

    return MeritOut(**award_service.merit_of(db, user.user_id))


@my_router.post("/{award_id}/seen", response_model=dict)
def mark_seen(award_id: int, user: CurrentUser, db: DbSession):
    from app.models import TopAward

    row = db.query(TopAward).filter(TopAward.id == award_id, TopAward.user_id == user.user_id).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sertifikat topilmadi")
    if row.seen_at is None:
        row.seen_at = datetime.utcnow()
        db.commit()
    return {"seen": True}
