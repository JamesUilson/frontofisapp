import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Loader2, PartyPopper, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { awardData } from "@/components/cabinet/AwardCertificatesSection";
import { awardsApi } from "@/lib/api";
import { DEFAULT_AWARD_TEMPLATE, renderAwardCertificate } from "@/lib/awardCertificate";
import type { TopAwardItem } from "@/types/admin";

const CONFETTI_COLORS = ["#c49a3c", "#e8c97a", "#14215c", "#3b82f6", "#10b981", "#f43f5e"];


/**
 * «Oyning eng faol koordinatori» — kabinetga kirganda animatsiya bilan
 * chiqadigan sertifikat. Ko'rilmagan sertifikat bo'lsa o'zi ochiladi,
 * bildirishnomadagi havola (`/cabinet?award=ID`) orqali qayta ochish mumkin.
 */
export function AwardCelebration() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [params, setParams] = useSearchParams();
  const [image, setImage] = useState<string | null>(null);
  const [dismissed, setDismissed] = useState<number[]>([]);

  const { data } = useQuery({ queryKey: ["my-awards"], queryFn: awardsApi.mine, staleTime: 60_000 });

  const requested = Number(params.get("award") || 0);
  const award: TopAwardItem | undefined = useMemo(() => {
    const list = data ?? [];
    if (requested) return list.find((item) => item.id === requested);
    return list.find((item) => !item.seen && !dismissed.includes(item.id));
  }, [data, requested, dismissed]);

  // Sertifikat rasmini tayyorlaymiz
  useEffect(() => {
    let cancelled = false;
    setImage(null);
    if (!award) return;
    void renderAwardCertificate(
      awardData(award),
      // E'lon paytida «muhrlangan» matnlar — rasmiy sertifikat o'zbek tilida
      award.template ?? DEFAULT_AWARD_TEMPLATE,
    ).then((canvas) => {
      if (!cancelled) setImage(canvas.toDataURL("image/png"));
    });
    return () => {
      cancelled = true;
    };
  }, [award, t]);

  const confetti = useMemo(
    () =>
      Array.from({ length: 70 }, (_, index) => ({
        left: Math.random() * 100,
        delay: Math.random() * 2.5,
        duration: 3 + Math.random() * 3,
        size: 6 + Math.random() * 8,
        color: CONFETTI_COLORS[index % CONFETTI_COLORS.length],
        rotate: Math.random() * 360,
      })),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [award?.id],
  );

  if (!award) return null;

  const close = () => {
    setDismissed((list) => [...list, award.id]);
    if (!award.seen) {
      void awardsApi.seen(award.id).then(() => queryClient.invalidateQueries({ queryKey: ["my-awards"] }));
    }
    if (params.get("award")) {
      const next = new URLSearchParams(params);
      next.delete("award");
      setParams(next, { replace: true });
    }
  };

  const download = () => {
    if (!image) return;
    const link = document.createElement("a");
    link.href = image;
    link.download = `eng-faol-koordinator-${award.month}.png`;
    link.click();
  };

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center overflow-hidden bg-ink-900/75 p-4 backdrop-blur-sm" role="dialog" aria-modal="true">
      {/* Konfetti */}
      <div className="pointer-events-none absolute inset-0" aria-hidden>
        {confetti.map((piece, index) => (
          <span
            key={index}
            className="award-confetti absolute top-0 block rounded-sm"
            style={{
              left: `${piece.left}%`,
              width: piece.size,
              height: piece.size * 0.45,
              background: piece.color,
              animationDelay: `${piece.delay}s`,
              animationDuration: `${piece.duration}s`,
              transform: `rotate(${piece.rotate}deg)`,
            }}
          />
        ))}
      </div>

      <div className="relative w-full max-w-4xl">
        <button
          type="button"
          onClick={close}
          className="absolute -top-2 right-0 z-10 rounded-full bg-white/15 p-2 text-white transition-colors hover:bg-white/25 sm:-right-2"
          aria-label={t("common.close")}
        >
          <X className="h-5 w-5" aria-hidden />
        </button>

        <div className="award-title mb-4 text-center text-white">
          <p className="inline-flex items-center gap-2 font-display text-2xl font-extrabold sm:text-3xl">
            <PartyPopper className="h-7 w-7 text-gold-400" aria-hidden />
            {t("awards.congrats")}
          </p>
          <p className="mt-1 text-sm text-white/80 sm:text-base">
            {t("awards.congratsText", { month: award.month_label })}
          </p>
        </div>

        <div className="award-pop relative overflow-hidden rounded-lg shadow-2xl">
          {image ? (
            <>
              <img src={image} alt={award.template?.title ?? DEFAULT_AWARD_TEMPLATE.title} className="block h-auto w-full" />
              <span className="award-shine pointer-events-none absolute inset-0" aria-hidden />
            </>
          ) : (
            <div className="flex aspect-[2000/1414] w-full items-center justify-center bg-white">
              <Loader2 className="h-8 w-8 animate-spin text-brand-600" aria-hidden />
            </div>
          )}
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
          <button
            type="button"
            onClick={download}
            disabled={!image}
            className="inline-flex h-11 items-center gap-2 rounded-md bg-gold-500 px-5 text-sm font-semibold text-brand-900 transition-colors hover:bg-gold-400 disabled:opacity-60"
          >
            <Download className="h-4 w-4" aria-hidden />
            {t("awards.download")}
          </button>
          <button
            type="button"
            onClick={close}
            className="inline-flex h-11 items-center rounded-md border border-white/40 px-5 text-sm font-semibold text-white transition-colors hover:bg-white/10"
          >
            {t("awards.close")}
          </button>
        </div>
      </div>
    </div>
  );
}
