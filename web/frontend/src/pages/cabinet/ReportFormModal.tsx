import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { useAvailableMonths, useSaveReport } from "@/hooks/useCabinet";
import { errorMessage } from "@/lib/api";
import type { Report, ReportPayload } from "@/types/cabinet";

interface Props {
  open: boolean;
  report: Report | null;
  onClose: () => void;
}

const EMPTY: ReportPayload = {
  month_year: "",
  event_count: 0,
  material_count: 0,
  message_count: 0,
  safety_score: 5,
  description: "",
  challenges: "",
  suggestions: "",
  file_path: null,
};

export function ReportFormModal({ open, report, onClose }: Props) {
  const { t } = useTranslation();
  const { data: months } = useAvailableMonths();
  const save = useSaveReport(report?.id);

  const [form, setForm] = useState<ReportPayload>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setServerError(null);
    setErrors({});
    setForm(
      report
        ? {
            month_year: report.month_year,
            event_count: report.event_count,
            material_count: report.material_count,
            message_count: report.message_count,
            safety_score: report.safety_score,
            description: report.description ?? "",
            challenges: report.challenges ?? "",
            suggestions: report.suggestions ?? "",
            file_path: report.file_path,
          }
        : { ...EMPTY, month_year: months?.[0] ?? "" },
    );
  }, [open, report, months]);

  const setNumber = (key: keyof ReportPayload) => (event: React.ChangeEvent<HTMLInputElement>) => {
    const value = Math.max(0, Number(event.target.value.replace(/\D/g, "")) || 0);
    setForm((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: "" }));
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setServerError(null);

    const next: Record<string, string> = {};
    if (!form.month_year) next.month_year = t("common.required");
    if (!form.description?.trim()) next.description = t("common.required");
    setErrors(next);
    if (Object.keys(next).length) return;

    try {
      await save.mutateAsync(form);
      onClose();
    } catch (error) {
      setServerError(errorMessage(error));
    }
  };

  const monthOptions = report ? [report.month_year] : (months ?? []);

  return (
    <Modal
      open={open}
      title={report ? t("reports.editTitle") : t("reports.newTitle")}
      onClose={onClose}
      size="lg"
      footer={
        <>
          <Button variant="ghost" onClick={onClose} type="button">
            {t("common.cancel")}
          </Button>
          <Button form="report-form" type="submit" loading={save.isPending}>
            {report ? t("common.save") : t("reports.submit")}
          </Button>
        </>
      }
    >
      <form id="report-form" onSubmit={submit} className="space-y-4" noValidate>
        {serverError && (
          <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{serverError}</p>
        )}

        <Field label={t("reports.fields.month")} required error={errors.month_year}>
          <select
            className={inputClass}
            value={form.month_year}
            disabled={Boolean(report)}
            onChange={(event) => setForm((prev) => ({ ...prev, month_year: event.target.value }))}
          >
            <option value="">{t("reports.selectMonth")}</option>
            {monthOptions.map((month) => (
              <option key={month} value={month}>
                {month}
              </option>
            ))}
          </select>
        </Field>

        <div className="grid gap-4 sm:grid-cols-3">
          <Field label={t("reports.fields.events")} required>
            <input className={inputClass} inputMode="numeric" value={form.event_count} onChange={setNumber("event_count")} />
          </Field>
          <Field label={t("reports.fields.materials")} required>
            <input className={inputClass} inputMode="numeric" value={form.material_count} onChange={setNumber("material_count")} />
          </Field>
          <Field label={t("reports.fields.messages")} required>
            <input className={inputClass} inputMode="numeric" value={form.message_count} onChange={setNumber("message_count")} />
          </Field>
        </div>

        <Field label={`${t("reports.fields.safety")}: ${form.safety_score}/10`}>
          <input
            type="range"
            min={0}
            max={10}
            value={form.safety_score}
            onChange={(event) => setForm((prev) => ({ ...prev, safety_score: Number(event.target.value) }))}
            className="w-full accent-brand-600"
          />
        </Field>

        <Field label={t("reports.fields.description")} required error={errors.description}>
          <textarea
            className={textareaClass}
            value={form.description ?? ""}
            onChange={(event) => setForm((prev) => ({ ...prev, description: event.target.value }))}
            placeholder={t("reports.placeholders.description")}
          />
        </Field>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("reports.fields.challenges")}>
            <textarea
              className={textareaClass}
              value={form.challenges ?? ""}
              onChange={(event) => setForm((prev) => ({ ...prev, challenges: event.target.value }))}
            />
          </Field>
          <Field label={t("reports.fields.suggestions")}>
            <textarea
              className={textareaClass}
              value={form.suggestions ?? ""}
              onChange={(event) => setForm((prev) => ({ ...prev, suggestions: event.target.value }))}
            />
          </Field>
        </div>

        <Field label={t("reports.fields.file")} hint={t("reports.fileHint")}>
          <FileUpload
            value={form.file_path ?? null}
            onChange={(path) => setForm((prev) => ({ ...prev, file_path: path }))}
            accept=".pdf,.doc,.docx,.xls,.xlsx,.jpg,.jpeg,.png,.zip,.rar"
          />
        </Field>
      </form>
    </Modal>
  );
}
