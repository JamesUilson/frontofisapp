"""Tadbirlarga ro'yxatdan o'tish (volontyorlar) va bedjiklar.

Ochiq (saytga kirmasdan):
  GET  /events/{id}/registration         — forma (savollar, muddat, joylar)
  POST /events/{id}/register             — ariza topshirish
  POST /events/applications/lookup       — ariza holati (ariza raqami + telefon)
  POST /events/applications/badge        — tasdiqlangan arizaning bedjigi (PDF)

Kabinet:
  GET  /my/event-applications            — mening arizalarim
  GET  /my/event-applications/{id}/badge — bedjik (PDF)

Panel (matbuot xizmati va bosh administrator — hammasi; hudud administratori
va respublika koordinatori — o'z hududlaridagi arizalar):
  GET/PUT /admin/events/{id}/registration          — sozlamalar va savollar
  GET     /admin/events/{id}/applications          — arizalar
  POST    /admin/events/{id}/applications/decide   — ommaviy tasdiqlash/rad etish
  GET     /admin/events/{id}/applications/export   — Excel
  GET     /admin/events/{id}/badges                — tasdiqlanganlar bedjiklari (bitta PDF)
  PATCH/DELETE /admin/event-applications/{id}
  GET     /admin/event-applications/{id}/badge
"""
from __future__ import annotations

import io
import json
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.api.deps import ContentUser, CurrentUser, DbSession, OptionalUser, client_ip, require_roles
from app.api.scope import scoped_codes
from app.core.config import settings
from app.models import Event, EventApplication, EventForm, Role, User
from app.services import badge_service, verify_token
from app.services.logging_service import log_action, notify
from app.utils.i18n import pick
from app.utils.regions import REGION_BY_CODE, region_name

router = APIRouter(tags=["event-registration"])

Lang = Annotated[Literal["uz", "ru", "en"], Query(description="Til")]

#: Arizalarni ko'rib chiqadiganlar
EventStaff = Annotated[
    User, Depends(require_roles(Role.CONTENT, Role.SUPERADMIN, Role.ADMIN, Role.REPUBLIC))
]

QuestionType = Literal["short", "long", "single", "multiple", "dropdown", "number", "date", "email", "phone"]
CHOICE_TYPES = ("single", "multiple", "dropdown")
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MAX_BADGES_PER_FILE = 300
#: Bitta IP manzildan bir soatda topshirish mumkin bo'lgan arizalar
IP_HOURLY_LIMIT = 30


# ------------------------------------------------------------------ sxemalar
class Question(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9]{4,16}$")
    type: QuestionType
    label: str = Field(min_length=1, max_length=300)
    help: str | None = Field(default=None, max_length=500)
    required: bool = False
    options: list[str] = []

    @model_validator(mode="after")
    def _check(self) -> "Question":
        self.label = self.label.strip()
        self.help = (self.help or "").strip() or None
        if self.type in CHOICE_TYPES:
            cleaned: list[str] = []
            for option in self.options:
                value = " ".join(str(option).split())[:200]
                if value and value not in cleaned:
                    cleaned.append(value)
            if len(cleaned) < 2:
                raise ValueError(f"«{self.label}» savoliga kamida 2 ta variant kiriting")
            if len(cleaned) > 30:
                raise ValueError("Variantlar 30 tadan oshmasin")
            self.options = cleaned
        else:
            self.options = []
        return self


class FormIn(BaseModel):
    is_open: bool = False
    mode: Literal["direct", "form"] = "direct"
    intro: str | None = Field(default=None, max_length=3000)
    deadline: datetime | None = None
    capacity: int | None = Field(default=None, ge=1, le=100000)
    auto_approve: bool = False
    badge_enabled: bool = True
    badge_date: str | None = Field(default=None, max_length=64)
    #: Bedjik shabloni: fold | sheet | duplex
    badge_layout: Literal["fold", "sheet", "duplex"] = "fold"
    questions: list[Question] = Field(default=[], max_length=40)

    @model_validator(mode="after")
    def _check(self) -> "FormIn":
        ids = [question.id for question in self.questions]
        if len(ids) != len(set(ids)):
            raise ValueError("Savollar identifikatori takrorlanmasin")
        if self.mode == "form" and not self.questions:
            raise ValueError("Savollar bilan ro'yxatdan o'tish uchun kamida bitta savol qo'shing")
        self.intro = (self.intro or "").strip() or None
        self.badge_date = (self.badge_date or "").strip() or None
        return self


class EventBrief(BaseModel):
    id: int
    title: str | None = None
    location: str | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    cover: str | None = None
    date_text: str


class FormPublicOut(BaseModel):
    event: EventBrief
    exists: bool
    is_open: bool
    #: closed | deadline | full | None
    closed_reason: str | None = None
    mode: str = "direct"
    intro: str | None = None
    deadline: datetime | None = None
    capacity: int | None = None
    spots_left: int | None = None
    badge_enabled: bool = True
    questions: list[Question] = []


