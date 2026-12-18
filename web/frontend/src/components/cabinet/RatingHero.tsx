/** Kabinet bosh sahifasidagi asosiy blok: reyting halqasi, o'rin va tez amallar. */
import { ArrowUpRight, ClipboardList, FilePlus2, Trophy } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { ProgressRing } from "@/components/charts/ProgressRing";
import { CrownMark, MeritChip, useMyMerit } from "@/components/ui/Merit";
import { cn } from "@/lib/utils";
import type { DashboardCounters } from "@/types/cabinet";

const LEVEL_TONE: Record<string, string> = {
  low: "from-slate-600 to-slate-700",
  average: "from-amber-500 to-amber-600",
  good: "from-brand-600 to-brand-700",
  excellent: "from-emerald-600 to-emerald-700",
};

export function RatingHero({ counters, name }: { counters: DashboardCounters; name?: string | null }) {
  const { t } = useTranslation();
  const awardCount = counters.award_count ?? 0;
  const crowned = Boolean(counters.crowned);
  const merit = useMyMerit(awardCount > 0);

  const ranked = counters.rank > 0 && counters.rank_total > 0;
  /** Yuqoridan necha foiz ichidaligi: 1-o'rin 141 kishidan → «eng yaxshi 1%» */
  const percentile = ranked
    ? Math.max(1, Math.round((counters.rank / counters.rank_total) * 100))
    : 0;

  return (
    <section
      className={cn(
        "overflow-hidden rounded-xl bg-gradient-to-br p-5 text-white shadow-card sm:p-6",
        LEVEL_TONE[counters.rating_level] ?? LEVEL_TONE.low,
      )}
    >
      <div className="flex flex-wrap items-center gap-6">
        <div className="relative text-white/90">
          {crowned && <CrownMark size="lg" className="right-0 -top-4" />}
          <ProgressRing
            value={counters.rating}
            max={20}
            sublabel={t(`rating.levels.${counters.rating_level}`)}
          />
        </div>

        <div className="min-w-[200px] flex-1">
          <p className="text-sm text-white/75">{t("cabinet.greeting", { name: name?.split(" ")[0] ?? "" })}</p>
          <p className="mt-1 font-display text-xl font-extrabold sm:text-2xl">
            {ranked
              ? t("cabinet.hero.rankLine", { rank: counters.rank, total: counters.rank_total })
              : t("cabinet.hero.noRank")}
          </p>
          {awardCount > 0 && (
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <MeritChip count={awardCount} crowned={crowned} onDark />
              {crowned && merit.data?.latest_month_label && (
                <span className="text-xs font-semibold text-amber-100">
                  {t("merit.crownMonth", { month: merit.data.latest_month_label })}
                </span>
              )}
            </div>
          )}
          {ranked && percentile <= 50 && (
            <p className="mt-1 inline-flex items-center gap-1.5 rounded bg-white/15 px-2 py-1 text-xs font-semibold">
              <Trophy className="h-3.5 w-3.5" aria-hidden />
              {t("cabinet.hero.percentile", { percent: percentile })}
            </p>
          )}

          <div className="mt-4 flex flex-wrap gap-2">
            <Link
              to="/cabinet/reports"
              className="inline-flex items-center gap-1.5 rounded-md bg-white px-3.5 py-2 text-sm font-semibold text-brand-700 transition-colors hover:bg-white/90"
            >
              <FilePlus2 className="h-4 w-4" aria-hidden />
              {t("cabinet.hero.newReport")}
            </Link>
            <Link
              to="/cabinet/tasks"
              className="inline-flex items-center gap-1.5 rounded-md border border-white/40 px-3.5 py-2 text-sm font-semibold transition-colors hover:bg-white/10"
            >
              <ClipboardList className="h-4 w-4" aria-hidden />
              {t("cabinet.hero.myTasks")}
            </Link>
            <Link
              to="/cabinet/rating"
              className="inline-flex items-center gap-1.5 rounded-md border border-white/40 px-3.5 py-2 text-sm font-semibold transition-colors hover:bg-white/10"
            >
              <ArrowUpRight className="h-4 w-4" aria-hidden />
              {t("cabinet.hero.ratingDetails")}
            </Link>
          </div>
        </div>

        <dl className="grid shrink-0 grid-cols-3 gap-4 sm:gap-6">
          {[
            { label: t("cabinet.stats.reports"), value: counters.reports_total },
            { label: t("cabinet.stats.done"), value: counters.tasks_completed },
            { label: t("cabinet.stats.overdue"), value: counters.tasks_overdue },
          ].map((item) => (
            <div key={item.label}>
              <dt className="text-xs text-white/70">{item.label}</dt>
              <dd className="font-display text-2xl font-extrabold leading-none">{item.value}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
