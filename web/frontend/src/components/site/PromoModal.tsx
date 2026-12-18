/** Birinchi tashrifda chiqadigan e'lon oynasi (admin paneldan boshqariladi). */
import { useQuery } from "@tanstack/react-query";
import { ExternalLink, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { publicApi } from "@/lib/api";
import { mediaUrl } from "@/lib/utils";

const STORAGE_KEY = "fo_promo_seen";

function seenRecently(id: number, frequencyDays: number): boolean {
  if (frequencyDays === 0) return false; // har safar ko'rsatiladi
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}") as Record<string, number>;
    const last = raw[String(id)];
    if (!last) return false;
    return Date.now() - last < frequencyDays * 24 * 60 * 60 * 1000;
  } catch {
    return false;
  }
}

function markSeen(id: number) {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}") as Record<string, number>;
    raw[String(id)] = Date.now();
    localStorage.setItem(STORAGE_KEY, JSON.stringify(raw));
  } catch {
    /* localStorage bloklangan bo'lsa ham oyna ishlashda davom etadi */
  }
}

export function PromoModal() {
  const { t } = useTranslation();
  const lang = useLang();
  const [open, setOpen] = useState(false);

  const { data } = useQuery({
    queryKey: ["promo", lang],
    queryFn: () => publicApi.promo(lang),
    staleTime: 10 * 60 * 1000,
    retry: false,
  });

  useEffect(() => {
    if (!data || seenRecently(data.id, data.frequency_days)) return;

    const timer = window.setTimeout(() => setOpen(true), (data.delay_seconds ?? 2) * 1000);
    return () => window.clearTimeout(timer);
  }, [data]);

  useEffect(() => {
    if (!open) return;
    const onEsc = (event: KeyboardEvent) => event.key === "Escape" && close();
    document.addEventListener("keydown", onEsc);
    return () => document.removeEventListener("keydown", onEsc);
  });

  const close = () => {
    if (data) markSeen(data.id);
    setOpen(false);
  };

  if (!open || !data) return null;

  const image = mediaUrl(data.image);

  return (
    <div className="fixed inset-0 z-[90] flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={close} aria-hidden />

      <div
        role="dialog"
        aria-modal="true"
        aria-label={data.title ?? ""}
        className="relative w-full max-w-md overflow-hidden rounded-xl bg-[rgb(var(--surface))] shadow-pop animate-fade-up"
      >
        <button
          type="button"
          onClick={close}
          className="absolute right-3 top-3 z-10 flex h-8 w-8 items-center justify-center rounded-full bg-black/20 text-white backdrop-blur transition-colors hover:bg-black/40"
          aria-label={t("common.close")}
        >
          <X className="h-4 w-4" aria-hidden />
        </button>

        {image ? (
          <img src={image} alt="" className="h-44 w-full object-cover" />
        ) : (
          <div className="h-28 w-full bg-gradient-to-br from-brand-700 via-brand-600 to-brand-500" />
        )}

        <div className="p-6 text-center">
          <h2 className="font-display text-lg font-extrabold leading-snug">{data.title}</h2>
          {data.body && (
            <p className="mt-2 text-sm leading-relaxed text-[rgb(var(--text-muted))]">{data.body}</p>
          )}

          <div className="mt-5 flex flex-col gap-2">
            {data.button_url && (
              <a
                href={data.button_url}
                target="_blank"
                rel="noreferrer noopener"
                onClick={close}
                className="inline-flex h-11 items-center justify-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
              >
                {data.button_text ?? t("common.more")}
                <ExternalLink className="h-4 w-4" aria-hidden />
              </a>
            )}

            <button
              type="button"
              onClick={close}
              className="text-sm font-medium text-[rgb(var(--text-muted))] hover:text-brand-600"
            >
              {t("site.promo.later")}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