def clean_name(value: str | None) -> str | None:
    """Ortiqcha bo'shliqlarni olib tashlaydi; faqat harflar, apostrof va chiziqcha."""
    if value is None:
        return None
    value = " ".join(value.split())
    if value and not re.fullmatch(r"[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳʻʼ'`‘’\- ]+", value):
        raise ValueError("Ism-familiyada faqat harflar bo'lsin")
    return value or None


class ApplyIn(BaseModel):
    #: Familiya bo'lmasa — otasining ismi majburiy
    last_name: str | None = Field(default=None, max_length=60)
    first_name: str = Field(min_length=2, max_length=60)
    middle_name: str | None = Field(default=None, max_length=60)
    phone: str = Field(min_length=7, max_length=32)
    region_code: str = Field(pattern=r"^\d{2}$")
    answers: dict[str, Any] = {}
    #: Shaxsiy ma'lumotlarni qayta ishlashga rozilik
    consent: bool

    @field_validator("last_name", "first_name", "middle_name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return clean_name(value)

    @model_validator(mode="after")
    def _surname_or_patronymic(self) -> "ApplyIn":
        if not self.last_name and not self.middle_name:
            raise ValueError("Familiya yoki otasining ismini kiriting")
        if self.last_name and len(self.last_name) < 2:
            raise ValueError("Familiya juda qisqa")
        return self

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        digits = "".join(char for char in value if char.isdigit())
        if len(digits) < 9 or len(digits) > 15:
            raise ValueError("Telefon raqamini to'liq kiriting")
        return value.strip()


class ApplyOut(BaseModel):
    code: str
    status: str
    detail: str
    badge_id: str | None = None


class LookupIn(BaseModel):
    code: str = Field(min_length=4, max_length=16)
    phone: str = Field(min_length=7, max_length=32)


class ApplicationPublicOut(BaseModel):
    id: int
    code: str
    status: str
    full_name: str
    reject_reason: str | None = None
    badge_id: str | None = None
    badge_available: bool = False
    created_at: datetime
    event: EventBrief


class AnswerOut(BaseModel):
    id: str
    label: str
    value: str


class ApplicationAdminOut(BaseModel):
    id: int
    code: str
    status: str
    last_name: str | None = None
    first_name: str
    middle_name: str | None = None
    #: Bedjikda yoziladigan ism
    badge_name: str = ""
    phone: str
    region_code: str | None = None
    region_name: str | None = None
    answers: list[AnswerOut] = []
    reject_reason: str | None = None
    badge_id: str | None = None
    user_id: str | None = None
    created_at: datetime
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None


class ApplicationsPage(BaseModel):
    items: list[ApplicationAdminOut]
    total: int
    page: int
    pages: int
    counts: dict[str, int]


class FormAdminOut(FormIn):
    event: EventBrief
    exists: bool
    can_edit: bool
    counts: dict[str, int]
    effective_open: bool
    closed_reason: str | None = None
    updated_at: datetime | None = None


class DecideIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=1000)
    approve: bool
    reason: str | None = Field(default=None, max_length=500)


class ApplicationPatch(BaseModel):
    last_name: str | None = Field(default=None, max_length=60)
    first_name: str | None = Field(default=None, min_length=2, max_length=60)
    middle_name: str | None = Field(default=None, max_length=60)
    phone: str | None = Field(default=None, min_length=7, max_length=32)
    region_code: str | None = Field(default=None, pattern=r"^\d{2}$")


class FormSummary(BaseModel):
    event_id: int
    title: str | None = None
    starts_at: datetime
    is_published: bool = True
    has_form: bool = False
    is_open: bool = False
    effective_open: bool = False
    counts: dict[str, int] = {}


# ------------------------------------------------------------------ yordamchi
def _phone_key(phone: str) -> str:
    return "".join(char for char in phone if char.isdigit())[-9:]


def badge_label(no: int | None) -> str | None:
    return f"VL-{no:04d}" if no else None


def parse_badge(value: str) -> int | None:
    match = re.fullmatch(r"VL-?0*(\d{1,7})", (value or "").strip().upper())
    return int(match.group(1)) if match else None


def date_text(event: Event, override: str | None = None) -> str:
    """Bedjikdagi sana: 05.11.2026 · 05–07.11.2026 · 29.11–02.12.2026."""
    if override:
        return override
    start = event.starts_at
    end = event.ends_at
    if not end or end.date() <= start.date():
        return start.strftime("%d.%m.%Y")
    if start.year == end.year and start.month == end.month:
        return f"{start:%d}–{end:%d.%m.%Y}"
    if start.year == end.year:
        return f"{start:%d.%m}–{end:%d.%m.%Y}"
    return f"{start:%d.%m.%Y}–{end:%d.%m.%Y}"


