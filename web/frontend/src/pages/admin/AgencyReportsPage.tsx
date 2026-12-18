import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarCheck, Download, FileText, Pencil, Plus, Save, Send, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { agencyAdminApi, errorMessage } from "@/lib/api";
import type { AgencyMonthlyReport } from "@/types/admin";
import { cn, formatDate, mediaUrl } from "@/lib/utils";

/** Oxirgi 12 oyni «2026-09» ko'rinishida qaytaradi (joriy oydan oldingisi birinchi). */
function lastMonths(count = 12): string[] {
  const result: string[] = [];
  const today = new Date();
  let year = today.getFullYear();
  let month = today.getMonth(); // 0-based: joriy oydan bitta oldingisi
  for (let index = 0; index < count; index += 1) {
    if (month === 0) {
      month = 12;
      year -= 1;
    }
    result.push(`${year}-${String(month).padStart(2, "0")}`);
    month -= 1;
  }
  return result;
}

/**
 * Nazorat organiga oylik hisobot topshirish — bosh administrator uchun.
 *
 * Tizim tanlangan oy bo'yicha ko'rsatkichlarni o'zi yig'adi, bosh
 * administrator esa qisqacha xulosa yozib yuboradi. Agentlik hisobotni
 * qabul qiladi yoki izoh bilan qaytaradi.
 */
