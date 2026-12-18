import { CalendarDays, Download, FileText, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState } from "@/components/ui/ErrorState";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { Skeleton } from "@/components/ui/Skeleton";
import { useDeleteReport, useReportStats, useReports } from "@/hooks/useCabinet";
import { errorMessage } from "@/lib/api";
import { cn, formatDate, mediaUrl } from "@/lib/utils";
import type { Report } from "@/types/cabinet";

import { ApplicationsPanel } from "./ApplicationsPanel";
import { ReportFormModal } from "./ReportFormModal";

const FILTERS = ["all", "pending", "approved", "rejected", "revision"] as const;
const TABS = ["reports", "applications"] as const;

export default function ReportsPage() {
  const { t } = useTranslation();
  const lang = useLang();

  const [tab, setTab] = useState<(typeof TABS)[number]>("reports");
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Report | null>(null);
  const [creating, setCreating] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const { data, isLoading, isError, refetch } = useReports({
    status: filter === "all" ? undefined : filter,
    page,
  });
  const { data: stats } = useReportStats();
  const remove = useDeleteReport();

  const onDelete = async (report: Report) => {
    if (!window.confirm(t("reports.confirmDelete", { month: report.month_year }))) return;
    setActionError(null);
    try {
      await remove.mutateAsync(report.id);
    } catch (error) {
      setActionError(errorMessage(error));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("reports.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("reports.subtitle")}</p>
        </div>
        {tab === "reports" && (
          <Button onClick={() => setCreating(true)}>
            <Plus className="h-4 w-4" aria-hidden />
            {t("reports.new")}
          </Button>
        )}
      </div>

      {/* Hisobot va ariza — bitta bo'limda */}
      <div className="flex gap-2 border-b border-[rgb(var(--border))]">
        {TABS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setTab(item)}
            className={cn(
              "-mb-px border-b-2 px-4 py-2.5 text-sm font-medium transition-colors",
              tab === item
                ? "border-brand-600 text-brand-600"
                : "border-transparent text-[rgb(var(--text-muted))] hover:text-brand-600",
            )}
          >
            {item === "reports" ? t("reports.tabReports") : t("applications.title")}
          </button>
        ))}
      </div>

      {tab === "applications" ? (
        <ApplicationsPanel />
      ) : (
        <>

      {stats && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: t("reports.stats.total"), value: stats.total },
            { label: t("reports.stats.events"), value: stats.total_events },
            { label: t("reports.stats.materials"), value: stats.total_materials },
            { label: t("reports.stats.avgScore"), value: stats.average_score.toFixed(1) },
          ].map((item) => (
            <div key={item.label} className="surface rounded-lg p-4">
              <p className="text-sm text-[rgb(var(--text-muted))]">{item.label}</p>
              <p className="mt-1 font-display text-2xl font-extrabold">{item.value}</p>
            </div>
          ))}
        </div>
      )}

      {/* Muddat ogohlantirishi — topshirilmagan oylar reytingni pasaytiradi */}
      {stats && stats.missed_months.length > 0 && (
        <p className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          <b>{t("reports.missedTitle")}:</b> {stats.missed_months.join(", ")}.{" "}
          {t("reports.missedHint")}
        </p>
      )}
      {stats?.next_deadline && (
        <p className="flex items-center gap-2 text-xs text-[rgb(var(--text-muted))]">
          <CalendarDays className="h-3.5 w-3.5" aria-hidden />
          {t("reports.deadlineHint", { date: stats.next_deadline })}
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => {
              setFilter(item);
              setPage(1);
            }}
            className={cn(
              "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
              filter === item
                ? "border-brand-600 bg-brand-600 text-white"
                : "border-[rgb(var(--border))] bg-[rgb(var(--surface))] hover:border-brand-600 hover:text-brand-600",
            )}
          >
            {item === "all" ? t("common.all") : t(`status.${item}`)}
          </button>
        ))}
      </div>

      {actionError && (
        <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{actionError}</p>
      )}

      {isError ? (
        <ErrorState onRetry={() => void refetch()} />
      ) : isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-28" />
          ))}
        </div>
      ) : (data?.items.length ?? 0) === 0 ? (
        <EmptyState message={t("reports.empty")} />
      ) : (
        <div className="space-y-3">
          {data?.items.map((report) => (
            <article key={report.id} className="surface rounded-lg p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                    <FileText className="h-5 w-5" aria-hidden />
                  </span>
                  <div>
                    <h2 className="font-display text-base font-bold">
                      {t("reports.monthReport", { month: report.month_year })}
                    </h2>
                    <p className="mt-0.5 flex items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]">
                      <CalendarDays className="h-3.5 w-3.5" aria-hidden />
                      {formatDate(report.submitted_date, lang)}
                    </p>
                  </div>
                </div>
                <StatusBadge status={report.status} />
              </div>

              <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  { label: t("reports.fields.events"), value: report.event_count },
                  { label: t("reports.fields.materials"), value: report.material_count },
                  { label: t("reports.fields.messages"), value: report.message_count },
                  { label: t("reports.fields.safety"), value: `${report.safety_score}/10` },
                ].map((item) => (
                  <div key={item.label} className="rounded-md bg-[rgb(var(--surface-muted))] p-2.5">
                    <dt className="text-xs text-[rgb(var(--text-muted))]">{item.label}</dt>
                    <dd className="mt-0.5 font-display text-lg font-bold">{item.value}</dd>
                  </div>
                ))}
              </dl>

              {report.rating && (
                <div className="mt-3 rounded-md border border-brand-200 bg-brand-50 p-3">
                  <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">
                    {t("reports.adminRating")}: {report.rating.total}
                  </p>
                  <div className="mt-2 grid grid-cols-2 gap-2 text-xs text-brand-800 sm:grid-cols-4">
                    <span>{t("reports.criteria.faollik")}: {report.rating.faollik}</span>
                    <span>{t("reports.criteria.tashabbus")}: {report.rating.tashabbus}</span>
                    <span>{t("reports.criteria.intizom")}: {report.rating.intizom}</span>
                    <span>{t("reports.criteria.tasir")}: {report.rating.tasir}</span>
                  </div>
                  {report.rating.admin_comment && (
                    <p className="mt-2 text-sm text-brand-900">{report.rating.admin_comment}</p>
                  )}
                </div>
              )}

              {report.admin_comment && !report.rating && (
                <p className="mt-3 rounded-md bg-amber-50 p-3 text-sm text-amber-800">
                  {report.admin_comment}
                </p>
              )}

              <div className="mt-4 flex flex-wrap gap-2">
                {report.file_path && (
                  <a
                    href={mediaUrl(report.file_path) ?? "#"}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="inline-flex items-center gap-1.5 rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm hover:border-brand-600 hover:text-brand-600"
                  >
                    <Download className="h-4 w-4" aria-hidden />
                    {t("reports.file")}
                  </a>
                )}
                {(report.status === "pending" || report.status === "revision") && (
                  <Button variant="outline" size="sm" onClick={() => setEditing(report)}>
                    {t("common.edit")}
                  </Button>
                )}
                {report.status === "pending" && (
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-red-600 hover:bg-red-50"
                    onClick={() => void onDelete(report)}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                    {t("common.delete")}
                  </Button>
                )}
              </div>
            </article>
          ))}

          {(data?.pages ?? 1) > 1 && (
            <div className="flex items-center justify-center gap-2 pt-4">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                ←
              </Button>
              <span className="px-3 text-sm text-[rgb(var(--text-muted))]">
                {page} / {data?.pages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= (data?.pages ?? 1)}
                onClick={() => setPage(page + 1)}
              >
                →
              </Button>
            </div>
          )}
        </div>
      )}
        </>
      )}

      <ReportFormModal
        open={creating || editing !== null}
        report={editing}
        onClose={() => {
          setCreating(false);
          setEditing(null);
        }}
      />
    </div>
  );
}
