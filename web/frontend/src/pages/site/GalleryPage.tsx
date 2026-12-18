import { ExternalLink, Images, PlayCircle, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { CardSkeleton } from "@/components/ui/Skeleton";
import { useMedia } from "@/hooks/useSite";
import { embedUrl, formatDate, mediaUrl } from "@/lib/utils";
import type { MediaItem } from "@/types/api";

export default function GalleryPage({ kind = "photo" }: { kind?: "photo" | "video" }) {
  const { t } = useTranslation();
  const lang = useLang();
  const [page, setPage] = useState(1);
  const [active, setActive] = useState<MediaItem | null>(null);
  const { data, isLoading } = useMedia(kind, page);

  return (
    <Container className="py-10">
      <h1 className="section-title mb-2">
        {kind === "photo" ? t("site.gallery.title") : t("site.video.title")}
      </h1>
      <p className="mb-8 text-sm text-[rgb(var(--text-muted))]">
        {kind === "photo" ? t("site.gallery.subtitle") : t("site.video.subtitle")}
      </p>

      {isLoading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      ) : (data?.items.length ?? 0) === 0 ? (
        <EmptyState message={t("site.gallery.empty")} />
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {data?.items.map((item) => {
            const cover = mediaUrl(item.cover) ?? mediaUrl(item.images[0]);
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActive(item)}
                className="surface group overflow-hidden rounded-lg text-left transition-all hover:-translate-y-0.5 hover:shadow-card"
              >
                <span className="relative block h-44 overflow-hidden bg-brand-50">
                  {cover ? (
                    <img src={cover} alt="" loading="lazy" className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105" />
                  ) : (
                    <span className="flex h-full w-full items-center justify-center bg-gradient-to-br from-brand-600 to-brand-400 text-white/40">
                      {kind === "photo" ? <Images className="h-10 w-10" aria-hidden /> : <PlayCircle className="h-10 w-10" aria-hidden />}
                    </span>
                  )}
                  {kind === "video" && (
                    <span className="absolute inset-0 flex items-center justify-center bg-black/25">
                      <PlayCircle className="h-12 w-12 text-white" aria-hidden />
                    </span>
                  )}
                  {kind === "photo" && item.images.length > 0 && (
                    <span className="absolute bottom-2 right-2 rounded bg-black/60 px-2 py-0.5 text-xs font-semibold text-white">
                      {item.images.length}
                    </span>
                  )}
                </span>

                <span className="block p-4">
                  <span className="block text-xs text-[rgb(var(--text-muted))]">
                    {formatDate(item.published_at, lang)}
                  </span>
                  <span className="mt-1 line-clamp-2 block font-display text-sm font-bold leading-snug">
                    {item.title}
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      )}

      {(data?.pages ?? 1) > 1 && (
        <div className="mt-8 flex justify-center gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
            className="rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm disabled:opacity-40"
          >
            ←
          </button>
          <span className="px-3 py-1.5 text-sm text-[rgb(var(--text-muted))]">
            {page} / {data?.pages}
          </span>
          <button
            type="button"
            disabled={page >= (data?.pages ?? 1)}
            onClick={() => setPage(page + 1)}
            className="rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm disabled:opacity-40"
          >
            →
          </button>
        </div>
      )}

      {active && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/80 p-4">
          <button
            type="button"
            onClick={() => setActive(null)}
            className="absolute right-4 top-4 rounded-full bg-white/10 p-2 text-white hover:bg-white/20"
            aria-label={t("common.close")}
          >
            <X className="h-5 w-5" aria-hidden />
          </button>

          <div className="max-h-[88vh] w-full max-w-4xl overflow-y-auto">
            <h2 className="mb-3 font-display text-lg font-bold text-white">{active.title}</h2>

            {active.kind === "video" && active.video_url ? (
              embedUrl(active.video_url) ? (
                <div className="aspect-video w-full overflow-hidden rounded-lg bg-black">
                  <iframe
                    src={embedUrl(active.video_url) ?? ""}
                    title={active.title ?? ""}
                    className="h-full w-full"
                    referrerPolicy="strict-origin-when-cross-origin"
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; fullscreen"
                    allowFullScreen
                  />
                </div>
              ) : (
                // Havolani tanib bo'lmadi — hech bo'lmasa tashqarida ochib beramiz
                <a
                  href={active.video_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-2 rounded-md bg-white px-4 py-3 text-sm font-semibold text-ink-900"
                >
                  <ExternalLink className="h-4 w-4" aria-hidden />
                  {t("site.video.openExternal")}
                </a>
              )
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {(active.images.length ? active.images : [active.cover ?? ""]).filter(Boolean).map((image) => (
                  <img key={image} src={mediaUrl(image) ?? ""} alt="" className="w-full rounded-lg" />
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </Container>
  );
}
