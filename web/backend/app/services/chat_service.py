"""Chat mantig'i: kim kim bilan yozisha oladi, avtomatik guruhlar, xabarlar.

Kim bilan yozishish mumkin (ierarxiya bo'yicha)
----------------------------------------------
  • Bosh administrator, respublika HR, matbuot, butun respublikaga mas'ul
    xodim — hamma bilan.
  • Respublika koordinatori va hududlari biriktirilgan mas'ul xodim — o'z
    hududlaridagi xodimlar va respublika tarkibi bilan.
  • Hududdagi xodimlar (admin, viloyat HR, koordinatorlar, sektor xodimlari) —
    o'z hududidagilar va respublika tarkibi bilan.
  • A'zo — o'z hududidagi xodimlar (a'zolardan tashqari) va o'z koordinatori bilan.
  • Nazorat organi (agency) chatda qatnashmaydi.

Guruhni a'zo va oddiy sektor koordinatoridan boshqa xodimlar ochadi;
guruhga faqat o'zi yoza oladigan kishilarni qo'shadi.

Avtomatik guruhlar: «Respublika tarkibi», har bir hudud jamoasi va har bir
OTM/tuman jamoasi — xodimlar o'zi qo'shiladi, hududi o'zgarsa chiqariladi.
"""
from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    REPUBLIC_CODE,
    ChatKind,
    ChatMember,
    ChatMessage,
    ChatRoom,
    Notification,
    Role,
    SectorUnit,
    User,
)
from app.utils.regions import region_name

MAX_BODY = 4000
EDIT_WINDOW = timedelta(hours=24)
MAX_FILE_MB = 15
ALLOWED_FILES = {
    "jpg", "jpeg", "png", "gif", "webp", "pdf", "doc", "docx", "xls", "xlsx",
    "ppt", "pptx", "txt", "zip", "rar", "mp3", "ogg", "m4a", "mp4", "mov",
}
IMAGE_EXT = {"jpg", "jpeg", "png", "gif", "webp"}
#: Chat fayllari ochiq `/static` ostida emas — faqat suhbat a'zolariga beriladi
CHAT_DIR = Path(os.environ.get("CHAT_FILES_DIR") or settings.UPLOAD_DIR.parent.parent / "chat_files")

#: Hamma bilan yozisha oladiganlar
GLOBAL_ROLES = (Role.SUPERADMIN, Role.HR_HEAD, Role.CONTENT)
#: Guruh ocha olmaydiganlar
NO_GROUP_ROLES = (Role.MEMBER, Role.SECTOR_COORD, Role.AGENCY)
#: «Respublika tarkibi» avtomatik guruhiga kiradiganlar
REPUBLIC_STAFF = (Role.REPUBLIC, Role.CONTENT, Role.SUPERADMIN, Role.HR_HEAD)
#: Hudud jamoasi guruhiga kiradiganlar
REGION_STAFF = (Role.ADMIN, Role.HR, Role.CURATOR, Role.USER, Role.SECTOR_LEAD, Role.SECTOR_CHIEF, Role.SECTOR_COORD)
#: OTM/tuman jamoasi guruhiga kiradiganlar
UNIT_STAFF = (Role.SECTOR_CHIEF, Role.SECTOR_COORD)


# ================================================================== ruxsatlar
def is_republic_staff(user: User) -> bool:
    return user.role in REPUBLIC_STAFF


def _codes(user: User) -> list[str] | None:
    """Foydalanuvchi yozisha oladigan hududlar (`None` — hammasi)."""
    if user.role in GLOBAL_ROLES:
        return None
    if user.role == Role.CURATOR:
        from app.services.hr_service import curator_codes

        return curator_codes(user)
    if user.role == Role.REPUBLIC:
        return user.supervised_codes
    district = (user.district or "").zfill(2) if user.district else ""
    return [district] if district and district != REPUBLIC_CODE else []


def usable(user: User | None) -> bool:
    return bool(user) and user.role != Role.AGENCY and user.is_active is not False


