/**
 * Sektor xodimining «Hisobotlar» sahifasi: oylik hisobotni shablon orqali
 * topshirish, holatini kuzatish va Word hujjatni yuklab olish.
 * Sektor bosh koordinatori shu yerda jamoasining ijrosini ham ko'radi.
 */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  ChevronRight,
  Download,
  Eye,
  Pencil,
  Star,
  Trash2,
  Users,
} from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { SectorReportEditor } from "@/components/sector/SectorReportEditor";
import { PercentBar, ReportStatusChip, SectorReportView } from "@/components/sector/SectorReportView";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { blobErrorMessage, errorMessage, sectorReportsApi } from "@/lib/api";
import { percentText } from "@/lib/sectorReport";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { SectorReport } from "@/types/sectorReport";

export default function SectorReportsPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const userId = useAuthStore((state) => state.user?.user_id) ?? "";
  const [month, setMonth] = useState<string | undefined>(undefined);
  const [editing, setEditing] = useState(false);
  const [viewing, setViewing] = useState<number | null>(null);
  const [notice, setNotice] = useState<SectorReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  const form = useQuery({
    queryKey: ["sector-report-form", month],
    queryFn: () => sectorReportsApi.form(month),
  });
  const mine = useQuery({ queryKey: ["my-sector-reports"], queryFn: sectorReportsApi.mine });

  if (form.isLoading) return <Skeleton className="h-[30rem]" />;
  if (form.isError || !form.data) {
    return <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(form.error)}</p>;
  }
  const data = form.data;
  const selected = data.month;
  const existing = data.existing;
  const openMonth = data.months.some((item) => item.month === selected);
  const showEditor = (!existing && openMonth) || (existing?.can_edit && editing);

  const download = async (report: SectorReport) => {
    setError(null);
    try {
      await sectorReportsApi.docx(report.id, `sektor-${report.sector}-hisobot-${report.month_year}.docx`);
    } catch (err) {
      setError(await blobErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-brand-600">{t(`sectorReport.sectorTitle.${data.sector}`)}</p>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("sectorReport.pageTitle")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{data.position}</p>
        </div>
      </header>

      {data.missed_months.length > 0 && (
        <p className="flex items-start gap-2 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-800">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
          {t("sectorReport.missed", { months: data.missed_months.join(", ") })}
        </p>
      )}
      {notice && (
        <div className="flex flex-wrap items-center gap-3 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden />
          <span className="flex-1">{t("sectorReport.sentNotice", { month: notice.month_title, stage: t(`sectorReport.stage.${notice.stage}`) })}</span>
          <Button size="sm" variant="outline" onClick={() => void download(notice)}>
            <Download className="h-4 w-4" aria-hidden />
            Word
          </Button>
        </div>
      )}
      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {/* Oy va zanjir */}
      <section className="surface rounded-xl p-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-2">
          {data.months.map((item) => (
            <button
              key={item.month}
              type="button"
              onClick={() => {
                setMonth(item.month);
                setEditing(false);
                setNotice(null);
              }}
              className={cn(
                "rounded-lg border px-3 py-2 text-left text-sm transition-colors",
                item.month === selected
                  ? "border-brand-600 bg-brand-600 text-white"
                  : "border-[rgb(var(--border))] hover:border-brand-600",
              )}
            >
              <span className="block font-semibold capitalize">{item.title}</span>
              <span className={cn("block text-[11px]", item.month === selected ? "text-white/80" : "text-[rgb(var(--text-muted))]")}>
                {t("sectorReport.until", { date: item.deadline })}
              </span>
            </button>
          ))}
          {data.months.length === 0 && (
            <p className="text-sm text-[rgb(var(--text-muted))]">{t("sectorReport.noOpenMonths")}</p>
          )}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-1.5 text-xs">
          <CalendarClock className="h-4 w-4 text-brand-600" aria-hidden />
          <span className="mr-2 font-semibold">{t("sectorReport.route")}:</span>
          {data.chain.map((step, index) => (
            <span key={step.stage} className="inline-flex items-center gap-1.5">
              {index > 0 && <ChevronRight className="h-3.5 w-3.5 text-[rgb(var(--text-muted))]" aria-hidden />}
              <span className="rounded-full bg-[rgb(var(--surface-muted))] px-2.5 py-1">
                {step.rates && <Star className="mr-1 inline h-3 w-3 text-amber-500" aria-hidden />}
                {t(`sectorReport.stage.${step.stage}`)}
                {step.names.length > 0 && <b className="ml-1">{step.names.join(", ")}</b>}
              </span>
            </span>
          ))}
        </div>
      </section>

      {/* Jamoa ijrosi — sektor bosh koordinatori */}
      {data.team && (
        <section className="surface rounded-xl p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="flex items-center gap-2 font-display text-base font-bold">
              <Users className="h-5 w-5 text-brand-600" aria-hidden />
              {t("sectorReport.teamProgress")}
            </h2>
            <span
              className={cn(
                "rounded-full px-3 py-1 text-sm font-bold",
                data.team.total && data.team.done === data.team.total ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800",
              )}
            >
              {data.team.done} / {data.team.total}
            </span>
          </div>
          <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{t("sectorReport.teamRule")}</p>
          {data.team.rows.length > 0 && (
            <div className="mt-3 overflow-hidden rounded-lg border border-[rgb(var(--border))]">
              {data.team.rows.map((row) => (
                <button
                  key={row.user_id}
                  type="button"
                  disabled={!row.report_id}
                  onClick={() => row.report_id && setViewing(row.report_id)}
                  className="grid w-full grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 border-b border-[rgb(var(--border))] px-4 py-2.5 text-left last:border-b-0 enabled:hover:bg-[rgb(var(--surface-muted))] sm:grid-cols-[1fr_9rem_9rem]"
                >
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">{row.full_name ?? row.user_id}</span>
                    <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{row.position ?? "—"}</span>
                  </span>
                  <ReportStatusChip status={row.status} />
                  <PercentBar value={row.kpi_percent} className="col-span-2 sm:col-span-1" />
                </button>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Shu oy hisoboti */}
      {existing && !showEditor && (
        <section className="surface flex flex-wrap items-center gap-4 rounded-xl p-4 sm:p-5">
          <div className="min-w-0 flex-1">
            <p className="text-sm text-[rgb(var(--text-muted))]">{t("sectorReport.thisMonth", { month: existing.month_title })}</p>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <ReportStatusChip status={existing.status} stage={existing.stage} />
              <span className="text-sm">
                {t("sectorReport.kpiDone")}: <b>{percentText(existing.kpi_percent)}</b>
              </span>
              {existing.score !== null && (
                <span className="text-sm">
                  {t("sectorReport.score")}: <b>{existing.score}/20</b>
                </span>
              )}
            </div>
            {existing.status === "revision" && existing.review_comment && (
              <p className="mt-2 rounded-md bg-sky-50 px-3 py-2 text-sm text-sky-800">
                <b>{t("sectorReport.returnedWhy")}:</b> {existing.review_comment}
              </p>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={() => setViewing(existing.id)}>
              <Eye className="h-4 w-4" aria-hidden />
              {t("sectorReport.view")}
            </Button>
            <Button size="sm" variant="outline" onClick={() => void download(existing)}>
              <Download className="h-4 w-4" aria-hidden />
              Word
            </Button>
            {existing.can_edit && (
              <Button size="sm" onClick={() => setEditing(true)}>
                <Pencil className="h-4 w-4" aria-hidden />
                {existing.status === "revision" ? t("sectorReport.fixAndResend") : t("common.edit")}
              </Button>
            )}
          </div>
        </section>
      )}

      {showEditor && selected && (
        <SectorReportEditor
          key={`${selected}-${existing?.id ?? "new"}`}
          userId={userId}
          month={selected}
          kpis={data.kpis}
          report={existing && editing ? existing : null}
          onCancel={existing ? () => setEditing(false) : undefined}
          onDone={(saved) => {
            setEditing(false);
            setNotice(saved);
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        />
      )}

      {!existing && !openMonth && data.months.length > 0 && (
        <p className="surface rounded-xl px-4 py-8 text-center text-sm text-[rgb(var(--text-muted))]">{t("sectorReport.pickMonth")}</p>
      )}

      {/* Tarix */}
      <section>
        <h2 className="mb-3 font-display text-base font-bold">{t("sectorReport.myHistory")}</h2>
        {mine.isLoading ? (
          <Skeleton className="h-32" />
        ) : (mine.data ?? []).length === 0 ? (
          <p className="surface rounded-lg px-4 py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("sectorReport.noHistory")}</p>
        ) : (
          <div className="surface overflow-hidden rounded-lg">
            {(mine.data ?? []).map((row) => (
              <div
                key={row.id}
                className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1.5 border-b border-[rgb(var(--border))] px-4 py-3 last:border-b-0 sm:grid-cols-[10rem_1fr_9rem_auto]"
              >
                <span className="font-semibold capitalize">{row.month_title}</span>
                <span className="justify-self-end sm:justify-self-start">
                  <ReportStatusChip status={row.status} stage={row.stage} />
                </span>
                <PercentBar value={row.kpi_percent} />
                <span className="flex items-center justify-end gap-1">
                  {row.score !== null && <span className="mr-2 text-sm font-semibold">{row.score}/20</span>}
                  <button type="button" onClick={() => setViewing(row.id)} className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600" title={t("sectorReport.view")}>
                    <Eye className="h-4 w-4" aria-hidden />
                  </button>
                  <button type="button" onClick={() => void download(row)} className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600" title="Word">
                    <Download className="h-4 w-4" aria-hidden />
                  </button>
                  {row.can_edit && row.score === null && row.status === "pending" && (
                    <button
                      type="button"
                      onClick={async () => {
                        if (!window.confirm(t("sectorReport.confirmDelete"))) return;
                        try {
                          await sectorReportsApi.remove(row.id);
                          void queryClient.invalidateQueries({ queryKey: ["my-sector-reports"] });
                          void queryClient.invalidateQueries({ queryKey: ["sector-report-form"] });
                        } catch (err) {
                          setError(errorMessage(err));
                        }
                      }}
                      className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                      title={t("common.delete")}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden />
                    </button>
                  )}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>

      <Modal open={viewing !== null} title={t("sectorReport.viewTitle")} onClose={() => setViewing(null)} size="lg">
        {viewing !== null && (
          <SectorReportView
            reportId={viewing}
            onOpen={(id) => setViewing(id)}
            onChanged={() => void queryClient.invalidateQueries({ queryKey: ["sector-report-form"] })}
          />
        )}
      </Modal>
    </div>
  );
}
