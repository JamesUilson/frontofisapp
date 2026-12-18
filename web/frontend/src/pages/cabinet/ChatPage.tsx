/**
 * Kabinet ichidagi chat: shaxsiy suhbatlar, guruhlar va avtomatik jamoa guruhlari.
 * Jonli rejim — WebSocket; ulanish bo'lmasa har bir necha soniyada yangilanadi.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Bell,
  BellOff,
  Building2,
  Check,
  CheckCheck,
  CornerUpLeft,
  Download,
  FileText,
  Info,
  Loader2,
  LogOut,
  Map as MapIcon,
  MessageCirclePlus,
  Paperclip,
  Pencil,
  Search,
  SendHorizontal,
  Shield,
  ShieldCheck,
  Trash2,
  UserMinus,
  UserPlus,
  Users,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { Fragment, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { AuthImage } from "@/components/ui/AuthImage";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useChatSocket } from "@/hooks/useChatSocket";
import { chatApi, downloadBlob, errorMessage } from "@/lib/api";
import { cn, mediaUrl } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { ChatEvent, ChatMessage, ChatRoomItem, ChatUser } from "@/types/chat";

// ------------------------------------------------------------------ yordamchilar
function Avatar({ name, avatar, kind, size = "md" }: { name: string | null; avatar?: string | null; kind?: string; size?: "sm" | "md" }) {
  const cls = size === "sm" ? "h-8 w-8 text-[11px]" : "h-11 w-11 text-sm";
  if (kind === "region" || kind === "unit" || kind === "group") {
    const Icon = kind === "region" ? MapIcon : kind === "unit" ? Building2 : Users;
    const tone = kind === "region" ? "bg-emerald-100 text-emerald-700" : kind === "unit" ? "bg-violet-100 text-violet-700" : "bg-brand-100 text-brand-700";
    return (
      <span className={cn("flex shrink-0 items-center justify-center rounded-full", tone, cls)}>
        <Icon className="h-5 w-5" aria-hidden />
      </span>
    );
  }
  const photo = mediaUrl(avatar);
  if (photo) return <img src={photo} alt="" className={cn("shrink-0 rounded-full object-cover", cls)} />;
  const initials = (name ?? "?").split(" ").filter(Boolean).slice(0, 2).map((w) => w.charAt(0)).join("").toUpperCase();
  return <span className={cn("flex shrink-0 items-center justify-center rounded-full bg-brand-600 font-bold text-white", cls)}>{initials || "?"}</span>;
}

function timeOf(value: string) {
  const date = new Date(value.endsWith("Z") || value.includes("+") ? value : `${value}Z`);
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function dayKey(value: string) {
  const date = new Date(value.endsWith("Z") || value.includes("+") ? value : `${value}Z`);
  return date.toDateString();
}

function shortDate(value: string, t: (k: string) => string) {
  const date = new Date(value.endsWith("Z") || value.includes("+") ? value : `${value}Z`);
  const today = new Date();
  if (date.toDateString() === today.toDateString()) return timeOf(value);
  const yesterday = new Date(today.getTime() - 86_400_000);
  if (date.toDateString() === yesterday.toDateString()) return t("chat.yesterday");
  return date.toLocaleDateString([], { day: "2-digit", month: "2-digit" });
}

function dayLabel(value: string, t: (k: string) => string) {
  const date = new Date(value.endsWith("Z") || value.includes("+") ? value : `${value}Z`);
  const today = new Date();
  if (date.toDateString() === today.toDateString()) return t("chat.today");
  const yesterday = new Date(today.getTime() - 86_400_000);
  if (date.toDateString() === yesterday.toDateString()) return t("chat.yesterday");
  return date.toLocaleDateString([], { day: "numeric", month: "long", year: "numeric" });
}

function fileSize(bytes: number | null) {
  if (!bytes) return "";
  if (bytes < 1024 * 1024) return `${Math.ceil(bytes / 1024)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

// ------------------------------------------------------------------ sahifa
export default function ChatPage() {
  const { t } = useTranslation();
  const me = useAuthStore((s) => s.user);
  const queryClient = useQueryClient();
  const [params, setParams] = useSearchParams();
  const activeId = Number(params.get("room")) || null;
  const [filter, setFilter] = useState("");
  const [newChat, setNewChat] = useState(false);
  const [newGroup, setNewGroup] = useState(false);
  const [typing, setTyping] = useState<Record<number, { name: string; until: number }>>({});
  const [incoming, setIncoming] = useState<ChatEvent | null>(null);

  const rooms = useQuery({ queryKey: ["chat", "rooms"], queryFn: chatApi.rooms, refetchInterval: 15_000 });

  const onEvent = useCallback(
    (event: ChatEvent) => {
      if (event.type === "message" || event.type === "message_update" || event.type === "room" || event.type === "read") {
        void queryClient.invalidateQueries({ queryKey: ["chat", "rooms"] });
        void queryClient.invalidateQueries({ queryKey: ["chat", "unread"] });
        void queryClient.invalidateQueries({ queryKey: ["notifications"] });
      }
      if (event.type === "room") void queryClient.invalidateQueries({ queryKey: ["chat", "room", event.room_id] });
      if (event.type === "typing") {
        setTyping((prev) => ({ ...prev, [event.room_id]: { name: event.name ?? "", until: Date.now() + 4000 } }));
      }
      setIncoming(event);
    },
    [queryClient],
  );
  const socket = useChatSocket(onEvent);

  // «Yozmoqda» belgisi 4 soniyadan keyin o'chadi
  useEffect(() => {
    const timer = window.setInterval(() => {
      setTyping((prev) => {
        const now = Date.now();
        const next = Object.fromEntries(Object.entries(prev).filter(([, v]) => v.until > now));
        return Object.keys(next).length === Object.keys(prev).length ? prev : next;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const list = useMemo(() => {
    const q = filter.trim().toLowerCase();
    return (rooms.data?.rooms ?? []).filter((r) => !q || (r.title ?? "").toLowerCase().includes(q));
  }, [rooms.data, filter]);
  const active = rooms.data?.rooms.find((r) => r.id === activeId) ?? null;

  const select = (id: number | null) =>
    setParams((p) => {
      if (id) p.set("room", String(id));
      else p.delete("room");
      return p;
    });

  return (
    <div className="flex h-[calc(100vh-9rem)] min-h-[520px] overflow-hidden rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
      {/* Suhbatlar ro'yxati */}
      <aside className={cn("flex w-full flex-col border-r border-[rgb(var(--border))] md:w-[340px] md:shrink-0", activeId && "hidden md:flex")}>
        <div className="space-y-3 border-b border-[rgb(var(--border))] p-3">
          <div className="flex items-center gap-2">
            <h1 className="flex-1 font-display text-lg font-bold">{t("chat.title")}</h1>
            <span title={socket.connected ? t("chat.live") : t("chat.offline")}>
              {socket.connected ? <Wifi className="h-4 w-4 text-emerald-600" /> : <WifiOff className="h-4 w-4 text-[rgb(var(--text-muted))]" />}
            </span>
            <button type="button" onClick={() => setNewChat(true)} className="rounded-md p-2 hover:bg-[rgb(var(--surface-muted))]" title={t("chat.newChat")}>
              <MessageCirclePlus className="h-5 w-5 text-brand-600" />
            </button>
            {rooms.data?.can_create_group && (
              <button type="button" onClick={() => setNewGroup(true)} className="rounded-md p-2 hover:bg-[rgb(var(--surface-muted))]" title={t("chat.newGroup")}>
                <Users className="h-5 w-5 text-brand-600" />
              </button>
            )}
          </div>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" />
            <input className={cn(inputClass, "h-9 pl-9 text-sm")} placeholder={t("chat.search")} value={filter} onChange={(e) => setFilter(e.target.value)} />
          </div>
        </div>
        <div className="flex-1 overflow-y-auto">
          {rooms.isLoading && (
            <div className="space-y-2 p-3">
              {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-14 w-full" />)}
            </div>
          )}
          {rooms.data && list.length === 0 && (
            <p className="px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">{t("chat.noRooms")}</p>
          )}
          {list.map((room) => (
            <RoomRow key={room.id} room={room} active={room.id === activeId} me={me?.user_id ?? ""} typing={typing[room.id]?.name} onClick={() => select(room.id)} />
          ))}
        </div>
      </aside>

      {/* Suhbat oynasi */}
      <section className={cn("min-w-0 flex-1 flex-col", activeId ? "flex" : "hidden md:flex")}>
        {active ? (
          <Conversation
            key={active.id}
            room={active}
            meId={me?.user_id ?? ""}
            connected={socket.connected}
            sendSocket={socket.send}
            incoming={incoming}
            typingName={typing[active.id]?.name}
            onBack={() => select(null)}
            onLeft={() => select(null)}
          />
        ) : (
          <div className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center text-[rgb(var(--text-muted))]">
            <MessageCirclePlus className="h-12 w-12 opacity-40" />
            <p className="max-w-sm text-sm">{activeId && rooms.isSuccess ? t("chat.roomGone") : t("chat.pick")}</p>
          </div>
        )}
      </section>

      <NewChatModal open={newChat} onClose={() => setNewChat(false)} onOpened={(id) => select(id)} />
      <GroupModal open={newGroup} onClose={() => setNewGroup(false)} onCreated={(id) => select(id)} />
    </div>
  );
}