export default function AgencyReportsPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const months = lastMonths();

  const [open, setOpen] = useState(false);
  const [month, setMonth] = useState(months[0]);
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [file, setFile] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const list = useQuery({ queryKey: ["agency-admin-reports"], queryFn: agencyAdminApi.list });
  const draft = useQuery({
    queryKey: ["agency-draft", month],
    queryFn: () => agencyAdminApi.draft(month),
    enabled: open,
  });

  const send = useMutation({
    mutationFn: () =>
      agencyAdminApi.send({ month, title: title.trim(), summary: summary || null, file_path: file }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["agency-admin-reports"] });
      setOpen(false);
      setTitle("");
      setSummary("");
      setFile(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  // ------------------------------------------------- tahrirlash
  const [editing, setEditing] = useState<AgencyMonthlyReport | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editSummary, setEditSummary] = useState("");
  const [editFile, setEditFile] = useState<string | null>(null);
  const [editError, setEditError] = useState<string | null>(null);

  const startEdit = (row: AgencyMonthlyReport) => {
    setEditing(row);
    setEditTitle(row.title);
    setEditSummary(row.summary ?? "");
    setEditFile(row.file_path);
    setEditError(null);
  };

  const update = useMutation({
    mutationFn: () => {
      if (!editing) throw new Error("no report");
      // Faqat o'zgargan maydonlar yuboriladi
      const payload: { title?: string; summary?: string | null; file_path?: string | null } = {};
      if (editTitle.trim() !== editing.title) payload.title = editTitle.trim();
      if ((editSummary.trim() || null) !== (editing.summary ?? null)) payload.summary = editSummary.trim() || null;
      if (editFile !== editing.file_path) payload.file_path = editFile;
      if (Object.keys(payload).length === 0) return Promise.resolve(editing);
      return agencyAdminApi.update(editing.id, payload);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["agency-admin-reports"] });
      setEditing(null);
    },
    onError: (err) => setEditError(errorMessage(err)),
  });

  const withdraw = useMutation({
    mutationFn: agencyAdminApi.withdraw,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["agency-admin-reports"] }),
    onError: (err) => setError(errorMessage(err)),
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">
            {t("agencyReports.title")}
          </h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
            {t("agencyReports.subtitle")}
          </p>
        </div>
        <Button
          onClick={() => {
            setError(null);
            setMonth(months[0]);
            setTitle(t("agencyReports.defaultTitle", { month: months[0] }));
            setOpen(true);
          }}
        >
          <Plus className="h-4 w-4" aria-hidden />
          {t("agencyReports.new")}
        </Button>
      </div>

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {list.isLoading ? (
        <Skeleton className="h-64" />
      ) : (list.data?.length ?? 0) === 0 ? (
        <p className="rounded-lg border border-dashed border-[rgb(var(--border))] px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">
          {t("agencyReports.empty")}
        </p>
      ) : (
        <ul className="space-y-3">
          {list.data?.map((row) => (
            <li key={row.id} className="surface rounded-lg p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex min-w-0 items-start gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                    <CalendarCheck className="h-5 w-5" aria-hidden />
                  </span>
                  <div className="min-w-0">
                    <p className="font-semibold leading-snug">{row.title}</p>
                    <p className="mt-0.5 text-xs text-[rgb(var(--text-muted))]">
                      {row.month} · {formatDate(row.sent_at)}
                      {row.reviewed_at && ` · ${t("agencyReports.reviewed")}: ${formatDate(row.reviewed_at)}`}
                    </p>
                    {row.agency_note && (
                      <p
                        className={cn(
                          "mt-1.5 rounded-md px-3 py-2 text-xs",
                          row.status === "returned"
                            ? "bg-amber-50 text-amber-900"
                            : "bg-emerald-50 text-emerald-900",
                        )}
                      >
                        <b>{t("agencyReports.agencyNote")}:</b> {row.agency_note}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  {row.file_path && (
                    <a
                      href={mediaUrl(row.file_path) ?? "#"}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                      aria-label={t("common.download")}
                    >
                      <Download className="h-4 w-4" aria-hidden />
                    </a>
                  )}
                  <StatusBadge status={row.status === "sent" ? "pending" : row.status} />
                  <button
                    type="button"
                    onClick={() => startEdit(row)}
                    className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                    aria-label={t("agencyReports.edit")}
                    title={t("agencyReports.edit")}
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      if (window.confirm(t("agencyReports.confirmDelete"))) {
                        withdraw.mutate(row.id);
                      }
                    }}
                    className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                    aria-label={t("agencyReports.delete")}
                    title={t("agencyReports.delete")}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}

      {/* ------------------------------------------------- yangi hisobot */}
      <Modal
        open={open}
        title={t("agencyReports.new")}
        onClose={() => setOpen(false)}
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={() => setOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={send.isPending}
              onClick={() => {
                if (title.trim().length < 5) {
                  setError(t("agencyReports.errTitle"));
                  return;
                }
                setError(null);
                send.mutate();
              }}
            >
              <Send className="h-4 w-4" aria-hidden />
              {t("agencyReports.send")}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <p className="rounded-md bg-brand-50 px-4 py-3 text-xs leading-relaxed text-brand-800">
            {t("agencyReports.hint")}
          </p>

          <Field label={t("agencyReports.month")} required>
            <select
              className={inputClass}
              value={month}
              onChange={(event) => {
                setMonth(event.target.value);
                setTitle(t("agencyReports.defaultTitle", { month: event.target.value }));
              }}
            >
              {months.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </Field>

          {/* Tizim yig'gan ko'rsatkichlar */}
          {draft.isLoading ? (
            <Skeleton className="h-24" />
          ) : (
            draft.data && (
              <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  [t("agencyReports.reports"), `${draft.data.reports}/${draft.data.reports_expected}`],
                  [t("agencyReports.coverage"), `${draft.data.reports_percent}%`],
                  [t("agencyReports.events"), draft.data.events],
                  [t("agencyReports.participants"), draft.data.participants],
                  [t("agencyReports.materials"), draft.data.materials],
                  [t("agencyReports.certificates"), draft.data.certificates],
                  [t("agencyReports.messages"), draft.data.messages],
                  [t("agencyReports.answered"), draft.data.answered],
                ].map(([label, value]) => (
                  <div key={String(label)} className="rounded-md bg-[rgb(var(--surface-muted))] p-3">
                    <dt className="text-[11px] text-[rgb(var(--text-muted))]">{label}</dt>
                    <dd className="mt-0.5 font-display text-lg font-bold">{value}</dd>
                  </div>
                ))}
              </dl>
            )
          )}

          <Field label={t("agencyReports.docTitle")} required>
            <input
              className={inputClass}
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          </Field>

          <Field label={t("agencyReports.summary")} hint={t("agencyReports.summaryHint")}>
            <textarea
              className={textareaClass}
              rows={8}
              value={summary}
              onChange={(event) => setSummary(event.target.value)}
            />
          </Field>

          <Field label={t("agencyReports.file")}>
            <FileUpload value={file} onChange={setFile} />
          </Field>
        </div>
      </Modal>

      {/* ------------------------------------------------- tahrirlash */}
      <Modal
        open={editing !== null}
        title={t("agencyReports.editTitle")}
        onClose={() => setEditing(null)}
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={() => setEditing(null)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={update.isPending}
              onClick={() => {
                if (editTitle.trim().length < 5) {
                  setEditError(t("agencyReports.errTitle"));
                  return;
                }
                setEditError(null);
                update.mutate();
              }}
            >
              <Save className="h-4 w-4" aria-hidden />
              {t("agencyReports.save")}
            </Button>
          </>
        }
      >
        {editing && (
          <div className="space-y-4">
            <p className="rounded-md bg-brand-50 px-4 py-3 text-xs leading-relaxed text-brand-800">
              {editing.month} · {t("agencyReports.editHint")}
            </p>
            {editError && (
              <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{editError}</p>
            )}

            <Field label={t("agencyReports.docTitle")} required>
              <input
                className={inputClass}
                value={editTitle}
                onChange={(event) => setEditTitle(event.target.value)}
              />
            </Field>

            <Field label={t("agencyReports.summary")} hint={t("agencyReports.summaryHint")}>
              <textarea
                className={textareaClass}
                rows={8}
                value={editSummary}
                onChange={(event) => setEditSummary(event.target.value)}
              />
            </Field>

            <Field label={t("agencyReports.file")}>
              {editFile ? (
                <div className="flex flex-wrap items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 py-2.5">
                  <FileText className="h-4 w-4 shrink-0 text-brand-600" aria-hidden />
                  <a
                    href={mediaUrl(editFile) ?? "#"}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="min-w-0 flex-1 truncate text-sm font-medium text-brand-700 hover:underline"
                  >
                    {editFile.split("/").pop()}
                  </a>
                  <button
                    type="button"
                    onClick={() => setEditFile(null)}
                    className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-semibold text-red-600 hover:bg-red-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                    {t("agencyReports.removeFile")}
                  </button>
                </div>
              ) : (
                <p className="mb-2 text-xs text-[rgb(var(--text-muted))]">{t("agencyReports.noFile")}</p>
              )}
              <div className="mt-2">
                <p className="mb-1 text-xs font-medium text-[rgb(var(--text-muted))]">
                  {t("agencyReports.replaceFile")}
                </p>
                {/* Yangi fayl yuklanishi bilan eskisi o'rniga qo'yiladi */}
                <FileUpload key={editFile ?? "none"} value={null} onChange={(path) => path && setEditFile(path)} />
              </div>
            </Field>
          </div>
        )}
      </Modal>
    </div>
  );
}
