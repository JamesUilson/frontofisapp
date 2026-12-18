/** Sayt tashriflarini hisobga olish va materiallarga reaksiya (like). */
import { http } from "./api";

const VISITOR_KEY = "fo_visitor_id";

/** Brauzerga bog'langan anonim identifikator (shaxsiy ma'lumot saqlanmaydi). */
export function visitorId(): string {
  let id = localStorage.getItem(VISITOR_KEY);
  if (!id) {
    id =
      typeof crypto !== "undefined" && "randomUUID" in crypto
        ? crypto.randomUUID()
        : `v-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem(VISITOR_KEY, id);
  }
  return id;
}

export interface TrackMeta {
  title?: string;
  contentType?: "news" | "article" | "media" | "page";
  contentId?: number;
}

let lastPath = "";

export function trackPageView(path: string, meta: TrackMeta = {}) {
  // Bir sahifani ketma-ket ikki marta yozmaymiz
  const key = `${path}|${meta.contentId ?? ""}`;
  if (key === lastPath) return;
  lastPath = key;

  void http
    .post(
      "/track",
      {
        path,
        title: meta.title ?? document.title,
        content_type: meta.contentType,
        content_id: meta.contentId,
        referrer: document.referrer ? document.referrer.slice(0, 255) : undefined,
        lang: localStorage.getItem("fo_lang") ?? "uz",
      },
      { headers: { "X-Visitor-Id": visitorId() } },
    )
    .catch(() => undefined);
}

export interface LikeState {
  likes: number;
  liked: boolean;
}

export const likeApi = {
  state: (type: "news" | "media", id: number) =>
    http
      .get<LikeState>(`/like/${type}/${id}`, { headers: { "X-Visitor-Id": visitorId() } })
      .then((r) => r.data),
  toggle: (type: "news" | "media", id: number) =>
    http
      .post<LikeState>(`/like/${type}/${id}`, null, { headers: { "X-Visitor-Id": visitorId() } })
      .then((r) => r.data),
};
