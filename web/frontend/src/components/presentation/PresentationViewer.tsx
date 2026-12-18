/**
 * Sayt ichidagi taqdimot ko'rsatkichi — to'liq ekranli oyna.
 *
 * Boshqaruv: ← → / Probel / PageUp-PageDown, Home/End, F — to'liq ekran,
 * G — barcha slaydlar, P — avtoijro, Esc — yopish. Telefonda suring.
 */
import {
  ChevronLeft,
  ChevronRight,
  LayoutGrid,
  Loader2,
  Maximize,
  Minimize,
  Pause,
  Play,
  RotateCw,
  X,
} from "lucide-react";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";

import "./presentation.css";
import { Img, preloadAssets, SlideContext } from "./primitives";
import { SLIDES } from "./slides";

const W = 1600;
const H = 900;
const AUTOPLAY_MS = 9000;
/** Birinchi slayd rasmlarini kutishning eng uzoq vaqti */
const FIRST_LOAD_MAX_MS = 2500;

/**
 * CSS `zoom` bo'lsa sahna shu bilan kichraytiriladi: brauzer slaydni ekrandagi
 * haqiqiy o'lchamda chizadi (transform scale'dagidek 1600×900 da emas) —
 * Safari'da xotira kam sarflanadi va oq ekran bo'lib qolmaydi.
 */
const USE_ZOOM = typeof CSS !== "undefined" && typeof CSS.supports === "function" && CSS.supports("zoom", "0.5");

interface Props {
  start?: number;
  onClose: () => void;
  onChange?: (index: number) => void;
}

