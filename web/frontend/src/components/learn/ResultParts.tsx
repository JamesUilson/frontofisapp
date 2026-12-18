/** Natija ekranlari uchun animatsion qismlar: nurlar, sanagich, yulduzlar, foiz halqasi. */
import { useEffect, useState, type ReactNode } from "react";

import { play } from "@/lib/learnSound";
import { cn } from "@/lib/utils";

import { Icon3D } from "./Icon3D";

/** 0 dan qiymatgacha silliq sanash */
export function useCountUp(target: number, duration = 1100, delay = 0, from = 0) {
  const [value, setValue] = useState(from);
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setValue(target);
      return;
    }
    let raf = 0;
    const timer = window.setTimeout(() => {
      const start = performance.now();
      const tick = (now: number) => {
        const p = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - p, 3);
        setValue(Math.round(from + (target - from) * eased));
        if (p < 1) raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
    }, delay);
    return () => {
      window.clearTimeout(timer);
      cancelAnimationFrame(raf);
    };
  }, [target, duration, delay, from]);
  return value;
}

/** Aylanuvchi nurlar ustidagi qahramon (maskot yoki ikonka) */
export function Hero({ children, color = "rgba(255, 210, 90, 0.38)", size = 300 }: { children: ReactNode; color?: string; size?: number }) {
  return (
    <div className="relative flex items-center justify-center" style={{ width: size, height: size * 0.82 }}>
      <div className="learn-rays" style={{ ["--ray" as string]: color, width: size, height: size, top: -size * 0.09 }} aria-hidden />
      <div className="absolute inset-[18%] rounded-full bg-white/70 blur-2xl" aria-hidden />
      <div className="relative">{children}</div>
    </div>
  );
}

/** Uchta yulduz — birin-ketin «tushib» keladi */
export function StarRow({ stars, start = 500 }: { stars: number; start?: number }) {
  useEffect(() => {
    const timers = [1, 2, 3]
      .filter((i) => i <= stars)
      .map((i) => window.setTimeout(() => play(i === 3 ? "combo" : "correct"), start + (i - 1) * 260 + 300));
    return () => timers.forEach((t) => window.clearTimeout(t));
  }, [stars, start]);
  return (
    <div className="flex items-end justify-center gap-2 sm:gap-3">
      {[1, 2, 3].map((i) => {
        const on = i <= stars;
        return (
          <span
            key={i}
            className={cn("learn-star-drop relative", i === 2 && "mb-3")}
            style={{ animationDelay: `${start + (i - 1) * 260}ms` }}
          >
            {on && (
              <span className="learn-burst" style={{ animationDelay: `${start + (i - 1) * 260 + 380}ms`, ["--burst" as string]: "#fbbf24" }} />
            )}
            <Icon3D name="star" size={i === 2 ? 74 : 58} className={on ? "learn-glow" : "opacity-25 grayscale"} />
          </span>
        );
      })}
    </div>
  );
}

/** Foiz halqasi (imtihon natijasi) */
export function ScoreRing({ percent, pass, passed, size = 150 }: { percent: number; pass: number; passed: boolean; size?: number }) {
  const shown = useCountUp(percent, 1300, 300);
  const r = 44;
  const c = 2 * Math.PI * r;
  const color = passed ? "#22c55e" : "#ef4444";
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90">
        <circle cx="50" cy="50" r={r} fill="none" stroke="#e2e8f0" strokeWidth="9" />
        <circle
          cx="50"
          cy="50"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - shown / 100)}
        />
        {/* O'tish chegarasi belgisi */}
        <circle
          cx="50"
          cy="50"
          r={r}
          fill="none"
          stroke="#0f172a"
          strokeOpacity="0.35"
          strokeWidth="11"
          strokeDasharray={`1.2 ${c}`}
          strokeDashoffset={-c * (pass / 100) + 0.6}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-display text-4xl font-black" style={{ color }}>
          {shown}%
        </span>
      </div>
    </div>
  );
}

/** Natija kartasi (XP, aniqlik, vaqt) — sanagich bilan */
export function StatCard({
  icon,
  label,
  value,
  suffix = "",
  prefix = "",
  format,
  tone,
  delay,
}: {
  icon: "bolt" | "target" | "flame" | "medal" | "trophy" | "star" | "clock";
  label: string;
  value: number;
  suffix?: string;
  prefix?: string;
  format?: (n: number) => string;
  tone: string;
  delay: number;
}) {
  const n = useCountUp(value, 1000, delay + 250);
  return (
    <div className="learn-rise overflow-hidden rounded-2xl border-2 text-center" style={{ animationDelay: `${delay}ms`, borderColor: tone, background: tone }}>
      <p className="px-2 py-1 text-[10px] font-black uppercase tracking-wider text-white sm:text-[11px]">{label}</p>
      <p className="flex items-center justify-center gap-1 rounded-t-xl bg-white px-1.5 py-2.5 font-display text-lg font-black text-ink-900 sm:gap-1.5 sm:px-3 sm:py-3 sm:text-xl">
        <Icon3D name={icon} size={24} shadow={false} />
        {prefix}
        {format ? format(n) : n}
        {suffix}
      </p>
    </div>
  );
}
