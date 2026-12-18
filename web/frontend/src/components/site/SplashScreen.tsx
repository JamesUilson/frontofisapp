/** Sayt ochilganda ko'rsatiladigan logotipli yuklanish ekrani. */
import { useEffect, useState } from "react";

import { cn } from "@/lib/utils";

const MIN_DURATION = 700;

export function SplashScreen({ ready, siteName }: { ready: boolean; siteName?: string | null }) {
  const [visible, setVisible] = useState(true);
  const [fading, setFading] = useState(false);

  useEffect(() => {
    if (!ready) return;

    const start = Number(sessionStorage.getItem("fo_splash_start") ?? Date.now());
    const elapsed = Date.now() - start;
    const wait = Math.max(0, MIN_DURATION - elapsed);

    const fadeTimer = window.setTimeout(() => setFading(true), wait);
    const hideTimer = window.setTimeout(() => setVisible(false), wait + 350);

    return () => {
      window.clearTimeout(fadeTimer);
      window.clearTimeout(hideTimer);
    };
  }, [ready]);

  useEffect(() => {
    if (!sessionStorage.getItem("fo_splash_start")) {
      sessionStorage.setItem("fo_splash_start", String(Date.now()));
    }
  }, []);

  if (!visible) return null;

  return (
    <div
      className={cn(
        "fixed inset-0 z-[100] flex flex-col items-center justify-center bg-brand-800 transition-opacity duration-300",
        fading ? "opacity-0" : "opacity-100",
      )}
      role="status"
      aria-live="polite"
    >
      <div className="relative flex h-28 w-28 items-center justify-center">
        <span className="absolute inset-0 animate-ping rounded-full bg-white/10" aria-hidden />
        <span className="absolute inset-0 rounded-full border-2 border-white/15" aria-hidden />
        <span
          className="absolute inset-0 animate-spin rounded-full border-2 border-transparent border-t-gold-500"
          style={{ animationDuration: "1.1s" }}
          aria-hidden
        />
        <img
          src="/static/images/logo.png"
          alt=""
          className="h-16 w-16 object-contain"
          onError={(event) => {
            (event.currentTarget as HTMLImageElement).style.display = "none";
          }}
        />
      </div>

      <p className="mt-6 max-w-xs text-center font-display text-sm font-bold uppercase tracking-wide text-white">
        {siteName ?? "Yoshlar Front-Ofislari"}
      </p>

      <div className="mt-4 h-1 w-40 overflow-hidden rounded-full bg-white/15">
        <span className="block h-full w-1/3 animate-[marquee_1.2s_ease-in-out_infinite] rounded-full bg-gold-500" />
      </div>
    </div>
  );
}
