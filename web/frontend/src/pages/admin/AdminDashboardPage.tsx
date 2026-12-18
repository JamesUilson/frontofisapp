import { useQuery } from "@tanstack/react-query";
import { Award, ClipboardCheck, FileText, MessageSquare, Users } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { StatCard } from "@/components/cabinet/StatCard";
import { BarChart } from "@/components/charts/BarChart";
import { HorizontalBars } from "@/components/charts/HorizontalBars";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { adminApi } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";

export default function AdminDashboardPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["admin-dashboard"],
    queryFn: adminApi.dashboard,
  });

  if (isError) return <ErrorState onRetry={() => void refetch()} />;
  if (isLoading || !data) {
    return (
      <div className="space-y-5">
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
      <div>
        <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.dashboard.title")}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("admin.dashboard.subtitle")}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label={t("admin.dashboard.users")}
          value={counters.users_total}
          hint={`${counters.users_active} ${t("admin.dashboard.active")}`}
          icon={Users}
          to="/admin/users"
        />
        <StatCard
          label={t("admin.dashboard.pendingReports")}
          value={counters.reports_pending}
          hint={`${t("admin.dashboard.ofTotal")} ${counters.reports_total}`}
          icon={FileText}
          tone={counters.reports_pending > 0 ? "amber" : "emerald"}
          to="/admin/reports?status=pending"
        />
        <StatCard
          label={t("admin.dashboard.pendingSubmissions")}
          value={counters.submissions_pending}
          hint={`${counters.tasks_total} ${t("admin.dashboard.tasksTotal")}`}
          icon={ClipboardCheck}
          tone={counters.submissions_pending > 0 ? "amber" : "emerald"}
          to="/admin/tasks?tab=submissions"
        />
        <StatCard
          label={t("admin.dashboard.avgRating")}
          value={counters.average_rating.toFixed(2)}
          hint={t("admin.dashboard.avgHint")}
          icon={Award}
          to="/admin/users"
        />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.dashboard.reportsByMonth")}</h2>
          <BarChart data={data.reports_by_month} />
        </section>

        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.dashboard.ratingDistribution")}</h2>
          <BarChart data={data.rating_distribution} />
        </section>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.dashboard.topUsers")}</h2>
          <ol className="divide-y divide-[rgb(var(--border))]">
            {data.top_users.map((user, index) => (
              <li key={user.user_id} className="flex items-center gap-3 py-2.5">
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand-50 text-xs font-bold text-brand-700">
                  {index + 1}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium">{user.full_name}</span>
                  <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{user.district}</span>
                </span>
                <span className="font-display text-sm font-extrabold text-brand-600">
                  {user.rating.toFixed(2)}
                </span>
              </li>
            ))}
          </ol>
        </section>

        <section className="surface rounded-lg p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-display text-base font-bold">{t("admin.dashboard.recentLogs")}</h2>
            <Link to="/admin/logs" className="text-xs font-medium text-brand-600 hover:underline">
              {t("common.all")}
            </Link>
          </div>
          <ul className="divide-y divide-[rgb(var(--border))]">
            {data.recent_logs.map((log, index) => (
              <li key={index} className="py-2.5">
                <p className="text-sm">
                  <span className="font-semibold">{log.action}</span>
                  {log.details ? ` — ${log.details}` : ""}
                </p>
                <p className="text-xs text-[rgb(var(--text-muted))]">
                  {log.user_id} · {formatDateTime(log.timestamp, lang)}
                </p>
              </li>
            ))}
          </ul>
        </section>
      </div>

      {data.users_by_district.length > 1 && (
        <section className="surface rounded-lg p-5">
          <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
            <MessageSquare className="h-4 w-4 text-brand-600" aria-hidden />
            {t("admin.dashboard.byDistrict")}
          </h2>
          <HorizontalBars rows={data.users_by_district.map((row) => ({ label: row.label, value: row.value }))} />
        </section>
      )}
    </div>
  );
}
