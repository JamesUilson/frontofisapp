import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileSignature, Plus, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { errorMessage, officialApi } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type { ApplicationPayload } from "@/types/cabinet";

const EMPTY: ApplicationPayload = {
  kind: "ariza",
  subject: "",
  body: "",
  recipient: "",
  file_path: null,
};

/**
 * «Ariza yuborish» — hisobotlar bo'limining ikkinchi qismi.
 *
 * Yuborilgan ariza bosh koordinator tasdiqlagandan so'ng rasmiy hujjatga
 * aylanadi: unga hujjat raqami, tasdiq kodi va QR beriladi.
 */
export function ApplicationsPanel() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [form, setForm] = useState<ApplicationPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["my-applications"],
    queryFn: officialApi.mine,
  });

  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["my-applications"] });

  const save = useMutation({
    mutationFn: officialApi.create,
    onSuccess: () => {
      refresh();
      setForm(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const withdraw = useMutation({
    mutationFn: officialApi.withdraw,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display text-lg font-bold">{t("applications.title")}</h2>
          <p className="mt-0.5 text-sm text-[rgb(var(--text-muted))]">
            {t("applications.subtitle")}
          </p>
        </div>
        <Button
          size="sm"
          onClick={() => {
            setError(null);
            setForm({ ...EMPTY });
          }}
        >
          <Plus className="h-4 w-4" aria-hidden />
          {t("applications.new")}
        </Button>
      </div>

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {isLoading ? (
        <div className="h-24 animate-pulse rounded-lg bg-[rgb(var(--surface-muted))]" />
      ) : (data?.length ?? 0) === 0 ? (
        <p className="rounded-lg border border-dashed border-[rgb(var(--border))] px-4 py-8 text-center text-sm text-[rgb(var(--text-muted))]">
          {t("applications.empty")}
        </p>
      ) : (
        <ul className="space-y-3">
          {data?.map((item) => (
            <li key={item.id} className="surface rounded-lg p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex min-w-0 items-start gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                    <FileSignature className="h-5 w-5" aria-hidden />
                  </span>
                  <div className="min-w-0">
                    <p className="font-semibold leading-snug">{item.subject}</p>
                    <p className="mt-0.5 text-xs text-[rgb(var(--text-muted))]">
                      {formatDate(item.created_at)}
                      {item.doc_number && ` · ${item.doc_number}-son`}
                    </p>
                    {item.decision_note && (
                      <p className="mt-1 text-xs text-amber-700">{item.decision_note}</p>
                    )}
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  <StatusBadge status={item.status} />
                  {item.status === "pending" && (
                    <button
                      type="button"
                      onClick={() => {
                        if (window.confirm(t("applications.confirmWithdraw"))) {
                          withdraw.mutate(item.id);
                        }
                      }}
                      className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                      aria-label={t("applications.withdraw")}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden />
                    </button>
                  )}
                </div>
              </div>

              {/* Tasdiqlangan ariza — rasmiy blanka sifatida ochiladi */}
              {item.status === "approved" && item.verify_code && (
                <Link
                  to={`/hujjat/${item.verify_code}`}
                  className="mt-3 inline-flex h-9 items-center gap-2 rounded-md bg-emerald-600 px-3 text-xs font-semibold text-white transition-colors hover:bg-emerald-700"
                >
                  <ShieldCheck className="h-4 w-4" aria-hidden />
                  {t("applications.openDocument")}
                </Link>
              )}
            </li>
          ))}
        </ul>
      )}

      {/* ------------------------------------------------------ yangi ariza */}
      <Modal
        open={form !== null}
        title={t("applications.new")}
        onClose={() => setForm(null)}
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={() => setForm(null)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={save.isPending}
              onClick={() => {
                if (!form) return;
                if (form.subject.trim().length < 5) {
                  setError(t("applications.errSubject"));
                  return;
                }
                setError(null);
                save.mutate(form);
              }}
            >
              {t("applications.send")}
            </Button>
          </>
        }
      >
        {form && (
          <div className="space-y-4">
            <p className="rounded-md bg-brand-50 px-4 py-3 text-xs leading-relaxed text-brand-800">
              {t("applications.hint")}
            </p>

            <Field label={t("applications.kind")}>
              <select
                className={inputClass}
                value={form.kind ?? "ariza"}
                onChange={(event) => setForm({ ...form, kind: event.target.value })}
              >
                <option value="ariza">{t("applications.kinds.ariza")}</option>
                <option value="taqdimnoma">{t("applications.kinds.taqdimnoma")}</option>
              </select>
            </Field>

            <Field label={t("applications.recipient")} hint={t("applications.recipientHint")}>
              <input
                className={inputClass}
                value={form.recipient ?? ""}
                onChange={(event) => setForm({ ...form, recipient: event.target.value })}
              />
            </Field>

            <Field label={t("applications.subject")} required>
              <input
                className={inputClass}
                value={form.subject}
                onChange={(event) => setForm({ ...form, subject: event.target.value })}
              />
            </Field>

            <Field label={t("applications.body")}>
              <textarea
                className={textareaClass}
                rows={8}
                value={form.body ?? ""}
                onChange={(event) => setForm({ ...form, body: event.target.value })}
              />
            </Field>

            <Field label={t("applications.file")}>
              <FileUpload
                value={form.file_path ?? null}
                onChange={(path) => setForm({ ...form, file_path: path })}
              />
            </Field>
          </div>
        )}
      </Modal>
    </section>
  );
}