def can_message(me: User, other: User) -> bool:
    if not usable(me) or not usable(other) or me.user_id == other.user_id:
        return False
    if other.is_frozen and other.role != Role.MEMBER:
        return False
    if me.mentor_id == other.user_id or other.mentor_id == me.user_id:
        return True
    if me.role == Role.MEMBER:
        return (
            other.role != Role.MEMBER
            and bool(me.district)
            and other.district == me.district
            and other.role in REGION_STAFF
        )
    codes = _codes(me)
    if codes is None:
        return True
    if is_republic_staff(other):
        return True
    if other.role == Role.MEMBER and me.role in (Role.SECTOR_COORD,):
        return False
    return bool(other.district) and other.district in codes


def can_create_group(user: User) -> bool:
    return usable(user) and user.role not in NO_GROUP_ROLES


def contacts(db: Session, me: User, q: str | None, limit: int = 30) -> list[User]:
    """Yozish mumkin bo'lgan kishilar (qidiruv bilan)."""
    query = db.query(User).filter(
        User.is_active.is_(True), User.role != Role.AGENCY, User.user_id != me.user_id
    )
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(User.full_name.ilike(like), User.user_id.ilike(like)))
    if me.role == Role.MEMBER:
        query = query.filter(or_(User.district == me.district, User.user_id == (me.mentor_id or "")))
    else:
        codes = _codes(me)
        if codes is not None:
            query = query.filter(
                or_(User.district.in_(codes or [""]), User.role.in_(REPUBLIC_STAFF), User.mentor_id == me.user_id)
            )
    # Rahbarlar oldinda, so'ng ism bo'yicha
    rank = {Role.SUPERADMIN: 0, Role.HR_HEAD: 1, Role.REPUBLIC: 2, Role.CURATOR: 3, Role.CONTENT: 4,
            Role.ADMIN: 5, Role.HR: 6, Role.SECTOR_LEAD: 7, Role.USER: 8, Role.SECTOR_CHIEF: 9}
    rows = [u for u in query.order_by(User.full_name).limit(limit * 6).all() if can_message(me, u)]
    rows.sort(key=lambda u: (rank.get(u.role, 20), u.full_name or ""))
    return rows[:limit]


# ================================================================== avtomatik guruhlar
def _auto_keys(user: User) -> dict[str, dict]:
    """Foydalanuvchi a'zo bo'lishi kerak bo'lgan avtomatik guruhlar."""
    keys: dict[str, dict] = {}
    if not usable(user) or user.is_frozen:
        return keys
    if is_republic_staff(user):
        keys["region:00"] = {"kind": ChatKind.REGION, "region_code": REPUBLIC_CODE}
    if user.role in REGION_STAFF and user.district and user.district != REPUBLIC_CODE:
        keys[f"region:{user.district}"] = {"kind": ChatKind.REGION, "region_code": user.district}
    if user.role in UNIT_STAFF and user.unit_id:
        keys[f"unit:{user.unit_id}"] = {"kind": ChatKind.UNIT, "region_code": user.district, "unit_id": user.unit_id}
    return keys


def _auto_title(db: Session, key: str) -> str:
    kind, _, value = key.partition(":")
    if kind == "region":
        return "Respublika tarkibi" if value == REPUBLIC_CODE else f"{region_name(value) or value} jamoasi"
    unit = db.query(SectorUnit).filter(SectorUnit.id == int(value)).first()
    return f"{unit.name_uz} jamoasi" if unit else "Jamoa"


def _get_auto_room(db: Session, key: str, info: dict) -> ChatRoom:
    room = db.query(ChatRoom).filter(ChatRoom.key == key).first()
    if room is None:
        room = ChatRoom(
            kind=info["kind"], key=key, region_code=info.get("region_code"),
            title=_auto_title(db, key), created_by=None,
        )
        db.add(room)
        db.flush()
    return room


