import { CheckCircle2, Search, Send } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { useMembers, useRegions } from "@/hooks/useSite";
import { errorMessage, publicApi } from "@/lib/api";

interface FormState {
  full_name: string;
  phone: string;
  email: string;
  region_code: string;
  member_id: string;
  subject: string;
  message: string;
}

const EMPTY: FormState = {
  full_name: "",
  phone: "",
  email: "",
  region_code: "",
  member_id: "",
  subject: "",
  message: "",
};

const inputClass =
  "h-11 w-full rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] px-3 text-sm outline-none transition-colors focus:border-brand-600";

export default function ReceptionPage() {
  const { t } = useTranslation();
  const { data: regions } = useRegions();
  const [searchParams] = useSearchParams();
  const { data: members } = useMembers({ region_code: undefined });

  const [form, setForm] = useState<FormState>({ ...EMPTY, member_id: searchParams.get("member") ?? "" });
  const [errors, setErrors] = useState<Partial<Record<keyof FormState, string>>>({});
  const [sending, setSending] = useState(false);
  const [ticket, setTicket] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const [trackId, setTrackId] = useState("");
  const [trackResult, setTrackResult] = useState<Record<string, unknown> | null>(null);
  const [trackError, setTrackError] = useState<string | null>(null);

  const set = (key: keyof FormState) => (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    setForm((prev) => ({ ...prev, [key]: event.target.value }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const validate = () => {
    const next: Partial<Record<keyof FormState, string>> = {};
    if (form.full_name.trim().length < 3) next.full_name = t("common.required");
    if (form.subject.trim().length < 3) next.subject = t("common.required");
    if (form.message.trim().length < 10) next.message = t("common.required");
    if (form.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email)) next.email = "email";
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setServerError(null);
    if (!validate()) return;

    setSending(true);
    try {
      const result = await publicApi.submitReception({
        full_name: form.full_name.trim(),
        phone: form.phone.trim() || undefined,
        email: form.email.trim() || undefined,
        region_code: form.region_code || undefined,
        member_id: form.member_id ? Number(form.member_id) : undefined,
        subject: form.subject.trim(),
        message: form.message.trim(),
      });
      setTicket(result.ticket);
      setForm(EMPTY);
    } catch (error) {
      setServerError(errorMessage(error));
    } finally {
      setSending(false);
    }
  };

  const track = async (event: React.FormEvent) => {
    event.preventDefault();
    setTrackError(null);
    setTrackResult(null);
    try {
      setTrackResult(await publicApi.trackReception(trackId.trim()));
    } catch (error) {
      setTrackError(errorMessage(error, t("common.notFound")));
    }
  };

  return (
    <Container className="py-10">
      <div className="mb-8 max-w-2xl">
        <h1 className="section-title">{t("reception.title")}</h1>
        <p className="mt-2 text-sm text-[rgb(var(--text-muted))]">{t("reception.subtitle")}</p>
      </div>

      <div className="grid gap-8 lg:grid-cols-3">
        <div className="lg:col-span-2">
          {ticket ? (
            <div className="surface flex flex-col items-center gap-3 rounded-lg p-10 text-center">
              <CheckCircle2 className="h-12 w-12 text-emerald-500" aria-hidden />
              <h2 className="font-display text-xl font-bold">{t("reception.successTitle")}</h2>
              <p className="text-sm text-[rgb(var(--text-muted))]">
                {t("reception.successText", { ticket })}
              </p>
              <code className="mt-2 rounded bg-brand-50 px-4 py-2 font-mono text-lg font-bold text-brand-700">
                {ticket}
              </code>
              <Button variant="outline" size="sm" onClick={() => setTicket(null)}>
                {t("reception.submit")}
              </Button>
            </div>
          ) : (
            <form onSubmit={submit} className="surface space-y-4 rounded-lg p-6" noValidate>
              {serverError && (
                <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{serverError}</p>
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium">
                    {t("reception.fullName")} <span className="text-red-500">*</span>
                  </span>
                  <input
                    className={inputClass}
                    value={form.full_name}
                    onChange={set("full_name")}
                    aria-invalid={Boolean(errors.full_name)}
                  />
                  {errors.full_name && <span className="mt-1 block text-xs text-red-600">{errors.full_name}</span>}
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium">{t("reception.phone")}</span>
                  <input
                    className={inputClass}
                    value={form.phone}
                    onChange={set("phone")}
                    placeholder="+998 __ ___ __ __"
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium">{t("reception.email")}</span>
                  <input
                    className={inputClass}
                    value={form.email}
                    onChange={set("email")}
                    type="email"
                    aria-invalid={Boolean(errors.email)}
                  />
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium">{t("reception.region")}</span>
                  <select className={inputClass} value={form.region_code} onChange={set("region_code")}>
                    <option value="">{t("reception.selectRegion")}</option>
                    {regions?.map((region) => (
                      <option key={region.code} value={region.code}>
                        {region.name}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block sm:col-span-2">
                  <span className="mb-1.5 block text-sm font-medium">{t("reception.member")}</span>
                  <select className={inputClass} value={form.member_id} onChange={set("member_id")}>
                    <option value="">{t("reception.memberAny")}</option>
                    {(members ?? []).map((member) => (
                      <option key={member.id} value={member.id}>
                        {member.full_name}
                        {member.region_name ? " — " + member.region_name : ""}
                      </option>
                    ))}
                  </select>
                  <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">
                    {t("reception.memberHint")}
                  </span>
                </label>
              </div>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">
                  {t("reception.subject")} <span className="text-red-500">*</span>
                </span>
                <input
                  className={inputClass}
                  value={form.subject}
                  onChange={set("subject")}
                  aria-invalid={Boolean(errors.subject)}
                />
                {errors.subject && <span className="mt-1 block text-xs text-red-600">{errors.subject}</span>}
              </label>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">
                  {t("reception.message")} <span className="text-red-500">*</span>
                </span>
                <textarea
                  className="min-h-[160px] w-full rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-3 text-sm outline-none transition-colors focus:border-brand-600"
                  value={form.message}
                  onChange={set("message")}
                  aria-invalid={Boolean(errors.message)}
                />
                {errors.message && <span className="mt-1 block text-xs text-red-600">{errors.message}</span>}
              </label>

              <Button type="submit" loading={sending} size="lg">
                <Send className="h-4 w-4" aria-hidden />
                {sending ? t("common.sending") : t("reception.submit")}
              </Button>
            </form>
          )}
        </div>

        <aside id="track">
          <div className="surface rounded-lg p-6">
            <h2 className="mb-3 font-display text-base font-bold">{t("reception.trackTitle")}</h2>
            <form onSubmit={track} className="space-y-3">
              <input
                className={inputClass}
                value={trackId}
                onChange={(event) => setTrackId(event.target.value)}
                placeholder={t("reception.trackPlaceholder")}
              />
              <Button type="submit" variant="outline" className="w-full">
                <Search className="h-4 w-4" aria-hidden />
                {t("reception.track")}
              </Button>
            </form>

            {trackError && <p className="mt-3 text-sm text-red-600">{trackError}</p>}

            {trackResult && (
              <dl className="mt-4 space-y-2 border-t border-[rgb(var(--border))] pt-4 text-sm">
                <div className="flex justify-between gap-3">
                  <dt className="text-[rgb(var(--text-muted))]">№</dt>
                  <dd className="font-mono font-semibold">{String(trackResult.ticket)}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-[rgb(var(--text-muted))]">Status</dt>
                  <dd className="font-semibold text-brand-600">{String(trackResult.status)}</dd>
                </div>
                {trackResult.answer ? (
                  <div className="pt-2">
                    <dt className="mb-1 text-[rgb(var(--text-muted))]">Javob</dt>
                    <dd className="rounded bg-[rgb(var(--surface-muted))] p-3">{String(trackResult.answer)}</dd>
                  </div>
                ) : null}
              </dl>
            )}
          </div>
        </aside>
      </div>
    </Container>
  );
}