def _brief(event: Event, lang: str = "uz", form: EventForm | None = None) -> EventBrief:
    return EventBrief(
        id=event.id,
        title=pick(event, "title", lang),
        location=pick(event, "location", lang),
        starts_at=event.starts_at,
        ends_at=event.ends_at,
        cover=event.cover,
        date_text=date_text(event, form.badge_date if form else None),
    )


def _questions(form: EventForm | None) -> list[Question]:
    if not form or not form.questions:
        return []
    try:
        return [Question(**item) for item in json.loads(form.questions)]
    except Exception:  # noqa: BLE001 — buzilgan JSON bo'lsa savolsiz
        return []


def _counts(db, event_id: int) -> dict[str, int]:
    rows = (
        db.query(EventApplication.status, func.count(EventApplication.id))
        .filter(EventApplication.event_id == event_id)
        .group_by(EventApplication.status)
        .all()
    )
    counts = {"pending": 0, "approved": 0, "rejected": 0}
    counts.update({key: int(value) for key, value in rows})
    counts["total"] = sum(counts[key] for key in ("pending", "approved", "rejected"))
    return counts


def _open_state(db, form: EventForm | None, event: Event) -> tuple[bool, str | None, int | None]:
    """(ochiqmi, yopiq sababi, qolgan joylar)."""
    if form is None or not form.is_open:
        return False, "closed", None
    now = datetime.utcnow()
    if form.deadline and now > form.deadline:
        return False, "deadline", None
    spots = None
    if form.capacity:
        approved = (
            db.query(func.count(EventApplication.id))
            .filter(EventApplication.event_id == event.id, EventApplication.status == "approved")
            .scalar()
            or 0
        )
        spots = max(0, form.capacity - approved)
        if spots == 0:
            return False, "full", 0
    return True, None, spots


def _load_event(db, event_id: int, *, published: bool = True) -> Event:
    query = db.query(Event).filter(Event.id == event_id)
    if published:
        query = query.filter(Event.is_published.is_(True))
    event = query.first()
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    return event


def _form(db, event_id: int) -> EventForm | None:
    return db.query(EventForm).filter(EventForm.event_id == event_id).first()


def _clean_answers(questions: list[Question], raw: dict[str, Any]) -> dict[str, Any]:
    """Javoblarni savol turiga qarab tekshiradi va tozalaydi."""
    result: dict[str, Any] = {}
    for question in questions:
        value = raw.get(question.id)
        label = question.label
        if question.type == "multiple":
            values = value if isinstance(value, list) else ([] if value in (None, "") else [value])
            values = [str(item) for item in values if str(item) in question.options]
            if not values:
                if question.required:
                    raise HTTPException(status.HTTP_400_BAD_REQUEST, f"«{label}» savoliga javob bering")
                continue
            result[question.id] = values
            continue

        text = "" if value is None else " ".join(str(value).split()) if question.type != "long" else str(value).strip()
        if not text:
            if question.required:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, f"«{label}» savoliga javob bering")
            continue
        if question.type in ("single", "dropdown") and text not in question.options:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"«{label}» uchun variantlardan birini tanlang")
        if question.type == "short" and len(text) > 300:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"«{label}» javobi juda uzun")
        if question.type == "long" and len(text) > 3000:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"«{label}» javobi juda uzun")
        if question.type == "number":
            try:
                float(text.replace(",", "."))
            except ValueError:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, f"«{label}» — son kiriting") from None
        if question.type == "date":
            try:
                date.fromisoformat(text)
            except ValueError:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, f"«{label}» — sanani to'g'ri kiriting") from None
        if question.type == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"«{label}» — e-pochta manzili noto'g'ri")
        if question.type == "phone" and len("".join(c for c in text if c.isdigit())) < 9:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"«{label}» — telefon raqami to'liq emas")
        result[question.id] = text
    return result


def _answers_out(questions: list[Question], raw: str | None) -> list[AnswerOut]:
    try:
        values = json.loads(raw) if raw else {}
    except ValueError:
        values = {}
    known = {question.id: question for question in questions}
    out: list[AnswerOut] = []
    for question_id, value in values.items():
        question = known.get(question_id)
        text = ", ".join(value) if isinstance(value, list) else str(value)
        out.append(AnswerOut(id=question_id, label=question.label if question else question_id, value=text))
    # Forma tartibida
    order = {question.id: index for index, question in enumerate(questions)}
    out.sort(key=lambda item: order.get(item.id, 999))
    return out


def _full_name(row: EventApplication) -> str:
    return " ".join(part for part in (row.last_name, row.first_name, row.middle_name) if part)


def badge_name(row: EventApplication) -> str:
    """Bedjikdagi ism: «Familiya Ism»; familiya bo'lmasa — «Ism Otasining ismi»."""
    if row.last_name:
        return f"{row.last_name} {row.first_name}"
    return " ".join(part for part in (row.first_name, row.middle_name) if part)


def _next_badge_no(db) -> int:
    return int(db.query(func.max(EventApplication.badge_no)).scalar() or 0) + 1


