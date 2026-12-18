/**
 * Sektor hisobotlari ro'yxati — sektor panelida va admin «Hisobotlar»
 * bo'limidagi «Sektor A / Sektor B» toifalarida ishlatiladi.
 */
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ChevronLeft, ChevronRight, Image as ImageIcon, Inbox, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { PercentBar, ReportStatusChip, SectorReportView } from "@/components/sector/SectorReportView";
import { inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useRegions } from "@/hooks/useSite";
import { errorMessage, sectorReportsApi } from "@/lib/api";
import { stamp } from "@/lib/sectorReport";
import { cn } from "@/lib/utils";

const STATUSES = ["", "pending", "revision", "approved", "rejected"] as const;

function recentMonths(count = 12): string[] {
  const result: string[] = [];
  const now = new Date();
  for (let index = 0; index < count; index += 1) {
    const date = new Date(now.getFullYear(), now.getMonth() - index, 1);
    result.push(`${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`);
  }
  return result;
}

interface Props {
  /** Sektor qat'iy belgilangan bo'lsa (admin toifasi) */
  sector?: "A" | "B";
  /** Hudud filtri (bosh muvofiq. va bosh administrator uchun) */
  regionCodes?: string[] | null;
  /** Rol filtri uchun ko'rsatiladigan rollar */
  roles?: string[];
  /** Bosqichli navbat bo'lmasa (masalan, hudud administratori) — «Navbatim» yashiriladi */
  showTodo?: boolean;
}

