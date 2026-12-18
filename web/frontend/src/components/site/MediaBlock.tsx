/** Mediateka bloki — foto albomlar va videolar. */
import { Images, PlayCircle } from "lucide-react";
import { Link } from "react-router-dom";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { formatDate, mediaUrl } from "@/lib/utils";
import type { MediaItem } from "@/types/api";

export function MediaBlock({ photos, videos }: { photos: MediaItem[]; videos: MediaItem[] }) {
  const items = [...videos.slice(0, 2), ...photos.slice(0, 4)].slice(0, 6);
  if (!items.length) return null;

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {items.map((item) => (
        <MediaCard key={`${item.kind}-${item.id}`} item={item} />
      ))}
    </div>
  );
}

function MediaCard({ item }: { item: MediaItem }) {
  const lang = useLang();
  const cover = mediaUrl(item.cover) ?? mediaUrl(item.images?.[0]);

  return (
    <Link
      to={item.kind === "video" ? "/video" : "/gallery"}
      className="group relative block h-48 overflow-hidden rounded-lg bg-brand-800"
    >
      {cover ? (
        <img
          src={cover}
          alt=""
          loading="lazy"
          className="h-full w-full object-cover opacity-85 transition-transform duration-500 group-hover:scale-105"
        />
      ) : (
        <span className="flex h-full w-full items-center justify-center bg-gradient-to-br from-brand-700 to-brand-500" />
      )}

      <span className="absolute inset-0 bg-gradient-to-t from-brand-900/90 via-brand-900/30 to-transparent" />

      <span className="absolute left-3 top-3 inline-flex items-center gap-1.5 rounded bg-white/15 px-2 py-1 text-[11px] font-semibold uppercase text-white backdrop-blur">
        {item.kind === "video" ? (
          <PlayCircle className="h-3.5 w-3.5" aria-hidden />
        ) : (
          <Images className="h-3.5 w-3.5" aria-hidden />
        )}
        {item.kind === "video" ? "Video" : "Foto"}
        {item.kind === "photo" && item.images?.length > 0 && ` · ${item.images.length}`}
      </span>

      <span className="absolute inset-x-0 bottom-0 p-4">
        <span className="block text-[11px] text-white/70">{formatDate(item.published_at, lang)}</span>
        <span className="mt-0.5 line-clamp-2 block text-sm font-bold leading-snug text-white">{item.title}</span>
      </span>
    </Link>
  );
}
