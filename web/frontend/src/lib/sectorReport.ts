/** Sektor hisobotlari uchun umumiy yordamchilar. */
import type { SectorReportStatus } from "@/types/sectorReport";

export const REPORT_TONE: Record<SectorReportStatus | "none", string> = {
  pending: "bg-amber-50 text-amber-700 ring-amber-200",
  revision: "bg-sky-50 text-sky-700 ring-sky-200",
  approved: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  rejected: "bg-red-50 text-red-700 ring-red-200",
  none: "bg-red-50 text-red-600 ring-red-200",
};

export const CRITERIA = ["faollik", "tashabbus", "intizom", "tasir"] as const;
export type Criterion = (typeof CRITERIA)[number];

/** KPI ijrosi foiziga qarab rang. */
export function percentTone(value: number | null | undefined): string {
  if (value == null) return "bg-[rgb(var(--border))]";
  if (value >= 90) return "bg-emerald-500";
  if (value >= 60) return "bg-amber-500";
  return "bg-red-500";
}

export function percentText(value: number | null | undefined): string {
  if (value == null) return "—";
  return `${Number.isInteger(value) ? value : value.toFixed(1)}%`;
}

/** KPI bo'yicha joriy ijro (forma uchun, serverdagi bilan bir xil formula). */
export function kpiPercent(items: { kpi_id: number | null; target: number; fact: number }[]): number | null {
  const parts = items
    .filter((item) => item.kpi_id && item.target > 0)
    .map((item) => Math.min(1, Math.max(0, item.fact) / item.target));
  if (!parts.length) return null;
  return Math.round((parts.reduce((sum, part) => sum + part, 0) / parts.length) * 1000) / 10;
}

/** Bazadagi UTC vaqtni mahalliy ko'rinishga keltiradi. */
export function stamp(value: string | null | undefined): string {
  if (!value) return "—";
  const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return value;
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(date.getDate())}.${pad(date.getMonth() + 1)}.${date.getFullYear()} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** Hisobot qoralamasi (brauzerda) — internet uzilsa ham yozilganlar yo'qolmasin. */
export function draftKey(userId: string, month: string): string {
  return `sector-report-draft:${userId}:${month}`;
}

export function loadDraft<T>(key: string): T | null {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

export function saveDraft(key: string, value: unknown): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* xotira to'la yoki yopiq rejim — jimgina o'tkazib yuboriladi */
  }
}

export function clearDraft(key: string): void {
  try {
    window.localStorage.removeItem(key);
  } catch {
    /* e'tiborsiz */
  }
}