def _approve(db, row: EventApplication, reviewer: str | None) -> None:
    row.status = "approved"
    row.reject_reason = None
    row.reviewed_by = reviewer
    row.reviewed_at = datetime.utcnow()
    if not row.badge_no:
        row.badge_no = _next_badge_no(db)
        db.flush()


def _new_code(db) -> str:
    for _ in range(20):
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if not db.query(EventApplication.id).filter(EventApplication.code == code).first():
            return code
    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Qayta urinib ko'ring")


def _badge_data(row: EventApplication, event: Event, form: EventForm | None) -> badge_service.BadgeData:
    label = badge_label(row.badge_no) or ""
    return badge_service.BadgeData(
        # Otasining ismi yozilmaydi; familiya bo'lmasa — ism va otasining ismi
        full_name=badge_name(row),
        badge_id=label,
        date_text=date_text(event, form.badge_date if form else None),
        verify_url=f"{settings.public_url}/verify/{verify_token.sign('badge', label) if label else ''}",
    )


def _pdf_response(content: bytes, filename: str) -> Response:
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )


BadgeLayout = Annotated[
    Literal["fold", "sheet", "duplex"] | None,
    Query(description="Bedjik shabloni; bo'sh — tadbir sozlamasidagi"),
]


def _layout(form, layout: str | None) -> str:
    return layout or (form.badge_layout if form is not None and form.badge_layout else "fold")


def _badge_pdf(db, row: EventApplication, layout: str | None = None) -> Response:
    if row.status != "approved" or not row.badge_no:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bedjik faqat tasdiqlangan arizaga beriladi")
    event = _load_event(db, row.event_id, published=False)
    form = _form(db, row.event_id)
    if form is not None and not form.badge_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu tadbir uchun bedjik berilmaydi")
    chosen = _layout(form, layout)
    pdf = badge_service.build_pdf([_badge_data(row, event, form)], chosen)
    return _pdf_response(pdf, f"bedjik-{badge_label(row.badge_no)}-{chosen}.pdf")


def _public_out(db, row: EventApplication, lang: str = "uz") -> ApplicationPublicOut:
    event = _load_event(db, row.event_id, published=False)
    form = _form(db, row.event_id)
    badge_on = form is None or form.badge_enabled
    return ApplicationPublicOut(
        id=row.id,
        code=row.code,
        status=row.status,
        full_name=_full_name(row),
        reject_reason=row.reject_reason if row.status == "rejected" else None,
        badge_id=badge_label(row.badge_no) if row.status == "approved" else None,
        badge_available=row.status == "approved" and bool(row.badge_no) and badge_on,
        created_at=row.created_at,
        event=_brief(event, lang, form),
    )


# =================================================================== ochiq
@router.get("/events/{event_id}/registration", response_model=FormPublicOut)
def public_form(event_id: int, db: DbSession, lang: Lang = "uz"):
    event = _load_event(db, event_id)
    form = _form(db, event_id)
    is_open, reason, spots = _open_state(db, form, event)
    return FormPublicOut(
        event=_brief(event, lang, form),
        exists=form is not None,
        is_open=is_open,
        closed_reason=reason,
        mode=form.mode if form else "direct",
        intro=form.intro if form else None,
        deadline=form.deadline if form else None,
        capacity=form.capacity if form else None,
        spots_left=spots,
        badge_enabled=form.badge_enabled if form else True,
        questions=_questions(form) if form and form.mode == "form" else [],
    )


