/**
 * Kadrlar (HR) paneli.
 *
 * Bitta sahifa — rolga qarab imkoniyatlar: respublika HR va bosh administrator
 * hammasini bajaradi; viloyat HR o'z viloyatida ishlaydi va respublika HR
 * ruxsatini so'raydi; mas'ul xodim, respublika koordinatori va hudud admini
 * nazorat qiladi va taklif yuboradi.
 */
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  BadgeCheck,
  Clock,
  ClipboardList,
  Gauge,
  History,
  Info,
  LayoutGrid,
  Network,
  ShieldAlert,
  Snowflake,
  Sparkles,
  Trophy,
  UserCog,
  Users,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { hrApi } from "@/lib/api";
import { cn, formatDate, formatDateTime } from "@/lib/utils";
import type { HrAccess, HrCounts, HrKind, HrPeopleResponse, HrPerson } from "@/types/hr";

import { EMPTY_FILTERS, HrControl, type ControlFilters } from "./HrControl";
import { HrHonor } from "./HrHonor";
import { ActionModal, type ActionTarget, PersonModal, WarnModal } from "./HrModals";
import { HrRequests } from "./HrRequests";
import { HrStructure } from "./HrStructure";
import { LEVEL_STYLE, STATUS_ORDER, STATUS_STYLE, daysAgo, monthLabel } from "./hrUi";

type Tab = "overview" | "control" | "structure" | "requests" | "warnings" | "honor" | "frozen";

const TABS: { key: Tab; icon: typeof LayoutGrid }[] = [
  { key: "overview", icon: LayoutGrid },
  { key: "control", icon: Users },
  { key: "structure", icon: Network },
  { key: "requests", icon: ClipboardList },
  { key: "warnings", icon: ShieldAlert },
  { key: "honor", icon: Trophy },
  { key: "frozen", icon: Snowflake },
];