def _eligible_for(db: Session, room: ChatRoom) -> list[User]:
    kind, _, value = (room.key or "").partition(":")
    base = db.query(User).filter(User.is_active.is_(True), User.is_frozen.isnot(True))
    if kind == "region" and value == REPUBLIC_CODE:
        return base.filter(User.role.in_(REPUBLIC_STAFF)).all()
    if kind == "region":
        return base.filter(User.role.in_(REGION_STAFF), User.district == value).all()
    if kind == "unit":
        return base.filter(User.role.in_(UNIT_STAFF), User.unit_id == int(value)).all()
    return []


def _latest_id(db: Session, room_id: int) -> int:
    return db.query(func.max(ChatMessage.id)).filter(ChatMessage.room_id == room_id).scalar() or 0


def sync_auto_room(db: Session, room: ChatRoom) -> None:
    """Avtomatik guruh a'zolarini haqiqiy holatga keltirish."""
    if room.kind not in ChatKind.AUTO:
        return
    eligible = {u.user_id for u in _eligible_for(db, room)}
    members = {m.user_id: m for m in db.query(ChatMember).filter(ChatMember.room_id == room.id).all()}
    latest = _latest_id(db, room.id)
    for uid in eligible:
        member = members.get(uid)
        if member is None:
            db.add(ChatMember(room_id=room.id, user_id=uid, last_read_id=latest))
        elif member.left_at is not None:
            member.left_at = None
    for uid, member in members.items():
        if uid not in eligible and member.left_at is None:
            member.left_at = datetime.utcnow()


def ensure_auto_membership(db: Session, user: User) -> None:
    """Foydalanuvchini o'ziga tegishli avtomatik guruhlarga qo'shish / chiqarish."""
    wanted = _auto_keys(user)
    changed = False
    for key, info in wanted.items():
        room = _get_auto_room(db, key, info)
        member = db.query(ChatMember).filter(ChatMember.room_id == room.id, ChatMember.user_id == user.user_id).first()
        if member is None:
            sync_auto_room(db, room)  # yangi xona — butun jamoa birdan qo'shiladi
            changed = True
        elif member.left_at is not None:
            member.left_at = None
            changed = True
    stale = (
        db.query(ChatMember)
        .join(ChatRoom, ChatRoom.id == ChatMember.room_id)
        .filter(
            ChatMember.user_id == user.user_id,
            ChatMember.left_at.is_(None),
            ChatRoom.kind.in_(ChatKind.AUTO),
        )
        .all()
    )
    for member in stale:
        room = db.get(ChatRoom, member.room_id)
        if room is not None and room.key not in wanted:
            member.left_at = datetime.utcnow()
            changed = True
    if changed:
        db.commit()


# ================================================================== xonalar
def membership(db: Session, room_id: int, user_id: str) -> ChatMember | None:
    return (
        db.query(ChatMember)
        .filter(ChatMember.room_id == room_id, ChatMember.user_id == user_id, ChatMember.left_at.is_(None))
        .first()
    )


def require_member(db: Session, room_id: int, user: User) -> tuple[ChatRoom, ChatMember]:
    room = db.get(ChatRoom, room_id)
    member = membership(db, room_id, user.user_id) if room else None
    if room is None or member is None or room.is_archived:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Suhbat topilmadi")
    return room, member


def direct_key(a: str, b: str) -> str:
    x, y = sorted((a, b))
    return f"dm:{x}|{y}"


def open_direct(db: Session, me: User, other: User) -> ChatRoom:
    if not can_message(me, other):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu kishi bilan yozishish imkoni yo'q")
    key = direct_key(me.user_id, other.user_id)
    room = db.query(ChatRoom).filter(ChatRoom.key == key).first()
    if room is None:
        room = ChatRoom(kind=ChatKind.DIRECT, key=key, created_by=me.user_id)
        db.add(room)
        db.flush()
    for uid in (me.user_id, other.user_id):
        member = db.query(ChatMember).filter(ChatMember.room_id == room.id, ChatMember.user_id == uid).first()
        if member is None:
            db.add(ChatMember(room_id=room.id, user_id=uid))
        elif member.left_at is not None:
            member.left_at = None
    db.commit()
    db.refresh(room)
    return room


