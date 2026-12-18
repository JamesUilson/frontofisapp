import { Award, Crown, Medal, TrendingDown, TrendingUp, Trophy } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { LineChart } from "@/components/charts/LineChart";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { CrownMark, MeritChip, useMyMerit } from "@/components/ui/Merit";
import { EmptyState, ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useRating } from "@/hooks/useCabinet";
import { cabinetApi } from "@/lib/api";
import { cn, formatDateTime } from "@/lib/utils";
import { useQuery } from "@tanstack/react-query";

const LEVEL_TONES: Record<string, string> = {
  low: "from-slate-500 to-slate-600",
  average: "from-amber-500 to-amber-600",
  good: "from-brand-500 to-brand-600",
  excellent: "from-emerald-500 to-emerald-600",
};

export default function RatingPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const [scope, setScope] = useState<"all" | "district">("all");

  const { data, isLoading, isError, refetch } = useRating();
  const merit = useMyMerit();
  const leaderboard = useQuery({
    queryKey: ["leaderboard", scope],
    queryFn: () => cabinetApi.leaderboard(scope, 20),
  });

  if (isError) return <ErrorState onRetry={() => void refetch()} />;
  if (isLoading || !data) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-40" />
        <Skeleton className="h-64" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("rating.title")}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("rating.subtitle")}</p>
      </div>

      {/* «Oy faoli» nishonlari — oyning eng faol koordinatorlari qatoriga kirganlar uchun */}
      {merit.data && merit.data.count > 0 && (
        <section className="relative overflow-hidden rounded-lg border border-amber-300 bg-gradient-to-r from-amber-50 via-yellow-50 to-amber-100 p-5">
          <div className="flex flex-wrap items-center gap-4">
            <span className="relative flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-amber-300 to-amber-500 shadow-md ring-4 ring-amber-200/70">
              <Crown className="crown-float h-8 w-8 fill-amber-100 text-amber-900" aria-hidden />
            </span>
            <div className="min-w-[200px] flex-1">
              <p className="flex flex-wrap items-center gap-2 font-display text-lg font-extrabold text-amber-950">
                {t("merit.cardTitle")}
                <span className="rounded-full bg-amber-500 px-2 py-0.5 text-xs font-extrabold text-white">
                  ×{merit.data.count}
                </span>
              </p>
              <p className="mt-0.5 text-sm text-amber-900/80">
                {merit.data.crowned
                  ? t("merit.crownMonth", { month: merit.data.latest_month_label ?? "" })
                  : t("merit.hint", { count: merit.data.count })}
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {merit.data.months.map((item) => (
                  <span
                    key={item.month}
                    className="rounded-full border border-amber-300 bg-white/70 px-2.5 py-0.5 text-xs font-semibold text-amber-900"
                  >
                    {item.label}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </section>
      )}

      <div className="grid gap-5 lg:grid-cols-3">
        <section
          className={cn(
            "rounded-lg bg-gradient-to-br p-6 text-white shadow-card",
            LEVEL_TONES[data.level] ?? LEVEL_TONES.low,
          )}
        >
          <div className="flex items-start justify-between">
            <span className="text-sm text-white/80">{t("rating.current")}</span>
            <Award className="h-6 w-6 text-white/70" aria-hidden />
          </div>
          <p className="mt-2 font-display text-4xl font-black leading-none">
            {data.rating.toFixed(2)}
            <span className="ml-1 text-lg font-semibold text-white/70">/ 20</span>
          </p>
          <p className="mt-1 text-sm font-medium">{t(`rating.levels.${data.level}`)}</p>

          <div className="mt-4">
            <div className="h-2 overflow-hidden rounded-full bg-white/25">
              <div className="h-full bg-white transition-all" style={{ width: `${data.progress_percent}%` }} />
            </div>
            <p className="mt-1.5 text-xs text-white/80">
              {data.next_level_at
                ? t("rating.toNextLevel", { value: (data.next_level_at - data.rating).toFixed(2) })
                : t("rating.maxLevel")}
            </p>
          </div>

          {/* Yuqori chegara — testlar bilan 20 ballga chiqib bo'lmasligini tushuntiradi */}
          {data.cap < 20 && (
            <div className="mt-4 rounded-md bg-black/20 p-3">
              <p className="flex items-center justify-between text-xs font-semibold">
                <span>{t("rating.capTitle")}</span>
                <span className="font-display text-base">{data.cap.toFixed(0)} / 20</span>
              </p>
              <div className="mt-2 flex h-1.5 overflow-hidden rounded-full bg-white/20">
                <div className="h-full bg-white/80" style={{ width: "50%" }} title={t("rating.capBase")} />
                <div
                  className="h-full bg-emerald-300"
                  style={{ width: `${(data.cap_report_bonus / 20) * 100}%` }}
                  title={t("rating.capReports")}
                />
                <div
                  className="h-full bg-amber-300"
                  style={{ width: `${(data.cap_task_bonus / 20) * 100}%` }}
                  title={t("rating.capTasks")}
                />
              </div>
              <p className="mt-2 text-[11px] leading-relaxed text-white/80">{t("rating.capHint")}</p>
            </div>
          )}
        </section>

        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("rating.position")}</h2>
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                <Trophy className="h-5 w-5" aria-hidden />
              </span>
              <div>
                <p className="font-display text-xl font-extrabold leading-none">
                  {data.rank} <span className="text-sm font-medium text-[rgb(var(--text-muted))]">/ {data.rank_total}</span>
                </p>
                <p className="text-xs text-[rgb(var(--text-muted))]">{t("rating.republicRank")}</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-gold-500/15 text-gold-600">
                <Medal className="h-5 w-5" aria-hidden />
              </span>
              <div>
                <p className="font-display text-xl font-extrabold leading-none">
                  {data.district_rank}{" "}
                  <span className="text-sm font-medium text-[rgb(var(--text-muted))]">/ {data.district_total}</span>
                </p>
                <p className="text-xs text-[rgb(var(--text-muted))]">{t("rating.districtRank")}</p>
              </div>
            </div>
          </div>
        </section>

        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("rating.sources")}</h2>
          {Object.keys(data.breakdown).length === 0 ? (
            <p className="text-sm text-[rgb(var(--text-muted))]">{t("rating.noPoints")}</p>
          ) : (
            <ul className="space-y-3">
              {Object.entries(data.breakdown).map(([source, value]) => {
                const total = Object.values(data.breakdown).reduce((sum, item) => sum + item, 0) || 1;
                return (
                  <li key={source}>
                    <div className="mb-1 flex justify-between text-sm">
                      <span>{t(`rating.sourceTypes.${source}`, source)}</span>
                      <span className="font-semibold">{value}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
                      <div className="h-full bg-brand-600" style={{ width: `${(value / total) * 100}%` }} />
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>

      <section className="surface rounded-lg p-5">
        <h2 className="mb-4 font-display text-base font-bold">{t("rating.dynamics")}</h2>
        <LineChart data={data.trend} max={20} />
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="surface rounded-lg p-5">
          <div className="mb-4 flex items-center justify-between gap-3">
            <h2 className="font-display text-base font-bold">{t("rating.leaderboard")}</h2>
            <div className="flex rounded-md border border-[rgb(var(--border))] p-0.5">
              {(["all", "district"] as const).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => setScope(item)}
                  className={cn(
                    "rounded px-3 py-1 text-xs font-medium transition-colors",
                    scope === item ? "bg-brand-600 text-white" : "text-[rgb(var(--text-muted))]",
                  )}
                >
                  {t(`rating.scope.${item}`)}
                </button>
              ))}
            </div>
          </div>

          <ol className="divide-y divide-[rgb(var(--border))]">
            {(leaderboard.data ?? []).map((item) => (
              <li
                key={item.user_id}
                className={cn(
                  "flex items-center gap-3 py-2.5",
                  item.is_me && "-mx-2 rounded-md bg-brand-50 px-2",
                )}
              >
                <span
                  className={cn(
                    "relative flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold",
                    item.rank === 1
                      ? "bg-gold-500 text-brand-900"
                      : item.rank <= 3
                        ? "bg-brand-600 text-white"
                        : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
                  )}
                >
                  {item.rank}
                  {item.crowned && <CrownMark size="sm" />}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex min-w-0 items-center gap-1.5 text-sm font-medium">
                    <span className="truncate">
                      {item.full_name ?? item.user_id}
                      {item.is_me && <span className="ml-1 text-xs text-brand-600">({t("rating.you")})</span>}
                    </span>
                    <MeritChip count={item.award_count ?? 0} crowned={item.crowned} />
                  </span>
                  <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                    {item.district} · {item.tasks_completed} {t("rating.tasksShort")} · {item.reports_submitted}{" "}
                    {t("rating.reportsShort")}
                  </span>
                </span>
                <span className="shrink-0 font-display text-sm font-extrabold text-brand-600">
                  {item.rating.toFixed(2)}
                </span>
              </li>
            ))}
          </ol>
        </section>

        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("rating.history")}</h2>
          {data.history.length === 0 ? (
            <EmptyState message={t("rating.noHistory")} />
          ) : (
            <ul className="max-h-[420px] divide-y divide-[rgb(var(--border))] overflow-y-auto">
              {data.history.map((item, index) => (
                <li key={index} className="flex items-start gap-3 py-3">
                  <span
                    className={cn(
                      "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg",
                      item.change >= 0 ? "bg-emerald-50 text-emerald-600" : "bg-red-50 text-red-600",
                    )}
                  >
                    {item.change >= 0 ? (
                      <TrendingUp className="h-4 w-4" aria-hidden />
                    ) : (
                      <TrendingDown className="h-4 w-4" aria-hidden />
                    )}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-medium">
                      {item.old_rating} → {item.new_rating}
                      <span className={cn("ml-2 text-xs font-bold", item.change >= 0 ? "text-emerald-600" : "text-red-600")}>
                        {item.change >= 0 ? "+" : ""}
                        {item.change}
                      </span>
                    </span>
                    <span className="block text-xs text-[rgb(var(--text-muted))]">
                      {item.reason ?? t(`rating.sourceTypes.${item.source_type}`, item.source_type)} ·{" "}
                      {formatDateTime(item.created_at, lang)}
                      {item.period && (
                        <span className="ml-1.5 rounded bg-[rgb(var(--surface-muted))] px-1.5 py-0.5 font-medium">
                          {t("rating.forPeriod", { period: item.period })}
                        </span>
                      )}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
