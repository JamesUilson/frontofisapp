"""Kabinet ichidagi chat API.

REST — barcha amallar; WebSocket (`/chat/ws?token=…`) — jonli hodisalar
(yangi xabar, tahrir, «yozmoqda», o'qildi). WebSocket ulanmasa ham chat
ishlaydi: mijoz har bir necha soniyada `after_id` bilan yangilarini so'raydi.
"""
from __future__ import annotations

import asyncio
from datetime import datetime

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession
from app.core.security import decode_token
from app.db.session import SessionLocal
from app.models import ChatKind, ChatMember, ChatMessage, ChatRoom, User
from app.services import chat_bus, chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


def _ensure_usable(user: User) -> None:
    if not chat_service.usable(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chat sizga ochilmagan")


# ------------------------------------------------------------------ xonalar
@router.get("/rooms")
def list_rooms(user: CurrentUser, db: DbSession):
    _ensure_usable(user)
    chat_service.ensure_auto_membership(db, user)
    return {
        "rooms": chat_service.rooms_out(db, user),
        "can_create_group": chat_service.can_create_group(user),
        "me": user.user_id,
    }


@router.get("/unread")
def unread(user: CurrentUser, db: DbSession):
    if not chat_service.usable(user):
        return {"count": 0}
    return {"count": chat_service.unread_total(db, user)}


@router.get("/contacts")
def contacts(user: CurrentUser, db: DbSession, q: str | None = None):
    _ensure_usable(user)
    return [chat_service._user_brief(u) for u in chat_service.contacts(db, user, q)]


class DirectIn(BaseModel):
    user_id: str


@router.post("/direct")
def open_direct(payload: DirectIn, user: CurrentUser, db: DbSession):
    _ensure_usable(user)
    other = db.query(User).filter(User.user_id == payload.user_id).first()
    if other is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foydalanuvchi topilmadi")
    room = chat_service.open_direct(db, user, other)
    return {"id": room.id}


class GroupIn(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    member_ids: list[str] = Field(default_factory=list, max_length=1000)
    admins_only: bool = False


@router.post("/groups")
def create_group(payload: GroupIn, user: CurrentUser, db: DbSession):
    _ensure_usable(user)
    room = chat_service.create_group(db, user, payload.title, payload.member_ids, payload.description, payload.admins_only)
    chat_bus.publish({"type": "room", "room_id": room.id})
    return {"id": room.id, "added": getattr(room, "_added", [])}


@router.get("/rooms/{room_id}")
def room_detail(room_id: int, user: CurrentUser, db: DbSession):
    room, member = chat_service.require_member(db, room_id, user)
    return chat_service.room_detail(db, room, user, member)


class RoomUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    admins_only: bool | None = None


def _system(db, room: ChatRoom, actor: User, text: str) -> None:
    msg = ChatMessage(room_id=room.id, sender_id=actor.user_id, kind="system", body=text)
    db.add(msg)
    room.last_message_at = datetime.utcnow()
    db.commit()
    chat_bus.publish({"type": "message", "room_id": room.id, "message_id": msg.id})


@router.patch("/rooms/{room_id}")
def update_room(room_id: int, payload: RoomUpdate, user: CurrentUser, db: DbSession):
    room, member = chat_service.require_member(db, room_id, user)
    if not chat_service.can_manage_room(room, member, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Guruhni faqat uning adminlari o'zgartiradi")
    if payload.title:
        room.title = payload.title.strip()
    if payload.description is not None:
        room.description = payload.description.strip() or None
    if payload.admins_only is not None:
        room.admins_only = payload.admins_only
    db.commit()
    chat_bus.publish({"type": "room", "room_id": room.id})
    return chat_service.room_detail(db, room, user, member)


class MembersIn(BaseModel):
    user_ids: list[str] = Field(min_length=1, max_length=1000)


@router.post("/rooms/{room_id}/members")
def add_members(room_id: int, payload: MembersIn, user: CurrentUser, db: DbSession):
    room, member = chat_service.require_member(db, room_id, user)
    if not chat_service.can_manage_room(room, member, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A'zo qo'shish — guruh adminlari vakolati")
    added = chat_service.add_members(db, user, room, payload.user_ids)
    if added:
        names = [u.full_name or u.user_id for u in db.query(User).filter(User.user_id.in_(added)).all()]
        _system(db, room, user, f"{user.full_name or user.user_id} guruhga qo'shdi: {', '.join(names[:10])}"
                + (f" va yana {len(names) - 10} kishi" if len(names) > 10 else ""))
        chat_bus.publish({"type": "room", "room_id": room.id})
    return {"added": added}


class MemberRoleIn(BaseModel):
    role: str = Field(pattern="^(admin|member)$")


@router.patch("/rooms/{room_id}/members/{user_id}")
def set_member_role(room_id: int, user_id: str, payload: MemberRoleIn, user: CurrentUser, db: DbSession):
    room, member = chat_service.require_member(db, room_id, user)
    if not chat_service.can_manage_room(room, member, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    target = chat_service.membership(db, room_id, user_id)
    if target is None or target.role == "owner":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bu a'zoning huquqini o'zgartirib bo'lmaydi")
    target.role = payload.role
    db.commit()
    chat_bus.publish({"type": "room", "room_id": room.id})
    return {"ok": True}


@router.delete("/rooms/{room_id}/members/{user_id}")
def remove_member(room_id: int, user_id: str, user: CurrentUser, db: DbSession):
    room, member = chat_service.require_member(db, room_id, user)
    leaving = user_id == user.user_id
    if room.kind != ChatKind.GROUP and not (leaving and room.kind == ChatKind.DIRECT):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Avtomatik guruhdan chiqib bo'lmaydi")
    if not leaving and not chat_service.can_manage_room(room, member, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    target = chat_service.membership(db, room_id, user_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "A'zo topilmadi")
    if target.role == "owner" and not leaving:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Guruh egasini chiqarib bo'lmaydi")
    target.left_at = datetime.utcnow()
    if leaving and target.role == "owner":
        # Egalik keyingi adminga (yo'q bo'lsa — eng eski a'zoga) o'tadi
        heir = (
            db.query(ChatMember)
            .filter(ChatMember.room_id == room.id, ChatMember.left_at.is_(None), ChatMember.user_id != user_id)
            .order_by((ChatMember.role == "admin").desc(), ChatMember.id)
            .first()
        )
        if heir is not None:
            heir.role = "owner"
    db.commit()
    if room.kind == ChatKind.GROUP:
        person = db.query(User).filter(User.user_id == user_id).first()
        name = (person.full_name if person else None) or user_id
        _system(db, room, user, f"{name} guruhdan chiqdi" if leaving else f"{name} guruhdan chiqarildi")
    chat_bus.publish({"type": "room", "room_id": room.id, "extra_users": [user_id]})
    return {"ok": True}


@router.delete("/rooms/{room_id}")
def archive_room(room_id: int, user: CurrentUser, db: DbSession):
    room, member = chat_service.require_member(db, room_id, user)
    if room.kind != ChatKind.GROUP or member.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Guruhni faqat egasi o'chiradi")
    room.is_archived = True
    db.commit()
    chat_bus.publish({"type": "room", "room_id": room.id})
    return {"ok": True}


class MuteIn(BaseModel):
    muted: bool


@router.post("/rooms/{room_id}/mute")
def mute(room_id: int, payload: MuteIn, user: CurrentUser, db: DbSession):
    _, member = chat_service.require_member(db, room_id, user)
    member.muted = payload.muted
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ xabarlar
@router.get("/rooms/{room_id}/messages")
def messages(
    room_id: int,
    user: CurrentUser,
    db: DbSession,
    before_id: int | None = None,
    after_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=100),
):
    room, member = chat_service.require_member(db, room_id, user)
    query = db.query(ChatMessage).filter(ChatMessage.room_id == room.id)
    if after_id:
        rows = query.filter(ChatMessage.id > after_id).order_by(ChatMessage.id).limit(limit).all()
        has_more = False
    else:
        if before_id:
            query = query.filter(ChatMessage.id < before_id)
        rows = query.order_by(ChatMessage.id.desc()).limit(limit + 1).all()
        has_more = len(rows) > limit
        rows = list(reversed(rows[:limit]))
    return {"items": chat_service.messages_out(db, rows), "has_more": has_more}


@router.post("/rooms/{room_id}/messages")
async def send_message(
    room_id: int,
    user: CurrentUser,
    db: DbSession,
    body: str | None = Form(default=None),
    reply_to_id: int | None = Form(default=None),
    file: UploadFile | None = File(default=None),
):
    room, member = await asyncio.to_thread(chat_service.require_member, db, room_id, user)
    attachment = None
    if file is not None and file.filename:
        content = await file.read()
        attachment = chat_service.store_file(file.filename, content)
    msg = await asyncio.to_thread(chat_service.post_message, db, room, member, user, body, reply_to_id, attachment)
    await asyncio.to_thread(chat_bus.publish, {"type": "message", "room_id": room.id, "message_id": msg.id})
    out = await asyncio.to_thread(chat_service.messages_out, db, [msg])
    return out[0]


class EditIn(BaseModel):
    body: str = Field(min_length=1, max_length=chat_service.MAX_BODY)


def _own_message(db, message_id: int, user: User) -> ChatMessage:
    msg = db.get(ChatMessage, message_id)
    if msg is None or msg.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Xabar topilmadi")
    chat_service.require_member(db, msg.room_id, user)
    return msg


@router.patch("/messages/{message_id}")
def edit_message(message_id: int, payload: EditIn, user: CurrentUser, db: DbSession):
    msg = _own_message(db, message_id, user)
    if msg.sender_id != user.user_id or msg.kind != "text":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Faqat o'z xabaringizni tahrirlaysiz")
    if datetime.utcnow() - msg.created_at > chat_service.EDIT_WINDOW:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Xabarni 24 soat ichida tahrirlash mumkin")
    msg.body = payload.body.strip()
    msg.edited_at = datetime.utcnow()
    db.commit()
    chat_bus.publish({"type": "message_update", "room_id": msg.room_id, "message_id": msg.id})
    return chat_service.messages_out(db, [msg])[0]


@router.delete("/messages/{message_id}")
def delete_message(message_id: int, user: CurrentUser, db: DbSession):
    msg = _own_message(db, message_id, user)
    room, member = chat_service.require_member(db, msg.room_id, user)
    if msg.sender_id != user.user_id and not chat_service.can_manage_room(room, member, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Faqat o'z xabaringizni o'chirasiz")
    msg.deleted_at = datetime.utcnow()
    db.commit()
    chat_bus.publish({"type": "message_update", "room_id": msg.room_id, "message_id": msg.id})
    return {"ok": True}


class ReadIn(BaseModel):
    last_id: int


@router.post("/rooms/{room_id}/read")
def mark_read(room_id: int, payload: ReadIn, user: CurrentUser, db: DbSession):
    room, member = chat_service.require_member(db, room_id, user)
    latest = db.query(ChatMessage.id).filter(ChatMessage.room_id == room.id).order_by(ChatMessage.id.desc()).first()
    target = min(payload.last_id, latest[0] if latest else 0)
    if target > (member.last_read_id or 0):
        member.last_read_id = target
        db.commit()
        chat_bus.publish({"type": "read", "room_id": room.id, "user_id": user.user_id, "last_id": target})
    if target >= (latest[0] if latest else 0):
        chat_service.close_notifications(db, room.id, user.user_id)
    return {"last_read_id": member.last_read_id}


@router.get("/files/{stored}")
def download(stored: str, user: CurrentUser, db: DbSession):
    msg = db.query(ChatMessage).filter(ChatMessage.attachment == stored).first()
    if msg is None or msg.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fayl topilmadi")
    chat_service.require_member(db, msg.room_id, user)
    path = chat_service.file_path(stored)
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fayl topilmadi")
    return FileResponse(path, filename=msg.attachment_name or stored,
                        headers={"Cache-Control": "private, max-age=86400"})


# ------------------------------------------------------------------ WebSocket
def _ws_user(token: str | None) -> User | None:
    if not token:
        return None
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        return None
    with SessionLocal() as db:
        sid = payload.get("sid")
        if sid:
            from app.services import session_service

            row = session_service.get_active(db, sid)
            if row is None or row.user_id != payload.get("sub"):
                return None
        user = db.query(User).filter(User.user_id == payload.get("sub")).first()
        if user is None or not chat_service.usable(user):
            return None
        db.expunge(user)
        return user


@router.websocket("/ws")
async def chat_socket(ws: WebSocket, token: str | None = Query(default=None)):
    user = await asyncio.to_thread(_ws_user, token)
    if user is None:
        await ws.close(code=4401)
        return
    await ws.accept()
    chat_bus.register(user.user_id, ws)
    try:
        await ws.send_json({"type": "hello", "user_id": user.user_id})
        while True:
            data = await ws.receive_json()
            kind = data.get("type") if isinstance(data, dict) else None
            if kind == "ping":
                await ws.send_json({"type": "pong"})
            elif kind == "typing":
                room_id = data.get("room_id")
                if isinstance(room_id, int):
                    allowed = await asyncio.to_thread(_is_member, room_id, user.user_id)
                    if allowed:
                        await chat_bus.publish_async(
                            {"type": "typing", "room_id": room_id, "user_id": user.user_id, "name": user.full_name}
                        )
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        pass
    finally:
        chat_bus.unregister(user.user_id, ws)


def _is_member(room_id: int, user_id: str) -> bool:
    with SessionLocal() as db:
        return chat_service.membership(db, room_id, user_id) is not None
