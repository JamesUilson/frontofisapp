import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";

const STYLES: Record<string, string> = {
  pending: "bg-amber-50 text-amber-700 ring-amber-200",
  in_progress: "bg-blue-50 text-blue-700 ring-blue-200",
  submitted: "bg-indigo-50 text-indigo-700 ring-indigo-200",
  approved: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  rejected: "bg-red-50 text-red-700 ring-red-200",
  revision: "bg-orange-50 text-orange-700 ring-orange-200",
  overdue: "bg-red-50 text-red-700 ring-red-200",
};

export function StatusBadge({ status, className }: { status: string; className?: string }) {
  const { t } = useTranslation();
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1",
        STYLES[status] ?? "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))] ring-[rgb(var(--border))]",
        className,
      )}
    >
      {t(`status.${status}`, status)}
    </span>
  );
}

const PRIORITY_STYLES: Record<string, string> = {
  urgent: "bg-red-600 text-white",
  high: "bg-orange-500 text-white",
  medium: "bg-brand-600 text-white",
  low: "bg-slate-400 text-white",
};

export function PriorityBadge({ priority }: { priority: string }) {
  const { t } = useTranslation();
  return (
    <span
      className={cn(
        "inline-flex items-center rounded px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide",
        PRIORITY_STYLES[priority] ?? PRIORITY_STYLES.low,
      )}
    >
      {t(`priority.${priority}`, priority)}
    </span>
  );
}
