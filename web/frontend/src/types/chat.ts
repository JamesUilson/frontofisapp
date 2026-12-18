/** Kabinet ichidagi chat turlari. */

export type ChatKind = "direct" | "group" | "region" | "unit";

export interface ChatUser {
  user_id: string;
  full_name: string;
  avatar: string | null;
  role: string;
  region_name: string | null;
  position: string | null;
}

export interface ChatRoomItem {
  id: number;
  kind: ChatKind;
  title: string | null;
  description: string | null;
  region_code: string | null;
  admins_only: boolean;
  my_role: "owner" | "admin" | "member";
  muted: boolean;
  members_count: number;
  partner: ChatUser | null;
  partner_read_id: number | null;
  unread: number;
  last_read_id: number;
  last_message: {
    id: number;
    sender_id: string;
    sender_name: string;
    body: string;
    kind: string;
    created_at: string;
  } | null;
  updated_at: string;
}

export interface ChatRoomsResponse {
  rooms: ChatRoomItem[];
  can_create_group: boolean;
  me: string;
}

export interface ChatMessage {
  id: number;
  room_id: number;
  sender_id: string;
  sender_name: string;
  sender_avatar: string | null;
  body: string | null;
  kind: "text" | "system";
  attachment: { url: string; name: string | null; size: number | null; is_image: boolean } | null;
  reply_to: { id: number; sender_id: string; body: string | null } | null;
  created_at: string;
  edited_at: string | null;
  deleted: boolean;
  /** Yuborilmoqda (optimistik) */
  pending?: boolean;
}

export interface ChatRoomDetail {
  id: number;
  kind: ChatKind;
  title: string | null;
  description: string | null;
  admins_only: boolean;
  created_by: string | null;
  my_role: "owner" | "admin" | "member";
  can_manage: boolean;
  can_post: boolean;
  members: (ChatUser & { member_role: "owner" | "admin" | "member"; last_read_id: number })[];
}

export type ChatEvent =
  | { type: "hello"; user_id: string }
  | { type: "pong" }
  | { type: "message" | "message_update"; message: ChatMessage }
  | { type: "typing"; room_id: number; user_id: string; name: string | null }
  | { type: "read"; room_id: number; user_id: string; last_id: number }
  | { type: "room"; room_id: number };
