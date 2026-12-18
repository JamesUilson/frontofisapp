"""Tadbir davomati: QR kod yaratish, skaner qilish va qo'lda belgilash.

Xavfsizlik: QR kod ichidagi token har 30 soniyada yangilanadi va tadbir
maxfiy kalitidan HMAC bilan hisoblanadi. Shu sababli QR kodning surati
boshqa joyga yuborilsa ham, 1 daqiqadan keyin yaroqsiz bo'ladi.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.api.deps import CurrentUser, DbSession, client_ip
from app.core.config import settings
from app.api.scope import in_scope, is_global
from app.models import AttendanceEvent, AttendanceRecord, Role, User
from app.schemas.common import Message
from app.services import rating_service
from app.services.logging_service import log_action, notify
from app.utils.regions import region_name

router = APIRouter(prefix="/attendance", tags=["attendance"])

#: QR token qancha vaqt amal qiladi (soniya)
TOKEN_WINDOW = 30
#: Nechta oldingi oyna qabul qilinadi (sekin internet uchun zaxira)
TOKEN_GRACE_WINDOWS = 2


# ----------------------------------------------------------------- yordamchi
def _token_for(secret: str, window: int) -> str:
    raw = f"{secret}:{window}".encode()
    return hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()[:12]


def current_token(secret: str) -> str:
    return _token_for(secret, int(time.time()) // TOKEN_WINDOW)


def token_valid(secret: str, token: str) -> bool:
    now_window = int(time.time()) // TOKEN_WINDOW
    return any(
        hmac.compare_digest(_token_for(secret, now_window - offset), token)
        for offset in range(TOKEN_GRACE_WINDOWS + 1)
    )


#: Tadbir boshlanishidan necha daqiqa oldin skaner ochiladi
EARLY_MINUTES = 30
#: Tadbir tugaganidan keyin qabul qilinadigan qo'shimcha vaqt
GRACE_MINUTES = 15
#: Shundan kech kelgan ishtirokchi «kechikdi» deb belgilanadi
LATE_MINUTES = 15


def event_window(event: AttendanceEvent, now: datetime | None = None) -> tuple[str, str]:
    """Tadbirning vaqt holati: («upcoming» | «open» | «closed», izoh).

    Tadbir soat 14:00–17:00 ga belgilangan bo'lsa, QR 13:30 dan 17:15 gacha
    ishlaydi; undan keyin davomat qabul qilinmaydi.
    """
    now = now or datetime.utcnow()
    starts = event.starts_at
    ends = event.ends_at

    if starts and now < starts - timedelta(minutes=EARLY_MINUTES):
        left = starts - now
        hours, minutes = divmod(int(left.total_seconds()) // 60, 60)
        when = f"{hours} soat {minutes} daqiqa" if hours else f"{minutes} daqiqa"
        return "upcoming", f"Tadbir hali boshlanmadi — {when} qoldi"

    if ends and now > ends + timedelta(minutes=GRACE_MINUTES):
        return "closed", (
            f"Tadbir vaqti tugagan ({ends.strftime('%H:%M')}). Davomat qabul qilinmaydi"
        )

    # Tugash vaqti ko'rsatilmagan bo'lsa — boshlanishidan 12 soat ishlaydi
    if not ends and starts and now > starts + timedelta(hours=12):
        return "closed", "Tadbir vaqti tugagan. Davomat qabul qilinmaydi"

    return "open", ""


def ensure_event_open(db, event: AttendanceEvent) -> None:
    """Skaner/kod orqali davomatga ruxsat bormi — tekshiradi.

    Vaqti o'tgan tadbir shu yerda avtomatik yopiladi, shunday qilib
    ro'yxatlarda ham «yopilgan» bo'lib ko'rinadi.
    """
    if not event.is_open:
        raise HTTPException(status.HTTP_409_CONFLICT, "Tadbir yopilgan")

    state, message = event_window(event)
    if state == "upcoming":
        raise HTTPException(status.HTTP_409_CONFLICT, message)
    if state == "closed":
        event.is_open = False
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, message)


def can_manage_events(user: User) -> bool:
    """Tadbir yaratish va davomat belgilash huquqi.

    Tadbirni **hudud administratori** (hududiy koordinator), respublika
    koordinatori va bosh koordinator tashkil qiladi. Tumanlarga mas'ul
    koordinatorlar va a'zolar esa tadbirda qatnashadi: QR kodni skaner
    qilib davomatdan o'tadi va sertifikat oladi.
    """
    return user.role in Role.STAFF_MANAGERS


def _event_scope_ok(user: User, event: AttendanceEvent) -> bool:
    if is_global(user):
        return True
    if event.created_by == user.user_id:
        return True
    if user.role in (Role.ADMIN, Role.REPUBLIC):
        return in_scope(user, event.region_code)
    # koordinator va a'zo — faqat o'z hududi
    return bool(user.district) and user.district == event.region_code


# -------------------------------------------------------------------- sxemalar
class EventCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str | None = None
    location: str | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    points: int = Field(2, ge=0, le=10)
    event_type: str = Field("event", pattern="^(event|raid|meeting)$")


class EventOut(BaseModel):
    id: int
    code: str
    title: str
    description: str | None = None
    location: str | None = None
    region_code: str | None = None
    region_name: str | None = None
    created_by: str
    created_by_name: str | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    points: int
    is_open: bool
    event_type: str
    checked_in: int = 0
    total_expected: int = 0
    my_status: str | None = None
    #: upcoming — hali boshlanmadi, open — davomat ochiq, closed — vaqti tugagan
    time_state: str = "open"
    time_note: str | None = None


class QrOut(BaseModel):
    code: str
    token: str
    payload: str
    expires_in: int
    checked_in: int


class ScanIn(BaseModel):
    code: str
    token: str


class ManualIn(BaseModel):
    user_id: str
    status: str = Field("present", pattern="^(present|late|absent|excused)$")
    note: str | None = None


class RecordOut(BaseModel):
    id: int
    user_id: str
    full_name: str | None = None
    check_in_at: datetime | None = None
    check_out_at: datetime | None = None
    method: str
    status: str
    points_awarded: float = 0
    note: str | None = None


def _event_out(db, event: AttendanceEvent, viewer: User | None = None) -> EventOut:
    checked = (
        db.query(func.count(AttendanceRecord.id))
        .filter(AttendanceRecord.event_id == event.id, AttendanceRecord.status != "absent")
        .scalar()
        or 0
    )
    expected = (
        db.query(func.count(User.id))
        .filter(
            User.role.in_([Role.USER, Role.MEMBER]),
            User.is_active.is_(True),
            User.district == event.region_code,
        )
        .scalar()
        or 0
    )
    author = db.query(User).filter(User.user_id == event.created_by).first()
    mine = None
    if viewer:
        row = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.event_id == event.id, AttendanceRecord.user_id == viewer.user_id)
            .first()
        )
        mine = row.status if row else None

    state, note = event_window(event)
    if not event.is_open:
        state = "closed"

    return EventOut(
        id=event.id,
        code=event.code,
        title=event.title,
        description=event.description,
        location=event.location,
        region_code=event.region_code,
        region_name=region_name(event.region_code),
        created_by=event.created_by,
        created_by_name=author.full_name if author else None,
        starts_at=event.starts_at,
        ends_at=event.ends_at,
        points=event.points,
        is_open=event.is_open,
        event_type=event.event_type,
        checked_in=int(checked),
        total_expected=int(expected),
        my_status=mine,
        time_state=state,
        time_note=note or None,
    )


# --------------------------------------------------------------------- tadbir
@router.post("/events", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventCreate, user: CurrentUser, db: DbSession, request: Request):
    """Tadbir yaratish — koordinator, respublika koordinatori va adminlar."""
    if not can_manage_events(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tadbir yaratish huquqi yo'q")

    event = AttendanceEvent(
        code=secrets.token_urlsafe(6)[:8].upper().replace("_", "X").replace("-", "Y"),
        secret=secrets.token_hex(16),
        title=payload.title.strip(),
        description=payload.description,
        location=payload.location,
        region_code=user.district,
        created_by=user.user_id,
        starts_at=payload.starts_at or datetime.utcnow(),
        ends_at=payload.ends_at,
        points=payload.points,
        event_type=payload.event_type,
        is_open=True,
    )
    db.add(event)
    db.commit()

    # Hududdagi koordinator va a'zolarga xabar beramiz — QR kodni kutishsin
    members = (
        db.query(User)
        .filter(
            User.role.in_([Role.USER, Role.MEMBER]),
            User.is_active.is_(True),
            User.district == event.region_code,
        )
        .all()
    )
    for member in members:
        notify(
            db,
            member.user_id,
            "Yangi tadbir",
            f"{event.title} — QR kodni skaner qilib kelganingizni tasdiqlang",
            "info",
            "/cabinet/scan",
        )

    log_action(db, user.user_id, "event_created", f"{event.code} — {event.title}", client_ip(request))
    return _event_out(db, event, user)


@router.get("/events", response_model=list[EventOut])
def list_events(
    user: CurrentUser,
    db: DbSession,
    only_open: bool = False,
    limit: int = Query(50, ge=1, le=200),
):
    """Tadbirlar ro'yxati — foydalanuvchi doirasiga mos."""
    query = db.query(AttendanceEvent)

    if is_global(user):
        pass
    elif user.role in (Role.ADMIN, Role.REPUBLIC):
        codes = [code for code in (user.supervised_codes if user.role == Role.REPUBLIC else [user.district]) if code]
        query = query.filter(AttendanceEvent.region_code.in_(codes or [""]))
    elif user.role == Role.MEMBER:
        query = query.filter(AttendanceEvent.created_by == (user.mentor_id or ""))
    else:
        query = query.filter(AttendanceEvent.created_by == user.user_id)

    if only_open:
        query = query.filter(AttendanceEvent.is_open.is_(True))

    rows = query.order_by(AttendanceEvent.starts_at.desc()).limit(limit).all()
    return [_event_out(db, row, user) for row in rows]