@router.post("/events/{event_id}/register", response_model=ApplyOut, status_code=status.HTTP_201_CREATED)
def apply(event_id: int, payload: ApplyIn, request: Request, db: DbSession, viewer: OptionalUser = None):
    event = _load_event(db, event_id)
    form = _form(db, event_id)
    is_open, reason, _ = _open_state(db, form, event)
    if not is_open:
        message = {
            "deadline": "Ariza qabul qilish muddati tugagan",
            "full": "Barcha joylar band bo'ldi",
        }.get(reason or "", "Bu tadbirga ro'yxatdan o'tish yopiq")
        raise HTTPException(status.HTTP_409_CONFLICT, message)
    if not payload.consent:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Shaxsiy ma'lumotlarni qayta ishlashga rozilik bering")
    if payload.region_code not in REGION_BY_CODE:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Hududni tanlang")

    ip = client_ip(request)
    recent = (
        db.query(func.count(EventApplication.id))
        .filter(EventApplication.ip == ip, EventApplication.created_at > datetime.utcnow() - timedelta(hours=1))
        .scalar()
        or 0
    )
    if ip and ip != "-" and recent >= IP_HOURLY_LIMIT:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Juda ko'p ariza yuborildi. Birozdan so'ng urinib ko'ring")

    key = _phone_key(payload.phone)
    existing = (
        db.query(EventApplication)
        .filter(EventApplication.event_id == event_id, EventApplication.phone_key == key)
        .first()
    )
    if existing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Bu telefon raqami bilan ushbu tadbirga ariza topshirilgan. "
            "Holatini «Arizam holati» bo'limida tekshiring",
        )

    answers = _clean_answers(_questions(form) if form.mode == "form" else [], payload.answers or {})
    row = EventApplication(
        event_id=event_id,
        code=_new_code(db),
        last_name=payload.last_name,
        first_name=payload.first_name,
        middle_name=payload.middle_name,
        phone=payload.phone,
        phone_key=key,
        region_code=payload.region_code,
        answers=json.dumps(answers, ensure_ascii=False) if answers else None,
        status="pending",
        user_id=viewer.user_id if viewer else None,
        created_at=datetime.utcnow(),
        ip=ip,
    )
    db.add(row)
    try:
        db.flush()
        if form.auto_approve:
            _approve(db, row, None)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Bu telefon raqami bilan ushbu tadbirga ariza topshirilgan",
        ) from None

    if row.user_id:
        notify(
            db, row.user_id, "Ariza qabul qilindi",
            f"«{event.title_uz}» tadbiriga arizangiz qabul qilindi. Ariza raqami: {row.code}",
            type_="info", link="/cabinet/card",
        )
    approved = row.status == "approved"
    return ApplyOut(
        code=row.code,
        status=row.status,
        badge_id=badge_label(row.badge_no) if approved else None,
        detail=(
            "Arizangiz tasdiqlandi — bedjikni yuklab olishingiz mumkin"
            if approved
            else "Arizangiz qabul qilindi. Tasdiqlangach bedjikni yuklab olasiz"
        ),
    )


def _find_by_code(db, payload: LookupIn) -> EventApplication:
    row = (
        db.query(EventApplication)
        .filter(EventApplication.code == payload.code.strip().upper())
        .first()
    )
    if row is None or row.phone_key != _phone_key(payload.phone):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Ariza topilmadi — ariza raqami va telefonni tekshiring",
        )
    return row


@router.post("/events/applications/lookup", response_model=ApplicationPublicOut)
def lookup(payload: LookupIn, db: DbSession, lang: Lang = "uz"):
    return _public_out(db, _find_by_code(db, payload), lang)


@router.post("/events/applications/badge")
def public_badge(payload: LookupIn, db: DbSession, layout: BadgeLayout = None):
    return _badge_pdf(db, _find_by_code(db, payload), layout)


# =================================================================== kabinet
def _mine_query(db, user: User):
    conditions = [EventApplication.user_id == user.user_id]
    if user.phone:
        key = _phone_key(user.phone)
        if len(key) == 9:
            conditions.append(EventApplication.phone_key == key)
    return db.query(EventApplication).filter(or_(*conditions))


@router.get("/my/event-applications", response_model=list[ApplicationPublicOut])
def my_applications(user: CurrentUser, db: DbSession, lang: Lang = "uz"):
    rows = _mine_query(db, user).order_by(EventApplication.created_at.desc()).limit(100).all()
    out = []
    for row in rows:
        try:
            out.append(_public_out(db, row, lang))
        except HTTPException:
            continue  # tadbir o'chirilgan
    return out


@router.get("/my/event-applications/{application_id}/badge")
def my_badge(application_id: int, user: CurrentUser, db: DbSession, layout: BadgeLayout = None):
    row = _mine_query(db, user).filter(EventApplication.id == application_id).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ariza topilmadi")
    return _badge_pdf(db, row, layout)


# =================================================================== panel
def _is_editor(user: User) -> bool:
    return user.role in Role.CONTENT_MANAGERS


def _scoped(query, user: User):
    """Hudud administratori va respublika koordinatori — faqat o'z hududlari."""
    if _is_editor(user):
        return query
    codes = scoped_codes(user)
    if codes is None:
        return query
    return query.filter(EventApplication.region_code.in_(codes or [""]))


def _admin_row(db, row: EventApplication, questions: list[Question]) -> ApplicationAdminOut:
    return ApplicationAdminOut(
        id=row.id,
        code=row.code,
        status=row.status,
        last_name=row.last_name,
        first_name=row.first_name,
        middle_name=row.middle_name,
        badge_name=badge_name(row),
        phone=row.phone,
        region_code=row.region_code,
        region_name=region_name(row.region_code) if row.region_code else None,
        answers=_answers_out(questions, row.answers),
        reject_reason=row.reject_reason,
        badge_id=badge_label(row.badge_no),
        user_id=row.user_id,
        created_at=row.created_at,
        reviewed_by=row.reviewed_by,
        reviewed_at=row.reviewed_at,
    )


