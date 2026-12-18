/** Tanlangan yozuvlar ustidagi suzuvchi amallar paneli (Telegram uslubida). */
import { Loader2, X } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";

export interface BulkAction {
  key: string;
  label: string;
  icon?: ReactNode;
  tone?: "default" | "danger";
  confirm?: string;
}

interface Props {
  count: number;
  total?: number;
  actions: BulkAction[];
  loading?: boolean;
  onAction: (key: string) => void;
  onClear: () => void;
  onSelectAll?: () => void;
}

export function BulkBar({ count, total, actions, loading, onAction, onClear, onSelectAll }: Props) {
  const { t } = useTranslation();
  if (count === 0) return null;

  // Panel ekran pastiga qotiriladi (ro'yxat qancha uzun bo'lmasin, tugmalar doim
  // ko'rinib turadi). `sticky` ishlamaydi: asosiy blokda overflow-x yashirilgan.
  // Pastdagi bo'sh joy oxirgi qatorlar panel ostida qolib ketmasligi uchun.
  return (
    <>
      <div aria-hidden className="h-24" />
      <div className="pointer-events-none fixed inset-x-0 bottom-0 z-40 px-3 pb-[max(1rem,env(safe-area-inset-bottom))] lg:left-64">
      <div className="pointer-events-auto mx-auto flex w-full max-w-3xl flex-wrap items-center gap-2 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-2.5 shadow-pop">
        <button
          type="button"
          onClick={onClear}
          className="rounded-md p-1.5 text-[rgb(var(--text-muted))] transition-colors hover:bg-[rgb(var(--surface-muted))]"
          aria-label={t("common.close")}
        >
          <X className="h-4 w-4" aria-hidden />
        </button>

        <span className="text-sm font-semibold">
          {t("admin.bulk.selected", { count })}
          {total !== undefined && count < total && onSelectAll && (
            <button
              type="button"
              onClick={onSelectAll}
              className="ml-2 text-xs font-medium text-brand-600 hover:underline"
            >
              {t("admin.bulk.selectAll", { count: total })}
            </button>
          )}
        </span>

        <span className="flex-1" />

        {loading && <Loader2 className="h-4 w-4 animate-spin text-brand-600" aria-hidden />}

        {actions.map((action) => (
          <button
            key={action.key}
            type="button"
            disabled={loading}
            onClick={() => {
              if (action.confirm && !window.confirm(action.confirm)) return;
              onAction(action.key);
            }}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-sm font-medium transition-colors disabled:opacity-50",
              action.tone === "danger"
                ? "border-red-200 text-red-600 hover:bg-red-50"
                : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
            )}
          >
            {action.icon}
            {action.label}
          </button>
        ))}
      </div>
      </div>
    </>
  );
}