@router.get("/events/{code}", response_model=EventOut)
def event_detail(code: str, user: CurrentUser, db: DbSession):
    event = db.query(AttendanceEvent).filter(AttendanceEvent.code == code.upper()).first()
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    if not _event_scope_ok(user, event) and user.role != Role.MEMBER:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu tadbir sizga tegishli emas")
    return _event_out(db, event, user)


@router.get("/events/{code}/qr", response_model=QrOut)
def event_qr(code: str, user: CurrentUser, db: DbSession, request: Request):
    """Ekranga chiqariladigan QR kod uchun joriy token (har 30 soniyada yangilanadi)."""
    event = db.query(AttendanceEvent).filter(AttendanceEvent.code == code.upper()).first()
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    if not can_manage_events(user) or not _event_scope_ok(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "QR kodni faqat tadbir tashkilotchisi ko'radi")
    # Vaqti tugagan tadbirga QR berilmaydi
    ensure_event_open(db, event)

    token = current_token(event.secret)
    base = str(request.base_url).rstrip("/")
    checked = (
        db.query(func.count(AttendanceRecord.id))
        .filter(AttendanceRecord.event_id == event.id, AttendanceRecord.status != "absent")
        .scalar()
        or 0
    )
    return QrOut(
        code=event.code,
        token=token,
        payload=f"{base}/cabinet/scan?e={event.code}&t={token}",
        expires_in=TOKEN_WINDOW - int(time.time()) % TOKEN_WINDOW,
        checked_in=int(checked),
    )


