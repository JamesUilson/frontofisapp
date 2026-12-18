/**
 * «Arizam holati» — tadbirga topshirilgan arizani ariza raqami va telefon
 * orqali tekshirish; tasdiqlangan bo'lsa bedjikni yuklab olish.
 */
import { useMutation } from "@tanstack/react-query";
import {
  BadgeCheck,
  CalendarDays,
  CheckCircle2,
  Clock,
  Download,
  History,
  MapPin,
  Printer,
  Search,
  Trash2,
  XCircle,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { inputClass } from "@/components/ui/Field";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { blobErrorMessage, errorMessage, eventRegApi } from "@/lib/api";
import {
  forgetApplication,
  rememberApplication,
  rememberedApplications,
  STATUS_TONE,
  type RememberedApplication,
} from "@/lib/eventReg";
import { cn } from "@/lib/utils";
import type { RegApplicationPublic } from "@/types/eventReg";

export default function EventStatusPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const [params] = useSearchParams();
  const [code, setCode] = useState(params.get("code") ?? "");
  const [phone, setPhone] = useState("+998 ");
  const [result, setResult] = useState<RegApplicationPublic | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<RememberedApplication[]>([]);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    const list = rememberedApplications();
    setSaved(list);
    const fromUrl = params.get("code");
    const match = list.find((item) => item.code === fromUrl?.toUpperCase());
    if (match) {
      setCode(match.code);
      setPhone(match.phone);
      lookup.mutate({ code: match.code, phone: match.phone });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const lookup = useMutation({
    mutationFn: (values: { code: string; phone: string }) => eventRegApi.lookup(values.code.trim(), values.phone.trim(), lang),
    onSuccess: (data, values) => {
      setResult(data);
      setError(null);
      rememberApplication({ code: data.code, phone: values.phone.trim(), eventTitle: data.event.title });
      setSaved(rememberedApplications());
    },
    onError: (err) => {
      setResult(null);
      setError(errorMessage(err));
    },
  });

  const download = async () => {
    if (!result) return;
    setDownloading(true);
    try {
      await eventRegApi.publicBadge(result.code, phone.trim(), `bedjik-${result.badge_id ?? result.code}.pdf`);
    } catch (err) {
      setError(await blobErrorMessage(err));
    } finally {
      setDownloading(false);
    }
  };

  const StatusIcon = result?.status === "approved" ? CheckCircle2 : result?.status === "rejected" ? XCircle : Clock;

  return (
    <Container className="max-w-2xl space-y-6 py-10">
      <div className="text-center">
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50">
          <BadgeCheck className="h-7 w-7 text-brand-600" aria-hidden />
        </span>
        <h1 className="mt-4 font-display text-2xl font-extrabold">{t("eventReg.statusTitle")}</h1>
        <p className="mx-auto mt-2 max-w-md text-sm text-[rgb(var(--text-muted))]">{t("eventReg.statusSubtitle")}</p>
      </div>

      <form
        className="surface grid gap-4 rounded-2xl p-5 sm:grid-cols-[1fr_1fr_auto] sm:items-end sm:p-6"
        onSubmit={(event) => {
          event.preventDefault();
          if (code.trim().length < 4 || phone.replace(/\D/g, "").length < 9) {
            setError(t("eventReg.statusFill"));
            return;
          }
          lookup.mutate({ code, phone });
        }}
      >
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">{t("eventReg.yourCode")}</span>
          <input
            className={cn(inputClass, "font-mono uppercase tracking-widest")}
            value={code}
            maxLength={16}
            placeholder="A7K3M9"
            onChange={(event) => setCode(event.target.value.toUpperCase())}
          />
        </label>
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">{t("eventReg.phone")}</span>
          <input className={inputClass} inputMode="tel" value={phone} onChange={(event) => setPhone(event.target.value)} />
        </label>
        <Button type="submit" loading={lookup.isPending} className="h-11">
          <Search className="h-4 w-4" aria-hidden />
          {t("eventReg.check")}
        </Button>
      </form>

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {result && (
        <section className="surface animate-fade-up overflow-hidden rounded-2xl">
          <div className={cn("flex items-center gap-3 px-5 py-4 ring-1 ring-inset", STATUS_TONE[result.status])}>
            <StatusIcon className="h-6 w-6 shrink-0" aria-hidden />
            <div>
              <p className="font-display text-base font-bold">{t(`eventReg.status.${result.status}`)}</p>
              <p className="text-xs opacity-80">{t(`eventReg.statusHint.${result.status}`)}</p>
            </div>
          </div>
          <div className="space-y-3 p-5">
            <p className="font-display text-lg font-bold">{result.event.title}</p>
            <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-[rgb(var(--text-muted))]">
              <span className="inline-flex items-center gap-1.5">
                <CalendarDays className="h-4 w-4" aria-hidden />
                {result.event.date_text}
              </span>
              {result.event.location && (
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="h-4 w-4" aria-hidden />
                  {result.event.location}
                </span>
              )}
            </div>
            <dl className="grid gap-3 rounded-xl bg-[rgb(var(--surface-muted))] p-4 text-sm sm:grid-cols-3">
              <div>
                <dt className="text-xs text-[rgb(var(--text-muted))]">{t("eventReg.applicant")}</dt>
                <dd className="font-semibold">{result.full_name}</dd>
              </div>
              <div>
                <dt className="text-xs text-[rgb(var(--text-muted))]">{t("eventReg.yourCode")}</dt>
                <dd className="font-mono font-semibold tracking-widest">{result.code}</dd>
              </div>
              {result.badge_id && (
                <div>
                  <dt className="text-xs text-[rgb(var(--text-muted))]">{t("eventReg.badgeId")}</dt>
                  <dd className="font-display font-extrabold text-brand-700">{result.badge_id}</dd>
                </div>
              )}
            </dl>
            {result.reject_reason && (
              <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">
                <b>{t("eventReg.reason")}:</b> {result.reject_reason}
              </p>
            )}
            {result.badge_available && (
              <div className="rounded-xl border border-brand-100 bg-brand-50 p-4">
                <Button size="lg" className="w-full" onClick={() => void download()} loading={downloading}>
                  <Download className="h-4 w-4" aria-hidden />
                  {t("eventReg.downloadBadge")}
                </Button>
                <p className="mt-3 flex items-start gap-2 text-xs leading-relaxed text-brand-800">
                  <Printer className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                  {t("eventReg.printHint")}
                </p>
              </div>
            )}
          </div>
        </section>
      )}

      {saved.length > 0 && (
        <section className="surface rounded-2xl p-5">
          <h2 className="flex items-center gap-2 text-sm font-bold">
            <History className="h-4 w-4 text-brand-600" aria-hidden />
            {t("eventReg.savedTitle")}
          </h2>
          <ul className="mt-3 divide-y divide-[rgb(var(--border))]">
            {saved.map((item) => (
              <li key={item.code} className="flex items-center gap-3 py-2.5">
                <button
                  type="button"
                  className="min-w-0 flex-1 text-left hover:text-brand-600"
                  onClick={() => {
                    setCode(item.code);
                    setPhone(item.phone);
                    lookup.mutate({ code: item.code, phone: item.phone });
                  }}
                >
                  <span className="block truncate text-sm font-medium">{item.eventTitle ?? item.code}</span>
                  <span className="font-mono text-xs tracking-widest text-[rgb(var(--text-muted))]">{item.code}</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    forgetApplication(item.code);
                    setSaved(rememberedApplications());
                  }}
                  className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                  aria-label={t("eventReg.forget")}
                  title={t("eventReg.forget")}
                >
                  <Trash2 className="h-4 w-4" aria-hidden />
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="text-center text-sm">
        <Link to="/events" className="font-semibold text-brand-600 hover:underline">
          {t("eventReg.backToEvents")}
        </Link>
      </p>
    </Container>
  );
}
