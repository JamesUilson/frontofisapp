/**
 * Volontyorlar arizalari — tadbirlar ro'yxati va ro'yxatdan o'tish holati.
 * Tadbirni tanlab sozlamalar, savollar, arizalar va bedjiklarga o'tiladi.
 */
import { useQuery } from "@tanstack/react-query";
import { CalendarDays, ChevronRight, IdCard, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { eventRegApi } from "@/lib/api";
import { cn } from "@/lib/utils";

type Filter = "all" | "active" | "none";

export default function EventRegistrationsPage() {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const overview = useQuery({ queryKey: ["event-reg-overview"], queryFn: eventRegApi.overview });

  const rows = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return (overview.data ?? []).filter((row) => {
      if (needle && !(row.title ?? "").toLowerCase().includes(needle)) return false;
      if (filter === "active") return row.has_form;
      if (filter === "none") return !row.has_form;
      return true;
    });
  }, [overview.data, query, filter]);

  const pending = (overview.data ?? []).reduce((sum, row) => sum + (row.counts.pending ?? 0), 0);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("eventRegAdmin.title")}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("eventRegAdmin.subtitle")}</p>
      </div>

      {pending > 0 && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm font-medium text-amber-900">
          {t("eventRegAdmin.pendingTotal", { count: pending })}
        </p>
      )}

      <div className="flex flex-col gap-3 sm:flex-row">
        <label className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
          <input
            className={cn(inputClass, "pl-9")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("common.search")}
          />
        </label>
        <div className="inline-flex rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1">
          {(["all", "active", "none"] as const).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => setFilter(key)}
              aria-pressed={filter === key}
              className={cn(
                "rounded px-3 py-1.5 text-sm font-medium transition-colors",
                filter === key ? "bg-brand-600 text-white" : "hover:text-brand-600",
              )}
            >
              {t(`eventRegAdmin.filter.${key}`)}
            </button>
          ))}
        </div>
      </div>

      {overview.isLoading ? (
        <Skeleton className="h-80" />
      ) : rows.length === 0 ? (
        <p className="surface rounded-lg px-4 py-12 text-center text-sm text-[rgb(var(--text-muted))]">{t("eventRegAdmin.empty")}</p>
      ) : (
        <ul className="surface divide-y divide-[rgb(var(--border))] overflow-hidden rounded-lg">
          {rows.map((row) => {
            const date = new Date(row.starts_at);
            return (
              <li key={row.event_id}>
                <Link
                  to={`/admin/event-registrations/${row.event_id}`}
                  className="flex items-center gap-4 px-4 py-3.5 transition-colors hover:bg-[rgb(var(--surface-muted))]"
                >
                  <span className="flex h-12 w-12 shrink-0 flex-col items-center justify-center rounded-lg bg-brand-50 text-brand-700">
                    <span className="font-display text-lg font-extrabold leading-none">{date.getDate()}</span>
                    <span className="text-[10px] font-semibold">{String(date.getMonth() + 1).padStart(2, "0")}.{date.getFullYear() % 100}</span>
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold">{row.title}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                      {row.has_form ? (
                        <span
                          className={cn(
                            "rounded-full px-2 py-0.5 font-semibold",
                            row.effective_open ? "bg-emerald-50 text-emerald-700" : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
                          )}
                        >
                          {row.effective_open ? t("eventRegAdmin.openNow") : t("eventRegAdmin.closedNow")}
                        </span>
                      ) : (
                        <span className="text-[rgb(var(--text-muted))]">{t("eventRegAdmin.notConfigured")}</span>
                      )}
                      {!row.is_published && (
                        <span className="rounded-full bg-amber-50 px-2 py-0.5 font-semibold text-amber-700">{t("eventRegAdmin.unpublished")}</span>
                      )}
                      {row.counts.total > 0 && (
                        <span className="text-[rgb(var(--text-muted))]">
                          {t("eventRegAdmin.countsShort", {
                            total: row.counts.total,
                            pending: row.counts.pending,
                            approved: row.counts.approved,
                          })}
                        </span>
                      )}
                    </div>
                  </div>
                  {row.counts.pending > 0 && (
                    <span className="rounded-full bg-amber-500 px-2 py-0.5 text-xs font-bold text-white">{row.counts.pending}</span>
                  )}
                  {row.has_form ? (
                    <ChevronRight className="h-5 w-5 text-[rgb(var(--text-muted))]" aria-hidden />
                  ) : (
                    <span className="inline-flex items-center gap-1.5 rounded-md border border-brand-200 px-3 py-1.5 text-xs font-semibold text-brand-700">
                      <IdCard className="h-3.5 w-3.5" aria-hidden />
                      {t("eventRegAdmin.enable")}
                    </span>
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
      )}
      <p className="flex items-center gap-2 text-xs text-[rgb(var(--text-muted))]">
        <CalendarDays className="h-3.5 w-3.5" aria-hidden />
        {t("eventRegAdmin.eventsHint")}
      </p>
    </div>
  );
}
