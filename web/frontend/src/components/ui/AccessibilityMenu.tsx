import { Eye, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { useUiStore, type FontScale, type ThemeMode } from "@/store/ui";
import { cn } from "@/lib/utils";

const FONT_OPTIONS: { value: FontScale; label: string; size: string }[] = [
  { value: "normal", label: "a11y.normal", size: "text-xs" },
  { value: "large", label: "a11y.large", size: "text-sm" },
  { value: "xlarge", label: "a11y.xlarge", size: "text-base" },
];

const THEME_OPTIONS: { value: ThemeMode; label: string; swatch: string }[] = [
  { value: "normal", label: "a11y.themeNormal", swatch: "bg-white border-slate-300" },
  { value: "contrast", label: "a11y.themeContrast", swatch: "bg-black border-yellow-400" },
  { value: "sepia", label: "a11y.themeSepia", swatch: "bg-[#faf4e7] border-[#e0d2b8]" },
];

export function AccessibilityMenu() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const { fontScale, theme, setFontScale, setTheme, reset, apply } = useUiStore();

  useEffect(() => {
    apply();
  }, [apply]);

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    const onEsc = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onEsc);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onEsc);
    };
  }, []);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="inline-flex items-center gap-1.5 rounded px-2 py-1 text-xs font-medium transition-colors hover:bg-white/10"
        aria-haspopup="dialog"
        aria-expanded={open}
        title={t("a11y.title")}
      >
        <Eye className="h-3.5 w-3.5" aria-hidden />
        <span className="hidden sm:inline">{t("a11y.title")}</span>
      </button>

      {open && (
        <div
          role="dialog"
          aria-label={t("a11y.title")}
          className="absolute right-0 z-50 mt-1 w-64 rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4 text-[rgb(var(--text))] shadow-pop"
        >
          <p className="mb-2 text-xs font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]">
            {t("a11y.fontSize")}
          </p>
          <div className="mb-4 grid grid-cols-3 gap-1.5">
            {FONT_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={() => setFontScale(option.value)}
                className={cn(
                  "flex h-10 flex-col items-center justify-center rounded border border-[rgb(var(--border))] transition-colors hover:border-brand-600",
                  fontScale === option.value && "border-brand-600 bg-brand-50 text-brand-700",
                )}
                aria-pressed={fontScale === option.value}
              >
                <span className={cn("font-bold leading-none", option.size)}>A</span>
                <span className="mt-0.5 text-[9px] leading-none opacity-70">{t(option.label)}</span>
              </button>
            ))}
          </div>

          <p className="mb-2 text-xs font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]">
            {t("a11y.theme")}
          </p>
          <div className="mb-4 space-y-1">
            {THEME_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={() => setTheme(option.value)}
                className={cn(
                  "flex w-full items-center gap-2 rounded border border-transparent px-2 py-1.5 text-sm transition-colors hover:bg-brand-50",
                  theme === option.value && "border-brand-600 bg-brand-50 font-semibold",
                )}
                aria-pressed={theme === option.value}
              >
                <span className={cn("h-4 w-4 rounded-full border-2", option.swatch)} aria-hidden />
                {t(option.label)}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={reset}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600 hover:underline"
          >
            <RotateCcw className="h-3 w-3" aria-hidden />
            {t("a11y.reset")}
          </button>
        </div>
      )}
    </div>
  );
}
