/**
 * Nazorat: barcha koordinatorlar hudud → yo'nalish (asosiy / Sektor A / Sektor B)
 * → OTM/tuman bo'yicha guruhlangan, holati rang bilan (qizil/sariq/yashil/ko'k).
 */
import {
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  Clock,
  FileCheck2,
  FileX2,
  Search,
  ShieldAlert,
  UserMinus,
  UserRoundSearch,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { inputClass } from "@/components/ui/Field";
import { cn } from "@/lib/utils";
import type { HrAccess, HrPerson, HrPeopleResponse, HrStatus, HrTrack } from "@/types/hr";

import { MonthBars, PersonAvatar, STATUS_ORDER, STATUS_STYLE, StagePill, daysAgo } from "./hrUi";

export interface ControlFilters {
  region: string;
  track: "" | HrTrack;
  status: "" | HrStatus;
  unit: string;
  position: string;
  noLogin: boolean;
  q: string;
}

export const EMPTY_FILTERS: ControlFilters = { region: "", track: "", status: "", unit: "", position: "", noLogin: false, q: "" };

interface Props {
  access: HrAccess;
  data: HrPeopleResponse;
  filters: ControlFilters;
  setFilters: (next: ControlFilters) => void;
  onWarn: (people: HrPerson[]) => void;
  onAction: (person: HrPerson) => void;
  onOpen: (userId: string) => void;
}

function Counts({ rows }: { rows: HrPerson[] }) {
  const counts = STATUS_ORDER.map((status) => [status, rows.filter((r) => r.status === status).length] as const);
  return (
    <span className="flex items-center gap-2 text-xs">
      {counts.map(([status, count]) =>
        count ? (
          <span key={status} className={cn("inline-flex items-center gap-1 font-semibold", STATUS_STYLE[status].text)}>
            <span className={cn("h-2 w-2 rounded-full", STATUS_STYLE[status].dot)} />
            {count}
          </span>
        ) : null,
      )}
    </span>
  );
}

export function HrControl({ access, data, filters, setFilters, onWarn, onAction, onOpen }: Props) {
  const { t } = useTranslation();
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());

  const base = useMemo(
    () =>
      data.items.filter(
        (row) => (!filters.region || row.district === filters.region) && (!filters.track || row.track === filters.track),
      ),
    [data.items, filters.region, filters.track],
  );

  const units = useMemo(
    () => [...new Set(base.map((r) => r.unit_name).filter(Boolean) as string[])].sort((a, b) => a.localeCompare(b)),
    [base],
  );
  const positions = useMemo(
    () => [...new Set(base.map((r) => r.position).filter(Boolean))].sort((a, b) => a.localeCompare(b)),
    [base],
  );

  const rows = useMemo(() => {
    const q = filters.q.trim().toLowerCase();
    return base.filter(
      (row) =>
        (!filters.status || row.status === filters.status) &&
        (!filters.unit || row.unit_name === filters.unit) &&
        (!filters.position || row.position === filters.position) &&
        (!filters.noLogin || row.no_login) &&
        (!q || (row.full_name ?? "").toLowerCase().includes(q) || row.user_id.toLowerCase().includes(q)),
    );
  }, [base, filters]);

  // Hudud → yo'nalish/birlik guruhlari
  const groups = useMemo(() => {
    const map = new Map<string, { key: string; region: string; label: string; rows: HrPerson[] }>();
    for (const row of rows) {
      const unitLabel =
        row.track === "main"
          ? t("hr.track.main")
          : `${t(`hr.track.${row.track}`)}${row.unit_name ? ` · ${row.unit_name}` : ` · ${t("hr.regionLevel")}`}`;
      const key = `${row.district}|${row.track}|${row.unit_name ?? ""}`;
      if (!map.has(key)) map.set(key, { key, region: row.region_name ?? "—", label: unitLabel, rows: [] });
      map.get(key)!.rows.push(row);
    }
    const byRegion = new Map<string, { region: string; groups: { key: string; label: string; rows: HrPerson[] }[] }>();
    for (const group of map.values()) {
      if (!byRegion.has(group.region)) byRegion.set(group.region, { region: group.region, groups: [] });
      byRegion.get(group.region)!.groups.push(group);
    }
    return [...byRegion.values()];
  }, [rows, t]);

  const statusCounts = useMemo(() => {
    const counts: Record<string, number> = { "": base.length };
    for (const status of STATUS_ORDER) counts[status] = base.filter((r) => r.status === status).length;
    return counts;
  }, [base]);

  const toggle = (id: string) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };
  const toggleGroup = (key: string) => {
    const next = new Set(collapsed);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    setCollapsed(next);
  };
  const selectedRows = rows.filter((r) => selected.has(r.user_id));
  const actionLabel = access.can_act ? t("hr.actRotate") : access.can_request ? t("hr.actRequest") : t("hr.actPropose");
  const canAct = access.can_act || access.can_request || access.can_propose;

  return (
    <div className="space-y-4">
      {/* Filtrlar */}
      <div className="space-y-3 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
        <div className="flex flex-wrap gap-2">
          {access.regions.length > 1 && (
            <select
              className={cn(inputClass, "h-9 w-auto min-w-[180px] py-0 text-sm")}
              value={filters.region}
              onChange={(e) => setFilters({ ...filters, region: e.target.value, unit: "", position: "" })}
            >
              <option value="">{t("hr.allRegions")}</option>
              {access.regions.map((r) => (
                <option key={r.code} value={r.code}>{r.name}</option>
              ))}
            </select>
          )}
          <div className="inline-flex overflow-hidden rounded-md border border-[rgb(var(--border))]">
            {(["", "main", "A", "B"] as const).map((value) => (
              <button
                key={value || "all"}
                type="button"
                onClick={() => setFilters({ ...filters, track: value, unit: "", position: "" })}
                className={cn(
                  "h-9 px-3 text-sm font-medium transition",
                  filters.track === value ? "bg-brand-600 text-white" : "hover:bg-[rgb(var(--surface-muted))]",
                )}
              >
                {value ? t(`hr.track.${value}`) : t("hr.all")}
              </button>
            ))}
          </div>
          {units.length > 0 && (
            <select
              className={cn(inputClass, "h-9 w-auto max-w-[240px] py-0 text-sm")}
              value={filters.unit}
              onChange={(e) => setFilters({ ...filters, unit: e.target.value })}
            >
              <option value="">{t("hr.allUnits")}</option>
              {units.map((u) => (
                <option key={u} value={u}>{u}</option>
              ))}
            </select>
          )}
          <select
            className={cn(inputClass, "h-9 w-auto max-w-[240px] py-0 text-sm")}
            value={filters.position}
            onChange={(e) => setFilters({ ...filters, position: e.target.value })}
          >
            <option value="">{t("hr.allPositions")}</option>
            {positions.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
          <div className="relative min-w-[200px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
            <input
              className={cn(inputClass, "h-9 pl-9 text-sm")}
              placeholder={t("hr.search")}
              value={filters.q}
              onChange={(e) => setFilters({ ...filters, q: e.target.value })}
            />
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {(["", ...STATUS_ORDER] as const).map((status) => (
            <button
              key={status || "all"}
              type="button"
              onClick={() => setFilters({ ...filters, status })}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ring-1 transition",
                filters.status === status
                  ? status
                    ? cn(STATUS_STYLE[status].soft, STATUS_STYLE[status].text, "ring-2 ring-current")
                    : "bg-brand-600 text-white ring-brand-600"
                  : "ring-[rgb(var(--border))] hover:bg-[rgb(var(--surface-muted))]",
              )}
            >
              {status && <span className={cn("h-2 w-2 rounded-full", STATUS_STYLE[status].dot)} />}
              {status ? t(`hr.status.${status}`) : t("hr.all")}
              <span className="opacity-70">{statusCounts[status] ?? 0}</span>
            </button>
          ))}
          <label className="ml-auto inline-flex cursor-pointer items-center gap-2 text-xs font-medium">
            <input
              type="checkbox"
              checked={filters.noLogin}
              onChange={(e) => setFilters({ ...filters, noLogin: e.target.checked })}
              className="h-4 w-4 rounded"
            />
            <Clock className="h-3.5 w-3.5" aria-hidden />
            {t("hr.noLoginFilter")}
          </label>
        </div>
      </div>

      {/* Ommaviy amal */}
      {access.can_warn && selectedRows.length > 0 && (
        <div className="sticky top-16 z-20 flex flex-wrap items-center gap-3 rounded-lg bg-ink-900 px-4 py-2.5 text-white shadow-pop">
          <span className="text-sm font-semibold">{t("hr.selected", { count: selectedRows.length })}</span>
          <Button size="sm" variant="gold" onClick={() => onWarn(selectedRows)}>
            <ShieldAlert className="h-4 w-4" aria-hidden />
            {t("hr.warnSelected")}
          </Button>
          <button type="button" onClick={() => setSelected(new Set())} className="text-sm text-white/70 hover:text-white">
            {t("hr.clearSelection")}
          </button>
        </div>
      )}

      <p className="text-sm text-[rgb(var(--text-muted))]">{t("hr.shown", { count: rows.length, total: data.items.length })}</p>

      {groups.length === 0 && (
        <div className="rounded-xl border border-dashed border-[rgb(var(--border))] px-4 py-12 text-center text-sm text-[rgb(var(--text-muted))]">
          {t("hr.empty")}
        </div>
      )}

      {groups.map((region) => (
        <section key={region.region} className="space-y-2">
          <h3 className="flex items-center gap-2 pt-2 font-display text-base font-bold">
            {region.region}
            <Counts rows={region.groups.flatMap((g) => g.rows)} />
          </h3>
          {region.groups.map((group) => {
            const isCollapsed = collapsed.has(group.key);
            const groupIds = group.rows.map((r) => r.user_id);
            const allSelected = groupIds.every((id) => selected.has(id));
            return (
              <div key={group.key} className="overflow-hidden rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
                <div className="flex items-center gap-3 border-b border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))] px-3 py-2">
                  {access.can_warn && (
                    <input
                      type="checkbox"
                      className="h-4 w-4 rounded"
                      checked={allSelected}
                      onChange={() => {
                        const next = new Set(selected);
                        groupIds.forEach((id) => (allSelected ? next.delete(id) : next.add(id)));
                        setSelected(next);
                      }}
                      aria-label={t("hr.selectGroup")}
                    />
                  )}
                  <button type="button" onClick={() => toggleGroup(group.key)} className="flex min-w-0 flex-1 items-center gap-2 text-left">
                    {isCollapsed ? <ChevronRight className="h-4 w-4" aria-hidden /> : <ChevronDown className="h-4 w-4" aria-hidden />}
                    <span className="truncate text-sm font-semibold">{group.label}</span>
                    <span className="text-xs text-[rgb(var(--text-muted))]">({group.rows.length})</span>
                  </button>
                  <Counts rows={group.rows} />
                </div>
                {!isCollapsed && (
                  <ul className="divide-y divide-[rgb(var(--border))]">
                    {group.rows.map((row) => (
                      <PersonRow
                        key={row.user_id}
                        row={row}
                        access={access}
                        selected={selected.has(row.user_id)}
                        onToggle={() => toggle(row.user_id)}
                        onWarn={() => onWarn([row])}
                        onAction={canAct ? () => onAction(row) : undefined}
                        actionLabel={actionLabel}
                        onOpen={() => onOpen(row.user_id)}
                      />
                    ))}
                  </ul>
                )}
              </div>
            );
          })}
        </section>
      ))}
    </div>
  );
}

