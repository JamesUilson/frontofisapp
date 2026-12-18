/**
 * Sektor hisobotini ko'rish: KPI ijrosi, dalillar (rasmlar), jamoa jadvali,
 * zanjir va tarix. Navbat shu foydalanuvchida bo'lsa — baholash/tasdiqlash,
 * qaytarish va rad etish shu yerning o'zida.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  ChevronLeft,
  ChevronRight,
  CornerUpLeft,
  Download,
  FileText,
  Image as ImageIcon,
  Paperclip,
  Send,
  Star,
  X,
  XCircle,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { textareaClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { blobErrorMessage, errorMessage, sectorReportsApi } from "@/lib/api";
import { CRITERIA, REPORT_TONE, percentText, percentTone, stamp } from "@/lib/sectorReport";
import { cn, mediaUrl } from "@/lib/utils";
import type { ReportPhoto, SectorReport, SectorStage } from "@/types/sectorReport";

export function ReportStatusChip({ status, stage }: { status: SectorReport["status"] | null; stage?: SectorStage }) {
  const { t } = useTranslation();
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1",
        REPORT_TONE[status ?? "none"],
      )}
    >
      {status ? t(`sectorReport.status.${status}`) : t("sectorReport.status.none")}
      {status === "pending" && stage && stage !== "done" && (
        <span className="ml-1 font-normal opacity-80">· {t(`sectorReport.stageShort.${stage}`)}</span>
      )}
    </span>
  );
}

export function PercentBar({ value, className }: { value: number | null | undefined; className?: string }) {
  return (
    <div className={cn("flex items-center gap-2", className)}>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
        <div className={cn("h-full rounded-full transition-all", percentTone(value))} style={{ width: `${Math.min(100, value ?? 0)}%` }} />
      </div>
      <span className="w-12 text-right text-xs font-semibold tabular-nums">{percentText(value)}</span>
    </div>
  );
}

/** Rasmni katta ko'rinishda ochish (galereya). */
function Lightbox({ photos, index, onClose }: { photos: ReportPhoto[]; index: number; onClose: () => void }) {
  const [current, setCurrent] = useState(index);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
      if (event.key === "ArrowRight") setCurrent((value) => (value + 1) % photos.length);
      if (event.key === "ArrowLeft") setCurrent((value) => (value - 1 + photos.length) % photos.length);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [photos.length, onClose]);
  const photo = photos[current];
  return (
    <div className="fixed inset-0 z-[80] flex flex-col items-center justify-center bg-black/90 p-4" onClick={onClose}>
      <button type="button" className="absolute right-4 top-4 rounded-full p-2 text-white/80 hover:bg-white/10" aria-label="×">
        <X className="h-6 w-6" aria-hidden />
      </button>
      <img
        src={mediaUrl(photo.url) ?? ""}
        alt={photo.caption ?? ""}
        className="max-h-[80vh] max-w-full rounded-lg object-contain shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      />
      {photo.caption && <p className="mt-3 max-w-2xl text-center text-sm text-white/90">{photo.caption}</p>}
      {photos.length > 1 && (
        <div className="mt-3 flex items-center gap-3 text-white/80" onClick={(event) => event.stopPropagation()}>
          <button type="button" onClick={() => setCurrent((current - 1 + photos.length) % photos.length)} className="rounded-full p-2 hover:bg-white/10" aria-label="←">
            <ChevronLeft className="h-5 w-5" aria-hidden />
          </button>
          <span className="text-xs tabular-nums">
            {current + 1} / {photos.length}
          </span>
          <button type="button" onClick={() => setCurrent((current + 1) % photos.length)} className="rounded-full p-2 hover:bg-white/10" aria-label="→">
            <ChevronRight className="h-5 w-5" aria-hidden />
          </button>
        </div>
      )}
    </div>
  );
}

