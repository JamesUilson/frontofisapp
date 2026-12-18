import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, EyeOff, FileText, Pencil, Plus, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, publicReportsApi } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import type { PublicReportAdmin, PublicReportPayload } from "@/types/sector";

const EMPTY: PublicReportPayload = {
  title_uz: "",
  title_ru: "",
  title_en: "",
  period: "",
  summary_uz: "",
  summary_ru: "",
  summary_en: "",
  file_path: null,
  is_published: true,
};

type Lang = "uz" | "ru" | "en";

/**
 * Davriy hisobotlar — saytdagi «Faoliyat → Hisobotlar» bo'limi.
 *
 * Matbuot xizmati va bosh administrator qo'lda e'lon qiladi; nazorat organi
 * qabul qilgan oylik hisobotlar bu ro'yxatga avtomatik tushadi.
 */
export default function PublicReportsPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [form, setForm] = useState<(PublicReportPayload & { id?: number; source?: string }) | null>(null);
  const [lang, setLang] = useState<Lang>("uz");
  const [error, setError] = useState<string | null>(null);

  const list = useQuery({ queryKey: ["admin-public-reports"], queryFn: publicReportsApi.adminList });
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-public-reports"] });
    void queryClient.invalidateQueries({ queryKey: ["public-reports"] });
  };

  const save = useMutation({
    mutationFn: (payload: PublicReportPayload & { id?: number }) => {
      const { id, ...body } = payload;
      return id ? publicReportsApi.update(id, body) : publicReportsApi.create(body);
    },
    onSuccess: () => {
      refresh();
      setForm(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const remove = useMutation({
    mutationFn: publicReportsApi.remove,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const toggle = (row: PublicReportAdmin) =>
    save.mutate({ ...toPayload(row), id: row.id, is_published: !row.is_published });

  const toPayload = (row: PublicReportAdmin): PublicReportPayload => ({
    title_uz: row.title_uz,
    title_ru: row.title_ru ?? "",
    title_en: row.title_en ?? "",
    period: row.period ?? "",
    summary_uz: row.summary_uz ?? "",
    summary_ru: row.summary_ru ?? "",
    summary_en: row.summary_en ?? "",
    file_path: row.file_path,
    is_published: row.is_published,
  });

  const clean = (value: string | null | undefined) => (value ?? "").trim() || null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("publicReports.adminTitle")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("publicReports.adminSubtitle")}</p>
        </div>
        <Button
          size="sm"
          onClick={() => {
            setError(null);
            setLang("uz");
            setForm({ ...EMPTY });
          }}
        >
          <Plus className="h-4 w-4" aria-hidden />
          {t("publicReports.new")}
        </Button>
      </div>

      {error && !form && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {list.isLoading ? (
        <Skeleton className="h-64" />
      ) : (list.data?.length ?? 0) === 0 ? (
        <p className="rounded-lg border border-dashed border-[rgb(var(--border))] px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">
          {t("publicReports.empty")}
        </p>
      ) : (
        <ul className="space-y-3">
          {list.data?.map((row) => (
            <li key={row.id} className={cn("surface rounded-lg p-4", !row.is_published && "opacity-70")}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex min-w-0 items-start gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                    <FileText className="h-5 w-5" aria-hidden />
                  </span>
                  <div className="min-w-0">
                    <p className="font-semibold leading-snug">{row.title_uz}</p>
                    <p className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-[rgb(var(--text-muted))]">
                      {row.period && <span>{row.period}</span>}
                      <span>{formatDate(row.published_at ?? row.created_at)}</span>
                      {row.source === "agency" && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700">
                          <ShieldCheck className="h-3 w-3" aria-hidden />
                          {t("publicReports.fromAgency")}
                        </span>
                      )}
                      {!row.is_published && (
                        <span className="rounded-full bg-amber-50 px-2 py-0.5 font-semibold text-amber-700">
                          {t("publicReports.hidden")}
                        </span>
                      )}
                    </p>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <button
                    type="button"
                    onClick={() => toggle(row)}
                    className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                    title={row.is_published ? t("publicReports.hide") : t("publicReports.show")}
                    aria-label={row.is_published ? t("publicReports.hide") : t("publicReports.show")}
                  >
                    {row.is_published ? <EyeOff className="h-4 w-4" aria-hidden /> : <Eye className="h-4 w-4" aria-hidden />}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setError(null);
                      setLang("uz");
                      setForm({ ...toPayload(row), id: row.id, source: row.source });
                    }}
                    className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                    title={t("common.edit")}
                    aria-label={t("common.edit")}
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      if (window.confirm(t("publicReports.confirmDelete"))) remove.mutate(row.id);
                    }}
                    className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                    title={t("common.delete")}
                    aria-label={t("common.delete")}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}

      <Modal
        open={form !== null}
        title={form?.id ? t("publicReports.editTitle") : t("publicReports.new")}
        onClose={() => setForm(null)}
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={() => setForm(null)}>
              {t("common.cancel")}
            </Button>
            <Button form="public-report-form" type="submit" loading={save.isPending}>
              {t("common.save")}
            </Button>
          </>
        }
      >
        {form && (
          <form
            id="public-report-form"
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError(null);
              if (form.title_uz.trim().length < 3) {
                setLang("uz");
                setError(t("publicReports.titleRequired"));
                return;
              }
              save.mutate({
                ...form,
                title_uz: form.title_uz.trim(),
                title_ru: clean(form.title_ru),
                title_en: clean(form.title_en),
                period: clean(form.period),
                summary_uz: clean(form.summary_uz),
                summary_ru: clean(form.summary_ru),
                summary_en: clean(form.summary_en),
              });
            }}
          >
            {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
            {form.source === "agency" && (
              <p className="rounded-md bg-emerald-50 px-4 py-3 text-xs text-emerald-800">{t("publicReports.agencyHint")}</p>
            )}

            {/* Til tanlash */}
            <div className="inline-flex rounded-md border border-[rgb(var(--border))] p-1">
              {(["uz", "ru", "en"] as const).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => setLang(item)}
                  className={cn(
                    "rounded px-3 py-1 text-xs font-semibold uppercase",
                    lang === item ? "bg-brand-600 text-white" : "hover:text-brand-600",
                  )}
                >
                  {item}
                </button>
              ))}
            </div>

            <Field label={t("publicReports.docTitle")} required={lang === "uz"}>
              <input
                className={inputClass}
                value={(form[`title_${lang}` as const] as string | null) ?? ""}
                onChange={(event) => setForm({ ...form, [`title_${lang}`]: event.target.value })}
              />
            </Field>
            <Field label={t("publicReports.summary")}>
              <textarea
                className={textareaClass}
                rows={6}
                value={(form[`summary_${lang}` as const] as string | null) ?? ""}
                onChange={(event) => setForm({ ...form, [`summary_${lang}`]: event.target.value })}
              />
            </Field>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("publicReports.period")} hint={t("publicReports.periodHint")}>
                <input
                  className={inputClass}
                  value={form.period ?? ""}
                  maxLength={64}
                  onChange={(event) => setForm({ ...form, period: event.target.value })}
                />
              </Field>
              <label className="mt-6 inline-flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={form.is_published}
                  onChange={(event) => setForm({ ...form, is_published: event.target.checked })}
                  className="h-4 w-4 accent-brand-600"
                />
                {t("publicReports.published")}
              </label>
            </div>

            <Field label={t("publicReports.file")}>
              <FileUpload value={form.file_path ?? null} onChange={(path) => setForm({ ...form, file_path: path })} />
            </Field>
          </form>
        )}
      </Modal>
    </div>
  );
}