@router.get("/admin/event-registrations", response_model=list[FormSummary])
def registrations_overview(user: EventStaff, db: DbSession):
    """Tadbirlar va ularning ro'yxatdan o'tish holati.

    Matbuot xizmati/bosh administrator — barcha tadbirlar (yangi forma ochish uchun);
    hudud xodimlari — faqat ro'yxatdan o'tish yoqilgan tadbirlar.
    """
    forms = {form.event_id: form for form in db.query(EventForm).all()}
    query = db.query(Event)
    if _is_editor(user):
        border = datetime.utcnow() - timedelta(days=400)
        query = query.filter(or_(Event.starts_at >= border, Event.id.in_(list(forms) or [0])))
    else:
        query = query.filter(Event.id.in_(list(forms) or [0]))
    events = query.order_by(Event.starts_at.desc()).limit(300).all()

    count_rows = (
        _scoped(db.query(EventApplication.event_id, EventApplication.status, func.count(EventApplication.id)), user)
        .group_by(EventApplication.event_id, EventApplication.status)
        .all()
    )
    counts_by_event: dict[int, dict[str, int]] = {}
    for event_id, state, value in count_rows:
        bucket = counts_by_event.setdefault(event_id, {"pending": 0, "approved": 0, "rejected": 0})
        bucket[state] = int(value)

    out = []
    for event in events:
        form = forms.get(event.id)
        counts = counts_by_event.get(event.id, {"pending": 0, "approved": 0, "rejected": 0})
        counts["total"] = sum(counts.get(key, 0) for key in ("pending", "approved", "rejected"))
        out.append(
            FormSummary(
                event_id=event.id,
                title=event.title_uz,
                starts_at=event.starts_at,
                is_published=bool(event.is_published),
                has_form=form is not None,
                is_open=bool(form and form.is_open),
                effective_open=_open_state(db, form, event)[0] if form else False,
                counts=counts,
            )
        )
    return out


@router.get("/admin/events/{event_id}/registration", response_model=FormAdminOut)
def admin_form(event_id: int, user: EventStaff, db: DbSession):
    event = _load_event(db, event_id, published=False)
    form = _form(db, event_id)
    is_open, reason, _ = _open_state(db, form, event)
    base = (
        FormIn(
            is_open=form.is_open, mode=form.mode, intro=form.intro, deadline=form.deadline,
            capacity=form.capacity, auto_approve=form.auto_approve, badge_enabled=form.badge_enabled,
            badge_date=form.badge_date, badge_layout=form.badge_layout or "fold",
            questions=_questions(form) if form.mode == "form" else [],
        )
        if form
        else FormIn()
    )
    return FormAdminOut(
        **base.model_dump(),
        event=_brief(event, "uz", form),
        exists=form is not None,
        can_edit=_is_editor(user),
        counts=_counts(db, event_id),
        effective_open=is_open,
        closed_reason=reason,
        updated_at=form.updated_at if form else None,
    )


@router.put("/admin/events/{event_id}/registration", response_model=FormAdminOut)
def save_form(event_id: int, payload: FormIn, user: ContentUser, db: DbSession, request: Request):
    _load_event(db, event_id, published=False)
    form = _form(db, event_id)
    if form is None:
        form = EventForm(event_id=event_id, created_at=datetime.utcnow())
        db.add(form)
    form.is_open = payload.is_open
    form.mode = payload.mode
    form.intro = payload.intro
    deadline = payload.deadline
    if deadline is not None and deadline.tzinfo is not None:
        # Brauzer vaqt mintaqasi bilan yuboradi — bazada UTC saqlanadi
        deadline = deadline.astimezone(timezone.utc).replace(tzinfo=None)
    form.deadline = deadline
    form.capacity = payload.capacity
    form.auto_approve = payload.auto_approve
    form.badge_enabled = payload.badge_enabled
    form.badge_date = payload.badge_date
    form.badge_layout = payload.badge_layout
    form.questions = json.dumps([question.model_dump() for question in payload.questions], ensure_ascii=False)
    form.updated_at = datetime.utcnow()
    form.updated_by = user.user_id
    db.commit()
    log_action(db, user.user_id, "event_form_saved", f"tadbir #{event_id}", client_ip(request))
    return admin_form(event_id, user, db)


