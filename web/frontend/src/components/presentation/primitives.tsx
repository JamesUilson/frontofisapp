/** Taqdimot uchun kichik qurilish bloklari: animatsiyali element, rasm, sanagich. */
import { createContext, useContext, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

import { cn } from "@/lib/utils";

export const ASSET = "/taqdimot/";

export interface SlideState {
  /** Slayd hozir ekranda */
  active: boolean;
}

export const SlideContext = createContext<SlideState>({ active: false });

export const useSlide = () => useContext(SlideContext);

type Variant = "up" | "down" | "left" | "right" | "zoom" | "pop" | "blur" | "fade" | "tilt" | "line" | "vline";

/** Slayd faollashganda kechikish bilan paydo bo'ladigan element */
export function A({
  v = "up",
  d = 0,
  className,
  style,
  children,
  as: Tag = "div",
}: {
  v?: Variant;
  /** Kechikish, ms */
  d?: number;
  className?: string;
  style?: CSSProperties;
  children?: ReactNode;
  as?: "div" | "span" | "p" | "h1" | "h2" | "h3" | "li" | "ul";
}) {
  return (
    <Tag className={cn("pz-in", `pz-${v}`, className)} style={{ ...style, ["--d" as string]: `${d}ms` }}>
      {children}
    </Tag>
  );
}

/** Shaffof fonli rasmlar — WebP bo'lmasa PNG, qolganlari JPG ko'rinishida beriladi */
const TRANSPARENT = new Set(["kids", "ideas", "growth", "globe", "goal", "hand-green", "hand-blue", "hand-red", "logo"]);

/** WebP'ni ko'rsata olmaydigan eski brauzerlar uchun zaxira fayl */
export function fallbackOf(src: string): string {
  const base = src.replace(/\.webp$/, "");
  return `${base}.${TRANSPARENT.has(base.replace(/^t\//, "")) ? "png" : "jpg"}`;
}

let webpCheck: Promise<boolean> | null = null;

/** Brauzer WebP'ni ochadimi (bir marta tekshiriladi) */
export function supportsWebp(): Promise<boolean> {
  if (!webpCheck) {
    webpCheck = new Promise((resolve) => {
      const probe = new Image();
      probe.onload = () => resolve(probe.width > 0);
      probe.onerror = () => resolve(false);
      probe.src = "data:image/webp;base64,UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA==";
    });
  }
  return webpCheck;
}

const preloaded = new Map<string, Promise<void>>();

/**
 * Rasmlarni oldindan yuklab, xotirada ochib qo'yadi — slayd ochilganda
 * rasm darhol tayyor bo'ladi. Keyingi chaqiruvlarda kesh ishlatiladi.
 */
export function preloadAssets(names: string[]): Promise<void> {
  return supportsWebp().then((webp) =>
    Promise.all(
      names.map((name) => {
        const url = ASSET + (webp ? name : fallbackOf(name));
        let job = preloaded.get(url);
        if (!job) {
          job = new Promise<void>((resolve) => {
            const image = new Image();
            image.decoding = "async";
            image.onload = () => {
              if (image.decode) image.decode().then(() => resolve(), () => resolve());
              else resolve();
            };
            image.onerror = () => resolve();
            image.src = url;
          });
          preloaded.set(url, job);
        }
        return job;
      }),
    ).then(() => undefined),
  );
}

/** Rasm: WebP, eski brauzerlarda JPG/PNG */
export function Img({
  src,
  alt = "",
  className,
  style,
}: {
  src: string;
  alt?: string;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <picture>
      <source srcSet={ASSET + src} type="image/webp" />
      <img
        src={ASSET + fallbackOf(src)}
        alt={alt}
        draggable={false}
        decoding="async"
        className={cn("select-none", className)}
        style={style}
      />
    </picture>
  );
}

const nf = (value: number) => value.toLocaleString("ru-RU").replace(/ /g, " ");

/** Slayd ochilganda 0 dan berilgan songacha sanaydi */
export function Count({ to, d = 300, duration = 1800, suffix = "" }: { to: number; d?: number; duration?: number; suffix?: string }) {
  const { active } = useSlide();
  const [value, setValue] = useState(0);
  const frame = useRef<number>();

  useEffect(() => {
    if (!active) {
      // Slayd yopilib bo'lgach (o'tish animatsiyasidan keyin) nolga qaytadi
      const reset = window.setTimeout(() => setValue(0), 900);
      return () => window.clearTimeout(reset);
    }
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setValue(to);
      return;
    }
    let start = 0;
    setValue(0);
    const timer = window.setTimeout(() => {
      const tick = (now: number) => {
        if (!start) start = now;
        const progress = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - progress, 4);
        setValue(Math.round(to * eased));
        if (progress < 1) frame.current = requestAnimationFrame(tick);
      };
      frame.current = requestAnimationFrame(tick);
    }, d);
    return () => {
      window.clearTimeout(timer);
      if (frame.current) cancelAnimationFrame(frame.current);
    };
  }, [active, to, d, duration]);

  return (
    <span className="tabular-nums">
      {nf(value)}
      {suffix}
    </span>
  );
}

/** Slayd yuqorisidagi kichik belgi (bo'lim nomi) */
export function Kicker({ children, dark = false, d = 0, color }: { children: ReactNode; dark?: boolean; d?: number; color?: string }) {
  return (
    <A v="left" d={d} className="flex items-center gap-3">
      <span className="h-[3px] w-10 rounded-full" style={{ background: color ?? (dark ? "#7cc0ff" : "#2f86eb") }} />
      <span
        className={cn("text-[17px] font-bold uppercase tracking-[0.28em]", dark ? "text-white/70" : "text-[#2f86eb]")}
        style={color ? { color } : undefined}
      >
        {children}
      </span>
    </A>
  );
}