export default function HrPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") as Tab) || "overview";
  const setTab = (next: Tab) => setParams((p) => {
    p.set("tab", next);
    return p;
  });
  const [filters, setFilters] = useState<ControlFilters>(EMPTY_FILTERS);
  const [warnPeople, setWarnPeople] = useState<HrPerson[] | null>(null);
  const [action, setAction] = useState<{ target: ActionTarget; kind: HrKind } | null>(null);
  const [personId, setPersonId] = useState<string | null>(null);

  const access = useQuery({ queryKey: ["hr", "me"], queryFn: hrApi.me });
  const people = useQuery({ queryKey: ["hr", "people"], queryFn: hrApi.people, enabled: access.isSuccess, staleTime: 60_000 });
  const reqCount = useQuery({ queryKey: ["hr", "req-count"], queryFn: hrApi.requestsCount, enabled: access.isSuccess, refetchInterval: 60_000 });

  if (access.isError) return <ErrorState message={t("hr.noAccess")} />;
  if (!access.data) return <Skeleton className="h-64 w-full" />;
  const caps = access.data;

  const openControl = (patch: Partial<ControlFilters>) => {
    setFilters({ ...EMPTY_FILTERS, ...patch });
    setTab("control");
  };

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 font-display text-2xl font-bold">
            <UserCog className="h-6 w-6 text-brand-600" aria-hidden />
            {t("hr.title")}
          </h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
            {t(`hr.levelLabel.${caps.level}`)} ·{" "}
            {caps.codes === null ? t("hr.republicScope") : caps.regions.map((r) => r.name).join(", ") || t("hr.noRegions")}
          </p>
        </div>
        <RightsCard access={caps} />
      </header>

      <nav className="flex gap-1 overflow-x-auto rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1">
        {TABS.map(({ key, icon: Icon }) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={cn(
              "inline-flex shrink-0 items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition",
              tab === key ? "bg-brand-600 text-white shadow-sm" : "text-[rgb(var(--text-muted))] hover:bg-[rgb(var(--surface-muted))]",
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {t(`hr.tabs.${key}`)}
            {key === "requests" && (reqCount.data?.count ?? 0) > 0 && (
              <span className="rounded-full bg-red-500 px-1.5 text-[11px] font-bold text-white">{reqCount.data?.count}</span>
            )}
          </button>
        ))}
      </nav>

      {(tab === "overview" || tab === "control") && people.isLoading && <Skeleton className="h-96 w-full" />}
      {(tab === "overview" || tab === "control") && people.isError && <ErrorState onRetry={() => void people.refetch()} />}

      {tab === "overview" && people.data && (
        <Overview
          data={people.data}
          onRegion={(code) => openControl({ region: code })}
          onStatus={(status) => openControl({ status })}
          onNoLogin={() => openControl({ noLogin: true })}
          onOpen={setPersonId}
        />
      )}
      {tab === "control" && people.data && (
        <HrControl
          access={caps}
          data={people.data}
          filters={filters}
          setFilters={setFilters}
          onWarn={setWarnPeople}
          onAction={(row) =>
            setAction({
              kind: row.status === "demote" ? "replace" : "demote",
              target: { user_id: row.user_id, full_name: row.full_name, position: row.position, district: row.district, region_name: row.region_name },
            })
          }
          onOpen={setPersonId}
        />
      )}
      {tab === "structure" && <HrStructure access={caps} onOpen={setPersonId} />}
      {tab === "requests" && <HrRequests access={caps} onOpen={setPersonId} />}
      {tab === "warnings" && <WarningsLog onOpen={setPersonId} />}
      {tab === "honor" && <HrHonor access={caps} />}
      {tab === "frozen" && (
        <FrozenList
          access={caps}
          onRestore={(row) =>
            setAction({
              kind: "restore",
              target: { user_id: row.user_id, full_name: row.full_name, district: row.district, region_name: row.region_name, frozen: true, position: row.previous_position },
            })
          }
          onOpen={setPersonId}
        />
      )}

      <WarnModal open={Boolean(warnPeople)} people={warnPeople ?? []} onClose={() => setWarnPeople(null)} />
      <ActionModal
        open={Boolean(action)}
        access={caps}
        target={action?.target ?? null}
        initialKind={action?.kind ?? "demote"}
        onClose={() => setAction(null)}
      />
      <PersonModal userId={personId} onClose={() => setPersonId(null)} />
    </div>
  );
}

