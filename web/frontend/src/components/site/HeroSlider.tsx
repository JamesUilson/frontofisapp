import { ChevronLeft, ChevronRight, Pause, Play } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { cn, mediaUrl } from "@/lib/utils";
import type { Slide } from "@/types/api";

const INTERVAL = 7000;

export function HeroSlider({ slides }: { slides: Slide[] }) {
  const { t } = useTranslation();
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(true);
  const timer = useRef<number>();

  const total = slides.length;
  const go = useCallback((next: number) => setIndex(((next % total) + total) % total), [total]);

  useEffect(() => {
    if (!playing || total < 2) return;
    timer.current = window.setTimeout(() => go(index + 1), INTERVAL);
    return () => window.clearTimeout(timer.current);
  }, [index, playing, total, go]);

  if (!total) {
    return (
      <div className="relative h-[320px] overflow-hidden rounded-lg bg-gradient-to-br from-brand-700 to-brand-500 lg:h-[440px]" />
    );
  }

  const slide = slides[index];

  return (
    <section
      className="group relative h-[340px] overflow-hidden rounded-lg bg-brand-800 lg:h-[460px]"
      aria-roledescription="carousel"
      aria-label={t("home.heroBadge")}
      onKeyDown={(event) => {
        if (event.key === "ArrowRight") go(index + 1);
        if (event.key === "ArrowLeft") go(index - 1);
      }}
      tabIndex={0}
    >
      {slides.map((item, i) => {
        const src = mediaUrl(item.image);
        return (
          <div
            key={item.id}
            className={cn(
              "absolute inset-0 transition-opacity duration-700",
              i === index ? "opacity-100" : "pointer-events-none opacity-0",
            )}
            aria-hidden={i !== index}
          >
            {src ? (
              <img
                src={src}
                alt=""
                className="h-full w-full object-cover"
                loading={i === 0 ? "eager" : "lazy"}
                onError={(event) => {
                  (event.currentTarget as HTMLImageElement).style.opacity = "0";
                }}
              />
            ) : (
              <div className="h-full w-full bg-gradient-to-br from-brand-700 via-brand-600 to-brand-500" />
            )}
            <div className="absolute inset-0 bg-gradient-to-r from-brand-900/90 via-brand-900/60 to-brand-900/10" />
          </div>
        );
      })}

      <div className="relative flex h-full flex-col justify-end p-6 sm:p-8 lg:p-12">
        <span className="mb-3 inline-flex w-fit items-center rounded bg-gold-500 px-2.5 py-1 text-[11px] font-bold uppercase tracking-wider text-brand-900">
          {t("home.heroBadge")}
        </span>
        <h1 key={slide.id} className="max-w-3xl text-balance font-display text-2xl font-extrabold leading-tight text-white animate-fade-up sm:text-3xl lg:text-[2.6rem]">
          {slide.title}
        </h1>
        {slide.subtitle && (
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-white/85 sm:text-base">
            {slide.subtitle}
          </p>
        )}
        {slide.link && (
          <Link
            to={slide.link}
            className="mt-6 inline-flex w-fit items-center gap-2 rounded-md bg-white px-5 py-2.5 text-sm font-semibold text-brand-700 transition-colors hover:bg-gold-500 hover:text-brand-900"
          >
            {slide.button_text ?? t("common.more")}
            <ChevronRight className="h-4 w-4" aria-hidden />
          </Link>
        )}
      </div>

      {total > 1 && (
        <>
          <button
            type="button"
            onClick={() => go(index - 1)}
            className="absolute left-3 top-1/2 hidden h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full bg-black/30 text-white opacity-0 backdrop-blur transition hover:bg-black/50 group-hover:opacity-100 focus:opacity-100 sm:flex"
            aria-label="Oldingi"
          >
            <ChevronLeft className="h-5 w-5" aria-hidden />
          </button>
          <button
            type="button"
            onClick={() => go(index + 1)}
            className="absolute right-3 top-1/2 hidden h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full bg-black/30 text-white opacity-0 backdrop-blur transition hover:bg-black/50 group-hover:opacity-100 focus:opacity-100 sm:flex"
            aria-label="Keyingi"
          >
            <ChevronRight className="h-5 w-5" aria-hidden />
          </button>

          <div className="absolute bottom-4 right-4 flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPlaying((value) => !value)}
              className="flex h-7 w-7 items-center justify-center rounded-full bg-black/30 text-white backdrop-blur transition hover:bg-black/50"
              aria-label={playing ? "Pauza" : "Davom etish"}
            >
              {playing ? <Pause className="h-3 w-3" aria-hidden /> : <Play className="h-3 w-3" aria-hidden />}
            </button>
            <div className="flex gap-1.5">
              {slides.map((item, i) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => go(i)}
                  className={cn(
                    "h-1.5 rounded-full transition-all",
                    i === index ? "w-7 bg-gold-500" : "w-3 bg-white/50 hover:bg-white/80",
                  )}
                  aria-label={`${i + 1}-slayd`}
                  aria-current={i === index}
                />
              ))}
            </div>
          </div>
        </>
      )}
    </section>
  );
}
