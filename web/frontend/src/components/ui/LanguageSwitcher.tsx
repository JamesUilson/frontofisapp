import { Globe } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { LANGUAGES } from "@/i18n";
import { cn } from "@/lib/utils";
import type { Lang } from "@/types/api";

export function useLang(): Lang {
  const { i18n } = useTranslation();
  const code = i18n.resolvedLanguage ?? i18n.language ?? "uz";
  return (["uz", "ru", "en"].includes(code) ? code : "uz") as Lang;
}

export function LanguageSwitcher({ className }: { className?: string }) {
  const { i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const current = useLang();

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  useEffect(() => {
    document.documentElement.lang = current;
  }, [current]);

  return (
    <div ref={ref} className={cn("relative", className)}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="inline-flex items-center gap-1.5 rounded px-2 py-1 text-xs font-semibold uppercase transition-colors hover:bg-white/10"
        aria-haspopup="listbox"
        aria-expanded={open}
      >
        <Globe className="h-3.5 w-3.5" aria-hidden />
        {LANGUAGES.find((l) => l.code === current)?.short}
      </button>

      {open && (
        <ul
          role="listbox"
          className="absolute right-0 z-50 mt-1 w-36 overflow-hidden rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] py-1 shadow-pop"
        >
          {LANGUAGES.map((lang) => (
            <li key={lang.code}>
              <button
                type="button"
                role="option"
                aria-selected={lang.code === current}
                onClick={() => {
                  void i18n.changeLanguage(lang.code);
                  setOpen(false);
                }}
                className={cn(
                  "flex w-full items-center justify-between px-3 py-2 text-left text-sm text-[rgb(var(--text))] transition-colors hover:bg-brand-50",
                  lang.code === current && "font-semibold text-brand-600",
                )}
              >
                {lang.label}
                <span className="text-[10px] font-bold uppercase opacity-60">{lang.short}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