function RoomRow({ room, active, me, typing, onClick }: { room: ChatRoomItem; active: boolean; me: string; typing?: string; onClick: () => void }) {
  const { t } = useTranslation();
  const last = room.last_message;
  const preview = typing
    ? t("chat.typingShort", { name: typing.split(" ")[0] })
    : last
      ? `${last.sender_id === me ? `${t("chat.you")}: ` : room.kind !== "direct" && last.kind !== "system" ? `${last.sender_name.split(" ")[0]}: ` : ""}${last.body}`
      : room.kind === "direct"
        ? room.partner?.position ?? ""
        : t("chat.membersN", { count: room.members_count });
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn("flex w-full items-center gap-3 px-3 py-2.5 text-left transition", active ? "bg-brand-50" : "hover:bg-[rgb(var(--surface-muted))]")}
    >
      <Avatar name={room.title} avatar={room.partner?.avatar} kind={room.kind} />
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2">
          <span className="min-w-0 flex-1 truncate text-sm font-semibold">{room.title}</span>
          {last && <span className="shrink-0 text-[11px] text-[rgb(var(--text-muted))]">{shortDate(last.created_at, t)}</span>}
        </span>
        <span className="flex items-center gap-2">
          <span className={cn("min-w-0 flex-1 truncate text-xs", typing ? "text-emerald-600" : "text-[rgb(var(--text-muted))]")}>{preview}</span>
          {room.muted && <BellOff className="h-3 w-3 shrink-0 text-[rgb(var(--text-muted))]" />}
          {room.unread > 0 && (
            <span className={cn("shrink-0 rounded-full px-1.5 text-[11px] font-bold text-white", room.muted ? "bg-slate-400" : "bg-brand-600")}>
              {room.unread > 99 ? "99+" : room.unread}
            </span>
          )}
        </span>
      </span>
    </button>
  );
}

