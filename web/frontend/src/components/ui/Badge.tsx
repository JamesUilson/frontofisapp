import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

const TONES = {
  brand: "bg-brand-600/10 text-brand-700",
  gold: "bg-gold-500/15 text-gold-600",
  gray: "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
  danger: "bg-red-50 text-red-700",
  success: "bg-emerald-50 text-emerald-700",
  white: "bg-white/15 text-white backdrop-blur",
} as const;

export function Badge({
  children,
  tone = "brand",
  className,
}: {
  children: ReactNode;
  tone?: keyof typeof TONES;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs font-semibold uppercase tracking-wide",
        TONES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
