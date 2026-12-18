import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileSpreadsheet, Send, Sparkles, Trophy, Upload } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { ActivityFeed } from "@/components/charts/ActivityFeed";
import { DonutChart } from "@/components/charts/DonutChart";
import { Funnel } from "@/components/charts/Funnel";
import { GroupedBarChart } from "@/components/charts/GroupedBarChart";
import { Heatmap } from "@/components/charts/Heatmap";
import { HorizontalBars } from "@/components/charts/HorizontalBars";
import { KpiCard } from "@/components/charts/KpiCard";
import { MultiLineChart } from "@/components/charts/MultiLineChart";
import { RadarChart } from "@/components/charts/RadarChart";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { adminApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { PerformerRow } from "@/types/admin";

import { BroadcastModal } from "./BroadcastModal";

interface OnBehalfForm {
  row: PerformerRow;
  month: string;
  event_count?: number;
  material_count?: number;
  description?: string | null;
  file_path?: string | null;
}

const KPI_COLORS = ["#1d9e75", "#004387", "#c8a45c", "#7f77dd", "#0a5aa8", "#d85a30", "#5dcaa5", "#993556"];

export default function AnalyticsPage() {
  const { t } = useTranslation();
  const user = useAuthStore((state) => state.user);
  const isSuper = user?.role === "debugger";

  const [months, setMonths] = useState(6);
  const [broadcast, setBroadcast] = useState(false);

  // Koordinator nomidan hisobot kiritish
  const queryClient = useQueryClient();
  const [onBehalf, setOnBehalf] = useState<OnBehalfForm | null>(null);
  const [onBehalfError, setOnBehalfError] = useState<string | null>(null);

  const saveOnBehalf = useMutation({
    mutationFn: (form: OnBehalfForm) =>
      adminApi.reportOnBehalf({
        user_id: form.row.user_id,
        month_year: form.month,
        event_count: form.event_count ?? 0,
        material_count: form.material_count ?? 0,
        message_count: 0,
        safety_score: 0,
        description: form.description ?? null,
        file_path: form.file_path ?? null,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-analytics"] });
      setOnBehalf(null);
      setOnBehalfError(null);
    },
    onError: (err) => setOnBehalfError(errorMessage(err)),
  });

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["admin-analytics", months],
    queryFn: () => adminApi.analytics(months),
  });

  if (isError) return <ErrorState onRetry={() => void refetch()} />;
  if (isLoading || !data) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-24" />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, index) => (
            <Skeleton key={index} className="h-28" />
          ))}
        </div>
        <Skeleton className="h-80" />
      </div>
    );
  }

  const districtGroups = data.districts.slice(0, 10).map((row) => ({
    label: row.name,
    values: [row.reports_total, row.reports_approved, row.tasks_completed],
  }));

  return (
    <div className="space-y-5">
      {/* ---------- Sarlavha va kompozit indeks ---------- */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="mb-1 inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-widest text-brand-600">
            <Sparkles className="h-3.5 w-3.5" aria-hidden />
            {t("admin.analytics.title")} · {data.scope_label}
          </p>
          <h1 className="font-display text-2xl font-extrabold sm:text-[28px]">
            {t("admin.analytics.headline")}
          </h1>
          <p className="mt-1 max-w-2xl text-sm text-[rgb(var(--text-muted))]">
            {t("admin.analytics.subheadline")}
          </p>
        </div>

        <div className="surface flex items-stretch divide-x divide-[rgb(var(--border))] rounded-xl">
          <div className="px-4 py-3">
            <p className="text-[10px] font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]">
              {t("admin.analytics.compositeIndex")}
            </p>
            <p className="font-display text-2xl font-extrabold leading-tight">{data.composite_index}</p>
          </div>
          <div className="px-4 py-3">
            <p className="text-[10px] font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]">
              {t("admin.analytics.change")}
            </p>
            <p
              className={cn(
                "font-display text-2xl font-extrabold leading-tight",
                data.composite_change >= 0 ? "text-emerald-600" : "text-red-600",
              )}
            >
              {data.composite_change >= 0 ? "+" : ""}
              {data.composite_change}%
            </p>
          </div>
        </div>
      </div>

      {/* ---------- Filtr paneli ---------- */}
      <div className="surface flex flex-wrap items-center gap-3 rounded-xl p-3">
        <div className="flex items-center gap-2">
          <span className="text-[11px] font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]">
            {t("admin.analytics.period")}
          </span>
          <div className="flex rounded-md border border-[rgb(var(--border))] p-0.5">
            {[3, 6, 12].map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setMonths(item)}
                className={cn(
                  "rounded px-3 py-1.5 text-xs font-medium transition-colors",
                  months === item ? "bg-brand-600 text-white" : "text-[rgb(var(--text-muted))] hover:text-brand-600",
                )}
              >
                {item} {t("admin.analytics.months")}
              </button>
            ))}
          </div>
        </div>

        <span className="hidden h-6 w-px bg-[rgb(var(--border))] sm:block" aria-hidden />

        <span className="text-sm text-[rgb(var(--text-muted))]">
          {t("admin.analytics.scopeLabel")}: <b className="text-[rgb(var(--text))]">{data.scope_label}</b>
        </span>

        <span className="flex-1" />

        <Button
          variant="outline"
          size="sm"
          onClick={() => void adminApi.download("/admin/users/export/excel", "foydalanuvchilar.xlsx")}
        >
          <FileSpreadsheet className="h-4 w-4" aria-hidden />
          {t("admin.analytics.exportUsers")}
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void adminApi.download("/admin/reports/export/excel", "hisobotlar.xlsx")}
        >
          <Download className="h-4 w-4" aria-hidden />
          {t("admin.analytics.exportReports")}
        </Button>
        <Button size="sm" onClick={() => setBroadcast(true)}>
          <Send className="h-4 w-4" aria-hidden />
          {t("admin.broadcast.button")}
        </Button>
      </div>

      {/* ---------- KPI ---------- */}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {data.kpis.map((kpi, index) => (
          <KpiCard
            key={kpi.key}
            label={kpi.label}
            value={`${Number.isInteger(kpi.value) ? kpi.value : kpi.value.toFixed(2)}${kpi.unit ?? ""}`}
            change={kpi.change_percent}
            trend={kpi.trend}
            color={KPI_COLORS[index % KPI_COLORS.length]}
          />
        ))}
      </div>

      {/* ---------- Dinamika + radar ---------- */}
      <div className="grid gap-4 xl:grid-cols-3">
        <section className="surface rounded-xl p-5 xl:col-span-2">
          <h2 className="font-display text-base font-bold">{t("admin.analytics.dynamics")}</h2>
          <p className="mb-3 text-xs text-[rgb(var(--text-muted))]">{t("admin.analytics.dynamicsHint")}</p>
          <MultiLineChart
            labels={data.series.map((point) => point.label)}
            series={[
              { key: "reports", label: t("admin.analytics.reports"), color: "#004387", values: data.series.map((p) => p.reports) },
              { key: "submissions", label: t("admin.analytics.submissions"), color: "#c8a45c", values: data.series.map((p) => p.submissions) },
              { key: "logins", label: t("admin.analytics.logins"), color: "#1d9e75", values: data.series.map((p) => p.logins) },
            ]}
          />
        </section>

        <section className="surface rounded-xl p-5">
          <div className="mb-1 flex items-start justify-between gap-2">
            <h2 className="font-display text-base font-bold">{t("admin.analytics.radar")}</h2>
            <span className="flex shrink-0 gap-3 text-[11px] text-[rgb(var(--text-muted))]">
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-emerald-500" aria-hidden />
                {t("admin.analytics.now")}
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-violet-500" aria-hidden />
                {t("admin.analytics.before")}
              </span>
            </span>
          </div>
          <p className="mb-2 text-xs text-[rgb(var(--text-muted))]">{t("admin.analytics.radarHint")}</p>
          <RadarChart axes={data.radar} />
        </section>
      </div>

      {/* ---------- Holatlar ---------- */}
      <div className="grid gap-4 lg:grid-cols-3">
        <section className="surface rounded-xl p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.analytics.reportStatus")}</h2>
          <DonutChart data={data.report_status} />
        </section>
        <section className="surface rounded-xl p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.analytics.taskStatus")}</h2>
          <DonutChart data={data.task_status} />
        </section>
        <section className="surface rounded-xl p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.analytics.ratingSpread")}</h2>
          <DonutChart data={data.rating_distribution} unit={t("admin.dashboard.users")} />
        </section>
      </div>

      {/* ---------- Issiqlik xaritasi + jonli faoliyat ---------- */}
      <div className="grid gap-4 xl:grid-cols-3">
        <section className="surface rounded-xl p-5 xl:col-span-2">
          <h2 className="font-display text-base font-bold">{t("admin.analytics.heatmap")}</h2>
          <p className="mb-4 text-xs text-[rgb(var(--text-muted))]">{t("admin.analytics.heatmapHint")}</p>
          <Heatmap cells={data.heatmap} />
        </section>

        <section className="surface rounded-xl p-5">
          <h2 className="font-display text-base font-bold">{t("admin.analytics.liveFeed")}</h2>
          <p className="mb-2 text-xs text-[rgb(var(--text-muted))]">{t("admin.analytics.liveFeedHint")}</p>
          <div className="max-h-[420px] overflow-y-auto">
            <ActivityFeed
              items={data.activity}
              labelOf={(action) => t(`admin.actions.${action}`, action)}
            />
          </div>
        </section>
      </div>

      {/* ---------- Voronka + hududlar ---------- */}
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="surface rounded-xl p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.analytics.funnel")}</h2>
          <Funnel steps={data.funnel} />
        </section>

        <section className="surface rounded-xl p-5">
          <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
            <Trophy className="h-4 w-4 text-gold-500" aria-hidden />
            {t("admin.analytics.topPerformers")}
          </h2>
          <HorizontalBars
            rows={data.top_performers.map((row) => ({
              label: row.full_name ?? row.user_id,
              value: row.rating,
              hint: `${row.reports} / ${row.tasks}`,
            }))}
          />
        </section>
      </div>

      {isSuper && districtGroups.length > 0 && (
        <section className="surface rounded-xl p-5">
          <h2 className="font-display text-base font-bold">{t("admin.analytics.districtCompare")}</h2>
          <p className="mb-3 text-xs text-[rgb(var(--text-muted))]">{t("admin.analytics.districtHint")}</p>
          <GroupedBarChart
            groups={districtGroups}
            series={[
              { label: t("admin.analytics.reports"), color: "#004387" },
              { label: t("admin.analytics.approved"), color: "#1d9e75" },
              { label: t("admin.analytics.tasksDone"), color: "#c8a45c" },
            ]}
          />
        </section>
      )}

      {isSuper && data.districts.length > 0 && (
        <section className="surface overflow-hidden rounded-xl">
          <div className="border-b border-[rgb(var(--border))] p-5">
            <h2 className="font-display text-base font-bold">{t("admin.analytics.districtRanking")}</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))] text-xs uppercase tracking-wide text-[rgb(var(--text-muted))]">
                  <th className="px-4 py-3 text-left">#</th>
                  <th className="px-4 py-3 text-left">{t("admin.users.district")}</th>
                  <th className="px-4 py-3 text-right">{t("admin.dashboard.users")}</th>
                  <th className="hidden px-4 py-3 text-right md:table-cell">{t("admin.analytics.activeShort")}</th>
                  <th className="px-4 py-3 text-right">{t("admin.users.rating")}</th>
                  <th className="hidden px-4 py-3 text-right md:table-cell">{t("admin.analytics.reports")}</th>
                  <th className="hidden px-4 py-3 text-right lg:table-cell">{t("admin.analytics.approval")}</th>
                  <th className="px-4 py-3 text-right">{t("admin.analytics.index")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgb(var(--border))]">
                {data.districts.map((row) => (
                  <tr key={row.code} className="hover:bg-[rgb(var(--surface-muted))]">
                    <td className="px-4 py-3">
                      <span
                        className={cn(
                          "flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold",
                          row.rank === 1
                            ? "bg-gold-500 text-brand-900"
                            : row.rank <= 3
                              ? "bg-brand-600 text-white"
                              : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
                        )}
                      >
                        {row.rank}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-medium">{row.name}</td>
                    <td className="px-4 py-3 text-right">{row.users}</td>
                    <td className="hidden px-4 py-3 text-right md:table-cell">
                      <span className={cn(row.active_users === 0 && "text-red-600")}>{row.active_users}</span>
                    </td>
                    <td className="px-4 py-3 text-right font-semibold text-brand-600">{row.avg_rating}</td>
                    <td className="hidden px-4 py-3 text-right md:table-cell">{row.reports_total}</td>
                    <td className="hidden px-4 py-3 text-right lg:table-cell">{row.approval_rate}%</td>
                    <td className="px-4 py-3 text-right font-display font-extrabold">{row.activity_index}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="surface rounded-xl p-5">
        <h2 className="mb-4 font-display text-base font-bold">{t("admin.analytics.needsAttention")}</h2>
        {data.needs_attention.length === 0 ? (
          <p className="rounded-md bg-emerald-50 p-4 text-sm text-emerald-700">{t("admin.analytics.allGood")}</p>
        ) : (
          <ul className="grid gap-2 sm:grid-cols-2">
            {data.needs_attention.map((row) => (
              <li
                key={row.user_id}
                className="flex items-start gap-3 rounded-lg border border-[rgb(var(--border))] p-3"
              >
                <span className="min-w-0 flex-1">
                  <Link
                    to={`/admin/users?q=${row.user_id}`}
                    className="block truncate text-sm font-medium hover:text-brand-600"
                  >
                    {row.full_name ?? row.user_id}
                  </Link>
                  <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{row.district}</span>
                  <span className="mt-1 block text-xs text-red-600">{row.reason}</span>

                  {/* Hisobot topshirilmagan bo'lsa — admin uning o'rniga kiritadi */}
                  {row.missed_months.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setOnBehalf({ row, month: row.missed_months[0] })}
                      className="mt-2 inline-flex h-7 items-center gap-1.5 rounded-md bg-brand-600 px-2.5 text-[11px] font-semibold text-white transition-colors hover:bg-brand-700"
                    >
                      <Upload className="h-3 w-3" aria-hidden />
                      {t("admin.analytics.uploadReport")}
                    </button>
                  )}
                </span>
                <span className="shrink-0 font-display text-sm font-bold text-[rgb(var(--text-muted))]">
                  {row.rating}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Koordinator nomidan hisobot kiritish */}
      <Modal
        open={onBehalf !== null}
        title={t("admin.analytics.uploadReportTitle")}
        onClose={() => setOnBehalf(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setOnBehalf(null)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={saveOnBehalf.isPending}
              onClick={() => onBehalf && saveOnBehalf.mutate(onBehalf)}
            >
              {t("common.save")}
            </Button>
          </>
        }
      >
        {onBehalf && (
          <div className="space-y-4">
            <p className="rounded-md bg-brand-50 px-4 py-3 text-sm text-brand-800">
              {onBehalf.row.full_name ?? onBehalf.row.user_id} — {t("admin.analytics.onBehalfHint")}
            </p>
            <Field label={t("reports.fields.month")} required>
              <select
                className={inputClass}
                value={onBehalf.month}
                onChange={(event) => setOnBehalf({ ...onBehalf, month: event.target.value })}
              >
                {onBehalf.row.missed_months.map((month) => (
                  <option key={month} value={month}>
                    {month}
                  </option>
                ))}
              </select>
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("reports.fields.events")}>
                <input
                  type="number"
                  min={0}
                  className={inputClass}
                  value={onBehalf.event_count ?? 0}
                  onChange={(event) =>
                    setOnBehalf({ ...onBehalf, event_count: Number(event.target.value) })
                  }
                />
              </Field>
              <Field label={t("reports.fields.materials")}>
                <input
                  type="number"
                  min={0}
                  className={inputClass}
                  value={onBehalf.material_count ?? 0}
                  onChange={(event) =>
                    setOnBehalf({ ...onBehalf, material_count: Number(event.target.value) })
                  }
                />
              </Field>
            </div>
            <Field label={t("reports.fields.description")}>
              <textarea
                className={textareaClass}
                value={onBehalf.description ?? ""}
                onChange={(event) => setOnBehalf({ ...onBehalf, description: event.target.value })}
              />
            </Field>
            <Field label={t("reports.fields.file")}>
              <FileUpload
                value={onBehalf.file_path ?? null}
                onChange={(path) => setOnBehalf({ ...onBehalf, file_path: path })}
              />
            </Field>
            {onBehalfError && (
              <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{onBehalfError}</p>
            )}
          </div>
        )}
      </Modal>

      <BroadcastModal open={broadcast} onClose={() => setBroadcast(false)} />
    </div>
  );
}
