import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Award,
  Building2,
  CalendarCheck,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  FileText,
  Inbox,
  Printer,
  ShieldAlert,

} from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { DonutChart } from "@/components/charts/DonutChart";
import { GroupedBarChart } from "@/components/charts/GroupedBarChart";
import { Heatmap } from "@/components/charts/Heatmap";
import { HorizontalBars } from "@/components/charts/HorizontalBars";
import { KpiCard } from "@/components/charts/KpiCard";
import { MultiLineChart } from "@/components/charts/MultiLineChart";
import { RadarChart } from "@/components/charts/RadarChart";
import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { ErrorState } from "@/components/ui/ErrorState";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { agencyApi, errorMessage } from "@/lib/api";
import { cn, formatDate, mediaUrl } from "@/lib/utils";
import type { AgencyMonthlyReport } from "@/types/admin";

const TABS = [
  "overview",
  "analytics",
  "regions",
  "coordinators",
  "directions",
  "events",
  "reports",
  "monthly",
] as const;

const KPI_COLORS = ["#1d9e75", "#004387", "#c8a45c", "#7f77dd", "#0a5aa8", "#d85a30"];

/**
 * Nazorat organi paneli — Narkotik moddalar va o'qotar qurollar
 * nazorati agentligi uchun.
 *
 * Faqat ko'rish: umumiy ko'rsatkichlar, saytning to'liq analitikasi,
 * hududlar, koordinatorlar, yo'nalishlar, tadbirlar va oylik hisobotlar.
 * Ma'lumotlarni Excel yoki PDF qilib yuklab olish mumkin.
 */
