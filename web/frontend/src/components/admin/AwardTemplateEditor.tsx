import { useMutation, useQuery } from "@tanstack/react-query";
import { RotateCcw, Save } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { errorMessage, topCoordinatorsApi } from "@/lib/api";
import {
  DEFAULT_AWARD_TEMPLATE,
  normalizeAwardTemplate,
  renderAwardCertificate,
  type AwardTemplate,
} from "@/lib/awardCertificate";

interface Props {
  open: boolean;
  onClose: () => void;
  /** Namuna uchun: shablondagi birinchi koordinator */
  sample: { fullName: string; region: string | null; monthLabel: string };
}

const FIELDS: { key: keyof AwardTemplate; multiline?: boolean; max: number }[] = [
  { key: "title", max: 40 },
  { key: "category", max: 80 },
  { key: "presented", max: 80 },
  { key: "body", multiline: true, max: 400 },
  { key: "issued_label", max: 40 },
  { key: "verify_label", max: 40 },
  { key: "footer", max: 60 },
];

/**
 * «Oyning eng faol koordinatori» sertifikati matnlarini tahrirlash.
 * O'ng tomonda jonli ko'rinish — har o'zgarishda qayta chiziladi.
 */
export function AwardTemplateEditor({ open, onClose, sample }: Props) {
  const { t } = useTranslation();
  const [form, setForm] = useState<AwardTemplate>(DEFAULT_AWARD_TEMPLATE);
  const [preview, setPreview] = useState<string | null>(null);
  const [note, setNote] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  const saved = useQuery({ queryKey: ["award-template"], queryFn: topCoordinatorsApi.template, enabled: open });

  useEffect(() => {
    if (saved.data) setForm(normalizeAwardTemplate(saved.data));
  }, [saved.data]);

  // Jonli ko'rinish (kichik kechikish bilan — har harfda chizmaslik uchun)
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      void renderAwardCertificate(
        { ...sample, code: "FK00000000", issuedAt: new Date().toLocaleDateString("ru-RU") },
        form,
      ).then((canvas) => {
        if (!cancelled) setPreview(canvas.toDataURL("image/png"));
      });
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form, sample.fullName, sample.region, sample.monthLabel, open]);

  const save = useMutation({
    mutationFn: () => topCoordinatorsApi.saveTemplate(form),
    onSuccess: () => setNote({ tone: "ok", text: t("awardTemplate.saved") }),
    onError: (err) => setNote({ tone: "error", text: errorMessage(err) }),
  });

  return (
    <Modal
      open={open}
      title={t("awardTemplate.title")}
      onClose={onClose}
      size="lg"
      footer={
        <>
          <Button variant="ghost" onClick={() => setForm(DEFAULT_AWARD_TEMPLATE)}>
            <RotateCcw className="h-4 w-4" aria-hidden />
            {t("awardTemplate.reset")}
          </Button>
          <Button loading={save.isPending} onClick={() => save.mutate()}>
            <Save className="h-4 w-4" aria-hidden />
            {t("common.save")}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="rounded-md bg-brand-50 px-4 py-3 text-xs leading-relaxed text-brand-800">
          {t("awardTemplate.hint")}
        </p>
        {note && (
          <p
            className={
              note.tone === "ok"
                ? "rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
                : "rounded-md bg-red-50 px-4 py-3 text-sm text-red-700"
            }
          >
            {note.text}
          </p>
        )}

        <div className="overflow-hidden rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))]">
          {preview ? (
            <img src={preview} alt="" className="block h-auto w-full" />
          ) : (
            <div className="aspect-[2000/1414] w-full" />
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          {FIELDS.map(({ key, multiline, max }) => (
            <Field
              key={key}
              label={t(`awardTemplate.fields.${key}`)}
              hint={key === "body" ? t("awardTemplate.bodyHint") : undefined}
              className={multiline ? "sm:col-span-2" : undefined}
            >
              {multiline ? (
                <textarea
                  className={textareaClass}
                  rows={4}
                  maxLength={max}
                  value={form[key]}
                  onChange={(event) => setForm({ ...form, [key]: event.target.value })}
                />
              ) : (
                <input
                  className={inputClass}
                  maxLength={max}
                  value={form[key]}
                  onChange={(event) => setForm({ ...form, [key]: event.target.value })}
                />
              )}
            </Field>
          ))}
        </div>
      </div>
    </Modal>
  );
}