def create_group(db: Session, me: User, title: str, member_ids: list[str], description: str | None,
                 admins_only: bool) -> ChatRoom:
    if not can_create_group(me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Guruhni rahbarlar ochadi")
    title = (title or "").strip()
    if len(title) < 2:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Guruh nomini yozing")
    room = ChatRoom(kind=ChatKind.GROUP, title=title[:255], description=(description or "").strip()[:1000] or None,
                    created_by=me.user_id, admins_only=admins_only)
    db.add(room)
    db.flush()
    db.add(ChatMember(room_id=room.id, user_id=me.user_id, role="owner"))
    added = add_members(db, me, room, member_ids, commit=False)
    db.add(ChatMessage(room_id=room.id, sender_id=me.user_id, kind="system",
                       body=f"{me.full_name or me.user_id} «{room.title}» guruhini yaratdi"))
    room.last_message_at = datetime.utcnow()
    db.commit()
    db.refresh(room)
    room._added = added  # type: ignore[attr-defined]
    return room


def add_members(db: Session, me: User, room: ChatRoom, user_ids: list[str], commit: bool = True) -> list[str]:
    added = []
    ids = [uid for uid in dict.fromkeys(user_ids) if uid != me.user_id]
    if not ids:
        return added
    users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_(ids)).all()}
    latest = _latest_id(db, room.id)
    for uid in ids:
        user = users.get(uid)
        if user is None or not can_message(me, user):
            continue
        member = db.query(ChatMember).filter(ChatMember.room_id == room.id, ChatMember.user_id == uid).first()
        if member is None:
            db.add(ChatMember(room_id=room.id, user_id=uid, last_read_id=latest))
        elif member.left_at is not None:
            member.left_at = None
        else:
            continue
        added.append(uid)
    if commit:
        db.commit()
    return added


def can_manage_room(room: ChatRoom, member: ChatMember, user: User) -> bool:
    if room.kind != ChatKind.GROUP:
        return False
    return member.role in ("owner", "admin") or user.role == Role.SUPERADMIN


def can_post(room: ChatRoom, member: ChatMember, user: User) -> bool:
    if room.is_archived:
        return False
    if room.admins_only:
        return member.role in ("owner", "admin") or user.role == Role.SUPERADMIN
    return True


# ================================================================== chiqish ko'rinishi
def _user_brief(user: User | None) -> dict | None:
    if user is None:
        return None
    return {
        "user_id": user.user_id,
        "full_name": user.full_name or user.user_id,
        "avatar": user.avatar,
        "role": user.role,
        "region_name": region_name(user.district) if user.district and user.district != REPUBLIC_CODE else None,
        "position": user.position,
    }


def message_out(msg: ChatMessage, users: dict[str, User] | None = None, reply: ChatMessage | None = None) -> dict:
    sender = (users or {}).get(msg.sender_id)
    deleted = msg.deleted_at is not None
    ext = (msg.attachment or "").rsplit(".", 1)[-1].lower() if msg.attachment else ""
    return {
        "id": msg.id,
        "room_id": msg.room_id,
        "sender_id": msg.sender_id,
        "sender_name": (sender.full_name if sender else None) or msg.sender_id,
        "sender_avatar": sender.avatar if sender else None,
        "body": None if deleted else msg.body,
        "kind": msg.kind,
        "attachment": None if deleted or not msg.attachment else {
            "url": f"/api/v1/chat/files/{msg.attachment}",
            "name": msg.attachment_name,
            "size": msg.attachment_size,
            "is_image": ext in IMAGE_EXT,
        },
        "reply_to": None if not reply else {
            "id": reply.id,
            "sender_id": reply.sender_id,
            "body": None if reply.deleted_at else (reply.body or reply.attachment_name or "")[:200],
        },
        "created_at": msg.created_at,
        "edited_at": msg.edited_at,
        "deleted": deleted,
    }


def messages_out(db: Session, rows: list[ChatMessage]) -> list[dict]:
    users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_({m.sender_id for m in rows} or {""})).all()}
    reply_ids = {m.reply_to_id for m in rows if m.reply_to_id}
    replies = {m.id: m for m in db.query(ChatMessage).filter(ChatMessage.id.in_(reply_ids)).all()} if reply_ids else {}
    return [message_out(m, users, replies.get(m.reply_to_id) if m.reply_to_id else None) for m in rows]