function PersonRow({
  row,
  access,
  selected,
  onToggle,
  onWarn,
  onAction,
  actionLabel,
  onOpen,
}: {
  row: HrPerson;
  access: HrAccess;
  selected: boolean;
  onToggle: () => void;
  onWarn: () => void;
  onAction?: () => void;
  actionLabel: string;
  onOpen: () => void;
}) {
  const { t } = useTranslation();
  const style = STATUS_STYLE[row.status];
  const current = row.current;
  return (
    <li className={cn("flex flex-wrap items-center gap-3 border-l-4 px-3 py-2.5 lg:flex-nowrap", style.border, selected && "bg-brand-50/50")}>
      {access.can_warn && (
        <input type="checkbox" className="h-4 w-4 shrink-0 rounded" checked={selected} onChange={onToggle} aria-label={row.full_name ?? row.user_id} />
      )}
      <button type="button" onClick={onOpen} className="flex min-w-0 flex-1 basis-56 items-center gap-3 text-left">
        <PersonAvatar name={row.full_name} avatar={row.avatar} />
        <span className="min-w-0">
          <span className="block truncate text-sm font-semibold hover:text-brand-700">{row.full_name ?? row.user_id}</span>
          <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{row.position}</span>
        </span>
      </button>

      <div className="flex items-center gap-4">
        <MonthBars months={row.months} />
        <div className="w-16 text-center">
          <p className={cn("font-display text-lg font-bold leading-none", style.text)}>{row.average ?? "—"}</p>
          <p className="mt-0.5 text-[10px] uppercase text-[rgb(var(--text-muted))]">{t("hr.avgShort")}</p>
        </div>
        <div className="w-16 text-center" title={t("hr.currentScoreHint", { rating: row.rating })}>
          <p className="font-display text-lg font-bold leading-none text-brand-700">{current ? current.score : "—"}</p>
          <p className="mt-0.5 text-[10px] uppercase text-[rgb(var(--text-muted))]">{t("hr.currentShort")}</p>
        </div>
        <div className="hidden w-24 text-xs sm:block" title={t("hr.thisMonth")}>
          <p className="flex items-center gap-1">
            {current?.has_report ? (
              <FileCheck2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden />
            ) : (
              <FileX2 className="h-3.5 w-3.5 text-[rgb(var(--text-muted))]" aria-hidden />
            )}
            {current?.has_report ? t("hr.reportShortYes") : t("hr.reportShortNo")}
          </p>
          <p className="text-[rgb(var(--text-muted))]">{t("hr.tasksN", { count: current?.tasks ?? 0 })}</p>
        </div>
        <div className={cn("hidden w-24 text-xs md:block", row.no_login ? "font-semibold text-red-600" : "text-[rgb(var(--text-muted))]")}>
          <Clock className="mr-1 inline h-3.5 w-3.5" aria-hidden />
          {daysAgo(row.days_since_login, t)}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {row.warnings > 0 && (
          <span
            className={cn(
              "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold",
              row.warning_level >= 3 ? "bg-red-100 text-red-700" : row.warning_level === 2 ? "bg-orange-100 text-orange-700" : "bg-amber-100 text-amber-800",
            )}
            title={t("hr.warningsIn90")}
          >
            <AlertTriangle className="h-3 w-3" aria-hidden />
            {row.warnings}
          </span>
        )}
        {row.open_request && <StagePill stage={row.open_request.stage} />}
        {access.can_warn && (
          <button
            type="button"
            onClick={onWarn}
            className="inline-flex h-8 items-center gap-1 rounded-md border border-amber-300 px-2.5 text-xs font-semibold text-amber-800 hover:bg-amber-50"
          >
            <ShieldAlert className="h-3.5 w-3.5" aria-hidden />
            {t("hr.warn")}
          </button>
        )}
        {onAction && !row.open_request && (
          <button
            type="button"
            onClick={onAction}
            className="inline-flex h-8 items-center gap-1 rounded-md border border-red-300 px-2.5 text-xs font-semibold text-red-700 hover:bg-red-50"
          >
            <UserMinus className="h-3.5 w-3.5" aria-hidden />
            {actionLabel}
          </button>
        )}
        <button
          type="button"
          onClick={onOpen}
          className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-700"
          aria-label={t("hr.details")}
        >
          <UserRoundSearch className="h-4 w-4" aria-hidden />
        </button>
      </div>
    </li>
  );
}