export default function PresentationViewer({ start = 0, onClose, onChange }: Props) {
  const { t } = useTranslation();
  const total = SLIDES.length;
  const rootRef = useRef<HTMLDivElement>(null);
  const areaRef = useRef<HTMLDivElement>(null);

  const [index, setIndex] = useState(() => Math.min(Math.max(start, 0), total - 1));
  const [leaving, setLeaving] = useState<number | null>(null);
  const [back, setBack] = useState(false);
  const [scale, setScale] = useState(0.5);
  const [overview, setOverview] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const [rotateHint, setRotateHint] = useState(false);
  const [ready, setReady] = useState(false);

  // Birinchi slayd rasmlari tayyor bo'lgach animatsiya boshlanadi
  useEffect(() => {
    let finished = false;
    const finish = () => {
      if (finished) return;
      finished = true;
      setReady(true);
    };
    const timer = window.setTimeout(finish, FIRST_LOAD_MAX_MS);
    void preloadAssets(SLIDES[index].assets).then(finish);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Keyingi va oldingi slaydlar rasmlari oldindan yuklanadi
  useEffect(() => {
    if (!ready) return;
    const ids = [index + 1, index - 1, index + 2].filter((item) => item >= 0 && item < total);
    void ids.reduce<Promise<void>>((chain, item) => chain.then(() => preloadAssets(SLIDES[item].assets)), Promise.resolve());
  }, [index, ready, total]);

  // ------------------------------------------------------------ o'tish
  const indexRef = useRef(index);
  indexRef.current = index;
  const go = useCallback(
    (next: number) => {
      const target = Math.min(Math.max(next, 0), total - 1);
      const current = indexRef.current;
      if (target === current) return;
      setBack(target < current);
      setLeaving(current);
      setIndex(target);
    },
    [total],
  );
  const next = useCallback(() => go(index + 1), [go, index]);
  const prev = useCallback(() => go(index - 1), [go, index]);

  useEffect(() => {
    onChange?.(index);
    const timer = window.setTimeout(() => setLeaving(null), 900);
    return () => window.clearTimeout(timer);
  }, [index, onChange]);

  // Avtoijro — oxirgi slaydda to'xtaydi
  useEffect(() => {
    if (!playing || overview) return;
    if (index >= total - 1) {
      setPlaying(false);
      return;
    }
    const timer = window.setTimeout(() => go(index + 1), AUTOPLAY_MS);
    return () => window.clearTimeout(timer);
  }, [playing, overview, index, total, go]);

  // ------------------------------------------------------- o'lchamlash
  useLayoutEffect(() => {
    const area = areaRef.current;
    if (!area) return;
    const update = () => {
      const { width, height } = area.getBoundingClientRect();
      setScale(Math.min(width / W, height / H));
      setRotateHint(window.innerWidth < 640 && window.innerHeight > window.innerWidth);
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(area);
    return () => observer.disconnect();
  }, []);

  // ------------------------------------------- sahifa aylanishini to'xtatish
  useEffect(() => {
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    rootRef.current?.focus();
    return () => {
      document.body.style.overflow = previous;
    };
  }, []);

  // ------------------------------------------------------ to'liq ekran
  const toggleFullscreen = useCallback(() => {
    const root = rootRef.current;
    if (!root) return;
    if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
    else if (root.requestFullscreen) void root.requestFullscreen().catch(() => undefined);
  }, []);
  useEffect(() => {
    const sync = () => setFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", sync);
    return () => document.removeEventListener("fullscreenchange", sync);
  }, []);
  const canFullscreen = typeof document !== "undefined" && Boolean(document.fullscreenEnabled);

  const close = useCallback(() => {
    if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
    onClose();
  }, [onClose]);

  // ------------------------------------------------------- klaviatura
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      switch (event.key) {
        case "ArrowRight":
        case "PageDown":
        case " ":
        case "Enter":
          event.preventDefault();
          if (!overview) next();
          break;
        case "ArrowLeft":
        case "PageUp":
        case "Backspace":
          event.preventDefault();
          if (!overview) prev();
          break;
        case "Home":
          go(0);
          break;
        case "End":
          go(total - 1);
          break;
        case "Escape":
          if (overview) setOverview(false);
          else if (!document.fullscreenElement) close();
          break;
        case "f":
        case "F":
          toggleFullscreen();
          break;
        case "g":
        case "G":
          setOverview((value) => !value);
          break;
        case "p":
        case "P":
          setPlaying((value) => !value);
          break;
        default:
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [next, prev, go, total, overview, close, toggleFullscreen]);

  // ------------------------------------------------- surish va bosish
  const pointer = useRef<{ x: number; y: number; time: number } | null>(null);
  const onPointerDown = (event: React.PointerEvent) => {
    pointer.current = { x: event.clientX, y: event.clientY, time: Date.now() };
  };
  const onPointerUp = (event: React.PointerEvent) => {
    const startPoint = pointer.current;
    pointer.current = null;
    if (!startPoint) return;
    const dx = event.clientX - startPoint.x;
    const dy = event.clientY - startPoint.y;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) {
      if (dx < 0) next();
      else prev();
      return;
    }
    // Oddiy bosish: chap uchdan biri — orqaga, qolgani — oldinga
    if (Math.abs(dx) < 8 && Math.abs(dy) < 8 && Date.now() - startPoint.time < 400) {
      const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
      if (event.clientX - rect.left < rect.width * 0.3) prev();
      else next();
    }
  };

  const current = SLIDES[index];
  const progress = ((index + 1) / total) * 100;

  return (
    <div
      ref={rootRef}
      tabIndex={-1}
      role="dialog"
      aria-modal="true"
      aria-label={t("presentation.title")}
      className={cn("pz-root pz-open fixed inset-0 z-[90] flex flex-col bg-[#030714] text-white outline-none", fullscreen && "pz-fs")}
      style={{
        backgroundImage:
          "radial-gradient(900px 500px at 15% 0%, rgba(47,134,235,0.22), transparent 60%), radial-gradient(800px 500px at 100% 100%, rgba(34,179,91,0.14), transparent 60%)",
      }}
    >
      {/* Yuqori: progress va sarlavha */}
      <div className="relative h-1 w-full bg-white/10">
        <div
          className="h-full bg-gradient-to-r from-[#2f86eb] to-[#22b35b] transition-[width] duration-700 ease-out"
          style={{ width: `${progress}%` }}
        />
        {playing && (
          <div
            key={`auto-${index}`}
            className="absolute inset-x-0 top-0 h-full origin-left bg-white/40"
            style={{ animation: `pz-line ${AUTOPLAY_MS}ms linear both` }}
          />
        )}
      </div>
      {!fullscreen && (
        <header className="flex items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
          <div className="min-w-0">
            <p className="truncate text-[11px] font-semibold uppercase tracking-[0.2em] text-white/45">{t("presentation.title")}</p>
            <p key={current.id} className="animate-fade-in truncate font-display text-sm font-bold sm:text-base">
              {current.title}
            </p>
          </div>
          <button type="button" onClick={close} className="pz-btn" aria-label={t("common.close")} title={`${t("common.close")} (Esc)`}>
            <X className="h-5 w-5" aria-hidden />
          </button>
        </header>
      )}

      {/* Sahna */}
      <div
        ref={areaRef}
        className={cn(
          "pz-stage-wrap relative flex min-h-0 flex-1 items-center justify-center overflow-hidden",
          fullscreen ? "m-0" : "mx-2 mb-1 sm:mx-6",
        )}
      >
        {!ready && <Loader2 className="absolute h-9 w-9 animate-spin text-white/60" aria-hidden />}
        <div
          className={cn("pz-stage touch-pan-y", back && "pz-back", !ready && "invisible")}
          style={USE_ZOOM ? { zoom: scale } : { transform: `scale(${scale})` }}
          onPointerDown={onPointerDown}
          onPointerUp={onPointerUp}
        >
          {SLIDES.map((slide, slideIndex) => {
            if (!ready) return null;
            const active = slideIndex === index;
            // Faqat joriy, qo'shni va chiqib ketayotgan slayd chiziladi — xotira tejaladi
            if (Math.abs(slideIndex - index) > 1 && slideIndex !== leaving) return null;
            return (
              <section
                key={slide.id}
                className={cn("pz-slide", active && "is-active", slideIndex === leaving && !active && "is-leaving")}
                aria-hidden={!active}
                aria-roledescription="slide"
                aria-label={`${slideIndex + 1} / ${total}: ${slide.title}`}
              >
                <SlideContext.Provider value={{ active }}>{slide.render()}</SlideContext.Provider>
              </section>
            );
          })}
        </div>

        {/* Yon tugmalar (katta ekranda) */}
        <button
          type="button"
          onClick={prev}
          disabled={index === 0}
          className="absolute left-2 top-1/2 hidden h-12 w-12 -translate-y-1/2 items-center justify-center rounded-full bg-black/35 text-white backdrop-blur transition hover:bg-black/55 disabled:opacity-0 lg:flex"
          aria-label={t("presentation.prev")}
        >
          <ChevronLeft className="h-6 w-6" aria-hidden />
        </button>
        <button
          type="button"
          onClick={next}
          disabled={index === total - 1}
          className="absolute right-2 top-1/2 hidden h-12 w-12 -translate-y-1/2 items-center justify-center rounded-full bg-black/35 text-white backdrop-blur transition hover:bg-black/55 disabled:opacity-0 lg:flex"
          aria-label={t("presentation.next")}
        >
          <ChevronRight className="h-6 w-6" aria-hidden />
        </button>
      </div>

      {/* Pastki boshqaruv */}
      <footer
        className={cn(
          "flex items-center justify-between gap-2 px-3 py-2 sm:px-6",
          fullscreen && "absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/70 to-transparent opacity-0 transition-opacity duration-300 hover:opacity-100 focus-within:opacity-100",
        )}
      >
        <div className="flex items-center gap-1">
          <button
            type="button"
            className="pz-btn"
            onClick={() => setPlaying((value) => !value)}
            aria-pressed={playing}
            aria-label={playing ? t("presentation.pause") : t("presentation.play")}
            title={`${playing ? t("presentation.pause") : t("presentation.play")} (P)`}
          >
            {playing ? <Pause className="h-5 w-5" aria-hidden /> : <Play className="h-5 w-5" aria-hidden />}
            <span className="hidden text-sm font-medium sm:inline">{playing ? t("presentation.pause") : t("presentation.play")}</span>
          </button>
        </div>

        <div className="flex items-center gap-1 sm:gap-3">
          <button type="button" className="pz-btn" onClick={prev} disabled={index === 0} aria-label={t("presentation.prev")}>
            <ChevronLeft className="h-5 w-5" aria-hidden />
          </button>
          {/* Nuqtalar */}
          <div className="hidden items-center gap-1.5 md:flex">
            {SLIDES.map((slide, slideIndex) => (
              <button
                key={slide.id}
                type="button"
                onClick={() => go(slideIndex)}
                className={cn(
                  "h-2 rounded-full transition-all duration-300",
                  slideIndex === index ? "w-7 bg-white" : "w-2 bg-white/30 hover:bg-white/60",
                )}
                aria-label={`${slideIndex + 1}. ${slide.title}`}
                aria-current={slideIndex === index}
              />
            ))}
          </div>
          <span className="min-w-[64px] text-center font-display text-sm font-bold tabular-nums md:hidden">
            {index + 1} / {total}
          </span>
          <button type="button" className="pz-btn" onClick={next} disabled={index === total - 1} aria-label={t("presentation.next")}>
            <ChevronRight className="h-5 w-5" aria-hidden />
          </button>
        </div>

        <div className="flex items-center gap-1">
          <span className="mr-1 hidden font-display text-sm font-bold tabular-nums text-white/60 md:inline">
            {String(index + 1).padStart(2, "0")} / {String(total).padStart(2, "0")}
          </span>
          <button
            type="button"
            className="pz-btn"
            onClick={() => setOverview(true)}
            aria-label={t("presentation.overview")}
            title={`${t("presentation.overview")} (G)`}
          >
            <LayoutGrid className="h-5 w-5" aria-hidden />
          </button>
          {canFullscreen && (
            <button
              type="button"
              className="pz-btn"
              onClick={toggleFullscreen}
              aria-label={t("presentation.fullscreen")}
              title={`${t("presentation.fullscreen")} (F)`}
            >
              {fullscreen ? <Minimize className="h-5 w-5" aria-hidden /> : <Maximize className="h-5 w-5" aria-hidden />}
            </button>
          )}
          {fullscreen && (
            <button type="button" onClick={close} className="pz-btn" aria-label={t("common.close")}>
              <X className="h-5 w-5" aria-hidden />
            </button>
          )}
        </div>
      </footer>

      {/* Barcha slaydlar */}
      {overview && (
        <div className="pz-open absolute inset-0 z-20 overflow-y-auto bg-[#030714]/95 p-4 backdrop-blur-md sm:p-8">
          <div className="mx-auto max-w-6xl">
            <div className="mb-5 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold sm:text-xl">{t("presentation.overview")}</h2>
              <button type="button" className="pz-btn" onClick={() => setOverview(false)} aria-label={t("common.close")}>
                <X className="h-5 w-5" aria-hidden />
              </button>
            </div>
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4">
              {SLIDES.map((slide, slideIndex) => (
                <li key={slide.id} className="animate-fade-up" style={{ animationDelay: `${slideIndex * 30}ms` }}>
                  <button
                    type="button"
                    onClick={() => {
                      go(slideIndex);
                      setOverview(false);
                    }}
                    className={cn(
                      "group block w-full overflow-hidden rounded-xl text-left ring-2 transition",
                      slideIndex === index ? "ring-[#2f86eb]" : "ring-white/10 hover:ring-white/40",
                    )}
                  >
                    <span
                      className={cn(
                        "relative flex aspect-video items-center justify-center overflow-hidden",
                        slide.dark ? "bg-gradient-to-br from-[#071233] to-[#0f2463]" : "bg-[#f7f9fd]",
                      )}
                    >
                      <Img
                        src={`t/${slide.thumb}`}
                        className={cn(
                          "transition-transform duration-500 group-hover:scale-105",
                          slide.thumb.startsWith("p") || slide.thumb.startsWith("c")
                            ? "h-full w-full object-cover opacity-80"
                            : "h-3/4 w-3/4 object-contain",
                        )}
                      />
                      <span className="absolute left-2 top-2 rounded-md bg-black/55 px-2 py-0.5 font-display text-xs font-bold tabular-nums">
                        {String(slideIndex + 1).padStart(2, "0")}
                      </span>
                    </span>
                    <span className="block truncate bg-white/5 px-3 py-2 text-sm font-semibold">{slide.title}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Telefon tik holatda — burish maslahati */}
      {rotateHint && (
        <button
          type="button"
          onClick={() => setRotateHint(false)}
          className="absolute inset-x-4 bottom-20 z-10 flex items-center gap-3 rounded-xl bg-white/10 px-4 py-3 text-left text-sm backdrop-blur"
        >
          <RotateCw className="h-5 w-5 shrink-0 text-[#7cc0ff]" aria-hidden />
          <span>{t("presentation.rotate")}</span>
        </button>
      )}
    </div>
  );
}