def rooms_out(db: Session, me: User) -> list[dict]:
    rows = (
        db.query(ChatRoom, ChatMember)
        .join(ChatMember, ChatMember.room_id == ChatRoom.id)
        .filter(ChatMember.user_id == me.user_id, ChatMember.left_at.is_(None), ChatRoom.is_archived.is_(False))
        .all()
    )
    if not rows:
        return []
    room_ids = [room.id for room, _ in rows]

    # So'nggi xabarlar
    last_ids = dict(
        db.query(ChatMessage.room_id, func.max(ChatMessage.id))
        .filter(ChatMessage.room_id.in_(room_ids))
        .group_by(ChatMessage.room_id)
        .all()
    )
    last_msgs = {m.id: m for m in db.query(ChatMessage).filter(ChatMessage.id.in_(list(last_ids.values()) or [0])).all()}

    # O'qilmaganlar
    unread: dict[int, int] = {}
    for room, member in rows:
        unread[room.id] = (
            db.query(func.count(ChatMessage.id))
            .filter(
                ChatMessage.room_id == room.id,
                ChatMessage.id > (member.last_read_id or 0),
                ChatMessage.sender_id != me.user_id,
                ChatMessage.deleted_at.is_(None),
            )
            .scalar()
            or 0
        )

    # A'zolar soni va shaxsiy suhbatdagi ikkinchi kishi
    counts = dict(
        db.query(ChatMember.room_id, func.count(ChatMember.id))
        .filter(ChatMember.room_id.in_(room_ids), ChatMember.left_at.is_(None))
        .group_by(ChatMember.room_id)
        .all()
    )
    direct_ids = [room.id for room, _ in rows if room.kind == ChatKind.DIRECT]
    partners: dict[int, str] = {}
    partner_read: dict[int, int] = {}
    if direct_ids:
        for m in db.query(ChatMember).filter(ChatMember.room_id.in_(direct_ids), ChatMember.user_id != me.user_id).all():
            partners[m.room_id] = m.user_id
            partner_read[m.room_id] = m.last_read_id or 0
    needed = set(partners.values()) | {m.sender_id for m in last_msgs.values()}
    users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_(needed or {""})).all()}

    result = []
    for room, member in rows:
        last = last_msgs.get(last_ids.get(room.id, 0))
        partner = users.get(partners.get(room.id, "")) if room.kind == ChatKind.DIRECT else None
        title = room.title
        if room.kind == ChatKind.DIRECT:
            title = (partner.full_name if partner else None) or partners.get(room.id) or "Suhbat"
        sender = users.get(last.sender_id) if last else None
        result.append(
            {
                "id": room.id,
                "kind": room.kind,
                "title": title,
                "description": room.description,
                "region_code": room.region_code,
                "admins_only": room.admins_only,
                "my_role": member.role,
                "muted": member.muted,
                "members_count": counts.get(room.id, 0),
                "partner": _user_brief(partner),
                "partner_read_id": partner_read.get(room.id),
                "unread": unread.get(room.id, 0),
                "last_read_id": member.last_read_id or 0,
                "last_message": None if not last else {
                    "id": last.id,
                    "sender_id": last.sender_id,
                    "sender_name": (sender.full_name if sender else None) or last.sender_id,
                    "body": "Xabar o'chirildi" if last.deleted_at else (last.body or (f"📎 {last.attachment_name}" if last.attachment else "")),
                    "kind": last.kind,
                    "created_at": last.created_at,
                },
                "updated_at": (last.created_at if last else room.created_at),
            }
        )
    result.sort(key=lambda r: r["updated_at"] or datetime.min, reverse=True)
    return result