@router.post("/events/{code}/close", response_model=Message)
def close_event(code: str, user: CurrentUser, db: DbSession, request: Request):
    event = db.query(AttendanceEvent).filter(AttendanceEvent.code == code.upper()).first()
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    if not can_manage_events(user) or not _event_scope_ok(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")

    event.is_open = False
    event.ends_at = event.ends_at or datetime.utcnow()
    db.commit()
    log_action(db, user.user_id, "event_closed", event.code, client_ip(request))
    return Message(detail="Tadbir yopildi — skaner endi ishlamaydi")


# --------------------------------------------------------------------- skaner
@router.post("/scan", response_model=Message)
def scan(payload: ScanIn, user: CurrentUser, db: DbSession, request: Request):
    """A'zo QR kodni skaner qildi — davomat qayd etiladi va ball beriladi."""
    event = db.query(AttendanceEvent).filter(AttendanceEvent.code == payload.code.upper()).first()
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    ensure_event_open(db, event)
    if not token_valid(event.secret, payload.token.strip()):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "QR kod eskirgan. Ekrandagi yangi kodni qayta skaner qiling",
        )
    if event.region_code and user.district and event.region_code != user.district and not is_global(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu tadbir boshqa hududga tegishli")

    existing = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.event_id == event.id, AttendanceRecord.user_id == user.user_id)
        .first()
    )
    if existing and existing.check_in_at:
        # Ikkinchi skaner — chiqishni qayd etamiz (ball qayta berilmaydi)
        if existing.check_out_at:
            return Message(detail="Davomatingiz allaqachon qayd etilgan")
        existing.check_out_at = datetime.utcnow()
        db.commit()
        return Message(detail="Ketganingiz qayd etildi. Rahmat!")

    now = datetime.utcnow()
    late = event.starts_at and now > event.starts_at + timedelta(minutes=LATE_MINUTES)
    record = existing or AttendanceRecord(event_id=event.id, user_id=user.user_id)
    record.check_in_at = now
    record.method = "qr"
    record.status = "late" if late else "present"
    record.marked_by = None
    db.add(record)
    db.commit()

    points = event.points * (0.5 if late else 1)
    if points > 0:
        change = rating_service.award(
            db,
            user.user_id,
            points=points,
            source_type="attendance",
            source_id=event.code,
            reason=f"«{event.title}» tadbirida qatnashdi",
        )
        record.points_awarded = points
        db.commit()
        detail = (
            f"Qabul qilindi! {points} ball qo'shildi"
            + (f" (reyting: {change.new_rating})" if change else "")
        )
    else:
        detail = "Davomatingiz qayd etildi"

    log_action(db, user.user_id, "attendance_scan", f"{event.code} ({record.status})", client_ip(request))
    return Message(detail=("Kechikib keldingiz. " if late else "") + detail)


