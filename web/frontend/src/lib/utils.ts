import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

import type { Lang } from "@/types/api";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const LOCALES: Record<Lang, string> = { uz: "uz-UZ", ru: "ru-RU", en: "en-GB" };

export function formatDate(value: string | Date | null | undefined, lang: Lang = "uz"): string {
  if (!value) return "";
  const date = typeof value === "string" ? new Date(value) : value;
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(LOCALES[lang] ?? "uz-UZ", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  }).format(date);
}

export function formatDateTime(value: string | Date | null | undefined, lang: Lang = "uz"): string {
  if (!value) return "";
  const date = typeof value === "string" ? new Date(value) : value;
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(LOCALES[lang] ?? "uz-UZ", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

/** "12345" -> "12 345" */
export function formatNumber(value: number | string): string {
  const num = typeof value === "string" ? Number(value.replace(/\s/g, "")) : value;
  if (Number.isNaN(num)) return String(value);
  return new Intl.NumberFormat("ru-RU").format(num);
}

export function stripHtml(html: string | null | undefined, max = 180): string {
  if (!html) return "";
  const text = html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
  return text.length > max ? `${text.slice(0, max)}…` : text;
}

export function mediaUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (/^https?:\/\//i.test(path)) return path;
  return path.startsWith("/") ? path : `/static/uploads/${path}`;
}

/**
 * YouTube (yoki Vimeo) havolasini «embed» ko'rinishiga keltiradi.
 *
 * Oddiy havolani (youtube.com/watch?v=…, youtu.be/…, shorts/…, live/…)
 * to'g'ridan-to'g'ri <iframe> ga qo'yib bo'lmaydi — YouTube bunday sahifani
 * ramkada ko'rsatishni taqiqlaydi va «refused to connect» xatosi chiqadi.
 * Shu sababli video ID ajratib olinadi va rasmiy embed manzili yasaladi.
 *
 * Tanib bo'lmasa `null` qaytadi — sahifa o'rniga «YouTube'da ochish»
 * havolasini ko'rsatadi.
 */
export function embedUrl(raw: string | null | undefined): string | null {
  const value = (raw ?? "").trim();
  if (!value) return null;

  const youtube =
    value.match(/(?:youtube\.com|youtube-nocookie\.com)\/(?:embed|v|shorts|live)\/([\w-]{6,})/i) ??
    value.match(/[?&]v=([\w-]{6,})/) ??
    value.match(/youtu\.be\/([\w-]{6,})/i);
  if (youtube) {
    const start = value.match(/[?&](?:t|start)=(\d+)/);
    return `https://www.youtube-nocookie.com/embed/${youtube[1]}${start ? `?start=${start[1]}` : ""}`;
  }

  const vimeo = value.match(/vimeo\.com\/(?:video\/)?(\d+)/i);
  if (vimeo) return `https://player.vimeo.com/video/${vimeo[1]}`;

  // Fayl sifatida yuklangan video (mp4 va h.k.) — o'zi qaytariladi
  if (/\.(mp4|webm|ogg)(\?|$)/i.test(value)) return value;
  return null;
}
