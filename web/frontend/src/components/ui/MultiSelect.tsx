/** Bir nechta qiymatni tanlash mumkin bo'lgan ochiladigan ro'yxat (belgilash katakchalari bilan). */
import { Check, ChevronDown, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";

export interface MultiOption {
  value: string;
  label: string;
  /** Guruh sarlavhasi (ixtiyoriy) */
  group?: string;
}

interface Props {
  options: MultiOption[];
  value: string[];
  onChange: (next: string[]) => void;
  /** Hech narsa tanlanmaganda ko'rinadigan yozuv (masalan, «Barcha rollar») */
  placeholder: string;
  className?: string;
}

export function MultiSelect({ options, value, onChange, placeholder, className }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    const esc = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);

  const toggle = (item: string) => onChange(value.includes(item) ? value.filter((v) => v !== item) : [...value, item]);
  const selectedLabels = options.filter((o) => value.includes(o.value)).map((o) => o.label);
  const summary =
    selectedLabels.length === 0
      ? placeholder
      : selectedLabels.length <= 2
        ? selectedLabels.join(", ")
        : t("common.selectedN", { count: selectedLabels.length });

  let lastGroup: string | undefined;
  return (
    <div ref={ref} className={cn("relative", className)}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className={cn(
          "flex h-11 w-full items-center gap-2 rounded-md border bg-[rgb(var(--surface))] px-3 text-left text-sm transition",
          value.length ? "border-brand-500 ring-1 ring-brand-500/30" : "border-[rgb(var(--border))]",
        )}
        aria-haspopup="listbox"
        aria-expanded={open}
      >
        <span className={cn("min-w-0 flex-1 truncate", !value.length && "text-[rgb(var(--text-muted))]")}>{summary}</span>
        {value.length > 0 && (
          <span
            role="button"
            tabIndex={0}
            onClick={(event) => {
              event.stopPropagation();
              onChange([]);
            }}
            className="rounded p-0.5 text-[rgb(var(--text-muted))] hover:bg-[rgb(var(--surface-muted))]"
            aria-label={t("common.clear")}
          >
            <X className="h-3.5 w-3.5" />
          </span>
        )}
        <ChevronDown className={cn("h-4 w-4 shrink-0 transition", open && "rotate-180")} />
      </button>
      {open && (
        <div
          role="listbox"
          aria-multiselectable
          className="absolute z-40 mt-1 max-h-80 w-full min-w-[240px] overflow-y-auto rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1 shadow-pop"
        >
          {options.map((option) => {
            const header = option.group && option.group !== lastGroup ? option.group : null;
            lastGroup = option.group;
            const active = value.includes(option.value);
            return (
              <div key={option.value}>
                {header && (
                  <p className="px-2.5 pb-1 pt-2 text-[10px] font-bold uppercase tracking-wider text-[rgb(var(--text-muted))]">{header}</p>
                )}
                <button
                  type="button"
                  role="option"
                  aria-selected={active}
                  onClick={() => toggle(option.value)}
                  className={cn(
                    "flex w-full items-center gap-2.5 rounded px-2.5 py-2 text-left text-sm transition",
                    active ? "bg-brand-50 text-brand-800" : "hover:bg-[rgb(var(--surface-muted))]",
                  )}
                >
                  <span
                    className={cn(
                      "flex h-4 w-4 shrink-0 items-center justify-center rounded border",
                      active ? "border-brand-600 bg-brand-600 text-white" : "border-[rgb(var(--border))]",
                    )}
                  >
                    {active && <Check className="h-3 w-3" />}
                  </span>
                  {option.label}
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
