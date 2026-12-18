import { useQuery } from "@tanstack/react-query";
import { Download, Eye, Loader2, ShieldCheck, Trophy } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";

import { awardsApi } from "@/lib/api";
import { DEFAULT_AWARD_TEMPLATE, renderAwardCertificate, type AwardData } from "@/lib/awardCertificate";
import type { TopAwardItem } from "@/types/admin";

/** 20.10.2026 ko'rinishidagi sana */
export function formatAwardDay(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return `${String(date.getDate()).padStart(2, "0")}.${String(date.getMonth() + 1).padStart(2, "0")}.${date.getFullYear()}`;
}

/** Sertifikatga yoziladigan ma'lumotlar */
export function awardData(award: TopAwardItem): AwardData {
  return {
    fullName: award.full_name ?? award.user_id,
    region: award.region,
    monthLabel: award.month_label,
    code: award.code,
    issuedAt: formatAwardDay(award.created_at),
  };
}

/** Kichik ko'rinish uchun canvas'ni kichraytirib JPEG qiladi */
function thumbnail(source: HTMLCanvasElement, width = 800): string {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = Math.round((source.height / source.width) * width);
  const ctx = canvas.getContext("2d");
  if (!ctx) return source.toDataURL("image/jpeg", 0.85);
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/jpeg", 0.88);
}

function AwardCard({ award }: { award: TopAwardItem }) {
  const { t } = useTranslation();
  const [, setParams] = useSearchParams();
  const [preview, setPreview] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const template = award.template ?? DEFAULT_AWARD_TEMPLATE;

  useEffect(() => {
    let cancelled = false;
    void renderAwardCertificate(awardData(award), template).then((canvas) => {
      if (!cancelled) setPreview(thumbnail(canvas));
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [award.id, award.code]);

  // Animatsiyali oynani qayta ochadi (AwardCelebration ?award=ID ni kuzatadi)
  const open = () => setParams((current) => {
    const next = new URLSearchParams(current);
    next.set("award", String(award.id));
    return next;
  });

  const download = async () => {
    setDownloading(true);
    try {
      const canvas = await renderAwardCertificate(awardData(award), template);
      const link = document.createElement("a");
      link.href = canvas.toDataURL("image/png");
      link.download = `eng-faol-koordinator-${award.month}.png`;
      link.click();
    } finally {
      setDownloading(false);
    }
  };

  return (
    <li className="surface overflow-hidden rounded-lg">
      <button type="button" onClick={open} className="block w-full bg-[#fbf7ee]" aria-label={t("awards.view")}>
        {preview ? (
          <img
            src={preview}
            alt={template.category}
            className="aspect-[2000/1414] w-full object-cover transition-transform duration-500 hover:scale-[1.03]"
          />
        ) : (
          <span className="flex aspect-[2000/1414] w-full items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-gold-500" aria-hidden />
          </span>
        )}
      </button>
      <div className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="truncate font-semibold">{template.category || t("awards.badge")}</p>
            <p className="mt-0.5 text-xs text-[rgb(var(--text-muted))]">{award.month_label}</p>
            <p className="mt-0.5 font-mono text-xs text-[rgb(var(--text-muted))]">{award.code}</p>
          </div>
          <span className="shrink-0 rounded bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700">
            {t("awards.badge")}
          </span>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[rgb(var(--text-muted))]">
          <span>{formatAwardDay(award.created_at)}</span>
          <button type="button" onClick={open} className="inline-flex items-center gap-1 hover:text-brand-600">
            <Eye className="h-3.5 w-3.5" aria-hidden />
            {t("awards.view")}
          </button>
          <button
            type="button"
            onClick={() => void download()}
            disabled={downloading}
            className="inline-flex items-center gap-1 hover:text-brand-600 disabled:opacity-60"
          >
            {downloading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
            ) : (
              <Download className="h-3.5 w-3.5" aria-hidden />
            )}
            {t("certificate.download")}
          </button>
          <Link to={`/verify/${award.code}`} className="inline-flex items-center gap-1 hover:text-brand-600">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
            {t("awards.verify")}
          </Link>
        </div>
      </div>
    </li>
  );
}

/**
 * «Guvohnomam» sahifasidagi «Eng faol koordinator» sertifikatlari.
 * Animatsiya yopilgandan keyin ham shu yerda doim saqlanib turadi.
 */
export function AwardCertificatesSection() {
  const { t } = useTranslation();
  const { data } = useQuery({ queryKey: ["my-awards"], queryFn: awardsApi.mine, staleTime: 60_000 });
  const awards = data ?? [];
  if (awards.length === 0) return null;

  return (
    <section>
      <h2 className="mb-3 flex items-center gap-2 font-display text-base font-bold">
        <Trophy className="h-5 w-5 text-gold-500" aria-hidden />
        {t("awards.section")}
        <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-700">
          {awards.length}
        </span>
      </h2>
      <ul className="grid gap-4 sm:grid-cols-2">
        {awards.map((award) => (
          <AwardCard key={award.id} award={award} />
        ))}
      </ul>
    </section>
  );
}