@router.get("/admin/events/{event_id}/applications", response_model=ApplicationsPage)
def list_applications(
    event_id: int,
    user: EventStaff,
    db: DbSession,
    status_filter: Literal["pending", "approved", "rejected"] | None = Query(None, alias="status"),
    q: str | None = None,
    region: str | None = Query(None, pattern=r"^\d{2}$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
):
    _load_event(db, event_id, published=False)
    form = _form(db, event_id)
    questions = _questions(form)
    query = _scoped(db.query(EventApplication).filter(EventApplication.event_id == event_id), user)

    counts_rows = query.with_entities(EventApplication.status, func.count(EventApplication.id)).group_by(
        EventApplication.status
    ).all()
    counts = {"pending": 0, "approved": 0, "rejected": 0}
    counts.update({key: int(value) for key, value in counts_rows})
    counts["total"] = sum(counts.values())

    if status_filter:
        query = query.filter(EventApplication.status == status_filter)
    if region:
        query = query.filter(EventApplication.region_code == region)
    if q:
        like = f"%{q.strip()}%"
        badge_no = parse_badge(q)
        conditions = [
            EventApplication.last_name.ilike(like),
            EventApplication.first_name.ilike(like),
            EventApplication.phone.ilike(like),
            EventApplication.code.ilike(like),
        ]
        if badge_no:
            conditions.append(EventApplication.badge_no == badge_no)
        query = query.filter(or_(*conditions))

    total = query.count()
    rows = (
        query.order_by(EventApplication.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return ApplicationsPage(
        items=[_admin_row(db, row, questions) for row in rows],
        total=total,
        page=page,
        pages=max(1, (total + per_page - 1) // per_page),
        counts=counts,
    )


@router.post("/admin/events/{event_id}/applications/decide", response_model=dict)
def decide(event_id: int, payload: DecideIn, user: EventStaff, db: DbSession, request: Request):
    event = _load_event(db, event_id, published=False)
    form = _form(db, event_id)
    rows = (
        _scoped(db.query(EventApplication), user)
        .filter(EventApplication.event_id == event_id, EventApplication.id.in_(payload.ids))
        .order_by(EventApplication.created_at)
        .all()
    )
    if not payload.approve and not (payload.reason or "").strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rad etish sababini yozing")

    if payload.approve and form and form.capacity:
        approved = _counts(db, event_id)["approved"]
        new = sum(1 for row in rows if row.status != "approved")
        if approved + new > form.capacity:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Joylar soni {form.capacity} ta: yana {max(0, form.capacity - approved)} ta tasdiqlash mumkin",
            )

    changed = 0
    for row in rows:
        if payload.approve:
            if row.status == "approved":
                continue
            _approve(db, row, user.user_id)
        else:
            if row.status == "rejected" and row.reject_reason == payload.reason:
                continue
            row.status = "rejected"
            row.reject_reason = payload.reason.strip()
            row.reviewed_by = user.user_id
            row.reviewed_at = datetime.utcnow()
        changed += 1
        if row.user_id:
            notify(
                db, row.user_id,
                "Arizangiz tasdiqlandi" if payload.approve else "Arizangiz rad etildi",
                (
                    f"«{event.title_uz}» — bedjikni kabinetdan yuklab oling. Bedjik raqami: {badge_label(row.badge_no)}"
                    if payload.approve
                    else f"«{event.title_uz}»: {row.reject_reason}"
                ),
                type_="success" if payload.approve else "warning",
                link="/cabinet/card",
            )
    db.commit()
    log_action(
        db, user.user_id, "event_applications_decided",
        f"tadbir #{event_id}: {'tasdiq' if payload.approve else 'rad'} {changed} ta", client_ip(request),
    )
    return {"affected": changed, "skipped": len(payload.ids) - changed}


def _admin_application(db, user: User, application_id: int) -> EventApplication:
    row = _scoped(db.query(EventApplication), user).filter(EventApplication.id == application_id).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ariza topilmadi")
    return row


@router.patch("/admin/event-applications/{application_id}", response_model=ApplicationAdminOut)
def edit_application(application_id: int, payload: ApplicationPatch, user: EventStaff, db: DbSession, request: Request):
    """Ism-familiyadagi xatoni bedjik chiqarishdan oldin to'g'rilash."""
    row = _admin_application(db, user, application_id)
    data = payload.model_dump(exclude_unset=True)
    for field in ("last_name", "first_name", "middle_name"):
        if field in data:
            try:
                value = clean_name(data[field])
            except ValueError as error:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
            if field == "first_name" and not value:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ism bo'sh bo'lmasin")
            setattr(row, field, value)
    if not row.last_name and not row.middle_name:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Familiya yoki otasining ismi bo'lishi kerak")
    if "phone" in data and data["phone"]:
        key = _phone_key(data["phone"])
        clash = (
            db.query(EventApplication.id)
            .filter(
                EventApplication.event_id == row.event_id,
                EventApplication.phone_key == key,
                EventApplication.id != row.id,
            )
            .first()
        )
        if clash:
            raise HTTPException(status.HTTP_409_CONFLICT, "Bu telefon bilan boshqa ariza bor")
        row.phone = data["phone"].strip()
        row.phone_key = key
    if "region_code" in data and data["region_code"]:
        if data["region_code"] not in REGION_BY_CODE:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Hudud noto'g'ri")
        row.region_code = data["region_code"]
    db.commit()
    log_action(db, user.user_id, "event_application_edited", row.code, client_ip(request))
    return _admin_row(db, row, _questions(_form(db, row.event_id)))


@router.delete("/admin/event-applications/{application_id}", response_model=dict)
def delete_application(application_id: int, user: EventStaff, db: DbSession, request: Request):
    row = _admin_application(db, user, application_id)
    code = row.code
    db.delete(row)
    db.commit()
    log_action(db, user.user_id, "event_application_deleted", code, client_ip(request))
    return {"detail": "O'chirildi"}


@router.get("/admin/event-applications/{application_id}/badge")
def admin_badge(application_id: int, user: EventStaff, db: DbSession, layout: BadgeLayout = None):
    return _badge_pdf(db, _admin_application(db, user, application_id), layout)


@router.get("/admin/events/{event_id}/badges")
def admin_badges(
    event_id: int,
    user: EventStaff,
    db: DbSession,
    ids: str | None = Query(None, description="Vergul bilan ajratilgan ariza ID'lari"),
    layout: BadgeLayout = None,
):
    """Tasdiqlangan volontyorlar bedjiklari — bitta PDF (har biri alohida varaq)."""
    event = _load_event(db, event_id, published=False)
    form = _form(db, event_id)
    if form is not None and not form.badge_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu tadbir uchun bedjik berilmaydi")
    query = _scoped(db.query(EventApplication), user).filter(
        EventApplication.event_id == event_id,
        EventApplication.status == "approved",
        EventApplication.badge_no.isnot(None),
    )
    if ids:
        try:
            wanted = [int(part) for part in ids.split(",") if part.strip()]
        except ValueError:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "ID'lar noto'g'ri") from None
        query = query.filter(EventApplication.id.in_(wanted))
    rows = query.order_by(EventApplication.last_name, EventApplication.first_name).all()
    rows.sort(key=lambda item: badge_name(item).lower())
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tasdiqlangan volontyor yo'q")
    if len(rows) > MAX_BADGES_PER_FILE:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Bir faylda ko'pi bilan {MAX_BADGES_PER_FILE} ta bedjik — hudud bo'yicha filtrlab yuklang",
        )
    chosen = _layout(form, layout)
    pdf = badge_service.build_pdf([_badge_data(row, event, form) for row in rows], chosen)
    return _pdf_response(pdf, f"bedjiklar-tadbir-{event_id}-{chosen}.pdf")


@router.get("/admin/events/{event_id}/applications/export")
def export_applications(event_id: int, user: EventStaff, db: DbSession):
    """Arizalar va javoblar — Excel (Google Forms javoblari jadvali kabi)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    event = _load_event(db, event_id, published=False)
    questions = _questions(_form(db, event_id))
    rows = (
        _scoped(db.query(EventApplication), user)
        .filter(EventApplication.event_id == event_id)
        .order_by(EventApplication.created_at)
        .all()
    )
    labels = {"pending": "Kutilmoqda", "approved": "Tasdiqlangan", "rejected": "Rad etilgan"}
    book = Workbook()
    sheet = book.active
    sheet.title = "Arizalar"
    header = [
        "№", "Ariza raqami", "Holat", "Bedjik ID", "Familiya", "Ism", "Otasining ismi",
        "Telefon", "Hudud", *[question.label for question in questions], "Topshirilgan vaqt", "Rad etish sababi",
    ]
    sheet.append(header)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="004387")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for index, row in enumerate(rows, start=1):
        try:
            values = json.loads(row.answers) if row.answers else {}
        except ValueError:
            values = {}
        answers = []
        for question in questions:
            value = values.get(question.id, "")
            answers.append(", ".join(value) if isinstance(value, list) else value)
        sheet.append([
            index, row.code, labels.get(row.status, row.status), badge_label(row.badge_no) or "",
            row.last_name, row.first_name, row.middle_name or "", row.phone,
            region_name(row.region_code) or "", *answers,
            (row.created_at + timedelta(hours=5)).strftime("%d.%m.%Y %H:%M"), row.reject_reason or "",
        ])
    for column in range(1, len(header) + 1):
        letter = get_column_letter(column)
        width = max(len(str(cell.value or "")) for cell in sheet[letter])
        sheet.column_dimensions[letter].width = min(48, max(10, width + 2))
    sheet.freeze_panes = "A2"
    buffer = io.BytesIO()
    book.save(buffer)
    title = re.sub(r"[^A-Za-z0-9]+", "-", (event.title_uz or "tadbir"))[:40].strip("-") or "tadbir"
    return Response(
        content=buffer.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="arizalar-{title}.xlsx"'},
    )


# ------------------------------------------------------ tadbirlar ro'yxati uchun
def registration_flags(db, event_ids: list[int]) -> dict[int, bool]:
    """{tadbir_id: ro'yxat ochiqmi} — saytdagi tadbirlar ro'yxati uchun."""
    if not event_ids:
        return {}
    forms = db.query(EventForm).filter(EventForm.event_id.in_(event_ids), EventForm.is_open.is_(True)).all()
    events = {row.id: row for row in db.query(Event).filter(Event.id.in_([form.event_id for form in forms])).all()}
    flags: dict[int, bool] = {}
    for form in forms:
        event = events.get(form.event_id)
        if event is not None:
            flags[form.event_id] = _open_state(db, form, event)[0]
    return flags
