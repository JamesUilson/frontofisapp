/** HR paneli uchun umumiy kichik komponentlar: holat ranglari, avatar, oy ustunchalari. */
import { useTranslation } from "react-i18next";

import { cn, mediaUrl } from "@/lib/utils";
import type { HrMonth, HrStage, HrStatus } from "@/types/hr";

export const STATUS_STYLE: Record<HrStatus, { dot: string; text: string; soft: string; bar: string; border: string }> = {
  ok: { dot: "bg-emerald-500", text: "text-emerald-700", soft: "bg-emerald-50", bar: "bg-emerald-500", border: "border-l-emerald-500" },
  warn: { dot: "bg-amber-400", text: "text-amber-700", soft: "bg-amber-50", bar: "bg-amber-400", border: "border-l-amber-400" },
  demote: { dot: "bg-red-500", text: "text-red-700", soft: "bg-red-50", bar: "bg-red-500", border: "border-l-red-500" },
  new: { dot: "bg-sky-500", text: "text-sky-700", soft: "bg-sky-50", bar: "bg-sky-400", border: "border-l-sky-400" },
};

export const STATUS_ORDER: HrStatus[] = ["demote", "warn", "ok", "new"];

export function StatusPill({ status, className }: { status: HrStatus; className?: string }) {
  const { t } = useTranslation();
  const style = STATUS_STYLE[status];
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-semibold", style.soft, style.text, className)}>
      <span className={cn("h-2 w-2 rounded-full", style.dot)} aria-hidden />
      {t(`hr.status.${status}`)}
    </span>
  );
}

/** Ballga qarab rang (20 ballik shkala). */
export function scoreColor(score: number | null | undefined): string {
  if (score === null || score === undefined) return "bg-slate-200";
  if (score >= 12) return "bg-emerald-500";
  if (score >= 8) return "bg-amber-400";
  return "bg-red-500";
}

export function monthLabel(month: string, lang: string): string {
  const [year, mon] = month.split("-").map(Number);
  const date = new Date(year, (mon || 1) - 1, 1);
  const locale = lang === "ru" ? "ru-RU" : lang === "en" ? "en-GB" : "uz-UZ";
  try {
    return date.toLocaleDateString(locale, { month: "short" });
  } catch {
    return month.slice(5);
  }
}

/** Uch oylik ball — kichik ustunchalar (hisobga olinmagan oy — xira). */
export function MonthBars({ months }: { months: HrMonth[] }) {
  const { t, i18n } = useTranslation();
  return (
    <div className="flex items-end gap-1" aria-label={t("hr.months3")}>
      {months.map((item) => {
        const height = Math.max(3, Math.round((Math.min(item.score, 20) / 20) * 26));
        return (
          <div key={item.month} className="flex flex-col items-center gap-0.5" title={`${item.month}: ${item.score} · ${item.has_report ? t("hr.reportYes") : t("hr.reportNo")} · ${t("hr.tasksN", { count: item.tasks })}`}>
            <div className="flex h-[26px] items-end">
              <span
                className={cn("w-2.5 rounded-sm", item.counted === false ? "bg-slate-200" : scoreColor(item.score))}
                style={{ height: item.counted === false ? 3 : height }}
              />
            </div>
            <span className="text-[9px] uppercase leading-none text-[rgb(var(--text-muted))]">{monthLabel(item.month, i18n.language)}</span>
          </div>
        );
      })}
    </div>
  );
}

export function PersonAvatar({ name, avatar, size = "md" }: { name: string | null; avatar?: string | null; size?: "sm" | "md" | "lg" }) {
  const photo = mediaUrl(avatar);
  const cls = size === "sm" ? "h-8 w-8 text-[11px]" : size === "lg" ? "h-14 w-14 text-base" : "h-10 w-10 text-xs";
  if (photo) return <img src={photo} alt="" loading="lazy" className={cn("shrink-0 rounded-full object-cover", cls)} />;
  const initials = (name ?? "?")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word.charAt(0))
    .join("")
    .toUpperCase();
  return (
    <span className={cn("flex shrink-0 items-center justify-center rounded-full bg-brand-50 font-bold text-brand-700", cls)}>
      {initials || "?"}
    </span>
  );
}

export const STAGE_STYLE: Record<HrStage, string> = {
  hr_review: "bg-sky-50 text-sky-700 ring-sky-200",
  head_review: "bg-amber-50 text-amber-800 ring-amber-200",
  done: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  rejected: "bg-red-50 text-red-700 ring-red-200",
  cancelled: "bg-slate-100 text-slate-600 ring-slate-200",
};

export function StagePill({ stage }: { stage: HrStage }) {
  const { t } = useTranslation();
  return (
    <span className={cn("inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1", STAGE_STYLE[stage])}>
      {t(`hr.stage.${stage}`)}
    </span>
  );
}

export const LEVEL_STYLE: Record<number, string> = {
  1: "bg-amber-50 text-amber-800 ring-amber-200",
  2: "bg-orange-50 text-orange-800 ring-orange-200",
  3: "bg-red-50 text-red-700 ring-red-200",
};

export function daysAgo(days: number | null, t: (key: string, opts?: Record<string, unknown>) => string): string {
  if (days === null) return t("hr.neverLoggedIn");
  if (days <= 0) return t("hr.today");
  return t("hr.daysAgo", { count: days });
}