// ------------------------------------------------------------------ huquqlar
function RightsCard({ access }: { access: HrAccess }) {
  const { t } = useTranslation();
  const items = [
    { ok: access.can_warn, label: t("hr.rights.warn") },
    { ok: access.can_act, label: t("hr.rights.act") },
    { ok: access.can_request, label: t("hr.rights.request") },
    { ok: access.can_propose, label: t("hr.rights.propose") },
    { ok: access.can_announce, label: t("hr.rights.announce") },
  ].filter((item) => item.ok);
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((item) => (
        <span key={item.label} className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-800">
          <BadgeCheck className="h-3.5 w-3.5" aria-hidden />
          {item.label}
        </span>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ umumiy ko'rinish
function Kpi({ icon: Icon, label, value, tone, onClick, hint }: {
  icon: typeof Users;
  label: string;
  value: number | string;
  tone: string;
  onClick?: () => void;
  hint?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={!onClick}
      className="group rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4 text-left transition enabled:hover:border-brand-500 enabled:hover:shadow-sm"
    >
      <span className={cn("inline-flex h-9 w-9 items-center justify-center rounded-lg", tone)}>
        <Icon className="h-5 w-5" aria-hidden />
      </span>
      <p className="mt-3 font-display text-2xl font-bold">{value}</p>
      <p className="text-sm text-[rgb(var(--text-muted))]">{label}</p>
      {hint && <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{hint}</p>}
    </button>
  );
}

function StackBar({ counts }: { counts: HrCounts }) {
  const total = counts.total || 1;
  return (
    <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
      {STATUS_ORDER.map((status) => (
        <span key={status} className={STATUS_STYLE[status].bar} style={{ width: `${(counts[status] / total) * 100}%` }} />
      ))}
    </div>
  );
}

function Overview({
  data,
  onRegion,
  onStatus,
  onNoLogin,
  onOpen,
}: {
  data: HrPeopleResponse;
  onRegion: (code: string) => void;
  onStatus: (status: "ok" | "warn" | "demote" | "new") => void;
  onNoLogin: () => void;
  onOpen: (userId: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const total = data.summary.total;
  const risky = useMemo(
    () =>
      data.items
        .filter((r) => r.status === "demote")
        .sort((a, b) => (a.average ?? 0) - (b.average ?? 0) || (b.days_since_login ?? 999) - (a.days_since_login ?? 999))
        .slice(0, 8),
    [data.items],
  );
  const trendMax = Math.max(20, ...data.summary.trend.map((m) => m.average ?? 0));

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-6">
        <Kpi icon={Users} label={t("hr.kpi.total")} value={total.total} tone="bg-brand-50 text-brand-700"
             hint={`${t("hr.track.main")}: ${total.main} · A: ${total.A} · B: ${total.B}`} />
        <Kpi icon={Activity} label={t("hr.status.ok")} value={total.ok} tone="bg-emerald-50 text-emerald-700" onClick={() => onStatus("ok")} hint={`${total.active_pct}%`} />
        <Kpi icon={AlertTriangle} label={t("hr.status.warn")} value={total.warn} tone="bg-amber-50 text-amber-700" onClick={() => onStatus("warn")} />
        <Kpi icon={ShieldAlert} label={t("hr.status.demote")} value={total.demote} tone="bg-red-50 text-red-700" onClick={() => onStatus("demote")} />
        <Kpi icon={Sparkles} label={t("hr.status.new")} value={total.new} tone="bg-sky-50 text-sky-700" onClick={() => onStatus("new")} />
        <Kpi icon={Clock} label={t("hr.kpi.noLogin")} value={total.no_login} tone="bg-slate-100 text-slate-700" onClick={onNoLogin} />
      </div>

      <div className="flex items-start gap-2 rounded-xl bg-brand-50 px-4 py-3 text-sm text-brand-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
        <span>{t("hr.ruleExplain", { months: data.months.map((m) => monthLabel(m, i18n.language)).join(", ") })}</span>
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
        <section className="overflow-hidden rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
          <h3 className="flex items-center gap-2 border-b border-[rgb(var(--border))] px-4 py-3 font-display text-base font-bold">
            <Gauge className="h-4 w-4 text-brand-600" aria-hidden />
            {t("hr.byRegion")}
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead className="bg-[rgb(var(--surface-muted))] text-xs uppercase text-[rgb(var(--text-muted))]">
                <tr>
                  <th className="px-4 py-2 text-left">{t("hr.region")}</th>
                  <th className="px-2 py-2 text-right">{t("hr.kpi.total")}</th>
                  <th className="w-[34%] px-2 py-2 text-left">{t("hr.statusMix")}</th>
                  <th className="px-2 py-2 text-right">{t("hr.activePct")}</th>
                  <th className="px-2 py-2 text-right">{t("hr.avgShort")}</th>
                  <th className="px-2 py-2 text-right" title={t("hr.kpi.noLogin")}><Clock className="ml-auto h-3.5 w-3.5" /></th>
                  <th className="px-4 py-2 text-right" title={t("hr.warningsTitle")}><ShieldAlert className="ml-auto h-3.5 w-3.5" /></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgb(var(--border))]">
                {data.summary.regions.map((row) => (
                  <tr key={row.code} className="cursor-pointer hover:bg-brand-50/40" onClick={() => onRegion(row.code)}>
                    <td className="px-4 py-2.5 font-semibold text-brand-700">{row.name}</td>
                    <td className="px-2 py-2.5 text-right">{row.total}</td>
                    <td className="px-2 py-2.5">
                      <StackBar counts={row} />
                      <p className="mt-1 flex gap-2 text-[11px]">
                        <span className="text-red-600">{row.demote}</span>
                        <span className="text-amber-600">{row.warn}</span>
                        <span className="text-emerald-600">{row.ok}</span>
                        <span className="text-sky-600">{row.new}</span>
                      </p>
                    </td>
                    <td className={cn("px-2 py-2.5 text-right font-semibold", row.active_pct >= 60 ? "text-emerald-700" : row.active_pct >= 30 ? "text-amber-700" : "text-red-700")}>
                      {row.total ? `${row.active_pct}%` : "—"}
                    </td>
                    <td className="px-2 py-2.5 text-right">{row.average ?? "—"}</td>
                    <td className="px-2 py-2.5 text-right">{row.no_login || "—"}</td>
                    <td className="px-4 py-2.5 text-right">{row.warned || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <div className="space-y-5">
          <section className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
            <h3 className="mb-3 flex items-center gap-2 font-display text-base font-bold">
              <Activity className="h-4 w-4 text-brand-600" aria-hidden />
              {t("hr.trend")}
            </h3>
            <div className="flex h-36 items-end gap-4">
              {data.summary.trend.map((item) => (
                <div key={item.month} className="flex flex-1 flex-col items-center gap-1">
                  <span className="text-sm font-bold">{item.average ?? "—"}</span>
                  <div className="flex h-24 w-full items-end">
                    <span
                      className={cn("w-full rounded-t-md", (item.average ?? 0) >= 12 ? "bg-emerald-500" : (item.average ?? 0) >= 8 ? "bg-amber-400" : "bg-red-500")}
                      style={{ height: `${((item.average ?? 0) / trendMax) * 100}%` }}
                    />
                  </div>
                  <span className="text-xs uppercase text-[rgb(var(--text-muted))]">{monthLabel(item.month, i18n.language)}</span>
                  <span className="text-[10px] text-[rgb(var(--text-muted))]">{t("hr.peopleN", { count: item.people })}</span>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-xl border border-red-200 bg-[rgb(var(--surface))]">
            <h3 className="flex items-center gap-2 border-b border-red-100 px-4 py-3 font-display text-base font-bold text-red-700">
              <ShieldAlert className="h-4 w-4" aria-hidden />
              {t("hr.riskiest")}
            </h3>
            {risky.length === 0 ? (
              <p className="px-4 py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("hr.noRisk")}</p>
            ) : (
              <ul className="divide-y divide-[rgb(var(--border))]">
                {risky.map((row) => (
                  <li key={row.user_id}>
                    <button type="button" onClick={() => onOpen(row.user_id)} className="flex w-full items-center gap-3 px-4 py-2 text-left hover:bg-red-50/50">
                      <span className="h-2.5 w-2.5 rounded-full bg-red-500" />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-semibold">{row.full_name}</span>
                        <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                          {row.region_name} · {row.position}
                        </span>
                      </span>
                      <span className="text-right text-xs">
                        <span className="block font-bold text-red-700">{row.average}</span>
                        <span className="text-[rgb(var(--text-muted))]">{daysAgo(row.days_since_login, t)}</span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ ogohlantirishlar jurnali
export function WarningsLog({ onOpen }: { onOpen: (userId: string) => void }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as "uz" | "ru" | "en";
  const list = useQuery({ queryKey: ["hr", "warnings"], queryFn: hrApi.warnings });
  if (list.isLoading) return <Skeleton className="h-64 w-full" />;
  if (!list.data?.length)
    return (
      <div className="rounded-xl border border-dashed border-[rgb(var(--border))] px-4 py-12 text-center text-sm text-[rgb(var(--text-muted))]">
        {t("hr.noWarnings")}
      </div>
    );
  return (
    <div className="overflow-x-auto rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
      <table className="w-full min-w-[720px] text-sm">
        <thead className="bg-[rgb(var(--surface-muted))] text-xs uppercase text-[rgb(var(--text-muted))]">
          <tr>
            <th className="px-4 py-2 text-left">{t("hr.date")}</th>
            <th className="px-2 py-2 text-left">{t("hr.person")}</th>
            <th className="px-2 py-2 text-left">{t("hr.warnLevel")}</th>
            <th className="px-2 py-2 text-left">{t("hr.reason")}</th>
            <th className="px-2 py-2 text-left">{t("hr.issuedBy")}</th>
            <th className="px-4 py-2 text-left">{t("hr.acknowledged")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[rgb(var(--border))]">
          {list.data.map((row) => (
            <tr key={row.id}>
              <td className="whitespace-nowrap px-4 py-2.5 text-xs">{formatDateTime(row.created_at, lang)}</td>
              <td className="px-2 py-2.5">
                <button type="button" onClick={() => onOpen(row.user_id)} className="font-semibold text-brand-700 hover:underline">
                  {row.full_name}
                </button>
                <span className="block text-xs text-[rgb(var(--text-muted))]">{row.region_name}</span>
              </td>
              <td className="px-2 py-2.5">
                <span className={cn("rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1", LEVEL_STYLE[row.level])}>{t(`hr.level.${row.level}`)}</span>
              </td>
              <td className="max-w-sm px-2 py-2.5">{row.reason}</td>
              <td className="px-2 py-2.5 text-xs">
                {row.issued_by_name ?? row.issued_by}
                <span className="block text-[rgb(var(--text-muted))]">{t(`roles.${row.issuer_role}`, { defaultValue: row.issuer_role ?? "" })}</span>
              </td>
              <td className="px-4 py-2.5 text-xs">{row.acknowledged_at ? `✓ ${formatDate(row.acknowledged_at, lang)}` : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ------------------------------------------------------------------ muzlatilganlar
function FrozenList({
  access,
  onRestore,
  onOpen,
}: {
  access: HrAccess;
  onRestore: (row: { user_id: string; full_name: string | null; district: string | null; region_name: string | null; previous_position: string | null }) => void;
  onOpen: (userId: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as "uz" | "ru" | "en";
  const list = useQuery({ queryKey: ["hr", "frozen"], queryFn: hrApi.frozen });
  const canAct = access.can_act || access.can_request || access.can_propose;
  if (list.isLoading) return <Skeleton className="h-64 w-full" />;
  if (!list.data?.length)
    return (
      <div className="rounded-xl border border-dashed border-[rgb(var(--border))] px-4 py-12 text-center text-sm text-[rgb(var(--text-muted))]">
        {t("hr.noFrozen")}
      </div>
    );
  return (
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      {list.data.map((row) => (
        <article key={row.user_id} className="space-y-2 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
          <button type="button" onClick={() => onOpen(row.user_id)} className="block text-left font-semibold text-brand-700 hover:underline">
            {row.full_name}
          </button>
          <p className="text-xs text-[rgb(var(--text-muted))]">
            {row.region_name} · {t("hr.wasRole")}: {row.previous_position || t(`roles.${row.previous_role ?? "user"}`, { defaultValue: row.previous_role ?? "" })}
          </p>
          <p className="flex items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]">
            <History className="h-3.5 w-3.5" aria-hidden />
            {formatDate(row.frozen_at, lang)}
          </p>
          {row.frozen_reason && <p className="rounded-md bg-[rgb(var(--surface-muted))] px-3 py-2 text-sm">{row.frozen_reason}</p>}
          {canAct && (
            <button
              type="button"
              onClick={() => onRestore(row)}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-emerald-300 px-3 text-xs font-semibold text-emerald-700 hover:bg-emerald-50"
            >
              <BadgeCheck className="h-4 w-4" aria-hidden />
              {access.can_act ? t("hr.kind.restore") : t("hr.proposeRestore")}
            </button>
          )}
        </article>
      ))}
    </div>
  );
}