// ------------------------------------------------------------------ suhbat
function Conversation({
  room,
  meId,
  connected,
  sendSocket,
  incoming,
  typingName,
  onBack,
  onLeft,
}: {
  room: ChatRoomItem;
  meId: string;
  connected: boolean;
  sendSocket: (payload: Record<string, unknown>) => void;
  incoming: ChatEvent | null;
  typingName?: string;
  onBack: () => void;
  onLeft: () => void;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingOld, setLoadingOld] = useState(false);
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [reply, setReply] = useState<ChatMessage | null>(null);
  const [editing, setEditing] = useState<ChatMessage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState(false);
  const [partnerRead, setPartnerRead] = useState<number>(room.partner_read_id ?? 0);
  const listRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const stickRef = useRef(true);
  const typingSentRef = useRef(0);
  const lastReadRef = useRef(room.last_read_id);

  const detail = useQuery({ queryKey: ["chat", "room", room.id], queryFn: () => chatApi.room(room.id) });

  const merge = useCallback((incomingRows: ChatMessage[]) => {
    setMessages((prev) => {
      const map = new Map(prev.filter((m) => !m.pending).map((m) => [m.id, m]));
      for (const row of incomingRows) map.set(row.id, row);
      const pending = prev.filter((m) => m.pending && !incomingRows.some((r) => r.body === m.body && r.sender_id === m.sender_id));
      return [...[...map.values()].sort((a, b) => a.id - b.id), ...pending];
    });
  }, []);

  // Birinchi yuklash
  useEffect(() => {
    let alive = true;
    setLoading(true);
    chatApi
      .messages(room.id, { limit: 50 })
      .then((data) => {
        if (!alive) return;
        setMessages(data.items);
        setHasMore(data.has_more);
        stickRef.current = true;
      })
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [room.id]);

  // Jonli hodisalar
  useEffect(() => {
    if (!incoming) return;
    if ((incoming.type === "message" || incoming.type === "message_update") && incoming.message.room_id === room.id) {
      merge([incoming.message]);
    }
    if (incoming.type === "read" && incoming.room_id === room.id && incoming.user_id !== meId) {
      setPartnerRead((prev) => Math.max(prev, incoming.last_id));
    }
  }, [incoming, room.id, meId, merge]);

  // WebSocket yo'q bo'lsa — so'rov bilan yangilash
  useEffect(() => {
    if (connected) return;
    const timer = window.setInterval(() => {
      const lastId = messages.filter((m) => !m.pending).slice(-1)[0]?.id ?? 0;
      void chatApi.messages(room.id, { after_id: lastId }).then((data) => data.items.length && merge(data.items));
    }, 4000);
    return () => window.clearInterval(timer);
  }, [connected, messages, room.id, merge]);

  // Pastga yopishish
  useLayoutEffect(() => {
    const el = listRef.current;
    if (el && stickRef.current) el.scrollTop = el.scrollHeight;
  }, [messages, loading]);

  // O'qildi belgisi
  useEffect(() => {
    const lastId = messages.filter((m) => !m.pending).slice(-1)[0]?.id ?? 0;
    if (lastId > lastReadRef.current && document.visibilityState === "visible") {
      lastReadRef.current = lastId;
      void chatApi.read(room.id, lastId).then(() => {
        void queryClient.invalidateQueries({ queryKey: ["chat", "rooms"] });
        void queryClient.invalidateQueries({ queryKey: ["chat", "unread"] });
        void queryClient.invalidateQueries({ queryKey: ["notifications"] });
      });
    }
  }, [messages, room.id, queryClient]);

  const loadOlder = async () => {
    const first = messages.find((m) => !m.pending);
    if (!first || loadingOld) return;
    setLoadingOld(true);
    const el = listRef.current;
    const prevHeight = el?.scrollHeight ?? 0;
    try {
      const data = await chatApi.messages(room.id, { before_id: first.id, limit: 50 });
      stickRef.current = false;
      setMessages((prev) => [...data.items, ...prev]);
      setHasMore(data.has_more);
      requestAnimationFrame(() => {
        if (el) el.scrollTop = el.scrollHeight - prevHeight;
      });
    } finally {
      setLoadingOld(false);
    }
  };

  const send = useMutation({
    mutationFn: async () => {
      if (editing) return chatApi.edit(editing.id, text.trim());
      return chatApi.send(room.id, { body: text.trim() || undefined, reply_to_id: reply?.id, file });
    },
    onMutate: () => {
      setError(null);
      if (!editing && !file) {
        stickRef.current = true;
        setMessages((prev) => [
          ...prev,
          {
            id: Number.MAX_SAFE_INTEGER - prev.length,
            room_id: room.id,
            sender_id: meId,
            sender_name: "",
            sender_avatar: null,
            body: text.trim(),
            kind: "text",
            attachment: null,
            reply_to: reply ? { id: reply.id, sender_id: reply.sender_id, body: reply.body } : null,
            created_at: new Date().toISOString(),
            edited_at: null,
            deleted: false,
            pending: true,
          },
        ]);
      }
    },
    onSuccess: (message) => {
      stickRef.current = true;
      setText("");
      setFile(null);
      setReply(null);
      setEditing(null);
      merge([message]);
      void queryClient.invalidateQueries({ queryKey: ["chat", "rooms"] });
    },
    onError: (err) => {
      setMessages((prev) => prev.filter((m) => !m.pending));
      setError(errorMessage(err));
    },
  });

  const remove = useMutation({
    mutationFn: (id: number) => chatApi.remove(id),
    onSuccess: (_, id) => setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, deleted: true, body: null, attachment: null } : m))),
  });

  const submit = () => {
    if (send.isPending) return;
    if (!text.trim() && !file) return;
    send.mutate();
  };

  const onType = (value: string) => {
    setText(value);
    if (Date.now() - typingSentRef.current > 3000) {
      typingSentRef.current = Date.now();
      sendSocket({ type: "typing", room_id: room.id });
    }
  };

  const canPost = detail.data?.can_post ?? true;
  const isGroupish = room.kind !== "direct";
  const subtitle = typingName
    ? t("chat.typing", { name: typingName.split(" ")[0] })
    : room.kind === "direct"
      ? [room.partner?.position, room.partner?.region_name].filter(Boolean).join(" · ")
      : t("chat.membersN", { count: room.members_count });

  return (
    <>
      <header className="flex items-center gap-3 border-b border-[rgb(var(--border))] px-3 py-2.5">
        <button type="button" onClick={onBack} className="rounded-md p-1.5 hover:bg-[rgb(var(--surface-muted))] md:hidden" aria-label={t("common.back")}>
          <ArrowLeft className="h-5 w-5" />
        </button>
        <Avatar name={room.title} avatar={room.partner?.avatar} kind={room.kind} size="sm" />
        <button type="button" onClick={() => setInfo(true)} className="min-w-0 flex-1 text-left">
          <p className="truncate text-sm font-bold">{room.title}</p>
          <p className={cn("truncate text-xs", typingName ? "text-emerald-600" : "text-[rgb(var(--text-muted))]")}>{subtitle}</p>
        </button>
        <button type="button" onClick={() => setInfo(true)} className="rounded-md p-2 hover:bg-[rgb(var(--surface-muted))]" aria-label={t("chat.info")}>
          <Info className="h-5 w-5 text-[rgb(var(--text-muted))]" />
        </button>
      </header>

      <div
        ref={listRef}
        onScroll={(e) => {
          const el = e.currentTarget;
          stickRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        }}
        className="flex-1 space-y-1 overflow-y-auto bg-[rgb(var(--surface-muted))] px-3 py-4 sm:px-6"
      >
        {loading && <Loader2 className="mx-auto h-6 w-6 animate-spin text-brand-600" />}
        {hasMore && !loading && (
          <div className="flex justify-center pb-2">
            <button type="button" onClick={() => void loadOlder()} className="rounded-full bg-[rgb(var(--surface))] px-3 py-1 text-xs font-medium shadow-sm hover:text-brand-700">
              {loadingOld ? <Loader2 className="h-4 w-4 animate-spin" /> : t("chat.loadOlder")}
            </button>
          </div>
        )}
        {!loading && messages.length === 0 && (
          <p className="py-16 text-center text-sm text-[rgb(var(--text-muted))]">{t("chat.empty")}</p>
        )}
        {messages.map((msg, index) => {
          const prev = messages[index - 1];
          const newDay = !prev || dayKey(prev.created_at) !== dayKey(msg.created_at);
          const mine = msg.sender_id === meId;
          const grouped = !newDay && prev && prev.sender_id === msg.sender_id && prev.kind !== "system";
          return (
            <Fragment key={`${msg.id}-${msg.pending ? "p" : ""}`}>
              {newDay && (
                <div className="flex justify-center py-2">
                  <span className="rounded-full bg-[rgb(var(--surface))] px-3 py-0.5 text-[11px] font-medium text-[rgb(var(--text-muted))] shadow-sm">
                    {dayLabel(msg.created_at, t)}
                  </span>
                </div>
              )}
              {msg.kind === "system" ? (
                <p className="py-1 text-center text-xs text-[rgb(var(--text-muted))]">{msg.body}</p>
              ) : (
                <Bubble
                  msg={msg}
                  mine={mine}
                  showName={isGroupish && !mine && !grouped}
                  read={mine && room.kind === "direct" && !msg.pending && msg.id <= partnerRead}
                  canDelete={mine || Boolean(detail.data?.can_manage)}
                  onReply={() => setReply(msg)}
                  onEdit={mine && !msg.attachment ? () => { setEditing(msg); setText(msg.body ?? ""); setReply(null); } : undefined}
                  onDelete={() => remove.mutate(msg.id)}
                />
              )}
            </Fragment>
          );
        })}
      </div>

      <footer className="border-t border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-3">
        {error && <p className="mb-2 rounded-md bg-red-50 px-3 py-1.5 text-xs text-red-700">{error}</p>}
        {(reply || editing) && (
          <div className="mb-2 flex items-center gap-2 rounded-md border-l-4 border-brand-500 bg-brand-50 px-3 py-1.5 text-xs">
            {editing ? <Pencil className="h-3.5 w-3.5 text-brand-600" /> : <CornerUpLeft className="h-3.5 w-3.5 text-brand-600" />}
            <span className="min-w-0 flex-1 truncate">
              <b>{editing ? t("chat.editing") : reply?.sender_name}</b> {(editing ?? reply)?.body}
            </span>
            <button type="button" onClick={() => { setReply(null); if (editing) { setEditing(null); setText(""); } }}>
              <X className="h-4 w-4" />
            </button>
          </div>
        )}
        {file && (
          <div className="mb-2 flex items-center gap-2 rounded-md bg-[rgb(var(--surface-muted))] px-3 py-1.5 text-xs">
            <FileText className="h-4 w-4 text-brand-600" />
            <span className="min-w-0 flex-1 truncate">{file.name} · {fileSize(file.size)}</span>
            <button type="button" onClick={() => setFile(null)}><X className="h-4 w-4" /></button>
          </div>
        )}
        {canPost ? (
          <div className="flex items-end gap-2">
            <input
              ref={fileRef}
              type="file"
              className="hidden"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                e.target.value = "";
              }}
            />
            {!editing && (
              <button type="button" onClick={() => fileRef.current?.click()} className="rounded-md p-2.5 text-[rgb(var(--text-muted))] hover:bg-[rgb(var(--surface-muted))] hover:text-brand-600" aria-label={t("chat.attach")}>
                <Paperclip className="h-5 w-5" />
              </button>
            )}
            <textarea
              className={cn(textareaClass, "max-h-40 min-h-[44px] flex-1 resize-none py-2.5")}
              rows={1}
              placeholder={t("chat.placeholder")}
              value={text}
              maxLength={4000}
              onChange={(e) => onType(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  submit();
                }
                if (e.key === "Escape") {
                  setReply(null);
                  setEditing(null);
                }
              }}
            />
            <button
              type="button"
              onClick={submit}
              disabled={send.isPending || (!text.trim() && !file)}
              className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white transition hover:bg-brand-700 disabled:opacity-50"
              aria-label={t("chat.send")}
            >
              {send.isPending ? <Loader2 className="h-5 w-5 animate-spin" /> : editing ? <Check className="h-5 w-5" /> : <SendHorizontal className="h-5 w-5" />}
            </button>
          </div>
        ) : (
          <p className="flex items-center justify-center gap-2 py-2 text-sm text-[rgb(var(--text-muted))]">
            <Shield className="h-4 w-4" />
            {t("chat.adminsOnly")}
          </p>
        )}
      </footer>

      <RoomInfoModal open={info} roomId={room.id} room={room} meId={meId} onClose={() => setInfo(false)} onLeft={onLeft} />
    </>
  );
}