function ChainSteps({ report }: { report: SectorReport }) {
  const { t } = useTranslation();
  const finished = report.status === "approved";
  const currentIndex = report.chain.indexOf(report.stage);
  return (
    <ol className="flex flex-wrap items-center gap-1.5 text-xs">
      <li className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-700">
        <Check className="h-3.5 w-3.5" aria-hidden />
        {t("sectorReport.submitted")}
      </li>
      {report.chain.map((stage, index) => {
        const done = finished || (report.status === "pending" && currentIndex > index);
        const active = report.status === "pending" && currentIndex === index;
        return (
          <li key={stage} className="inline-flex items-center gap-1.5">
            <ChevronRight className="h-3.5 w-3.5 text-[rgb(var(--text-muted))]" aria-hidden />
            <span
              className={cn(
                "inline-flex items-center gap-1 rounded-full px-2.5 py-1 font-semibold",
                done && "bg-emerald-50 text-emerald-700",
                active && "bg-amber-100 text-amber-800 ring-1 ring-amber-300",
                !done && !active && "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
              )}
            >
              {done && <Check className="h-3.5 w-3.5" aria-hidden />}
              {t(`sectorReport.stage.${stage}`)}
              {index === 0 && <Star className="h-3 w-3" aria-label={t("sectorReport.ratesHere")} />}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

interface Props {
  reportId: number;
  /** Jamoa jadvalidan boshqa hisobotni ochish */
  onOpen?: (id: number) => void;
  onChanged?: () => void;
}

export function SectorReportView({ reportId, onOpen, onChanged }: Props) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [lightbox, setLightbox] = useState<{ photos: ReportPhoto[]; index: number } | null>(null);
  const [scores, setScores] = useState<Record<string, number>>({ faollik: 3, tashabbus: 3, intizom: 3, tasir: 3 });
  const [comment, setComment] = useState("");
  const [mode, setMode] = useState<"main" | "return" | "reject">("main");
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  const { data: report, isLoading, isError, error: loadError } = useQuery({
    queryKey: ["sector-report", reportId],
    queryFn: () => sectorReportsApi.detail(reportId),
  });

  useEffect(() => {
    setMode("main");
    setComment("");
    setError(null);
    setScores({ faollik: 3, tashabbus: 3, intizom: 3, tasir: 3 });
  }, [reportId]);

  const done = (updated: SectorReport) => {
    queryClient.setQueryData(["sector-report", reportId], updated);
    void queryClient.invalidateQueries({ queryKey: ["sector-reports"] });
    void queryClient.invalidateQueries({ queryKey: ["my-sector"] });
    setMode("main");
    setComment("");
    setError(null);
    onChanged?.();
  };

  const act = useMutation({
    mutationFn: async (action: "rate" | "approve" | "return" | "reject") => {
      if (action === "rate") {
        return sectorReportsApi.rate(reportId, {
          faollik: scores.faollik,
          tashabbus: scores.tashabbus,
          intizom: scores.intizom,
          tasir: scores.tasir,
          comment: comment.trim() || null,
        });
      }
      if (action === "approve") return sectorReportsApi.approve(reportId, comment.trim() || null);
      if (action === "return") return sectorReportsApi.sendBack(reportId, comment.trim());
      return sectorReportsApi.reject(reportId, comment.trim());
    },
    onSuccess: done,
    onError: (err) => setError(errorMessage(err)),
  });

  if (isLoading) return <Skeleton className="h-96" />;
  if (isError || !report) {
    return <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(loadError)}</p>;
  }

  const kpis = report.items.filter((item) => item.kpi_id);
  const evidence = report.items.filter((item) => item.note || item.photos.length || (!item.kpi_id && item.fact));
  const total = CRITERIA.reduce((sum, key) => sum + (scores[key] ?? 0), 0);

  return (
    <div className="space-y-5">
      {/* Sarlavha */}
      <div className="rounded-xl bg-gradient-to-br from-brand-700 to-brand-900 p-5 text-white">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs font-semibold uppercase tracking-wider text-white/70">
              {t(`sectorReport.sectorTitle.${report.sector}`)} · {report.month_title}
            </p>
            <h3 className="mt-1 font-display text-lg font-extrabold leading-tight">{report.full_name ?? report.user_id}</h3>
            <p className="mt-0.5 text-sm text-white/80">{report.position}</p>
            {report.region_name && <p className="text-xs text-white/60">{report.region_name}</p>}
          </div>
          <div className="flex shrink-0 items-center gap-3">
            <div className="text-center">
              <p className="font-display text-2xl font-extrabold leading-none">{percentText(report.kpi_percent)}</p>
              <p className="mt-1 text-[11px] text-white/70">{t("sectorReport.kpiDone")}</p>
            </div>
            {report.score !== null && (
              <div className="text-center">
                <p className="font-display text-2xl font-extrabold leading-none text-gold-400">{report.score}/20</p>
                <p className="mt-1 text-[11px] text-white/70">{t("sectorReport.score")}</p>
              </div>
            )}
          </div>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <ReportStatusChip status={report.status} stage={report.stage} />
          <Button
            size="sm"
            variant="ghost"
            className="h-8 bg-white/10 text-white hover:bg-white/20"
            loading={downloading}
            onClick={async () => {
              setDownloading(true);
              setError(null);
              try {
                await sectorReportsApi.docx(report.id, `sektor-${report.sector}-hisobot-${report.month_year}-${report.user_id}.docx`);
              } catch (err) {
                setError(await blobErrorMessage(err));
              } finally {
                setDownloading(false);
              }
            }}
          >
            <Download className="h-4 w-4" aria-hidden />
            {t("sectorReport.downloadWord")}
          </Button>
          {report.attachment && (
            <a
              href={mediaUrl(report.attachment) ?? "#"}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-8 items-center gap-1.5 rounded-md bg-white/10 px-3 text-sm font-medium text-white hover:bg-white/20"
            >
              <Paperclip className="h-4 w-4" aria-hidden />
              {t("sectorReport.attachment")}
            </a>
          )}
        </div>
      </div>

      <ChainSteps report={report} />

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {report.review_comment && report.status !== "pending" && (
        <p
          className={cn(
            "rounded-md px-4 py-3 text-sm",
            report.status === "approved" ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800",
          )}
        >
          <b>{t("sectorReport.reviewComment")}:</b> {report.review_comment}
        </p>
      )}

      {/* Harakatlar */}
      {(report.can_act || report.can_reopen) && (
        <section className="rounded-xl border-2 border-amber-300 bg-amber-50/60 p-4">
          <h4 className="mb-3 flex items-center gap-2 font-display text-sm font-bold text-amber-900">
            <Star className="h-4 w-4" aria-hidden />
            {report.can_rate
              ? t("sectorReport.actRate")
              : report.can_act
                ? t("sectorReport.actApprove")
                : t("sectorReport.actReopen")}
          </h4>
          {mode === "main" && report.can_rate && (
            <div className="mb-3 grid gap-3 sm:grid-cols-2">
              {CRITERIA.map((key) => (
                <div key={key}>
                  <div className="mb-1 flex justify-between text-sm">
                    <span>{t(`reports.criteria.${key}`)}</span>
                    <span className="font-bold text-brand-600">{scores[key]}/5</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={5}
                    value={scores[key]}
                    onChange={(event) => setScores({ ...scores, [key]: Number(event.target.value) })}
                    className="w-full accent-brand-600"
                  />
                </div>
              ))}
              <p className="text-sm font-semibold sm:col-span-2">
                {t("sectorReport.total")}: <span className="text-brand-700">{total}/20</span>
                <span className="ml-2 text-xs font-normal text-[rgb(var(--text-muted))]">
                  {t("sectorReport.pointsHint", { points: (total / 4).toFixed(2) })}
                </span>
              </p>
            </div>
          )}
          <textarea
            className={cn(textareaClass, "min-h-[72px] bg-white")}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
            placeholder={mode === "main" ? t("sectorReport.commentOptional") : t("sectorReport.commentRequired")}
            maxLength={2000}
          />
          <div className="mt-3 flex flex-wrap justify-end gap-2">
            {mode === "main" ? (
              <>
                <Button size="sm" variant="ghost" className="text-red-600" onClick={() => setMode("reject")}>
                  <XCircle className="h-4 w-4" aria-hidden />
                  {t("sectorReport.reject")}
                </Button>
                <Button size="sm" variant="outline" className="text-amber-700" onClick={() => setMode("return")}>
                  <CornerUpLeft className="h-4 w-4" aria-hidden />
                  {t("sectorReport.sendBack")}
                </Button>
                {report.can_act && (
                  <Button
                    size="sm"
                    loading={act.isPending}
                    onClick={() => act.mutate(report.can_rate ? "rate" : "approve")}
                  >
                    {report.can_rate ? <Send className="h-4 w-4" aria-hidden /> : <Check className="h-4 w-4" aria-hidden />}
                    {report.can_rate ? t("sectorReport.rateAndSend") : t("sectorReport.approve")}
                  </Button>
                )}
              </>
            ) : (
              <>
                <Button size="sm" variant="ghost" onClick={() => setMode("main")}>
                  {t("common.cancel")}
                </Button>
                <Button
                  size="sm"
                  className={mode === "reject" ? "bg-red-600 hover:bg-red-700" : "bg-amber-600 hover:bg-amber-700"}
                  disabled={comment.trim().length < 3}
                  loading={act.isPending}
                  onClick={() => act.mutate(mode)}
                >
                  {mode === "reject" ? t("sectorReport.confirmReject") : t("sectorReport.confirmReturn")}
                </Button>
              </>
            )}
          </div>
        </section>
      )}

      {/* KPI ijrosi */}
      {kpis.length > 0 && (
        <section>
          <h4 className="mb-2 font-display text-sm font-bold">{t("sectorReport.kpiTitle")}</h4>
          <div className="overflow-hidden rounded-lg border border-[rgb(var(--border))]">
            {kpis.map((item, index) => (
              <div key={item.kpi_id ?? index} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 border-b border-[rgb(var(--border))] px-4 py-2.5 last:border-b-0 sm:grid-cols-[1fr_9rem_10rem]">
                <p className="text-sm font-medium">{item.title}</p>
                <p className="text-right text-sm tabular-nums">
                  <b>{item.fact}</b> / {item.target} {item.unit_label}
                </p>
                <PercentBar value={item.percent} className="col-span-2 sm:col-span-1" />
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Dalillar */}
      {evidence.length > 0 && (
        <section className="space-y-4">
          <h4 className="font-display text-sm font-bold">{t("sectorReport.evidence")}</h4>
          {evidence.map((item, index) => (
            <article key={`${item.kpi_id ?? "x"}-${index}`} className="rounded-lg border border-[rgb(var(--border))] p-4">
              <p className="font-semibold">
                {item.title}
                {item.kpi_id && (
                  <span className="ml-2 text-sm font-normal text-[rgb(var(--text-muted))]">
                    {item.fact} {item.unit_label}
                  </span>
                )}
              </p>
              {item.note && <p className="mt-1 whitespace-pre-line text-sm text-[rgb(var(--text))]">{item.note}</p>}
              {item.photos.length > 0 && (
                <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {item.photos.map((photo, photoIndex) => (
                    <button
                      key={photo.url}
                      type="button"
                      onClick={() => setLightbox({ photos: item.photos, index: photoIndex })}
                      className="group overflow-hidden rounded-md border border-[rgb(var(--border))] text-left"
                    >
                      <img
                        src={mediaUrl(photo.url) ?? ""}
                        alt={photo.caption ?? ""}
                        loading="lazy"
                        className="aspect-[4/3] w-full object-cover transition-transform group-hover:scale-105"
                      />
                      {photo.caption && <p className="truncate px-2 py-1 text-[11px] text-[rgb(var(--text-muted))]">{photo.caption}</p>}
                    </button>
                  ))}
                </div>
              )}
            </article>
          ))}
        </section>
      )}
      {evidence.length === 0 && kpis.length === 0 && (
        <p className="flex items-center gap-2 text-sm text-[rgb(var(--text-muted))]">
          <ImageIcon className="h-4 w-4" aria-hidden />
          {t("sectorReport.noEvidence")}
        </p>
      )}

      {/* Xulosa */}
      {(report.summary || report.challenges || report.suggestions) && (
        <section className="grid gap-3 sm:grid-cols-3">
          {(["summary", "challenges", "suggestions"] as const).map((key) =>
            report[key] ? (
              <div key={key} className="rounded-lg bg-[rgb(var(--surface-muted))] p-3">
                <p className="text-xs font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]">{t(`sectorReport.fields.${key}`)}</p>
                <p className="mt-1 whitespace-pre-line text-sm">{report[key]}</p>
              </div>
            ) : null,
          )}
        </section>
      )}

      {/* Jamoa hisobotlari */}
      {report.team && (
        <section>
          <h4 className="mb-2 font-display text-sm font-bold">
            {t("sectorReport.teamTitle")}{" "}
            <span className="font-normal text-[rgb(var(--text-muted))]">
              · {t("sectorReport.teamDone", { done: report.team.filter((row) => row.status).length, total: report.team.length })}
            </span>
          </h4>
          <div className="overflow-hidden rounded-lg border border-[rgb(var(--border))]">
            {report.team.length === 0 ? (
              <p className="px-4 py-3 text-sm text-[rgb(var(--text-muted))]">{t("sectorReport.teamEmpty")}</p>
            ) : (
              report.team.map((row) => (
                <button
                  key={row.user_id}
                  type="button"
                  disabled={!row.report_id || !onOpen}
                  onClick={() => row.report_id && onOpen?.(row.report_id)}
                  className="grid w-full grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 border-b border-[rgb(var(--border))] px-4 py-2.5 text-left last:border-b-0 enabled:hover:bg-[rgb(var(--surface-muted))] sm:grid-cols-[1fr_8rem_9rem_3.5rem]"
                >
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">{row.full_name ?? row.user_id}</span>
                    <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{row.position ?? "—"}</span>
                  </span>
                  <ReportStatusChip status={row.status} />
                  <PercentBar value={row.kpi_percent} className="col-span-2 sm:col-span-1" />
                  <span className="hidden text-right text-sm font-semibold tabular-nums sm:block">
                    {row.score !== null ? `${row.score}/20` : "—"}
                  </span>
                </button>
              ))
            )}
          </div>
        </section>
      )}

      {/* Tarix */}
      {report.history.length > 0 && (
        <section>
          <h4 className="mb-2 font-display text-sm font-bold">{t("sectorReport.history")}</h4>
          <ol className="relative space-y-3 border-l-2 border-[rgb(var(--border))] pl-4">
            {report.history.map((entry, index) => (
              <li key={index} className="relative">
                <span className="absolute -left-[1.4rem] top-1 h-3 w-3 rounded-full border-2 border-white bg-brand-600" />
                <p className="text-sm">
                  <b>{t(`sectorReport.action.${entry.action}`, entry.action)}</b>
                  {entry.score !== null && <span className="ml-1 font-semibold text-brand-700">· {entry.score}/20</span>}
                </p>
                <p className="text-xs text-[rgb(var(--text-muted))]">
                  {entry.name ?? entry.by}
                  {entry.role && ` · ${t(`roles.${entry.role}`, entry.role)}`} · {stamp(entry.at)}
                </p>
                {entry.comment && <p className="mt-0.5 text-sm italic">«{entry.comment}»</p>}
              </li>
            ))}
          </ol>
        </section>
      )}

      <p className="flex items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]">
        <FileText className="h-3.5 w-3.5" aria-hidden />
        SR-{String(report.id).padStart(6, "0")} · {t("sectorReport.submittedAt")}: {stamp(report.submitted_at)}
      </p>

      {lightbox && <Lightbox photos={lightbox.photos} index={lightbox.index} onClose={() => setLightbox(null)} />}
    </div>
  );
}
