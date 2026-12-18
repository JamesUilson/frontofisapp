import { useMutation } from "@tanstack/react-query";
import { BadgeCheck, Download, Search, ShieldAlert, ShieldCheck, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { Container } from "@/components/ui/Container";
import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { publicApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { VerifyResult } from "@/types/cabinet";

/** Guvohnoma va sertifikatlarni ochiq tekshirish — QR kod shu sahifaga olib keladi. */
export default function VerifyPage() {
  const { t } = useTranslation();
  const { code: codeParam } = useParams();
  const [code, setCode] = useState(codeParam ?? "");
  const [result, setResult] = useState<VerifyResult | null>(null);

  const check = useMutation({
    mutationFn: (value: string) => publicApi.verify(value),
    onSuccess: (data) => setResult(data),
  });

  useEffect(() => {
    if (codeParam) {
      setCode(codeParam);
      check.mutate(codeParam);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [codeParam]);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (code.trim()) check.mutate(code.trim());
  };

  const rows = result?.valid
    ? [
        { label: t("verify.owner"), value: result.full_name },
        { label: t("verify.document"), value: result.title },
        { label: t("verify.cardId"), value: result.card_id },
        { label: t("verify.serial"), value: result.serial },
        { label: t("verify.region"), value: result.region },
        { label: t("verify.position"), value: result.position },
        {
          label: t("verify.score"),
          value:
            result.percent !== null && result.percent !== undefined
              ? `${result.score}/${result.total} · ${result.percent}%`
              : null,
        },
        { label: t("verify.issued"), value: result.issued_date },
        { label: t("verify.expires"), value: result.expires_date },
        {
          label: t("verify.issuedAt"),
          value: result.issued_at ? new Date(result.issued_at).toLocaleDateString() : null,
        },
      ].filter((row) => row.value)
    : [];

  return (
    <Container className="py-10">
      <div className="mx-auto max-w-2xl">
        <div className="mb-8 text-center">
          <span className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-brand-50">
            <ShieldCheck className="h-7 w-7 text-brand-600" aria-hidden />
          </span>
          <h1 className="section-title">{t("verify.title")}</h1>
          <p className="mt-2 text-sm text-[rgb(var(--text-muted))]">{t("verify.subtitle")}</p>
        </div>

        <form onSubmit={submit} className="surface flex flex-col gap-2 rounded-lg p-4 sm:flex-row">
          <label className="relative min-w-0 flex-1">
            <span className="sr-only">{t("verify.placeholder")}</span>
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]"
              aria-hidden
            />
            <input
              className={cn(inputClass, "pl-9 font-mono tracking-wider")}
              value={code}
              onChange={(event) => setCode(event.target.value)}
              placeholder={t("verify.placeholder")}
            />
          </label>
          <button
            type="submit"
            disabled={check.isPending}
            className="h-11 shrink-0 rounded-md bg-brand-600 px-6 text-sm font-semibold text-white transition-colors hover:bg-brand-700 disabled:opacity-60"
          >
            {t("verify.check")}
          </button>
        </form>

        {check.isPending && <Skeleton className="mt-5 h-48" />}

        {result && !check.isPending && (
          <div
            className={cn(
              "surface mt-5 overflow-hidden rounded-lg",
              result.valid ? "border-emerald-200" : "border-rose-200",
            )}
          >
            <div
              className={cn(
                "flex items-center gap-3 px-5 py-4",
                result.valid ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800",
              )}
            >
              {result.valid ? (
                <BadgeCheck className="h-6 w-6 shrink-0" aria-hidden />
              ) : (
                <ShieldAlert className="h-6 w-6 shrink-0" aria-hidden />
              )}
              <div>
                <p className="font-display text-base font-bold">
                  {result.valid ? t("verify.validTitle") : t("verify.invalidTitle")}
                </p>
                <p className="text-sm">
                  {result.valid
                    ? t(`verify.kind.${result.kind ?? "card"}`)
                    : t("verify.invalidHint")}
                </p>
              </div>
            </div>

            {result.valid && result.image_url && (
              <div className="border-b border-[rgb(var(--border))] bg-white p-4">
                <img
                  src={result.image_url}
                  alt={result.full_name ?? ""}
                  className="mx-auto w-full max-w-xl rounded-lg shadow-card animate-fade-up"
                />
                <div className="mt-4 flex flex-wrap items-center justify-center gap-3">
                  <a
                    href={`${result.image_url}?download=true`}
                    download={`sertifikat_${result.code ?? code}.png`}
                    className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    <Download className="h-4 w-4" aria-hidden />
                    {t("certificate.download")}
                  </a>
                  <Link
                    to={`/certificates/${result.code ?? code}`}
                    className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium hover:border-brand-600 hover:text-brand-600"
                  >
                    <Sparkles className="h-4 w-4" aria-hidden />
                    {t("certificate.open")}
                  </Link>
                </div>
              </div>
            )}

            {result.valid && (result.limited || result.note) && (
              <p className="border-b border-amber-200 bg-amber-50 px-5 py-3 text-sm text-amber-800">
                {result.limited ? t("verify.limited") : result.note}
              </p>
            )}

            {result.valid && (
              <dl className="divide-y divide-[rgb(var(--border))]">
                {rows.map((row) => (
                  <div key={row.label} className="flex flex-wrap gap-2 px-5 py-3">
                    <dt className="w-40 shrink-0 text-sm text-[rgb(var(--text-muted))]">{row.label}</dt>
                    <dd className="min-w-0 flex-1 font-medium">{row.value}</dd>
                  </div>
                ))}
              </dl>
            )}
          </div>
        )}

        <p className="mt-6 text-center text-xs text-[rgb(var(--text-muted))]">{t("verify.note")}</p>
      </div>
    </Container>
  );
}