# ------------------------------------------------------------------- davomat
@router.get("/events/{code}/records", response_model=list[RecordOut])
def event_records(code: str, user: CurrentUser, db: DbSession):
    """Tadbir davomati — tashkilotchi va yuqori rollar uchun."""
    event = db.query(AttendanceEvent).filter(AttendanceEvent.code == code.upper()).first()
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    if not can_manage_events(user) or not _event_scope_ok(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")

    rows = db.query(AttendanceRecord).filter(AttendanceRecord.event_id == event.id).all()
    names = {
        row.user_id: row.full_name
        for row in db.query(User).filter(User.user_id.in_([r.user_id for r in rows] or [""])).all()
    }
    return [
        RecordOut(
            id=row.id,
            user_id=row.user_id,
            full_name=names.get(row.user_id),
            check_in_at=row.check_in_at,
            check_out_at=row.check_out_at,
            method=row.method,
            status=row.status,
            points_awarded=round(float(row.points_awarded or 0), 2),
            note=row.note,
        )
        for row in rows
    ]


class ParticipantOut(BaseModel):
    user_id: str
    full_name: str | None = None
    role: str
    district: str | None = None
    status: str | None = None            # present | late | absent | excused | None
    method: str | None = None
    check_in_at: datetime | None = None
    cert_code: str | None = None


@router.get("/events/{code}/participants", response_model=list[ParticipantOut])
def event_participants(code: str, user: CurrentUser, db: DbSession):
    """Tadbir bo'lib o'tayotgan hududdagi koordinator va a'zolar — davomat uchun."""
    event = db.query(AttendanceEvent).filter(AttendanceEvent.code == code.upper()).first()
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    if not can_manage_events(user) or not _event_scope_ok(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")

    people = (
        db.query(User)
        .filter(
            User.role.in_([Role.USER, Role.MEMBER]),
            User.is_active.is_(True),
            User.district == event.region_code,
        )
        .order_by(User.role, User.full_name)
        .all()
    )
    records = {
        row.user_id: row
        for row in db.query(AttendanceRecord).filter(AttendanceRecord.event_id == event.id).all()
    }
    return [
        ParticipantOut(
            user_id=person.user_id,
            full_name=person.full_name,
            role=person.role,
            district=person.district,
            status=records[person.user_id].status if person.user_id in records else None,
            method=records[person.user_id].method if person.user_id in records else None,
            check_in_at=records[person.user_id].check_in_at if person.user_id in records else None,
            cert_code=records[person.user_id].cert_code if person.user_id in records else None,
        )
        for person in people
    ]


@router.post("/events/{code}/mark", response_model=Message)
def mark_manually(code: str, payload: ManualIn, user: CurrentUser, db: DbSession, request: Request):
    """Koordinator a'zoning kelgan/kelmaganini qo'lda belgilaydi."""
    event = db.query(AttendanceEvent).filter(AttendanceEvent.code == code.upper()).first()
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tadbir topilmadi")
    if not can_manage_events(user) or not _event_scope_ok(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")

    target = db.query(User).filter(User.user_id == payload.user_id).first()
    if not target:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")

    record = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.event_id == event.id, AttendanceRecord.user_id == target.user_id)
        .first()
    ) or AttendanceRecord(event_id=event.id, user_id=target.user_id)

    was_present = record.status in ("present", "late") and record.check_in_at is not None
    record.status = payload.status
    record.method = "manual"
    record.marked_by = user.user_id
    record.note = payload.note
    if payload.status in ("present", "late"):
        record.check_in_at = record.check_in_at or datetime.utcnow()
    else:
        record.check_in_at = None
    db.add(record)
    db.commit()

    # Ball faqat birinchi marta «keldi» deb belgilanganda beriladi
    if payload.status in ("present", "late") and not was_present and event.points > 0:
        points = event.points * (0.5 if payload.status == "late" else 1)
        rating_service.award(
            db,
            target.user_id,
            points=points,
            source_type="attendance",
            source_id=event.code,
            reason=f"«{event.title}» tadbiri — koordinator belgiladi",
            changed_by=user.user_id,
        )
        record.points_awarded = points
        db.commit()

    log_action(
        db, user.user_id, "attendance_marked",
        f"{event.code}: {target.user_id} → {payload.status}", client_ip(request),
    )
    return Message(detail="Davomat saqlandi")


@router.get("/my", response_model=list[RecordOut])
def my_attendance(user: CurrentUser, db: DbSession, limit: int = Query(50, ge=1, le=200)):
    """Foydalanuvchining o'z davomati tarixi."""
    rows = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.user_id == user.user_id)
        .order_by(AttendanceRecord.id.desc())
        .limit(limit)
        .all()
    )
    events = {
        row.id: row
        for row in db.query(AttendanceEvent)
        .filter(AttendanceEvent.id.in_([r.event_id for r in rows] or [0]))
        .all()
    }
    return [
        RecordOut(
            id=row.id,
            user_id=row.user_id,
            full_name=events[row.event_id].title if row.event_id in events else None,
            check_in_at=row.check_in_at,
            check_out_at=row.check_out_at,
            method=row.method,
            status=row.status,
            points_awarded=round(float(row.points_awarded or 0), 2),
            note=row.note,
        )
        for row in rows
    ]

