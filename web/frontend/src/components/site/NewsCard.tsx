import { CalendarDays, Eye, FileText, Heart } from "lucide-react";
import { Link } from "react-router-dom";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { cn, formatDate, mediaUrl } from "@/lib/utils";
import type { NewsItem } from "@/types/api";

interface Props {
  item: NewsItem;
  variant?: "card" | "row" | "compact";
  className?: string;
}

function Cover({ item, className }: { item: NewsItem; className?: string }) {
  const src = mediaUrl(item.cover_image);
  return (
    <div className={cn("relative overflow-hidden bg-brand-50", className)}>
      {src ? (
        <img
          src={src}
          alt=""
          loading="lazy"
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
        />
      ) : (
        <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-brand-600 to-brand-400">
          <span className="font-display text-3xl font-black text-white/25">FO</span>
        </div>
      )}
    </div>
  );
}

export function NewsCard({ item, variant = "card", className }: Props) {
  const lang = useLang();
  const date = formatDate(item.published_at, lang);

  if (variant === "compact") {
    return (
      <Link
        to={`/news/${item.slug}`}
        className={cn(
          "group flex gap-3 border-b border-[rgb(var(--border))] py-3 last:border-0",
          className,
        )}
      >
        <Cover item={item} className="h-16 w-20 shrink-0 rounded" />
        <span className="min-w-0">
          <span className="line-clamp-2 text-sm font-medium leading-snug text-[rgb(var(--text))] transition-colors group-hover:text-brand-600">
            {item.title}
          </span>
          <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">{date}</span>
        </span>
      </Link>
    );
  }

  if (variant === "row") {
    return (
      <Link
        to={`/news/${item.slug}`}
        className={cn(
          "surface group flex gap-4 overflow-hidden rounded-lg p-3 transition-shadow hover:shadow-card",
          className,
        )}
      >
        <Cover item={item} className="h-28 w-40 shrink-0 rounded-md sm:h-32 sm:w-52" />
        <span className="flex min-w-0 flex-col justify-center">
          <span className="mb-1 inline-flex items-center gap-1 text-xs text-[rgb(var(--text-muted))]">
            <CalendarDays className="h-3.5 w-3.5" aria-hidden />
            {date}
          </span>
          <span className="line-clamp-2 font-display text-base font-bold leading-snug text-[rgb(var(--text))] transition-colors group-hover:text-brand-600">
            {item.title}
          </span>
          {item.excerpt && (
            <span className="mt-1 line-clamp-2 hidden text-sm text-[rgb(var(--text-muted))] sm:block">
              {item.excerpt}
            </span>
          )}
        </span>
      </Link>
    );
  }

  return (
    <Link
      to={`/news/${item.slug}`}
      className={cn(
        "surface group flex flex-col overflow-hidden rounded-lg transition-all hover:-translate-y-0.5 hover:shadow-card",
        className,
      )}
    >
      <Cover item={item} className="h-44" />
      <span className="flex flex-1 flex-col p-4">
        <span className="mb-2 flex items-center gap-3 text-xs text-[rgb(var(--text-muted))]">
          <span className="inline-flex items-center gap-1">
            <CalendarDays className="h-3.5 w-3.5" aria-hidden />
            {date}
          </span>
          {item.views > 0 && (
            <span className="inline-flex items-center gap-1">
              <Eye className="h-3.5 w-3.5" aria-hidden />
              {item.views}
            </span>
          )}
          {item.likes > 0 && (
            <span className="inline-flex items-center gap-1">
              <Heart className="h-3.5 w-3.5" aria-hidden />
              {item.likes}
            </span>
          )}
          {item.has_file && (
            <span className="inline-flex items-center gap-1 text-brand-600" title="PDF">
              <FileText className="h-3.5 w-3.5" aria-hidden />
            </span>
          )}
        </span>
        <span className="line-clamp-3 font-display text-[15px] font-bold leading-snug text-[rgb(var(--text))] transition-colors group-hover:text-brand-600">
          {item.title}
        </span>
        {item.excerpt && (
          <span className="mt-2 line-clamp-2 text-sm text-[rgb(var(--text-muted))]">
            {item.excerpt}
          </span>
        )}
      </span>
    </Link>
  );
}
