/** Yutuqlar — xodimni rag'batlantirish uchun oddiy nishonlar. */
import { Award, CalendarCheck, Crown, Flame, ShieldCheck, Star, Target, type LucideIcon } from "lucide-react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";
import type { DashboardCounters } from "@/types/cabinet";

interface Badge {
  key: string;
  icon: LucideIcon;
  earned: boolean;
  progress: number;
  target: number;
  /** Alohida (oltin) ko'rinish — «Oy faoli» */
  special?: boolean;
  /** Necha marta olingani */
  times?: number;
}

export function Achievements({ counters }: { counters: DashboardCounters }) {
  const { t } = useTranslation();

  const awardCount = counters.award_count ?? 0;

  const badges: Badge[] = [
    {
      // «Oy faoli» — oyning eng faol koordinatorlari qatoriga kirgani uchun
      key: "monthActive",
      icon: Crown,
      earned: awardCount > 0,
      progress: Math.min(awardCount, 1),
      target: 1,
      special: true,
      times: awardCount,
    },
    {
      key: "firstReport",
      icon: CalendarCheck,
      earned: counters.reports_total > 0,
      progress: Math.min(counters.reports_total, 1),
      target: 1,
    },
    {
      key: "fiveReports",
      icon: Star,
      earned: counters.reports_total >= 5,
      progress: Math.min(counters.reports_total, 5),
      target: 5,
    },
    {
      key: "taskMaster",
      icon: Target,
      earned: counters.tasks_completed >= 10,
      progress: Math.min(counters.tasks_completed, 10),
      target: 10,
    },
    {
      key: "noOverdue",
      icon: ShieldCheck,
      earned: counters.tasks_overdue === 0 && counters.tasks_completed > 0,
      progress: counters.tasks_overdue === 0 ? 1 : 0,
      target: 1,
    },
    {
      key: "highRating",
      icon: Award,
      earned: counters.rating >= 15,
      progress: Math.min(counters.rating, 15),
      target: 15,
    },
    {
      key: "topTen",
      icon: Flame,
      earned: counters.rank > 0 && counters.rank <= 10,
      progress: counters.rank > 0 && counters.rank <= 10 ? 1 : 0,
      target: 1,
    },
  ];

  return (
    <section className="surface rounded-lg p-5">
      <h2 className="mb-4 font-display text-base font-bold">{t("cabinet.achievements.title")}</h2>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {badges.map(({ key, icon: Icon, earned, progress, target, special = false, times = 0 }) => (
          <li
            key={key}
            className={cn(
              "relative flex flex-col items-center gap-1.5 rounded-lg border p-3 text-center transition-colors",
              earned && special
                ? "border-amber-400 bg-gradient-to-b from-amber-50 to-yellow-100 shadow-sm"
                : earned
                  ? "border-gold-500/40 bg-gold-500/10"
                  : "border-[rgb(var(--border))] opacity-60",
            )}
            title={t(`cabinet.achievements.${key}Hint`)}
          >
            {earned && special && times > 1 && (
              <span className="absolute right-1.5 top-1.5 rounded-full bg-amber-500 px-1.5 py-0.5 text-[10px] font-extrabold leading-none text-white">
                ×{times}
              </span>
            )}
            <span
              className={cn(
                "flex h-10 w-10 items-center justify-center rounded-full",
                earned && special
                  ? "bg-gradient-to-br from-amber-300 to-amber-500 text-amber-950 ring-2 ring-amber-300/60"
                  : earned
                    ? "bg-gold-500 text-brand-900"
                    : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
              )}
            >
              <Icon className={cn("h-5 w-5", earned && special && "crown-float fill-amber-200")} aria-hidden />
            </span>
            <span className="text-xs font-semibold leading-tight">{t(`cabinet.achievements.${key}`)}</span>
            {!earned && (
              <span className="text-[10px] text-[rgb(var(--text-muted))]">
                {Math.round(progress)} / {target}
              </span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
