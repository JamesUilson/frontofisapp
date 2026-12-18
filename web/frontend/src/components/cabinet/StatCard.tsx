import type { LucideIcon } from "lucide-react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/utils";

interface Props {
  label: string;
  value: string | number;
  hint?: string;
  icon: LucideIcon;
  tone?: "brand" | "amber" | "emerald" | "red";
  to?: string;
}

const TONES = {
  brand: "bg-brand-50 text-brand-600",
  amber: "bg-amber-50 text-amber-600",
  emerald: "bg-emerald-50 text-emerald-600",
  red: "bg-red-50 text-red-600",
} as const;

export function StatCard({ label, value, hint, icon: Icon, tone = "brand", to }: Props) {
  const content = (
    <>
      <div className="flex items-start justify-between gap-3">
        <span className="text-sm text-[rgb(var(--text-muted))]">{label}</span>
        <span className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-lg", TONES[tone])}>
          <Icon className="h-4.5 w-4.5" aria-hidden />
        </span>
      </div>
      <p className="mt-2 font-display text-2xl font-extrabold leading-none">{value}</p>
      {hint && <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{hint}</p>}
    </>
  );

  const className =
    "surface block rounded-lg p-4 transition-all hover:-translate-y-0.5 hover:shadow-card";

  return to ? (
    <Link to={to} className={className}>
      {content}
    </Link>
  ) : (
    <div className={className}>{content}</div>
  );
}
