import { useQuery } from "@tanstack/react-query";
import {
  BadgeCheck,
  Calendar,
  Check,
  Download,
  Share2,
  ShieldCheck,
  Sparkles,
  User,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { certificateApi } from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * Sertifikat sahifasi — QR kod skanerlanganda shu yer ochiladi.
 *
 * Sertifikat sekin «ochilib» chiqadi (yorug'lik yugurishi bilan), tagida
 * yuklab olish va ulashish tugmalari turadi.
 */
export default function CertificatePage() {
  const { t } = useTranslation();
  const { code = "" } = useParams();
  const [revealed, setRevealed] = useState(false);
  const [copied, setCopied] = useState(false);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["certificate", code],
    queryFn: () => certificateApi.info(code),
    enabled: Boolean(code),
    retry: false,
  });

  useEffect(() => {
    if (!data) return;
    const timer = window.setTimeout(() => setRevealed(true), 120);
    return () => window.clearTimeout(timer);
  }, [data]);

  const share = async () => {
    const url = data?.verify_url ?? window.location.href;
    const title = `${data?.full_name ?? ""} — ${data?.title ?? t("certificate.title")}`;
    if (navigator.share) {
      try {
        await navigator.share({ title, text: title, url });
        return;
      } catch {
        /* foydalanuvchi bekor qildi */
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      /* clipboard yopiq bo'lsa — e'tiborsiz */
    }
  };

  if (isLoading) {
    return (
      <Container className="py-12">
        <Skeleton className="mx-auto aspect-[1.414/1] w-full max-w-3xl rounded-xl" />
      </Container>
    );
  }

  if (isError || !data) {
    return (
      <Container className="py-16">
        <EmptyState message={t("certificate.notFound")} />
        <div className="mt-6 text-center">
          <Link to="/verify" className="text-sm font-medium text-brand-600 hover:underline">
            {t("certificate.checkAnother")}
          </Link>
        </div>
      </Container>
    );
  }

  return (
    <Container className="py-10">
      {/* Sarlavha */}
      <div
        className={cn(
          "mx-auto max-w-3xl text-center transition-all duration-700",
          revealed ? "translate-y-0 opacity-100" : "-translate-y-3 opacity-0",
        )}
      >
        <span className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-gold-100">
          <Sparkles className="h-7 w-7 text-gold-600" aria-hidden />
        </span>
        <h1 className="section-title mb-1">{t("certificate.title")}</h1>
        <p className="inline-flex items-center gap-1.5 text-sm font-medium text-emerald-700">
          <BadgeCheck className="h-4 w-4" aria-hidden />
          {t("certificate.verified")}
        </p>
      </div>

      {/* Sertifikat — ochilish animatsiyasi bilan */}
      <div className="mx-auto mt-8 max-w-3xl [perspective:1800px]">
        <div
          className={cn(
            "relative overflow-hidden rounded-xl shadow-pop transition-all duration-1000 ease-out",
            revealed
              ? "translate-y-0 scale-100 opacity-100 [transform:rotateX(0deg)]"
              : "translate-y-6 scale-95 opacity-0 [transform:rotateX(12deg)]",
          )}
        >
          <img
            src={data.image_url}
            alt={`${data.full_name ?? ""} — ${data.title ?? ""}`}
            className="w-full bg-white object-contain"
            loading="eager"
          />
          {/* Yuzada yugurib o'tadigan yorug'lik */}
          <span
            className={cn(
              "pointer-events-none absolute inset-y-0 -left-1/3 w-1/3 skew-x-12 bg-gradient-to-r from-transparent via-white/55 to-transparent",
              revealed && "animate-shine [animation-delay:.45s]",
            )}
            aria-hidden
          />
        </div>

        {/* Tugmalar */}
        <div
          className={cn(
            "mt-5 flex flex-wrap items-center justify-center gap-3 transition-opacity delay-500 duration-700",
            revealed ? "opacity-100" : "opacity-0",
          )}
        >
          <a
            href={`${data.image_url}?download=true`}
            download={`sertifikat_${data.code}.png`}
            className="inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
          >
            <Download className="h-4 w-4" aria-hidden />
            {t("certificate.download")}
          </a>
          <button
            type="button"
            onClick={share}
            className="inline-flex h-11 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-5 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600"
          >
            {copied ? (
              <Check className="h-4 w-4 text-emerald-600" aria-hidden />
            ) : (
              <Share2 className="h-4 w-4" aria-hidden />
            )}
            {copied ? t("certificate.copied") : t("certificate.share")}
          </button>
          <Link
            to={`/verify/${data.code}`}
            className="inline-flex h-11 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-5 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600"
          >
            <ShieldCheck className="h-4 w-4" aria-hidden />
            {t("certificate.verify")}
          </Link>
        </div>

        {/* Ma'lumotlar */}
        <dl
          className={cn(
            "surface mt-6 grid gap-4 rounded-lg p-5 transition-opacity delay-700 duration-700 sm:grid-cols-2",
            revealed ? "opacity-100" : "opacity-0",
          )}
        >
          {[
            { label: t("certificate.owner"), value: data.full_name, icon: User },
            { label: t("certificate.document"), value: data.title, icon: BadgeCheck },
            { label: t("certificate.date"), value: data.date_text, icon: Calendar },
            { label: t("certificate.code"), value: data.code, icon: ShieldCheck, mono: true },
            {
              label: t("certificate.score"),
              value:
                data.percent !== null && data.percent !== undefined
                  ? `${data.score}/${data.total} · ${data.percent}%`
                  : null,
              icon: Sparkles,
            },
          ]
            .filter((row) => row.value)
            .map(({ label, value, icon: Icon, mono }) => (
              <div key={label} className="flex items-start gap-3">
                <Icon className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden />
                <div className="min-w-0">
                  <dt className="text-xs text-[rgb(var(--text-muted))]">{label}</dt>
                  <dd className={cn("font-medium", mono && "font-mono tracking-wider")}>{value}</dd>
                </div>
              </div>
            ))}
        </dl>
      </div>
    </Container>
  );
}