# ------------------------------------------------- kod bilan qatnashish
class JoinIn(BaseModel):
    code: str = Field(min_length=3, max_length=32)


class JoinOut(BaseModel):
    ok: bool = False
    detail: str = ""
    event_title: str | None = None
    cert_code: str | None = None
    image_url: str | None = None
    source: str | None = None      # site | bot


@router.post("/join", response_model=JoinOut)
def join_by_code(payload: JoinIn, user: CurrentUser, db: DbSession, request: Request):
    """Tadbir kodini kiritib qatnashish va sertifikat olish.

    Kod saytda ham, botda ham yaratilgan bo'lishi mumkin — ikkalasi ham shu
    yerda qidiriladi. Kod katta-kichik harf, bo'sh joy yoki «#» bilan
    kiritilsa ham topiladi.
    """
    import re as _re
    import secrets as _secrets

    from app.services import bot_data

    cleaned = _re.sub(r"[^0-9A-Za-z]", "", payload.code or "").upper()
    if not cleaned:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Tadbir kodini kiriting")

    # 1) Saytdagi tadbirlar
    event = db.query(AttendanceEvent).filter(AttendanceEvent.code == cleaned).first()
    if not event:
        for row in db.query(AttendanceEvent).all():
            if _re.sub(r"[^0-9A-Za-z]", "", row.code or "").upper() == cleaned:
                event = row
                break

    if event:
        if not event.is_open:
            return JoinOut(event_title=event.title, detail="Bu tadbir yopilgan.")

        # Tadbir vaqti tugagan bo'lsa — kod bilan ham qo'shilib bo'lmaydi
        state, message = event_window(event)
        if state != "open":
            if state == "closed":
                event.is_open = False
                db.commit()
            return JoinOut(event_title=event.title, detail=message)

        record = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.event_id == event.id,
                AttendanceRecord.user_id == user.user_id,
            )
            .first()
        )
        if not record:
            record = AttendanceRecord(
                event_id=event.id,
                user_id=user.user_id,
                status="present",
                method="code",
                points_awarded=event.points or 0,
            )
            db.add(record)
            db.flush()

        if not record.cert_code and event.certificate_template:
            raw = _secrets.token_hex(4).upper()
            record.cert_code = f"{raw[:4]}-{raw[4:]}"
            record.cert_issued_at = datetime.utcnow()

        db.commit()
        log_action(db, user.user_id, "event_joined", event.code, client_ip(request))
        return JoinOut(
            ok=True,
            source="site",
            event_title=event.title,
            cert_code=record.cert_code,
            image_url=(
                f"{settings.API_V1_PREFIX}/certificates/{record.cert_code}.png"
                if record.cert_code
                else None
            ),
            detail="Sertifikat tayyor." if record.cert_code else "Ishtirokingiz qayd etildi.",
        )

    # 2) Botda yaratilgan volontyorlik tadbirlari
    bot_event = bot_data.volunteer_event_by_code(db, cleaned)
    if bot_event:
        telegram_id = user.telegram_id
        if not telegram_id:
            from app.api.v1.bot_profile import phone_key

            found = bot_data.find_by_phone(db, phone_key(user.phone))
            if found and found.get("telegram_id"):
                telegram_id = int(found["telegram_id"])
                user.telegram_id = telegram_id
                db.commit()

        if not telegram_id:
            return JoinOut(
                event_title=bot_event.get("title"),
                detail="Bu tadbir Telegram bot orqali o'tkazilgan. "
                "Sertifikat olish uchun profilingizni bot bilan bog'lang.",
            )

        cert_code = bot_data.issue_volunteer_certificate(
            db,
            event_id=int(bot_event["id"]),
            telegram_id=telegram_id,
            full_name=user.full_name or user.user_id,
            open_mode=bool(bot_event.get("open_mode")),
        )
        if not cert_code:
            return JoinOut(
                event_title=bot_event.get("title"),
                detail="Siz bu tadbir ishtirokchilari ro'yxatida yo'qsiz. "
                "Tashkilotchilarga murojaat qiling.",
            )

        log_action(db, user.user_id, "bot_event_joined", cleaned, client_ip(request))
        return JoinOut(
            ok=True,
            source="bot",
            event_title=bot_event.get("title"),
            cert_code=cert_code,
            image_url=f"{settings.API_V1_PREFIX}/certificates/{cert_code}.png",
            detail="Sertifikat tayyor.",
        )

    raise HTTPException(status.HTTP_404_NOT_FOUND, "Bunday kodli tadbir topilmadi")
