/**
 * Sektor hisobotini to'ldirish — tez va qulay shablon.
 *
 * Har KPI uchun: bajarilgan son (+/−), rasm(lar) va ularning tagiga izoh,
 * qisqa matn. Qo'shimcha ishlarni alohida qo'shish mumkin. Yozilganlar
 * brauzerda qoralama sifatida saqlanib boriladi — sahifa yopilsa ham
 * yo'qolmaydi. Rasmiy Word hujjatni tizim o'zi yasaydi.
 */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Camera, CheckCircle2, Loader2, Minus, Plus, Send, Trash2, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { PercentBar } from "@/components/sector/SectorReportView";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { errorMessage, sectorReportsApi } from "@/lib/api";
import { clearDraft, draftKey, kpiPercent, loadDraft, saveDraft } from "@/lib/sectorReport";
import { cn, mediaUrl } from "@/lib/utils";
import type { FormKpi, ReportPhoto, SectorReport } from "@/types/sectorReport";

const MAX_PHOTOS = 12;

interface ItemState {
  fact: number;
  note: string;
  photos: ReportPhoto[];
}

interface ExtraState extends ItemState {
  key: string;
  title: string;
}

interface DraftState {
  items: Record<number, ItemState>;
  extras: ExtraState[];
  summary: string;
  challenges: string;
  suggestions: string;
  attachment: string | null;
}

function emptyDraft(kpis: FormKpi[]): DraftState {
  return {
    items: Object.fromEntries(kpis.map((kpi) => [kpi.id, { fact: 0, note: "", photos: [] }])),
    extras: [],
    summary: "",
    challenges: "",
    suggestions: "",
    attachment: null,
  };
}

function fromReport(report: SectorReport, kpis: FormKpi[]): DraftState {
  const draft = emptyDraft(kpis);
  for (const item of report.items) {
    if (item.kpi_id && draft.items[item.kpi_id]) {
      draft.items[item.kpi_id] = { fact: item.fact, note: item.note ?? "", photos: item.photos };
    } else if (!item.kpi_id) {
      draft.extras.push({
        key: `x${Math.random().toString(36).slice(2, 8)}`,
        title: item.title,
        fact: item.fact,
        note: item.note ?? "",
        photos: item.photos,
      });
    }
  }
  draft.summary = report.summary ?? "";
  draft.challenges = report.challenges ?? "";
  draft.suggestions = report.suggestions ?? "";
  draft.attachment = report.attachment;
  return draft;
}

