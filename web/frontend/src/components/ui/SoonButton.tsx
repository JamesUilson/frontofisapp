/**
 * Hali ishlamaydigan (tayyorlanayotgan) tugma: bosilmaydi, ustiga kelinganda
 * «Tez kunda» yozuvi chiqadi.
 */
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";

export function SoonButton({
  children,
  className,
  variant = "outline",
}: {
  children: ReactNode;
  className?: string;
  variant?: "primary" | "outline";
}) {
  const { t } = useTranslation();
  return (
    <span className="group relative inline-flex">
      <button
        type="button"
        aria-disabled="true"
        onClick={(event) => event.preventDefault()}
        className={cn(
          "inline-flex h-9 cursor-not-allowed items-center gap-2 rounded-md px-3 text-sm font-medium opacity-60",
          variant === "primary" ? "bg-brand-600 text-white" : "border border-[rgb(var(--border))] text-[rgb(var(--text))]",
          className,
        )}
      >
        {children}
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute -top-9 left-1/2 z-20 -translate-x-1/2 whitespace-nowrap rounded-md bg-ink-900 px-2.5 py-1 text-xs font-semibold text-white opacity-0 shadow-pop transition group-hover:opacity-100 group-focus-within:opacity-100"
      >
        ⏳ {t("common.comingSoon")}
      </span>
    </span>
  );
}