export default function AgencyPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<(typeof TABS)[number]>("overview");
  const [months, setMonths] = useState(6);
  const [month, setMonth] = useState<string>("");
  const [region, setRegion] = useState<string>("");
  const [order, setOrder] = useState<"rating" | "missed" | "reports" | "name">("rating");
  const [active, setActive] = useState<AgencyMonthlyReport | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  const overview = useQuery({
    queryKey: ["agency-overview", months],
    queryFn: () => agencyApi.overview(months),
  });
  const analytics = useQuery({
    queryKey: ["agency-analytics", months],
    queryFn: () => agencyApi.analytics(months),
    enabled: tab === "analytics",
  });
  const monthList = useQuery({ queryKey: ["agency-months"], queryFn: agencyApi.months });
  const reports = useQuery({
    queryKey: ["agency-reports", month, region],
    queryFn: () =>
      agencyApi.reports({ month: month || undefined, region_code: region || undefined }),
    enabled: tab === "reports",
  });
  const coordinators = useQuery({
    queryKey: ["agency-coordinators", region, order],
    queryFn: () => agencyApi.coordinators({ region_code: region || undefined, order }),
    enabled: tab === "coordinators",
  });
  const events = useQuery({
    queryKey: ["agency-events", months],
    queryFn: () => agencyApi.events(months),
    enabled: tab === "events",
  });
  const messages = useQuery({
    queryKey: ["agency-messages"],
    queryFn: agencyApi.messages,
    enabled: tab === "overview",
  });
  const status = useQuery({
    queryKey: ["agency-status", month],
    queryFn: () => agencyApi.status(month || undefined),
    enabled: tab === "overview",
  });
  const monthly = useQuery({
    queryKey: ["agency-monthly"],
    queryFn: agencyApi.monthlyReports,
    enabled: tab === "monthly",
  });

  const decide = useMutation({
    mutationFn: ({ id, accept }: { id: number; accept: boolean }) =>
      agencyApi.decideMonthly(id, accept, note || null),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["agency-monthly"] });
      setActive(null);
      setNote("");
    },
    onError: (err) => setError(errorMessage(err)),
  });

  if (overview.isError) return <ErrorState onRetry={() => void overview.refetch()} />;
  const data = overview.data;

  /** Yuklab olish tugmasi */
  const Download2 = ({
    path,
    file,
    label,
    params,
  }: {
    path: string;
    file: string;
    label: string;
    params?: Record<string, unknown>;
  }) => (
    <button
      type="button"
      onClick={() => void agencyApi.download(path, file, params)}
      className="inline-flex h-9 items-center gap-1.5 rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] px-3 text-xs font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
    >
      {path.endsWith(".pdf") ? (
        <FileText className="h-4 w-4" aria-hidden />
      ) : (
        <FileSpreadsheet className="h-4 w-4" aria-hidden />
      )}
      {label}
    </button>
  );

  return (
    <Container className="max-w-7xl py-6 sm:py-8">
      {/* ------------------------------------------------------------ sarlavha */}
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4 rounded-xl bg-gradient-to-br from-brand-800 to-brand-600 p-5 text-white sm:p-6 print:bg-white print:text-black">
        <div className="flex items-start gap-4">
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-white/15">
            <ShieldAlert className="h-6 w-6" aria-hidden />
          </span>
          <div className="min-w-0">
            <h1 className="font-display text-lg font-extrabold leading-tight sm:text-2xl">
              {t("agency.title")}
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-white/80 print:text-black">
              {t("agency.subtitle")}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 print:hidden">
          <select
            className="h-10 rounded-md border-0 bg-white/15 px-3 text-sm text-white outline-none"
            value={months}
            onChange={(event) => setMonths(Number(event.target.value))}
          >
            {[3, 6, 12, 24].map((value) => (
              <option key={value} value={value} className="text-[rgb(var(--text))]">
                {t("agency.lastMonths", { count: value })}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() =>
              void agencyApi.download("overview.xlsx", `front-ofis-hisobot.xlsx`, { months })
            }
            className="inline-flex h-10 items-center gap-2 rounded-md bg-white/15 px-3 text-sm font-semibold transition-colors hover:bg-white/25"
          >
            <FileSpreadsheet className="h-4 w-4" aria-hidden />
            Excel
          </button>
          <button
            type="button"
            onClick={() =>
              void agencyApi.download("summary.pdf", `front-ofis-hisobot.pdf`, { months })
            }
            className="inline-flex h-10 items-center gap-2 rounded-md bg-white/15 px-3 text-sm font-semibold transition-colors hover:bg-white/25"
          >
            <FileText className="h-4 w-4" aria-hidden />
            PDF
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex h-10 items-center gap-2 rounded-md bg-white/15 px-3 text-sm font-semibold transition-colors hover:bg-white/25"
          >
            <Printer className="h-4 w-4" aria-hidden />
            {t("agency.print")}
          </button>
        </div>
      </header>

      {error && <p className="mb-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {/* --------------------------------------------------------------- tablar */}
      <div className="mb-6 flex flex-wrap gap-1 overflow-x-auto border-b border-[rgb(var(--border))] print:hidden">
        {TABS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setTab(item)}
            className={cn(
              "-mb-px shrink-0 border-b-2 px-3 py-2.5 text-sm font-medium transition-colors sm:px-4",
              tab === item
                ? "border-brand-600 text-brand-600"
                : "border-transparent text-[rgb(var(--text-muted))] hover:text-brand-600",
            )}
          >
            {t(`agency.tabs.${item}`)}
          </button>
        ))}
      </div>

      {overview.isLoading || !data ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, index) => (
            <Skeleton key={index} className="h-24" />
          ))}
        </div>
      ) : (
        <>
          {/* ===================================================== UMUMIY */}
          {tab === "overview" && (
            <div className="space-y-6">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {data.kpis.map((kpi) => (
                  <div key={kpi.key} className="surface rounded-lg p-4">
                    <p className="text-xs text-[rgb(var(--text-muted))]">{kpi.label}</p>
                    <p className="mt-1 font-display text-2xl font-extrabold">
                      {kpi.value.toLocaleString()}
                      {kpi.unit && (
                        <span className="ml-1 text-sm font-semibold text-[rgb(var(--text-muted))]">
                          {kpi.unit}
                        </span>
                      )}
                    </p>
                    {kpi.hint && (
                      <p className="mt-0.5 text-[11px] text-[rgb(var(--text-muted))]">{kpi.hint}</p>
                    )}
                  </div>
                ))}
              </div>

              <section className="surface rounded-xl p-5">
                <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
                  <Activity className="h-4 w-4 text-brand-600" aria-hidden />
                  {t("agency.dynamics")}
                </h2>
                <GroupedBarChart
                  groups={data.months.map((row) => ({
                    label: row.month.slice(5),
                    values: [row.reports, row.events, row.participants],
                  }))}
                  series={[
                    { label: t("agency.reports"), color: "#004387" },
                    { label: t("agency.events"), color: "#1d9e75" },
                    { label: t("agency.participants"), color: "#c8a45c" },
                  ]}
                />
              </section>

              <div className="grid gap-5 lg:grid-cols-2">
                {/* Hisobot topshirish holati */}
                {status.data && (
                  <section className="surface rounded-xl p-5">
                    <h2 className="mb-1 flex items-center gap-2 font-display text-base font-bold">
                      <FileText className="h-4 w-4 text-brand-600" aria-hidden />
                      {t("agency.reportingStatus")} — {status.data.month}
                    </h2>
                    <p className="mb-4 text-sm text-[rgb(var(--text-muted))]">
                      {t("agency.submittedOf", {
                        submitted: status.data.submitted,
                        total: status.data.total,
                      })}
                    </p>
                    <ul className="space-y-2">
                      {status.data.regions.map((row) => (
                        <li key={row.code} className="flex items-center gap-3">
                          <span className="w-36 shrink-0 truncate text-sm">{row.name}</span>
                          <span className="h-2 flex-1 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
                            <span
                              className={cn(
                                "block h-full rounded-full",
                                row.percent >= 80
                                  ? "bg-emerald-500"
                                  : row.percent >= 40
                                    ? "bg-amber-500"
                                    : "bg-red-500",
                              )}
                              style={{ width: `${row.percent}%` }}
                            />
                          </span>
                          <span className="w-16 shrink-0 text-right text-xs font-semibold">
                            {row.submitted}/{row.total}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </section>
                )}

                {/* Fuqaro murojaatlari */}
                {messages.data && (
                  <section className="surface rounded-xl p-5">
                    <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
                      <Inbox className="h-4 w-4 text-brand-600" aria-hidden />
                      {t("agency.messages")}
                    </h2>
                    <div className="mb-4 grid grid-cols-3 gap-3 text-center">
                      <div className="rounded-md bg-[rgb(var(--surface-muted))] p-3">
                        <p className="font-display text-xl font-extrabold">
                          {messages.data.total}
                        </p>
                        <p className="text-[11px] text-[rgb(var(--text-muted))]">
                          {t("agency.msgTotal")}
                        </p>
                      </div>
                      <div className="rounded-md bg-emerald-50 p-3">
                        <p className="font-display text-xl font-extrabold text-emerald-700">
                          {messages.data.answer_rate}%
                        </p>
                        <p className="text-[11px] text-emerald-800">{t("agency.msgAnswered")}</p>
                      </div>
                      <div className="rounded-md bg-red-50 p-3">
                        <p className="font-display text-xl font-extrabold text-red-700">
                          {messages.data.overdue}
                        </p>
                        <p className="text-[11px] text-red-800">{t("agency.msgOverdue")}</p>
                      </div>
                    </div>
                    <HorizontalBars
                      rows={messages.data.by_region.slice(0, 8).map((row) => ({
                        label: row.name,
                        value: row.value,
                      }))}
                    />
                  </section>
                )}
              </div>
            </div>
          )}

          {/* =================================================== ANALITIKA */}
          {tab === "analytics" && (
            <div className="space-y-6">
              {analytics.isLoading || !analytics.data ? (
                <Skeleton className="h-96" />
              ) : (
                <>
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                    {analytics.data.kpis.map((kpi, index) => (
                      <KpiCard
                        key={kpi.key}
                        label={kpi.label}
                        value={`${
                          Number.isInteger(kpi.value) ? kpi.value : kpi.value.toFixed(2)
                        }${kpi.unit ?? ""}`}
                        change={kpi.change_percent}
                        trend={kpi.trend}
                        color={KPI_COLORS[index % KPI_COLORS.length]}
                      />
                    ))}
                  </div>

                  <section className="surface rounded-xl p-5">
                    <h2 className="mb-4 font-display text-base font-bold">
                      {t("agency.seriesTitle")}
                    </h2>
                    {analytics.data.series.length === 0 && (
                      <p className="py-8 text-center text-sm text-[rgb(var(--text-muted))]">
                        {t("agency.noData")}
                      </p>
                    )}
                    <MultiLineChart
                      labels={analytics.data.series.map((point) => point.label)}
                      series={[
                        {
                          key: "reports",
                          label: t("agency.reports"),
                          color: "#004387",
                          values: analytics.data.series.map((point) => point.reports),
                        },
                        {
                          key: "submissions",
                          label: t("agency.tasks"),
                          color: "#1d9e75",
                          values: analytics.data.series.map((point) => point.submissions),
                        },
                        {
                          key: "logins",
                          label: t("agency.logins"),
                          color: "#c8a45c",
                          values: analytics.data.series.map((point) => point.logins),
                        },
                        {
                          key: "new_users",
                          label: t("agency.newUsers"),
                          color: "#7f77dd",
                          values: analytics.data.series.map((point) => point.new_users),
                        },
                      ]}
                    />
                  </section>

                  <div className="grid gap-5 lg:grid-cols-3">
                    <section className="surface rounded-xl p-5">
                      <h2 className="mb-4 font-display text-base font-bold">
                        {t("agency.reportStatus")}
                      </h2>
                      <DonutChart data={analytics.data.report_status} />
                    </section>
                    <section className="surface rounded-xl p-5">
                      <h2 className="mb-4 font-display text-base font-bold">
                        {t("agency.taskStatus")}
                      </h2>
                      <DonutChart data={analytics.data.task_status} />
                    </section>
                    <section className="surface rounded-xl p-5">
                      <h2 className="mb-4 font-display text-base font-bold">
                        {t("agency.ratingSpread")}
                      </h2>
                      <DonutChart data={analytics.data.rating_distribution} />
                    </section>
                  </div>

                  <div className="grid gap-5 lg:grid-cols-2">
                    <section className="surface rounded-xl p-5">
                      <h2 className="mb-4 font-display text-base font-bold">
                        {t("agency.activityHeatmap")}
                      </h2>
                      {analytics.data.heatmap.length === 0 ? (
                        <p className="py-8 text-center text-sm text-[rgb(var(--text-muted))]">
                          {t("agency.noData")}
                        </p>
                      ) : (
                        <Heatmap cells={analytics.data.heatmap} />
                      )}
                    </section>
                    <section className="surface rounded-xl p-5">
                      <h2 className="mb-4 flex items-baseline justify-between gap-3 font-display text-base font-bold">
                        {t("agency.compositeIndex")}
                        <span className="font-display text-xl text-brand-600">
                          {analytics.data.composite_index}
                        </span>
                      </h2>
                      {analytics.data.radar.length === 0 ? (
                        <p className="py-8 text-center text-sm text-[rgb(var(--text-muted))]">
                          {t("agency.noData")}
                        </p>
                      ) : (
                        <RadarChart axes={analytics.data.radar} />
                      )}
                    </section>
                  </div>

                  <section className="surface rounded-xl p-5">
                    <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
                      <Award className="h-4 w-4 text-emerald-600" aria-hidden />
                      {t("agency.topPerformers")}
                    </h2>
                    {analytics.data.top_performers.length === 0 ? (
                      <p className="py-6 text-center text-sm text-[rgb(var(--text-muted))]">
                        {t("agency.noData")}
                      </p>
                    ) : (
                      <ol className="grid gap-2 sm:grid-cols-2">
                        {analytics.data.top_performers.map((row, index) => (
                          <li
                            key={row.user_id}
                            className="flex items-center gap-3 rounded-lg border border-[rgb(var(--border))] p-3"
                          >
                            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-50 text-xs font-bold text-brand-700">
                              {index + 1}
                            </span>
                            <span className="min-w-0 flex-1">
                              <span className="block truncate text-sm font-medium">
                                {row.full_name ?? row.user_id}
                              </span>
                              <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                                {row.district} · {t("agency.reports")}: {row.reports}
                              </span>
                            </span>
                            <span className="shrink-0 font-display text-sm font-bold text-brand-600">
                              {row.rating}
                            </span>
                          </li>
                        ))}
                      </ol>
                    )}
                  </section>

                  <section className="surface rounded-xl p-5">
                    <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
                      <AlertTriangle className="h-4 w-4 text-amber-600" aria-hidden />
                      {t("agency.needsAttention")}
                    </h2>
                    {analytics.data.needs_attention.length === 0 ? (
                      <p className="rounded-md bg-emerald-50 p-4 text-sm text-emerald-700">
                        {t("agency.allGood")}
                      </p>
                    ) : (
                      <ul className="grid gap-2 sm:grid-cols-2">
                        {analytics.data.needs_attention.map((row) => (
                          <li
                            key={row.user_id}
                            className="rounded-lg border border-[rgb(var(--border))] p-3"
                          >
                            <p className="text-sm font-medium">{row.full_name ?? row.user_id}</p>
                            <p className="text-xs text-[rgb(var(--text-muted))]">{row.district}</p>
                            <p className="mt-1 text-xs text-red-600">{row.reason}</p>
                          </li>
                        ))}
                      </ul>
                    )}
                  </section>
                </>
              )}
            </div>
          )}

          {/* ===================================================== HUDUDLAR */}
          {tab === "regions" && (
            <div className="space-y-4">
              <div className="flex justify-end print:hidden">
                <Download2
                  path="overview.xlsx"
                  file="hududlar.xlsx"
                  label={t("agency.exportExcel")}
                  params={{ months }}
                />
              </div>
              <section className="surface overflow-x-auto rounded-xl">
                <table className="w-full min-w-[800px] text-sm">
                  <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs uppercase text-[rgb(var(--text-muted))]">
                    <tr>
                      <th className="px-4 py-3">{t("agency.region")}</th>
                      <th className="px-4 py-3">{t("agency.coordinators")}</th>
                      <th className="px-4 py-3">{t("agency.members")}</th>
                      <th className="px-4 py-3">{t("agency.reports")}</th>
                      <th className="px-4 py-3">{t("agency.events")}</th>
                      <th className="px-4 py-3">{t("agency.participants")}</th>
                      <th className="px-4 py-3">{t("agency.messages")}</th>
                      <th className="px-4 py-3">{t("agency.certificates")}</th>
                      <th className="px-4 py-3">{t("agency.avgRating")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.regions.map((row) => (
                      <tr key={row.code} className="border-t border-[rgb(var(--border))]">
                        <td className="px-4 py-3 font-medium">{row.name}</td>
                        <td className="px-4 py-3">{row.coordinators}</td>
                        <td className="px-4 py-3">{row.members}</td>
                        <td className="px-4 py-3">{row.reports}</td>
                        <td className="px-4 py-3">{row.events}</td>
                        <td className="px-4 py-3">{row.participants}</td>
                        <td className="px-4 py-3">{row.messages}</td>
                        <td className="px-4 py-3">{row.certificates}</td>
                        <td className="px-4 py-3 font-semibold text-brand-600">{row.avg_rating}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            </div>
          )}

          {/* ================================================ KOORDINATORLAR */}
          {tab === "coordinators" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3 print:hidden">
                <select
                  className={cn(inputClass, "sm:w-56")}
                  value={region}
                  onChange={(event) => setRegion(event.target.value)}
                >
                  <option value="">{t("agency.allRegions")}</option>
                  {data.regions.map((row) => (
                    <option key={row.code} value={row.code}>
                      {row.name}
                    </option>
                  ))}
                </select>
                <select
                  className={cn(inputClass, "sm:w-48")}
                  value={order}
                  onChange={(event) => setOrder(event.target.value as typeof order)}
                >
                  <option value="rating">{t("agency.sortRating")}</option>
                  <option value="missed">{t("agency.sortMissed")}</option>
                  <option value="reports">{t("agency.sortReports")}</option>
                  <option value="name">{t("agency.sortName")}</option>
                </select>
                <span className="flex-1" />
                <Download2
                  path="coordinators.xlsx"
                  file="koordinatorlar.xlsx"
                  label={t("agency.exportExcel")}
                  params={{ region_code: region || undefined }}
                />
              </div>

              {coordinators.isLoading ? (
                <Skeleton className="h-96" />
              ) : (
                <section className="surface overflow-x-auto rounded-xl">
                  <table className="w-full min-w-[840px] text-sm">
                    <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs uppercase text-[rgb(var(--text-muted))]">
                      <tr>
                        <th className="px-4 py-3">#</th>
                        <th className="px-4 py-3">{t("agency.coordinator")}</th>
                        <th className="px-4 py-3">{t("agency.region")}</th>
                        <th className="px-4 py-3">{t("agency.rating")}</th>
                        <th className="px-4 py-3">{t("agency.reports")}</th>
                        <th className="px-4 py-3">{t("agency.tasks")}</th>
                        <th className="px-4 py-3">{t("agency.certificates")}</th>
                        <th className="px-4 py-3">{t("agency.missed")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {coordinators.data?.map((row, index) => (
                        <tr key={row.user_id} className="border-t border-[rgb(var(--border))]">
                          <td className="px-4 py-3 text-[rgb(var(--text-muted))]">{index + 1}</td>
                          <td className="px-4 py-3">
                            <span className="block font-medium">
                              {row.full_name ?? row.user_id}
                            </span>
                            <span className="block text-xs text-[rgb(var(--text-muted))]">
                              {row.user_id} · {t(`roles.${row.role}`, row.role)}
                            </span>
                          </td>
                          <td className="px-4 py-3">{row.region ?? "—"}</td>
                          <td className="px-4 py-3 font-semibold text-brand-600">{row.rating}</td>
                          <td className="px-4 py-3">{row.reports}</td>
                          <td className="px-4 py-3">{row.tasks_done}</td>
                          <td className="px-4 py-3">{row.certificates}</td>
                          <td className="px-4 py-3">
                            {row.missed_months > 0 ? (
                              <span className="rounded bg-red-50 px-2 py-0.5 text-xs font-semibold text-red-700">
                                {row.missed_months}
                              </span>
                            ) : (
                              <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden />
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              )}
            </div>
          )}

          {/* =================================================== YO'NALISHLAR */}
          {tab === "directions" && (
            <div className="space-y-6">
              <section className="surface rounded-xl p-5">
                <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
                  <Award className="h-4 w-4 text-brand-600" aria-hidden />
                  {t("agency.byDirection")}
                </h2>
                <HorizontalBars
                  rows={data.directions.map((row) => ({
                    label: row.title,
                    value: row.attempts,
                    hint: `${row.passed} / ${row.attempts}`,
                  }))}
                />
              </section>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {data.directions.map((row) => (
                  <article key={row.slug} className="surface rounded-lg p-5">
                    <span
                      className="mb-3 block h-1.5 w-12 rounded-full"
                      style={{ background: row.color ?? "#004387" }}
                    />
                    <h3 className="font-display text-base font-bold">{row.title}</h3>
                    <dl className="mt-3 space-y-1.5 text-sm">
                      {[
                        [t("agency.quizzes"), row.quizzes],
                        [t("agency.attempts"), row.attempts],
                        [t("agency.passed"), row.passed],
                        [t("agency.certificates"), row.certificates],
                      ].map(([label, value]) => (
                        <div key={String(label)} className="flex justify-between">
                          <dt className="text-[rgb(var(--text-muted))]">{label}</dt>
                          <dd className="font-semibold">{value}</dd>
                        </div>
                      ))}
                      <div className="flex justify-between border-t border-[rgb(var(--border))] pt-1.5">
                        <dt className="text-[rgb(var(--text-muted))]">{t("agency.passRate")}</dt>
                        <dd className="font-display font-bold text-brand-600">{row.pass_rate}%</dd>
                      </div>
                    </dl>
                  </article>
                ))}
              </div>
            </div>
          )}

          {/* ===================================================== TADBIRLAR */}
          {tab === "events" && (
            <section className="surface overflow-x-auto rounded-xl">
              {events.isLoading ? (
                <Skeleton className="h-96" />
              ) : (events.data?.length ?? 0) === 0 ? (
                <p className="px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">
                  {t("agency.noEvents")}
                </p>
              ) : (
                <table className="w-full min-w-[720px] text-sm">
                  <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs uppercase text-[rgb(var(--text-muted))]">
                    <tr>
                      <th className="px-4 py-3">{t("agency.event")}</th>
                      <th className="px-4 py-3">{t("agency.region")}</th>
                      <th className="px-4 py-3">{t("agency.date")}</th>
                      <th className="px-4 py-3">{t("agency.participants")}</th>
                      <th className="px-4 py-3">{t("agency.certificates")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {events.data?.map((row) => (
                      <tr key={row.code} className="border-t border-[rgb(var(--border))]">
                        <td className="px-4 py-3">
                          <span className="block font-medium">{row.title}</span>
                          <span className="block font-mono text-xs text-[rgb(var(--text-muted))]">
                            {row.code}
                          </span>
                        </td>
                        <td className="px-4 py-3">{row.region ?? "—"}</td>
                        <td className="px-4 py-3">{formatDate(row.starts_at)}</td>
                        <td className="px-4 py-3 font-semibold">{row.participants}</td>
                        <td className="px-4 py-3">{row.certificates}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>
          )}

          {/* ===================================================== HISOBOTLAR */}
          {tab === "reports" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3 print:hidden">
                <select
                  className={cn(inputClass, "sm:w-48")}
                  value={month}
                  onChange={(event) => setMonth(event.target.value)}
                >
                  <option value="">{t("agency.allMonths")}</option>
                  {monthList.data?.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
                <select
                  className={cn(inputClass, "sm:w-56")}
                  value={region}
                  onChange={(event) => setRegion(event.target.value)}
                >
                  <option value="">{t("agency.allRegions")}</option>
                  {data.regions.map((row) => (
                    <option key={row.code} value={row.code}>
                      {row.name}
                    </option>
                  ))}
                </select>
                <span className="flex-1" />
                <Download2
                  path="reports.xlsx"
                  file="hisobotlar.xlsx"
                  label={t("agency.exportExcel")}
                  params={{ month: month || undefined, region_code: region || undefined }}
                />
              </div>

              {reports.isLoading ? (
                <Skeleton className="h-96" />
              ) : (reports.data?.length ?? 0) === 0 ? (
                <p className="rounded-lg border border-dashed border-[rgb(var(--border))] px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">
                  {t("agency.noReports")}
                </p>
              ) : (
                <section className="surface overflow-x-auto rounded-xl">
                  <table className="w-full min-w-[900px] text-sm">
                    <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs uppercase text-[rgb(var(--text-muted))]">
                      <tr>
                        <th className="px-4 py-3">{t("agency.month")}</th>
                        <th className="px-4 py-3">{t("agency.coordinator")}</th>
                        <th className="px-4 py-3">{t("agency.region")}</th>
                        <th className="px-4 py-3">{t("agency.events")}</th>
                        <th className="px-4 py-3">{t("agency.materials")}</th>
                        <th className="px-4 py-3">{t("agency.messages")}</th>
                        <th className="px-4 py-3">{t("agency.score")}</th>
                        <th className="px-4 py-3">{t("agency.file")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {reports.data?.map((row) => (
                        <tr key={row.id} className="border-t border-[rgb(var(--border))]">
                          <td className="px-4 py-3 font-medium">{row.month_year}</td>
                          <td className="px-4 py-3">
                            <span className="block">{row.full_name ?? row.user_id}</span>
                            <span className="block text-xs text-[rgb(var(--text-muted))]">
                              {formatDate(row.submitted_date)}
                            </span>
                          </td>
                          <td className="px-4 py-3">{row.region ?? "—"}</td>
                          <td className="px-4 py-3">{row.event_count}</td>
                          <td className="px-4 py-3">{row.material_count}</td>
                          <td className="px-4 py-3">{row.message_count}</td>
                          <td className="px-4 py-3 font-semibold text-brand-600">
                            {row.rating_total !== null ? `${row.rating_total}/20` : "—"}
                          </td>
                          <td className="px-4 py-3">
                            {row.file_path ? (
                              <a
                                href={mediaUrl(row.file_path) ?? "#"}
                                target="_blank"
                                rel="noreferrer noopener"
                                className="inline-flex items-center gap-1.5 font-semibold text-brand-600 hover:underline"
                              >
                                <Download className="h-4 w-4" aria-hidden />
                                {t("agency.open")}
                              </a>
                            ) : (
                              <span className="text-[rgb(var(--text-muted))]">—</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              )}
            </div>
          )}

          {/* ============================================ OYLIK HISOBOTLAR */}
          {tab === "monthly" && (
            <div className="space-y-4">
              <p className="rounded-lg bg-brand-50 px-4 py-3 text-sm text-brand-900">
                {t("agency.monthlyHint")}
              </p>

              {monthly.isLoading ? (
                <Skeleton className="h-64" />
              ) : (monthly.data?.length ?? 0) === 0 ? (
                <p className="rounded-lg border border-dashed border-[rgb(var(--border))] px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">
                  {t("agency.noMonthly")}
                </p>
              ) : (
                <ul className="space-y-3">
                  {monthly.data?.map((row) => (
                    <li
                      key={row.id}
                      className="surface cursor-pointer rounded-lg p-4 transition-colors hover:border-brand-400"
                      onClick={() => {
                        setActive(row);
                        setNote(row.agency_note ?? "");
                        setError(null);
                      }}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="flex min-w-0 items-start gap-3">
                          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                            <CalendarCheck className="h-5 w-5" aria-hidden />
                          </span>
                          <div className="min-w-0">
                            <p className="font-semibold leading-snug">{row.title}</p>
                            <p className="mt-0.5 text-xs text-[rgb(var(--text-muted))]">
                              {row.month} · {row.sent_by_name ?? row.sent_by} ·{" "}
                              {formatDate(row.sent_at)}
                            </p>
                          </div>
                        </div>
                        <StatusBadge status={row.status === "sent" ? "pending" : row.status} />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </>
      )}

      {/* --------------------------------------- oylik hisobotni ko'rib chiqish */}
      <Modal
        open={active !== null}
        title={active?.title ?? ""}
        onClose={() => setActive(null)}
        size="lg"
        footer={
          active && (
            <>
              <Button variant="ghost" onClick={() => setActive(null)}>
                {t("common.close")}
              </Button>
              {active.status === "sent" && (
                <>
                  <Button
                    variant="outline"
                    className="text-red-600"
                    loading={decide.isPending}
                    onClick={() => decide.mutate({ id: active.id, accept: false })}
                  >
                    {t("agency.return")}
                  </Button>
                  <Button
                    loading={decide.isPending}
                    onClick={() => decide.mutate({ id: active.id, accept: true })}
                  >
                    {t("agency.accept")}
                  </Button>
                </>
              )}
            </>
          )
        }
      >
        {active && (
          <div className="space-y-4">
            {active.summary && (
              <p className="whitespace-pre-wrap rounded-md bg-[rgb(var(--surface-muted))] p-3 text-sm leading-relaxed">
                {active.summary}
              </p>
            )}

            {/* Hisobot yuborilgan paytdagi ko'rsatkichlar */}
            {active.snapshot && (
              <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  ["reports", t("agency.reports")],
                  ["events", t("agency.events")],
                  ["participants", t("agency.participants")],
                  ["certificates", t("agency.certificates")],
                  ["materials", t("agency.materials")],
                  ["messages", t("agency.messages")],
                  ["quiz_attempts", t("agency.attempts")],
                  ["reports_percent", t("agency.coverage")],
                ].map(([key, label]) => (
                  <div key={key} className="rounded-md bg-[rgb(var(--surface-muted))] p-3">
                    <dt className="text-[11px] text-[rgb(var(--text-muted))]">{label}</dt>
                    <dd className="mt-0.5 font-display text-lg font-bold">
                      {String(active.snapshot?.[key] ?? "—")}
                      {key === "reports_percent" && "%"}
                    </dd>
                  </div>
                ))}
              </dl>
            )}

            {active.file_path && (
              <a
                href={mediaUrl(active.file_path) ?? "#"}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center gap-2 text-sm font-semibold text-brand-600 hover:underline"
              >
                <Download className="h-4 w-4" aria-hidden />
                {active.file_path.split("/").pop()}
              </a>
            )}

            {active.status === "sent" ? (
              <Field label={t("agency.note")} hint={t("agency.noteHint")}>
                <textarea
                  className={textareaClass}
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                />
              </Field>
            ) : (
              active.agency_note && (
                <p className="rounded-md border border-[rgb(var(--border))] p-3 text-sm">
                  <b>{t("agency.note")}:</b> {active.agency_note}
                </p>
              )
            )}
          </div>
        )}
      </Modal>

      <p className="mt-8 flex items-center justify-center gap-2 text-center text-xs text-[rgb(var(--text-muted))]">
        <Building2 className="h-3.5 w-3.5 shrink-0" aria-hidden />
        {t("agency.footer")}
        {data && ` · ${formatDate(data.generated_at)}`}
      </p>
    </Container>
  );
}

