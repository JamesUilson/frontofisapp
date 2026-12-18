import {
  AlertTriangle,
  Award,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  FileText,
  TrendingUp,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Achievements } from "@/components/cabinet/Achievements";
import { RatingHero } from "@/components/cabinet/RatingHero";
import { StatCard } from "@/components/cabinet/StatCard";
import { BarChart } from "@/components/charts/BarChart";
import { LineChart } from "@/components/charts/LineChart";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { EmptyState, ErrorState } from "@/components/ui/ErrorState";
import { HonorBoardWidget } from "@/components/cabinet/HonorBoard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { Skeleton } from "@/components/ui/Skeleton";
import { useDashboard } from "@/hooks/useCabinet";
import { cn, formatDateTime } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";

const ACTIVITY_ICON = {
  report: FileText,
  task: ClipboardList,
  rating: TrendingUp,
} as const;

export default function DashboardPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const user = useAuthStore((state) => state.user);
  const { data, isLoading, isError, refetch } = useDashboard();

  if (isError) return <ErrorState onRetry={() => void refetch()} />;

  if (isLoading || !data) {
    return (
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-28" />
          ))}
        </div>
        <Skeleton className="h-64" />
      </div>
    );
  }

  const { counters } = data;

  return (
    <div className="space-y-6">
      <RatingHero counters={counters} name={user?.full_name} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label={t("cabinet.stats.rating")}
          value={counters.rating.toFixed(2)}
          hint={`${t(`rating.levels.${counters.rating_level}`)} · ${counters.rank}/${counters.rank_total} ${t("cabinet.stats.rank")}`}
          icon={Award}
          tone="brand"
          to="/cabinet/rating"
        />
        <StatCard
          label={t("cabinet.stats.reports")}
          value={counters.reports_total}
          hint={`${counters.reports_pending} ${t("cabinet.stats.pending")} · ${counters.reports_approved} ${t("cabinet.stats.approved")}`}
          icon={FileText}
          tone="emerald"
          to="/cabinet/reports"
        />
        <StatCard
          label={t("cabinet.stats.activeTasks")}
          value={counters.tasks_active}
          hint={`${counters.tasks_completed} ${t("cabinet.stats.done")}`}
          icon={ClipboardList}
          tone="amber"
          to="/cabinet/tasks"
        />
        <StatCard
          label={t("cabinet.stats.overdue")}
          value={counters.tasks_overdue}
          hint={counters.tasks_overdue > 0 ? t("cabinet.stats.overdueHint") : t("cabinet.stats.allOnTime")}
          icon={AlertTriangle}
          tone={counters.tasks_overdue > 0 ? "red" : "emerald"}
          to="/cabinet/tasks?status=overdue"
        />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("cabinet.charts.rating")}</h2>
          <LineChart data={data.rating_trend} max={20} />
        </section>

        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("cabinet.charts.events")}</h2>
          <BarChart data={data.reports_trend} />
        </section>

        <Achievements counters={counters} />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <section className="surface rounded-lg p-5 lg:col-span-2">
          <h2 className="mb-4 font-display text-base font-bold">{t("cabinet.recentActivity")}</h2>
          {data.recent_activity.length === 0 ? (
            <EmptyState message={t("cabinet.noActivity")} />
          ) : (
            <ul className="divide-y divide-[rgb(var(--border))]">
              {data.recent_activity.map((item, index) => {
                const Icon = ACTIVITY_ICON[item.type] ?? FileText;
                return (
                  <li key={`${item.type}-${index}`} className="flex items-start gap-3 py-3">
                    <span
                      className={cn(
                        "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg",
                        item.type === "report" && "bg-emerald-50 text-emerald-600",
                        item.type === "task" && "bg-amber-50 text-amber-600",
                        item.type === "rating" && "bg-brand-50 text-brand-600",
                      )}
                    >
                      <Icon className="h-4 w-4" aria-hidden />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{item.title}</span>
                      {item.subtitle && (
                        <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                          {item.subtitle}
                        </span>
                      )}
                    </span>
                    <span className="shrink-0 text-right">
                      {item.status && item.type !== "rating" && <StatusBadge status={item.status} />}
                      <span className="mt-1 block text-[11px] text-[rgb(var(--text-muted))]">
                        {formatDateTime(item.date, lang)}
                      </span>
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
            <CalendarClock className="h-4 w-4 text-brand-600" aria-hidden />
            {t("cabinet.deadlines")}
          </h2>
          {data.upcoming_deadlines.length === 0 ? (
            <p className="flex items-center gap-2 rounded-md bg-emerald-50 p-3 text-sm text-emerald-700">
              <CheckCircle2 className="h-4 w-4" aria-hidden />
              {t("cabinet.noDeadlines")}
            </p>
          ) : (
            <ul className="space-y-3">
              {data.upcoming_deadlines.map((item) => (
                <li key={item.task_id}>
                  <Link
                    to={`/cabinet/tasks?task=${item.task_id}`}
                    className="block rounded-md border border-[rgb(var(--border))] p-3 transition-colors hover:border-brand-600"
                  >
                    <span className="block text-sm font-medium leading-snug">{item.title}</span>
                    <span
                      className={cn(
                        "mt-1 block text-xs font-semibold",
                        item.days_left < 0
                          ? "text-red-600"
                          : item.days_left <= 3
                            ? "text-amber-600"
                            : "text-[rgb(var(--text-muted))]",
                      )}
                    >
                      {item.days_left < 0
                        ? t("cabinet.overdueDays", { count: Math.abs(item.days_left) })
                        : t("cabinet.daysLeft", { count: item.days_left })}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <HonorBoardWidget compact className="max-w-xl" />
    </div>
  );
}