def room_detail(db: Session, room: ChatRoom, me: User, member: ChatMember) -> dict:
    members = db.query(ChatMember).filter(ChatMember.room_id == room.id, ChatMember.left_at.is_(None)).all()
    users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_([m.user_id for m in members] or [""])).all()}
    order = {"owner": 0, "admin": 1, "member": 2}
    people = []
    for m in sorted(members, key=lambda x: (order.get(x.role, 3), (users.get(x.user_id).full_name if users.get(x.user_id) else "") or "")):
        brief = _user_brief(users.get(m.user_id))
        if brief:
            people.append({**brief, "member_role": m.role, "last_read_id": m.last_read_id or 0})
    return {
        "id": room.id,
        "kind": room.kind,
        "title": room.title,
        "description": room.description,
        "admins_only": room.admins_only,
        "created_by": room.created_by,
        "my_role": member.role,
        "can_manage": can_manage_room(room, member, me),
        "can_post": can_post(room, member, me),
        "members": people,
    }


# ================================================================== xabarlar
def post_message(db: Session, room: ChatRoom, member: ChatMember, me: User, body: str | None,
                 reply_to_id: int | None, attachment: dict | None) -> ChatMessage:
    if not can_post(room, member, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu guruhda faqat adminlar yoza oladi")
    text = (body or "").strip()
    if not text and not attachment:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Xabar bo'sh")
    if len(text) > MAX_BODY:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Xabar {MAX_BODY} belgidan oshmasin")
    if reply_to_id:
        parent = db.get(ChatMessage, reply_to_id)
        if parent is None or parent.room_id != room.id:
            reply_to_id = None
    if room.kind in ChatKind.AUTO:
        sync_auto_room(db, room)
    if room.kind == ChatKind.DIRECT:
        # Ikkinchi kishi suhbatni yashirgan bo'lsa — qaytadan ko'rinadi
        for m in db.query(ChatMember).filter(ChatMember.room_id == room.id, ChatMember.left_at.isnot(None)).all():
            m.left_at = None
    msg = ChatMessage(
        room_id=room.id, sender_id=me.user_id, body=text or None, reply_to_id=reply_to_id,
        attachment=(attachment or {}).get("stored"), attachment_name=(attachment or {}).get("name"),
        attachment_size=(attachment or {}).get("size"),
    )
    db.add(msg)
    db.flush()
    member.last_read_id = msg.id
    room.last_message_at = msg.created_at or datetime.utcnow()
    db.commit()
    db.refresh(msg)
    try:
        notify_members(db, room, msg, me)
    except Exception:  # noqa: BLE001 — bildirishnoma xabar yuborilishiga xalaqit bermasin
        db.rollback()
    return msg


def room_link(room_id: int) -> str:
    return f"/cabinet/chat?room={room_id}"


def notify_members(db: Session, room: ChatRoom, msg: ChatMessage, sender: User) -> None:
    """Yangi xabar — bildirishnoma.

    Har bir suhbat uchun bitta yig'ma bildirishnoma: o'qilmagani bo'lsa
    yangilanadi (oxirgi xabar va soni), yangisi qo'shilmaydi. Ovozsiz
    qilingan suhbatlar bildirishnoma bermaydi; suhbat o'qilganda u ham yopiladi.
    """
    members = (
        db.query(ChatMember)
        .filter(
            ChatMember.room_id == room.id,
            ChatMember.left_at.is_(None),
            ChatMember.user_id != sender.user_id,
            ChatMember.muted.is_(False),
        )
        .all()
    )
    if not members:
        return
    link = room_link(room.id)
    ids = [m.user_id for m in members]
    sender_name = sender.full_name or sender.user_id
    preview = (msg.body or (f"📎 {msg.attachment_name}" if msg.attachment else "")).strip().replace("\n", " ")
    if len(preview) > 160:
        preview = preview[:157] + "…"
    if room.kind == ChatKind.DIRECT:
        title = f"💬 {sender_name}"
        body = preview
    else:
        title = f"💬 {room.title or 'Guruh'}"
        body = f"{sender_name}: {preview}"
    existing = {
        n.user_id: n
        for n in db.query(Notification)
        .filter(Notification.link == link, Notification.is_read.is_(False), Notification.user_id.in_(ids))
        .all()
    }
    now = datetime.utcnow()
    for member in members:
        unread = (
            db.query(func.count(ChatMessage.id))
            .filter(
                ChatMessage.room_id == room.id,
                ChatMessage.id > (member.last_read_id or 0),
                ChatMessage.sender_id != member.user_id,
                ChatMessage.deleted_at.is_(None),
            )
            .scalar()
            or 1
        )
        text = body if unread <= 1 else f"{body}\n({unread} ta o'qilmagan xabar)"
        row = existing.get(member.user_id)
        if row is None:
            db.add(Notification(user_id=member.user_id, title=title, body=text, type="info", link=link, created_at=now))
        else:
            row.title = title
            row.body = text
            row.created_at = now
    db.commit()


def close_notifications(db: Session, room_id: int, user_id: str) -> None:
    """Suhbat o'qilganda unga oid bildirishnoma ham o'qilgan bo'ladi."""
    db.query(Notification).filter(
        Notification.user_id == user_id,
        Notification.link == room_link(room_id),
        Notification.is_read.is_(False),
    ).update({Notification.is_read: True}, synchronize_session=False)
    db.commit()


def store_file(filename: str, content: bytes) -> dict:
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    if ext not in ALLOWED_FILES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu turdagi faylni yuborib bo'lmaydi")
    if len(content) > MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Fayl {MAX_FILE_MB} MB dan oshmasin")
    # Mazmuni turiga mos bo'lishi shart (rasm qayta kodlanadi)
    from app.services import file_check

    content = file_check.check(content, ext)
    CHAT_DIR.mkdir(parents=True, exist_ok=True)
    stored = f"{datetime.utcnow():%Y%m}-{secrets.token_urlsafe(18)}.{ext}"
    (CHAT_DIR / stored).write_bytes(content)
    return {"stored": stored, "name": Path(filename).name[:255], "size": len(content)}


def file_path(stored: str) -> Path | None:
    safe = Path(stored).name
    path = CHAT_DIR / safe
    return path if path.is_file() else None


def unread_total(db: Session, me: User) -> int:
    total = 0
    for member in db.query(ChatMember).filter(ChatMember.user_id == me.user_id, ChatMember.left_at.is_(None), ChatMember.muted.is_(False)).all():
        total += (
            db.query(func.count(ChatMessage.id))
            .filter(
                ChatMessage.room_id == member.room_id,
                ChatMessage.id > (member.last_read_id or 0),
                ChatMessage.sender_id != me.user_id,
                ChatMessage.deleted_at.is_(None),
            )
            .scalar()
            or 0
        )
    return total


# ================================================================== jonli hodisalar
def resolve_event(event: dict, online: set[str]) -> tuple[list[str], dict | None]:
    """Hodisa → (qabul qiluvchilar, yuboriladigan JSON). Worker ichida chaqiriladi."""
    from app.db.session import SessionLocal

    room_id = event.get("room_id")
    if not room_id:
        return [], None
    with SessionLocal() as db:
        members = [
            uid for (uid,) in db.query(ChatMember.user_id)
            .filter(ChatMember.room_id == room_id, ChatMember.left_at.is_(None))
            .all()
        ]
        if event.get("extra_users"):
            members += list(event["extra_users"])
        recipients = [uid for uid in members if uid in online]
        if not recipients:
            return [], None
        kind = event.get("type")
        if kind in ("message", "message_update"):
            msg = db.get(ChatMessage, event.get("message_id"))
            if msg is None:
                return [], None
            return recipients, {"type": kind, "message": messages_out(db, [msg])[0]}
        if kind == "typing":
            return [u for u in recipients if u != event.get("user_id")], {
                "type": "typing", "room_id": room_id, "user_id": event.get("user_id"), "name": event.get("name"),
            }
        if kind == "read":
            return recipients, {"type": "read", "room_id": room_id, "user_id": event.get("user_id"),
                                "last_id": event.get("last_id")}
        if kind == "room":
            return recipients, {"type": "room", "room_id": room_id}
    return [], None