/** Rasmlar: yuklash, izoh yozish, o'chirish. */
function PhotoField({
  photos,
  onChange,
  invalid,
}: {
  photos: ReportPhoto[];
  onChange: (photos: ReportPhoto[]) => void;
  invalid?: boolean;
}) {
  const { t } = useTranslation();
  const input = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const latest = useRef(photos);
  latest.current = photos;

  const upload = async (files: File[]) => {
    setError(null);
    const room = MAX_PHOTOS - latest.current.length;
    const queue = files.slice(0, Math.max(0, room));
    if (files.length > queue.length) setError(t("sectorReport.editor.photoLimit", { max: MAX_PHOTOS }));
    setUploading(queue.length);
    for (const file of queue) {
      try {
        const result = await sectorReportsApi.uploadPhoto(file);
        latest.current = [...latest.current, { url: result.url, caption: "" }];
        onChange(latest.current);
      } catch (err) {
        setError(errorMessage(err));
      } finally {
        setUploading((value) => value - 1);
      }
    }
  };

  return (
    <div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
        {photos.map((photo, index) => (
          <div key={photo.url} className="overflow-hidden rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
            <div className="relative">
              <img src={mediaUrl(photo.url) ?? ""} alt="" className="aspect-[4/3] w-full object-cover" />
              <button
                type="button"
                onClick={() => onChange(photos.filter((_, i) => i !== index))}
                className="absolute right-1 top-1 rounded-full bg-black/60 p-1 text-white hover:bg-red-600"
                aria-label={t("common.delete")}
              >
                <X className="h-3.5 w-3.5" aria-hidden />
              </button>
            </div>
            <input
              className="w-full border-t border-[rgb(var(--border))] bg-transparent px-2 py-1.5 text-xs outline-none focus:bg-brand-50/50"
              value={photo.caption ?? ""}
              maxLength={500}
              placeholder={t("sectorReport.editor.caption")}
              onChange={(event) =>
                onChange(photos.map((item, i) => (i === index ? { ...item, caption: event.target.value } : item)))
              }
            />
          </div>
        ))}
        {Array.from({ length: uploading }).map((_, index) => (
          <div key={`u${index}`} className="flex aspect-[4/3] items-center justify-center rounded-md border border-dashed border-brand-300 bg-brand-50/50">
            <Loader2 className="h-5 w-5 animate-spin text-brand-600" aria-hidden />
          </div>
        ))}
        {photos.length + uploading < MAX_PHOTOS && (
          <button
            type="button"
            onClick={() => input.current?.click()}
            className={cn(
              "flex aspect-[4/3] flex-col items-center justify-center gap-1 rounded-md border-2 border-dashed text-xs font-semibold transition-colors",
              invalid
                ? "border-red-300 bg-red-50 text-red-600"
                : "border-[rgb(var(--border))] text-[rgb(var(--text-muted))] hover:border-brand-600 hover:text-brand-600",
            )}
          >
            <Camera className="h-5 w-5" aria-hidden />
            {t("sectorReport.editor.addPhoto")}
          </button>
        )}
      </div>
      <input
        ref={input}
        type="file"
        accept="image/*"
        multiple
        className="hidden"
        onChange={(event) => {
          const files = Array.from(event.target.files ?? []);
          event.target.value = "";
          if (files.length) void upload(files);
        }}
      />
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}

interface Props {
  userId: string;
  month: string;
  kpis: FormKpi[];
  /** Tahrirlanayotgan (qaytarilgan) hisobot */
  report?: SectorReport | null;
  onDone: (report: SectorReport) => void;
  onCancel?: () => void;
}

export function SectorReportEditor({ userId, month, kpis, report, onDone, onCancel }: Props) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const key = draftKey(userId, month);
  const editing = Boolean(report);
  const [state, setState] = useState<DraftState>(() => {
    if (report) return fromReport(report, kpis);
    const saved = loadDraft<DraftState>(key);
    const base = emptyDraft(kpis);
    if (!saved) return base;
    // Qoralamadagi faqat hozirgi KPI'lar olinadi
    return {
      ...base,
      ...saved,
      items: Object.fromEntries(kpis.map((kpi) => [kpi.id, saved.items?.[kpi.id] ?? base.items[kpi.id]])),
    };
  });
  const [problems, setProblems] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const restored = useRef(!report && Boolean(loadDraft(key)));

  // Qoralama brauzerda saqlanib boradi (yangi hisobot uchun)
  useEffect(() => {
    if (editing) return;
    const timer = window.setTimeout(() => saveDraft(key, state), 500);
    return () => window.clearTimeout(timer);
  }, [state, key, editing]);

  const percent = useMemo(
    () =>
      kpiPercent(kpis.map((kpi) => ({ kpi_id: kpi.id, target: kpi.target, fact: state.items[kpi.id]?.fact ?? 0 }))),
    [kpis, state.items],
  );
  const photos = Object.values(state.items).reduce((sum, item) => sum + item.photos.length, 0) +
    state.extras.reduce((sum, item) => sum + item.photos.length, 0);

  const setItem = (id: number, patch: Partial<ItemState>) =>
    setState((current) => ({ ...current, items: { ...current.items, [id]: { ...current.items[id], ...patch } } }));
  const setExtra = (keyName: string, patch: Partial<ExtraState>) =>
    setState((current) => ({
      ...current,
      extras: current.extras.map((item) => (item.key === keyName ? { ...item, ...patch } : item)),
    }));

  const validate = (): boolean => {
    const found: Record<string, string> = {};
    for (const kpi of kpis) {
      const item = state.items[kpi.id];
      if (kpi.photo_required && item.fact > 0 && item.photos.length === 0) {
        found[`k${kpi.id}`] = t("sectorReport.editor.needPhoto");
      }
    }
    for (const extra of state.extras) {
      const filled = extra.note.trim() || extra.photos.length;
      if (filled && extra.title.trim().length < 3) found[extra.key] = t("sectorReport.editor.needTitle");
    }
    const anything =
      Object.values(state.items).some((item) => item.fact > 0 || item.note.trim() || item.photos.length) ||
      state.extras.some((item) => item.note.trim() || item.photos.length) ||
      state.summary.trim();
    if (!anything) found.empty = t("sectorReport.editor.empty");
    setProblems(found);
    const first = Object.keys(found)[0];
    if (first && first !== "empty") {
      document.getElementById(`sr-${first}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
    }
    return Object.keys(found).length === 0;
  };

  const submit = useMutation({
    mutationFn: () => {
      const payload = {
        month_year: month,
        items: [
          ...kpis.map((kpi) => ({
            kpi_id: kpi.id,
            fact: state.items[kpi.id].fact,
            note: state.items[kpi.id].note.trim() || null,
            photos: state.items[kpi.id].photos.map((photo) => ({ url: photo.url, caption: photo.caption?.trim() || null })),
          })),
          ...state.extras.map((extra) => ({
            kpi_id: null,
            title: extra.title.trim(),
            fact: extra.fact,
            note: extra.note.trim() || null,
            photos: extra.photos.map((photo) => ({ url: photo.url, caption: photo.caption?.trim() || null })),
          })),
        ],
        summary: state.summary.trim() || null,
        challenges: state.challenges.trim() || null,
        suggestions: state.suggestions.trim() || null,
        attachment: state.attachment,
      };
      return report ? sectorReportsApi.update(report.id, payload) : sectorReportsApi.submit(payload);
    },
    onSuccess: (saved) => {
      clearDraft(key);
      void queryClient.invalidateQueries({ queryKey: ["sector-report-form"] });
      void queryClient.invalidateQueries({ queryKey: ["my-sector-reports"] });
      onDone(saved);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  return (
    <div className="space-y-4">
      {restored.current && (
        <p className="flex items-center justify-between gap-3 rounded-md bg-brand-50 px-4 py-2.5 text-sm text-brand-800">
          {t("sectorReport.editor.draftRestored")}
          <button
            type="button"
            className="shrink-0 text-xs font-semibold underline"
            onClick={() => {
              restored.current = false;
              clearDraft(key);
              setState(emptyDraft(kpis));
            }}
          >
            {t("sectorReport.editor.clearDraft")}
          </button>
        </p>
      )}

      {kpis.length === 0 && (
        <p className="rounded-md bg-[rgb(var(--surface-muted))] px-4 py-3 text-sm text-[rgb(var(--text-muted))]">
          {t("sectorReport.editor.noKpi")}
        </p>
      )}

      {kpis.map((kpi, index) => {
        const item = state.items[kpi.id];
        const itemPercent = kpi.target > 0 ? Math.round(Math.min(1, item.fact / kpi.target) * 1000) / 10 : null;
        const problem = problems[`k${kpi.id}`];
        return (
          <article
            key={kpi.id}
            id={`sr-k${kpi.id}`}
            className={cn("surface rounded-xl p-4 sm:p-5", problem && "ring-2 ring-red-300")}
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex min-w-0 gap-3">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-600 font-display text-sm font-bold text-white">
                  {index + 1}
                </span>
                <div className="min-w-0">
                  <h3 className="font-semibold leading-snug">{kpi.title}</h3>
                  {kpi.hint && <p className="mt-0.5 text-xs text-[rgb(var(--text-muted))]">{kpi.hint}</p>}
                </div>
              </div>
              <span className="rounded-full bg-brand-50 px-2.5 py-1 text-xs font-semibold text-brand-700">
                {t("sectorReport.editor.plan")}: {kpi.target} {kpi.unit_label}
              </span>
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-4">
              <div className="inline-flex items-center rounded-lg border border-[rgb(var(--border))]">
                <button
                  type="button"
                  onClick={() => setItem(kpi.id, { fact: Math.max(0, item.fact - 1) })}
                  className="flex h-10 w-10 items-center justify-center text-[rgb(var(--text-muted))] hover:text-brand-600"
                  aria-label="−"
                >
                  <Minus className="h-4 w-4" aria-hidden />
                </button>
                <input
                  type="number"
                  inputMode="numeric"
                  min={0}
                  className="h-10 w-20 border-x border-[rgb(var(--border))] bg-transparent text-center font-display text-lg font-bold outline-none"
                  value={item.fact}
                  onChange={(event) => setItem(kpi.id, { fact: Math.max(0, Math.min(1_000_000, Number(event.target.value) || 0)) })}
                  aria-label={t("sectorReport.editor.done")}
                />
                <button
                  type="button"
                  onClick={() => setItem(kpi.id, { fact: item.fact + 1 })}
                  className="flex h-10 w-10 items-center justify-center text-[rgb(var(--text-muted))] hover:text-brand-600"
                  aria-label="+"
                >
                  <Plus className="h-4 w-4" aria-hidden />
                </button>
              </div>
              <span className="text-sm text-[rgb(var(--text-muted))]">{kpi.unit_label}</span>
              <PercentBar value={itemPercent} className="min-w-[10rem] flex-1" />
            </div>

            {(kpi.photo_required || item.photos.length > 0 || item.fact > 0) && (
              <div className="mt-4">
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-[rgb(var(--text-muted))]">
                  {t("sectorReport.editor.photos")}
                  {kpi.photo_required && <span className="ml-1 normal-case text-red-500">*</span>}
                </p>
                <PhotoField
                  photos={item.photos}
                  invalid={Boolean(problem)}
                  onChange={(next) => {
                    setItem(kpi.id, { photos: next });
                    if (problem) setProblems(({ [`k${kpi.id}`]: _drop, ...rest }) => rest);
                  }}
                />
              </div>
            )}
            <textarea
              className={cn(textareaClass, "mt-3 min-h-[70px]")}
              value={item.note}
              maxLength={4000}
              onChange={(event) => setItem(kpi.id, { note: event.target.value })}
              placeholder={t("sectorReport.editor.notePlaceholder")}
            />
            {problem && (
              <p className="mt-2 flex items-center gap-1.5 text-sm font-medium text-red-600">
                <AlertTriangle className="h-4 w-4" aria-hidden />
                {problem}
              </p>
            )}
          </article>
        );
      })}

      {/* Qo'shimcha ishlar */}
      {state.extras.map((extra) => (
        <article key={extra.key} id={`sr-${extra.key}`} className={cn("surface rounded-xl p-4 sm:p-5", problems[extra.key] && "ring-2 ring-red-300")}>
          <div className="flex items-start gap-3">
            <input
              className={cn(inputClass, "flex-1 font-semibold")}
              value={extra.title}
              maxLength={255}
              placeholder={t("sectorReport.editor.extraTitle")}
              onChange={(event) => setExtra(extra.key, { title: event.target.value })}
            />
            <button
              type="button"
              onClick={() => setState((current) => ({ ...current, extras: current.extras.filter((item) => item.key !== extra.key) }))}
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-md text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
              aria-label={t("common.delete")}
            >
              <Trash2 className="h-4 w-4" aria-hidden />
            </button>
          </div>
          <div className="mt-3">
            <PhotoField photos={extra.photos} onChange={(next) => setExtra(extra.key, { photos: next })} />
          </div>
          <textarea
            className={cn(textareaClass, "mt-3 min-h-[70px]")}
            value={extra.note}
            maxLength={4000}
            onChange={(event) => setExtra(extra.key, { note: event.target.value })}
            placeholder={t("sectorReport.editor.notePlaceholder")}
          />
          {problems[extra.key] && <p className="mt-2 text-sm font-medium text-red-600">{problems[extra.key]}</p>}
        </article>
      ))}
      <button
        type="button"
        onClick={() =>
          setState((current) => ({
            ...current,
            extras: [
              ...current.extras,
              { key: `x${Date.now().toString(36)}`, title: "", fact: 0, note: "", photos: [] },
            ],
          }))
        }
        className="flex w-full items-center justify-center gap-2 rounded-xl border-2 border-dashed border-[rgb(var(--border))] py-3 text-sm font-semibold text-[rgb(var(--text-muted))] transition-colors hover:border-brand-600 hover:text-brand-600"
      >
        <Plus className="h-4 w-4" aria-hidden />
        {t("sectorReport.editor.addExtra")}
      </button>

      {/* Xulosa */}
      <section className="surface space-y-3 rounded-xl p-4 sm:p-5">
        <Field label={t("sectorReport.fields.summary")} hint={t("sectorReport.editor.summaryHint")}>
          <textarea
            className={cn(textareaClass, "min-h-[80px]")}
            value={state.summary}
            maxLength={5000}
            onChange={(event) => setState({ ...state, summary: event.target.value })}
          />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("sectorReport.fields.challenges")}>
            <textarea
              className={cn(textareaClass, "min-h-[70px]")}
              value={state.challenges}
              maxLength={5000}
              onChange={(event) => setState({ ...state, challenges: event.target.value })}
            />
          </Field>
          <Field label={t("sectorReport.fields.suggestions")}>
            <textarea
              className={cn(textareaClass, "min-h-[70px]")}
              value={state.suggestions}
              maxLength={5000}
              onChange={(event) => setState({ ...state, suggestions: event.target.value })}
            />
          </Field>
        </div>
        <Field label={t("sectorReport.editor.attachment")} hint={t("sectorReport.editor.attachmentHint")}>
          <FileUpload
            value={state.attachment}
            onChange={(value) => setState({ ...state, attachment: value })}
            accept=".doc,.docx,.pdf"
          />
        </Field>
      </section>

      {(error || problems.empty) && (
        <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error ?? problems.empty}</p>
      )}

      {/* Yuborish paneli */}
      <div className="sticky bottom-3 z-10 flex flex-wrap items-center gap-3 rounded-xl bg-ink-900 px-4 py-3 text-white shadow-pop">
        <div className="flex items-center gap-4 text-sm">
          <span>
            <span className="font-display text-xl font-extrabold">{percent === null ? "—" : `${percent}%`}</span>
            <span className="ml-1 text-white/70">{t("sectorReport.kpiDone")}</span>
          </span>
          <span className="text-white/70">
            <Camera className="mr-1 inline h-4 w-4" aria-hidden />
            {photos}
          </span>
        </div>
        <div className="ml-auto flex gap-2">
          {onCancel && (
            <Button size="sm" variant="ghost" className="text-white hover:bg-white/10" onClick={onCancel}>
              {t("common.cancel")}
            </Button>
          )}
          <Button
            size="sm"
            className="bg-gold-500 text-brand-900 hover:bg-gold-400"
            loading={submit.isPending}
            onClick={() => {
              setError(null);
              if (validate()) submit.mutate();
            }}
          >
            {editing ? <CheckCircle2 className="h-4 w-4" aria-hidden /> : <Send className="h-4 w-4" aria-hidden />}
            {editing && report?.status === "revision" ? t("sectorReport.editor.resubmit") : editing ? t("common.save") : t("sectorReport.editor.submit")}
          </Button>
        </div>
      </div>
    </div>
  );
}
