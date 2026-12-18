/**
 * Bedjik shabloni tanlovi: buklama (yo'riqnoma bilan), yo'riqnomasiz
 * (old va orqa bitta varaqda) va ikki tomonlama chop etish.
 * Har birida varaqning kichik sxemasi ko'rsatiladi.
 */
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";
import type { BadgeLayout } from "@/types/eventReg";

export const BADGE_LAYOUTS: BadgeLayout[] = ["fold", "sheet", "duplex"];

/** A4 varaq sxemasi: O — old tomon, Or — orqa tomon, Y — yo'riqnoma */
function Scheme({ layout }: { layout: BadgeLayout }) {
  const cell = "flex items-center justify-center text-[8px] font-bold";
  const front = cn(cell, "bg-brand-600 text-white");
  const back = cn(cell, "bg-brand-300 text-brand-900");
  if (layout === "duplex") {
    return (
      <span className="flex gap-1">
        {[front, back].map((tone, index) => (
          <span key={index} className="grid h-12 w-[2.1rem] grid-cols-2 grid-rows-2 gap-px rounded-sm bg-white p-px ring-1 ring-[rgb(var(--border))]">
            {Array.from({ length: 4 }).map((_, i) => (
              <span key={i} className={tone}>
                {index === 0 ? "1" : "2"}
              </span>
            ))}
          </span>
        ))}
      </span>
    );
  }
  return (
    <span className="grid h-12 w-[2.1rem] grid-cols-2 grid-rows-2 gap-px rounded-sm bg-white p-px ring-1 ring-[rgb(var(--border))]">
      <span className={back}>2</span>
      <span className={front}>1</span>
      {layout === "fold" ? (
        <span className={cn(cell, "col-span-2 bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]")}>Y</span>
      ) : (
        <>
          <span className={back}>2</span>
          <span className={front}>1</span>
        </>
      )}
    </span>
  );
}

interface Props {
  value: BadgeLayout;
  onChange: (value: BadgeLayout) => void;
  compact?: boolean;
}

export function BadgeLayoutPicker({ value, onChange, compact = false }: Props) {
  const { t } = useTranslation();
  return (
    <div role="radiogroup" className={cn("grid gap-2", compact ? "grid-cols-3" : "sm:grid-cols-3")}>
      {BADGE_LAYOUTS.map((layout) => (
        <button
          key={layout}
          type="button"
          role="radio"
          aria-checked={value === layout}
          onClick={() => onChange(layout)}
          className={cn(
            "flex items-start gap-3 rounded-lg border p-3 text-left transition-colors",
            value === layout
              ? "border-brand-600 bg-brand-50 ring-1 ring-brand-600"
              : "border-[rgb(var(--border))] hover:border-brand-400",
            compact && "items-center gap-2 p-2",
          )}
        >
          <Scheme layout={layout} />
          <span className="min-w-0">
            <span className={cn("block font-semibold", compact ? "text-xs" : "text-sm")}>{t(`badgeLayout.${layout}.title`)}</span>
            {!compact && <span className="mt-0.5 block text-xs text-[rgb(var(--text-muted))]">{t(`badgeLayout.${layout}.hint`)}</span>}
          </span>
        </button>
      ))}
    </div>
  );
}
