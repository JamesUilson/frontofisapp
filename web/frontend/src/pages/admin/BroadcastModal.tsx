import { useMutation } from "@tanstack/react-query";
import { BellRing, Send } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { adminApi, errorMessage } from "@/lib/api";

export function BroadcastModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  const [form, setForm] = useState({ title: "", body: "", type: "info", audience: "district" });
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const send = useMutation({
    mutationFn: () => adminApi.broadcast(form),
    onSuccess: (data) => {
      setResult((data as { detail: string }).detail);
      setForm({ title: "", body: "", type: "info", audience: "district" });
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const reminders = useMutation({
    mutationFn: adminApi.sendDeadlineReminders,
    onSuccess: (data) => setResult((data as { detail: string }).detail),
    onError: (err) => setError(errorMessage(err)),
  });

  return (
    <Modal
      open={open}
      title={t("admin.broadcast.title")}
      onClose={() => {
        setResult(null);
        setError(null);
        onClose();
      }}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t("common.close")}
          </Button>
          <Button variant="outline" loading={reminders.isPending} onClick={() => reminders.mutate()}>
            <BellRing className="h-4 w-4" aria-hidden />
            {t("admin.broadcast.reminders")}
          </Button>
          <Button
            loading={send.isPending}
            disabled={form.title.trim().length < 3}
            onClick={() => {
              setError(null);
              send.mutate();
            }}
          >
            <Send className="h-4 w-4" aria-hidden />
            {t("common.send")}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {result && <p className="rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{result}</p>}
        {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

        <Field label={t("admin.broadcast.audience")} hint={t("admin.broadcast.audienceHint")}>
          <select
            className={inputClass}
            value={form.audience}
            onChange={(event) => setForm({ ...form, audience: event.target.value })}
          >
            <option value="district">{t("admin.broadcast.audienceDistrict")}</option>
            <option value="all">{t("admin.broadcast.audienceAll")}</option>
            <option value="inactive">{t("admin.broadcast.audienceInactive")}</option>
            <option value="low_rating">{t("admin.broadcast.audienceLowRating")}</option>
          </select>
        </Field>

        <Field label={t("admin.broadcast.messageTitle")} required>
          <input
            className={inputClass}
            value={form.title}
            onChange={(event) => setForm({ ...form, title: event.target.value })}
          />
        </Field>

        <Field label={t("admin.broadcast.messageBody")}>
          <textarea
            className={textareaClass}
            value={form.body}
            onChange={(event) => setForm({ ...form, body: event.target.value })}
          />
        </Field>

        <Field label={t("admin.cms.type")}>
          <select
            className={inputClass}
            value={form.type}
            onChange={(event) => setForm({ ...form, type: event.target.value })}
          >
            <option value="info">{t("admin.cms.typeInfo")}</option>
            <option value="success">{t("admin.broadcast.typeSuccess")}</option>
            <option value="warning">{t("admin.cms.typeWarning")}</option>
            <option value="danger">{t("admin.cms.typeUrgent")}</option>
          </select>
        </Field>
      </div>
    </Modal>
  );
}