function Bubble({
  msg,
  mine,
  showName,
  read,
  canDelete,
  onReply,
  onEdit,
  onDelete,
}: {
  msg: ChatMessage;
  mine: boolean;
  showName: boolean;
  read: boolean;
  canDelete: boolean;
  onReply: () => void;
  onEdit?: () => void;
  onDelete: () => void;
}) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const download = async () => {
    if (!msg.attachment) return;
    setBusy(true);
    try {
      downloadBlob(await chatApi.file(msg.attachment.url), msg.attachment.name ?? "fayl");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={cn("group flex", mine ? "justify-end" : "justify-start", showName && "pt-2")}>
      <div className={cn("relative max-w-[85%] sm:max-w-[70%]")}>
        {showName && <p className="mb-0.5 px-2 text-[11px] font-semibold text-brand-700">{msg.sender_name}</p>}
        <div
          className={cn(
            "rounded-2xl px-3 py-2 text-sm shadow-sm",
            mine ? "rounded-br-md bg-brand-600 text-white" : "rounded-bl-md bg-[rgb(var(--surface))]",
            msg.pending && "opacity-70",
          )}
        >
          {msg.reply_to && (
            <div className={cn("mb-1.5 rounded-md border-l-2 px-2 py-1 text-xs", mine ? "border-white/60 bg-white/10" : "border-brand-500 bg-brand-50")}>
              <p className="line-clamp-2">{msg.reply_to.body ?? t("chat.deleted")}</p>
            </div>
          )}
          {msg.deleted ? (
            <p className="italic opacity-70">{t("chat.deleted")}</p>
          ) : (
            <>
              {msg.attachment?.is_image && (
                <button type="button" onClick={() => void download()} className="mb-1 block overflow-hidden rounded-lg">
                  <AuthImage src={msg.attachment.url} alt={msg.attachment.name ?? ""} className="max-h-72 w-full object-cover" />
                </button>
              )}
              {msg.attachment && !msg.attachment.is_image && (
                <button
                  type="button"
                  onClick={() => void download()}
                  className={cn("mb-1 flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left", mine ? "bg-white/15" : "bg-[rgb(var(--surface-muted))]")}
                >
                  {busy ? <Loader2 className="h-5 w-5 animate-spin" /> : <Download className="h-5 w-5 shrink-0" />}
                  <span className="min-w-0">
                    <span className="block truncate text-xs font-semibold">{msg.attachment.name}</span>
                    <span className="block text-[10px] opacity-75">{fileSize(msg.attachment.size)}</span>
                  </span>
                </button>
              )}
              {msg.body && <p className="whitespace-pre-wrap break-words">{msg.body}</p>}
            </>
          )}
          <p className={cn("mt-0.5 flex items-center justify-end gap-1 text-[10px]", mine ? "text-white/70" : "text-[rgb(var(--text-muted))]")}>
            {msg.edited_at && !msg.deleted && <span>{t("chat.edited")}</span>}
            {timeOf(msg.created_at)}
            {mine && (msg.pending ? <Loader2 className="h-3 w-3 animate-spin" /> : read ? <CheckCheck className="h-3.5 w-3.5" /> : <Check className="h-3.5 w-3.5" />)}
          </p>
        </div>
        {!msg.deleted && !msg.pending && (
          <div className={cn("absolute top-1 hidden gap-0.5 rounded-md bg-[rgb(var(--surface))] p-0.5 shadow group-hover:flex", mine ? "-left-2 -translate-x-full" : "-right-2 translate-x-full")}>
            <button type="button" onClick={onReply} className="rounded p-1 hover:bg-[rgb(var(--surface-muted))]" title={t("chat.reply")}>
              <CornerUpLeft className="h-3.5 w-3.5" />
            </button>
            {onEdit && (
              <button type="button" onClick={onEdit} className="rounded p-1 hover:bg-[rgb(var(--surface-muted))]" title={t("chat.edit")}>
                <Pencil className="h-3.5 w-3.5" />
              </button>
            )}
            {canDelete && (
              <button type="button" onClick={onDelete} className="rounded p-1 text-red-600 hover:bg-red-50" title={t("chat.delete")}>
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ kontaktlar tanlash
function ContactPicker({ selected, onToggle, single }: { selected: Set<string>; onToggle: (user: ChatUser) => void; single?: boolean }) {
  const { t } = useTranslation();
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(q), 300);
    return () => window.clearTimeout(timer);
  }, [q]);
  const contacts = useQuery({ queryKey: ["chat", "contacts", debounced], queryFn: () => chatApi.contacts(debounced) });
  return (
    <div className="space-y-2">
      <div className="relative">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" />
        <input className={cn(inputClass, "pl-9")} placeholder={t("chat.searchPeople")} value={q} onChange={(e) => setQ(e.target.value)} autoFocus />
      </div>
      <div className="max-h-80 space-y-0.5 overflow-y-auto">
        {contacts.isLoading && <Skeleton className="h-12 w-full" />}
        {contacts.data?.length === 0 && <p className="py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("chat.noContacts")}</p>}
        {contacts.data?.map((user) => (
          <button
            key={user.user_id}
            type="button"
            onClick={() => onToggle(user)}
            className={cn("flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left", selected.has(user.user_id) ? "bg-brand-50" : "hover:bg-[rgb(var(--surface-muted))]")}
          >
            <Avatar name={user.full_name} avatar={user.avatar} size="sm" />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold">{user.full_name}</span>
              <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                {t(`roles.${user.role}`, { defaultValue: user.role })}
                {user.region_name ? ` · ${user.region_name}` : ""}
              </span>
            </span>
            {!single && (
              <span className={cn("flex h-5 w-5 items-center justify-center rounded-full border", selected.has(user.user_id) ? "border-brand-600 bg-brand-600 text-white" : "border-[rgb(var(--border))]")}>
                {selected.has(user.user_id) && <Check className="h-3.5 w-3.5" />}
              </span>
            )}
          </button>
        ))}
      </div>
    </div>
  );
}

function NewChatModal({ open, onClose, onOpened }: { open: boolean; onClose: () => void; onOpened: (id: number) => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const openDirect = useMutation({
    mutationFn: (userId: string) => chatApi.openDirect(userId),
    onSuccess: (room) => {
      void queryClient.invalidateQueries({ queryKey: ["chat", "rooms"] });
      onOpened(room.id);
      onClose();
    },
    onError: (err) => setError(errorMessage(err)),
  });
  return (
    <Modal open={open} onClose={onClose} title={t("chat.newChat")}>
      {error && <p className="mb-2 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {open && <ContactPicker single selected={new Set()} onToggle={(user) => openDirect.mutate(user.user_id)} />}
    </Modal>
  );
}

function GroupModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: (id: number) => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [adminsOnly, setAdminsOnly] = useState(false);
  const [members, setMembers] = useState<Map<string, ChatUser>>(new Map());
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (open) {
      setTitle("");
      setDescription("");
      setAdminsOnly(false);
      setMembers(new Map());
      setError(null);
    }
  }, [open]);
  const create = useMutation({
    mutationFn: () => chatApi.createGroup({ title: title.trim(), description: description.trim() || undefined, member_ids: [...members.keys()], admins_only: adminsOnly }),
    onSuccess: (room) => {
      void queryClient.invalidateQueries({ queryKey: ["chat", "rooms"] });
      onCreated(room.id);
      onClose();
    },
    onError: (err) => setError(errorMessage(err)),
  });
  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title={t("chat.newGroup")}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>{t("common.cancel")}</Button>
          <Button disabled={title.trim().length < 2} loading={create.isPending} onClick={() => create.mutate()}>
            {t("chat.createGroup", { count: members.size })}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {error && <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("chat.groupTitle")} required>
            <input className={inputClass} value={title} maxLength={255} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Field label={t("chat.groupDescription")}>
            <input className={inputClass} value={description} maxLength={1000} onChange={(e) => setDescription(e.target.value)} />
          </Field>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" className="h-4 w-4 rounded" checked={adminsOnly} onChange={(e) => setAdminsOnly(e.target.checked)} />
          {t("chat.adminsOnlyOption")}
        </label>
        {members.size > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {[...members.values()].map((user) => (
              <span key={user.user_id} className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-2.5 py-1 text-xs font-medium text-brand-800">
                {user.full_name}
                <button type="button" onClick={() => setMembers((prev) => { const next = new Map(prev); next.delete(user.user_id); return next; })}>
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
          </div>
        )}
        {open && (
          <ContactPicker
            selected={new Set(members.keys())}
            onToggle={(user) =>
              setMembers((prev) => {
                const next = new Map(prev);
                if (next.has(user.user_id)) next.delete(user.user_id);
                else next.set(user.user_id, user);
                return next;
              })
            }
          />
        )}
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------ guruh ma'lumoti
function RoomInfoModal({
  open,
  roomId,
  room,
  meId,
  onClose,
  onLeft,
}: {
  open: boolean;
  roomId: number;
  room: ChatRoomItem;
  meId: string;
  onClose: () => void;
  onLeft: () => void;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const detail = useQuery({ queryKey: ["chat", "room", roomId], queryFn: () => chatApi.room(roomId), enabled: open });
  const [adding, setAdding] = useState(false);
  const [title, setTitle] = useState("");
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (detail.data) setTitle(detail.data.title ?? "");
  }, [detail.data]);
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["chat", "room", roomId] });
    void queryClient.invalidateQueries({ queryKey: ["chat", "rooms"] });
  };
  const run = useMutation({
    mutationFn: (fn: () => Promise<unknown>) => fn(),
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });
  const data = detail.data;

  return (
    <Modal open={open} onClose={onClose} title={room.title ?? t("chat.info")} size="lg">
      {!data ? (
        <Skeleton className="h-48 w-full" />
      ) : (
        <div className="space-y-4">
          {error && <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          {data.description && <p className="text-sm text-[rgb(var(--text-muted))]">{data.description}</p>}
          {data.kind !== "direct" && data.kind !== "group" && (
            <p className="rounded-md bg-sky-50 px-3 py-2 text-xs text-sky-900">{t("chat.autoGroupNote")}</p>
          )}
          {data.can_manage && (
            <div className="flex flex-wrap items-end gap-2">
              <Field label={t("chat.groupTitle")} className="min-w-[220px] flex-1">
                <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} />
              </Field>
              <Button size="sm" variant="outline" disabled={title.trim().length < 2 || title === data.title} onClick={() => run.mutate(() => chatApi.updateRoom(roomId, { title: title.trim() }))}>
                {t("common.save")}
              </Button>
              <label className="flex items-center gap-2 pb-2 text-sm">
                <input type="checkbox" className="h-4 w-4 rounded" checked={data.admins_only} onChange={(e) => run.mutate(() => chatApi.updateRoom(roomId, { admins_only: e.target.checked }))} />
                {t("chat.adminsOnlyOption")}
              </label>
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={() => run.mutate(() => chatApi.mute(roomId, !room.muted))}>
              {room.muted ? <Bell className="h-4 w-4" /> : <BellOff className="h-4 w-4" />}
              {room.muted ? t("chat.unmute") : t("chat.mute")}
            </Button>
            {data.can_manage && (
              <Button size="sm" variant="outline" onClick={() => setAdding((v) => !v)}>
                <UserPlus className="h-4 w-4" />
                {t("chat.addMembers")}
              </Button>
            )}
            {(data.kind === "group" || data.kind === "direct") && (
              <Button
                size="sm"
                variant="outline"
                className="border-red-400 text-red-700 hover:bg-red-600 hover:text-white"
                onClick={() =>
                  run.mutate(async () => {
                    await chatApi.removeMember(roomId, meId);
                    onClose();
                    onLeft();
                  })
                }
              >
                <LogOut className="h-4 w-4" />
                {data.kind === "direct" ? t("chat.hideChat") : t("chat.leave")}
              </Button>
            )}
          </div>
          {adding && (
            <ContactPicker
              single
              selected={new Set(data.members.map((m) => m.user_id))}
              onToggle={(user) => run.mutate(() => chatApi.addMembers(roomId, [user.user_id]))}
            />
          )}
          <div>
            <p className="mb-2 text-sm font-bold">{t("chat.membersN", { count: data.members.length })}</p>
            <ul className="max-h-80 divide-y divide-[rgb(var(--border))] overflow-y-auto rounded-md border border-[rgb(var(--border))]">
              {data.members.map((member) => (
                <li key={member.user_id} className="flex items-center gap-3 px-3 py-2">
                  <Avatar name={member.full_name} avatar={member.avatar} size="sm" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold">
                      {member.full_name}
                      {member.user_id === meId && <span className="font-normal text-[rgb(var(--text-muted))]"> ({t("chat.you")})</span>}
                    </span>
                    <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                      {t(`roles.${member.role}`, { defaultValue: member.role })}
                      {member.region_name ? ` · ${member.region_name}` : ""}
                    </span>
                  </span>
                  {member.member_role !== "member" && (
                    <span className="rounded-full bg-gold-500/15 px-2 py-0.5 text-[10px] font-bold uppercase text-gold-600">{t(`chat.memberRole.${member.member_role}`)}</span>
                  )}
                  {data.can_manage && member.user_id !== meId && member.member_role !== "owner" && (
                    <>
                      <button
                        type="button"
                        title={member.member_role === "admin" ? t("chat.makeMember") : t("chat.makeAdmin")}
                        onClick={() => run.mutate(() => chatApi.setMemberRole(roomId, member.user_id, member.member_role === "admin" ? "member" : "admin"))}
                        className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))]"
                      >
                        <ShieldCheck className={cn("h-4 w-4", member.member_role === "admin" ? "text-gold-600" : "text-[rgb(var(--text-muted))]")} />
                      </button>
                      <button
                        type="button"
                        title={t("chat.remove")}
                        onClick={() => run.mutate(() => chatApi.removeMember(roomId, member.user_id))}
                        className="rounded p-1.5 text-red-600 hover:bg-red-50"
                      >
                        <UserMinus className="h-4 w-4" />
                      </button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </Modal>
  );
}