export function SectorReportsBoard({ sector, regionCodes, roles = [], showTodo = true }: Props) {
  const { t } = useTranslation();
  const { data: regions } = useRegions();
  const [box, setBox] = useState<"todo" | "all">(showTodo ? "todo" : "all");
  const [month, setMonth] = useState("");
  const [status, setStatus] = useState("");
  const [region, setRegion] = useState("");
  const [role, setRole] = useState("");
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [page, setPage] = useState(1);
  const [stack, setStack] = useState<number[]>([]);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [query]);
  useEffect(() => setPage(1), [box, month, status, region, role, debounced, sector]);

  const list = useQuery({
    queryKey: ["sector-reports", { box, month, status, region, role, debounced, page, sector }],
    queryFn: () =>
      sectorReportsApi.list({
        box,
        sector,
        month: month || undefined,
        status: status || undefined,
        region: region || undefined,
        role: role || undefined,
        q: debounced || undefined,
        page,
        per_page: 20,
      }),
  });

  // Navbatda hisobot bo'lmasa — avtomatik «Barchasi»ga o'tadi
  useEffect(() => {
    if (showTodo && box === "todo" && list.data && list.data.todo === 0 && page === 1) setBox("all");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [list.data?.todo]);

  const regionOptions = (regions ?? []).filter((item) => item.code !== "00" && (!regionCodes || regionCodes.includes(item.code)));
  const current = stack[stack.length - 1];
  const items = list.data?.items ?? [];

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        {showTodo && (
          <div className="inline-flex rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1">
            {(["todo", "all"] as const).map((key) => (
              <button
                key={key}
                type="button"
                onClick={() => setBox(key)}
                aria-pressed={box === key}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-sm font-medium transition-colors",
                  box === key ? "bg-brand-600 text-white" : "hover:text-brand-600",
                )}
              >
                {key === "todo" && <Inbox className="h-4 w-4" aria-hidden />}
                {t(`sectorReport.box.${key}`)}
                {key === "todo" && (list.data?.todo ?? 0) > 0 && (
                  <span className={cn("rounded-full px-1.5 text-[11px] font-bold", box === key ? "bg-white/20" : "bg-amber-100 text-amber-800")}>
                    {list.data?.todo}
                  </span>
                )}
              </button>
            ))}
          </div>
        )}
        <select className={cn(inputClass, "h-9 w-auto")} value={month} onChange={(event) => setMonth(event.target.value)}>
          <option value="">{t("sectorReport.filters.allMonths")}</option>
          {recentMonths().map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
        <select className={cn(inputClass, "h-9 w-auto")} value={status} onChange={(event) => setStatus(event.target.value)}>
          {STATUSES.map((value) => (
            <option key={value} value={value}>
              {value ? t(`sectorReport.status.${value}`) : t("sectorReport.filters.allStatuses")}
            </option>
          ))}
        </select>
        {regionCodes !== undefined && regionOptions.length > 1 && (
          <select className={cn(inputClass, "h-9 w-auto")} value={region} onChange={(event) => setRegion(event.target.value)}>
            <option value="">{t("sectorReport.filters.allRegions")}</option>
            {regionOptions.map((item) => (
              <option key={item.code} value={item.code}>
                {item.name}
              </option>
            ))}
          </select>
        )}
        {roles.length > 1 && (
          <select className={cn(inputClass, "h-9 w-auto")} value={role} onChange={(event) => setRole(event.target.value)}>
            <option value="">{t("sectorReport.filters.allRoles")}</option>
            {roles.map((value) => (
              <option key={value} value={value}>
                {t(`roles.${value}`)}
              </option>
            ))}
          </select>
        )}
        <label className="relative min-w-[12rem] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
          <input
            className={cn(inputClass, "h-9 pl-9")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("sectorReport.filters.search")}
          />
        </label>
      </div>

      {list.isLoading ? (
        <Skeleton className="h-72" />
      ) : list.isError ? (
        <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(list.error)}</p>
      ) : items.length === 0 ? (
        <p className="surface rounded-lg px-4 py-12 text-center text-sm text-[rgb(var(--text-muted))]">
          {box === "todo" ? t("sectorReport.emptyTodo") : t("sectorReport.empty")}
        </p>
      ) : (
        <div className="surface overflow-hidden rounded-lg">
          {items.map((row) => (
            <button
              key={row.id}
              type="button"
              onClick={() => setStack([row.id])}
              className={cn(
                "grid w-full grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1.5 border-b border-[rgb(var(--border))] px-4 py-3 text-left transition-colors last:border-b-0 hover:bg-[rgb(var(--surface-muted))] md:grid-cols-[minmax(0,1.6fr)_minmax(0,1.2fr)_6rem_9rem_4rem]",
                row.can_act && "bg-amber-50/50",
              )}
            >
              <span className="min-w-0">
                <span className="block truncate font-medium">{row.full_name ?? row.user_id}</span>
                <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{row.position}</span>
              </span>
              <span className="hidden min-w-0 text-xs text-[rgb(var(--text-muted))] md:block">
                <span className="block truncate">{row.unit_name ?? row.region_name ?? "—"}</span>
                <span className="block truncate">
                  {t(`roles.${row.author_role}`)} · {stamp(row.submitted_at)}
                </span>
              </span>
              <span className="text-right font-mono text-xs md:text-left">{row.month_year}</span>
              <span className="flex flex-col gap-1">
                <ReportStatusChip status={row.status} stage={row.stage} />
                <PercentBar value={row.kpi_percent} />
              </span>
              <span className="hidden items-center justify-end gap-2 text-xs md:flex">
                {row.photos_count > 0 && (
                  <span className="inline-flex items-center gap-0.5 text-[rgb(var(--text-muted))]">
                    <ImageIcon className="h-3.5 w-3.5" aria-hidden />
                    {row.photos_count}
                  </span>
                )}
                <span className="font-semibold tabular-nums">{row.score !== null ? `${row.score}` : ""}</span>
              </span>
            </button>
          ))}
          {(list.data?.pages ?? 1) > 1 && (
            <div className="flex items-center justify-between border-t border-[rgb(var(--border))] px-4 py-2 text-sm">
              <span className="text-[rgb(var(--text-muted))]">
                {page} / {list.data?.pages} · {list.data?.total}
              </span>
              <div className="flex gap-1">
                <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))] disabled:opacity-30" aria-label="←">
                  <ChevronLeft className="h-4 w-4" aria-hidden />
                </button>
                <button type="button" disabled={page >= (list.data?.pages ?? 1)} onClick={() => setPage(page + 1)} className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))] disabled:opacity-30" aria-label="→">
                  <ChevronRight className="h-4 w-4" aria-hidden />
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      <Modal open={current !== undefined} title={t("sectorReport.viewTitle")} onClose={() => setStack([])} size="lg">
        {current !== undefined && (
          <div className="space-y-3">
            {stack.length > 1 && (
              <button
                type="button"
                onClick={() => setStack(stack.slice(0, -1))}
                className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600 hover:underline"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden />
                {t("sectorReport.backToTeam")}
              </button>
            )}
            <SectorReportView reportId={current} onOpen={(id) => setStack([...stack, id])} />
          </div>
        )}
      </Modal>
    </div>
  );
}
