/** Foydali havolalar — logotipli kartalar va gorizontal karusel. */
import { ChevronLeft, ChevronRight, ExternalLink } from "lucide-react";
import { useRef } from "react";

import { mediaUrl } from "@/lib/utils";
import type { UsefulLink } from "@/types/api";

function hostOf(url: string) {
  try {
    return `www.${new URL(url).hostname.replace(/^www\./, "")}`;
  } catch {
    return url;
  }
}

export function UsefulLinks({ links }: { links: UsefulLink[] }) {
  const scroller = useRef<HTMLDivElement>(null);

  if (!links.length) return null;

  const scroll = (direction: 1 | -1) => {
    scroller.current?.scrollBy({ left: direction * 320, behavior: "smooth" });
  };

  return (
    <div className="relative">
      <div className="absolute -top-14 right-0 hidden gap-2 sm:flex">
        {([-1, 1] as const).map((direction) => (
          <button
            key={direction}
            type="button"
            onClick={() => scroll(direction)}
            className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-600 text-white transition-colors hover:bg-brand-700"
            aria-label={direction === -1 ? "Oldingi" : "Keyingi"}
          >
            {direction === -1 ? (
              <ChevronLeft className="h-4 w-4" aria-hidden />
            ) : (
              <ChevronRight className="h-4 w-4" aria-hidden />
            )}
          </button>
        ))}
      </div>

      <div ref={scroller} className="no-scrollbar flex gap-4 overflow-x-auto scroll-smooth pb-2">
        {links.map((link) => {
          const image = mediaUrl(link.image);
          return (
            <a
              key={link.id}
              href={link.url}
              target="_blank"
              rel="noreferrer noopener"
              className="group flex w-[240px] shrink-0 flex-col items-center rounded-lg bg-[rgb(var(--surface-muted))] p-5 text-center transition-all hover:-translate-y-0.5 hover:bg-[rgb(var(--surface))] hover:shadow-card"
            >
              <span className="flex h-24 w-full items-center justify-center">
                {image ? (
                  <img src={image} alt="" loading="lazy" className="max-h-20 max-w-[150px] object-contain" />
                ) : (
                  <span className="flex h-16 w-16 items-center justify-center rounded-full bg-brand-600/10 text-brand-600">
                    <ExternalLink className="h-7 w-7" aria-hidden />
                  </span>
                )}
              </span>

              <span className="mt-4 line-clamp-3 min-h-[3.6rem] text-sm font-medium leading-snug text-[rgb(var(--text))]">
                {link.title}
              </span>

              <span className="mt-3 text-sm font-medium text-brand-600 group-hover:underline">
                {hostOf(link.url)}
              </span>
            </a>
          );
        })}
      </div>
    </div>
  );
}
