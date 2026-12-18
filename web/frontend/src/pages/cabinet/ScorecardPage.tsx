import { AlertTriangle, CheckCircle2, ClipboardCheck, FileText, Gauge, MapPin, Users } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useScorecard } from "@/hooks/useCabinet";
import { cn } from "@/lib/utils";

const LEVEL_STYLE: Record<string, string> = {
  excellent: "text-emerald-600",
  good: "text-sky-600",
  average: "text-amber-600",
  low: "text-rose-600",
};

function Bar({ label, value, hint }: { label: string; value: number; hint?: string }) {
  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between gap-2">
        <span className="text-sm font-medium">{label}</span>
        <span className="font-display text-sm font-bold">{value}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
        <div
          className={cn(
            "h-full rounded-full transition-all",
            value >= 80 ? "bg-emerald-500" : value >= 50 ? "bg-amber-500" : "bg-rose-500",
          )}
          style={{ width: `${Math.max(0, Math.min(100, value))}%` }}
        />
      </div>
      {hint && <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{hint}</p>}
    </div>
  );
}

export default function ScorecardPage() {
  const { t } = useTranslation();
  const { data, isLoading } = useScorecard();

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-40" />
        <Skeleton className="h-64" />
      </div>
    );
  }

  if (!data?.is_republic) {
    return <EmptyState message={t("scorecard.onlyRepublic")} />;
  }

  const progress = Math.round((data.score / 20) * 100);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="font-display text-2xl font-extrabold">{t("scorecard.title")}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("scorecard.subtitle")}</p>
      </header>

      {/* Umumiy baho */}
      <section className="surface rounded-lg p-6">
        <div className="flex flex-wrap items-center gap-6">
          <div className="flex items-center gap-4">
            <span className="flex h-16 w-16 items-center justify-center rounded-full bg-brand-50">
              <Gauge className="h-8 w-8 text-brand-600" aria-hidden />
            </span>
            <div>
              <p className="text-xs uppercase tracking-wide text-[rgb(var(--text-muted))]">
                {t("scorecard.myScore")}
              </p>
              <p className="font-display text-4xl font-black leading-none">
                {data.score}
                <span className="ml-1 text-lg font-bold text-[rgb(var(--text-muted))]">/20</span>
              </p>
              <p className={cn("mt-1 text-sm font-semibold", LEVEL_STYLE[data.level])}>
                {t(`rating.levels.${data.level}`)}
              </p>
            </div>
          </div>

          <div className="min-w-[200px] flex-1">
            <div className="h-3 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
              <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${progress}%` }} />
            </div>
            <p className="mt-2 text-xs text-[rgb(var(--text-muted))]">{t("scorecard.formulaHint")}</p>
          </div>

          <dl className="grid grid-cols-3 gap-4 text-center">
            {[
              { icon: Users, label: t("scorecard.staff"), value: data.staff_count },
              { icon: FileText, label: t("scorecard.pendingReports"), value: data.pending_reports },
              { icon: ClipboardCheck, label: t("scorecard.pendingTasks"), value: data.pending_submissions },
            ].map(({ icon: Icon, label, value }) => (
              <div key={label}>
                <Icon className="mx-auto h-4 w-4 text-[rgb(var(--text-muted))]" aria-hidden />
                <p className="mt-1 font-display text-xl font-extrabold leading-none">{value}</p>
                <p className="mt-1 text-[11px] text-[rgb(var(--text-muted))]">{label}</p>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {/* Baho tarkibi */}
      <section className="surface rounded-lg p-6">
        <h2 className="mb-4 font-display text-base font-bold">{t("scorecard.breakdown")}</h2>
        <div className="grid gap-5 sm:grid-cols-2">
          <Bar
            label={`${t("scorecard.regionsAvg")} · ${Math.round((data.weights.regions ?? 0) * 100)}%`}
            value={Math.round((data.regions_avg / 20) * 100)}
            hint={`${t("scorecard.regionsAvgHint")}: ${data.regions_avg}/20`}
          />
          <Bar
            label={`${t("scorecard.timeliness")} · ${Math.round((data.weights.timeliness ?? 0) * 100)}%`}
            value={data.timeliness}
            hint={t("scorecard.timelinessHint")}
          />
          <Bar
            label={`${t("scorecard.review")} · ${Math.round((data.weights.review ?? 0) * 100)}%`}
            value={data.review}
            hint={t("scorecard.reviewHint")}
          />
          <Bar
            label={`${t("scorecard.tasks")} · ${Math.round((data.weights.tasks ?? 0) * 100)}%`}
            value={data.tasks}
            hint={t("scorecard.tasksHint")}
          />
        </div>
      </section>

      {/* Hududlar kesimi */}
      <section className="surface rounded-lg p-6">
        <h2 className="mb-4 font-display text-base font-bold">{t("scorecard.myRegions")}</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          {data.regions.map((region) => {
            const needsAttention = region.reports_pending > 0 || region.submissions_pending > 0;
            return (
              <div key={region.code} className="rounded-lg border border-[rgb(var(--border))] p-4">
                <div className="mb-3 flex items-start justify-between gap-2">
                  <p className="flex items-center gap-2 font-semibold">
                    <MapPin className="h-4 w-4 text-brand-600" aria-hidden />
                    {region.name}
                  </p>
                  <span
                    className={cn(
                      "inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs font-medium",
                      needsAttention ? "bg-amber-50 text-amber-700" : "bg-emerald-50 text-emerald-700",
                    )}
                  >
                    {needsAttention ? (
                      <AlertTriangle className="h-3 w-3" aria-hidden />
                    ) : (
                      <CheckCircle2 className="h-3 w-3" aria-hidden />
                    )}
                    {needsAttention ? t("scorecard.needsAttention") : t("scorecard.allClear")}
                  </span>
                </div>

                <dl className="grid grid-cols-2 gap-2 text-center sm:grid-cols-4">
                  {[
                    { label: t("scorecard.staff"), value: region.staff },
                    { label: t("scorecard.avgRating"), value: region.avg_rating },
                    { label: t("scorecard.reports"), value: region.reports_total },
                    { label: t("scorecard.waiting"), value: region.reports_pending },
                  ].map((item) => (
                    <div key={item.label} className="rounded-md bg-[rgb(var(--surface-muted))] py-2">
                      <dd className="font-display text-base font-extrabold leading-none">{item.value}</dd>
                      <dt className="mt-1 text-[10px] text-[rgb(var(--text-muted))]">{item.label}</dt>
                    </div>
                  ))}
                </dl>

                <div className="mt-3 flex gap-2">
                  <Link
                    to={`/admin/reports?district=${region.code}`}
                    className="flex h-9 flex-1 items-center justify-center rounded-md border border-[rgb(var(--border))] text-xs font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
                  >
                    {t("scorecard.openReports")}
                  </Link>
                  <Link
                    to={`/admin/users?district=${region.code}`}
                    className="flex h-9 flex-1 items-center justify-center rounded-md border border-[rgb(var(--border))] text-xs font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
                  >
                    {t("scorecard.openStaff")}
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
