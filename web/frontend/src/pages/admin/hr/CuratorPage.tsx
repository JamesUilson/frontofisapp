/**
 * Kurator paneli — Yoshlar ishlari agentligining hududiy mas'ul xodimi.
 *
 * HR kadr qarorlarini qiladi; kurator esa faoliyatni kuzatadi: faollik
 * reytingi, hisobot ijrosi, tadbirlar, jamoa qamrovi. Zarur bo'lsa
 * ogohlantiradi va HR'ga almashtirish taklifini yuboradi.
 */
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  Building2,
  ChevronRight,
  GraduationCap,
  MapPin,
  CalendarDays,
  ClipboardList,
  Crown,
  FileCheck2,
  FileWarning,
  Landmark,
  Medal,
  ShieldAlert,
  Trophy,
  UserPlus,
  Users,
} from "lucide-react";
import { Fragment, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { ErrorState } from "@/components/ui/ErrorState";
import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { hrApi } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import type { CuratorOverview, CuratorUnit, HrKind, HrPerson, HrTrack } from "@/types/hr";

import { EMPTY_FILTERS, HrControl, type ControlFilters } from "./HrControl";
import { ActionModal, type ActionTarget, PersonModal, WarnModal } from "./HrModals";
import { WarningsLog } from "./HrPage";
import { HrRequests } from "./HrRequests";
import { MonthBars, PersonAvatar, STATUS_STYLE, StatusPill, monthLabel } from "./hrUi";

type Tab = "overview" | "rating" | "reports" | "events" | "control" | "proposals" | "warnings";

const TABS: { key: Tab; icon: typeof Users }[] = [
  { key: "overview", icon: BarChart3 },
  { key: "rating", icon: Trophy },
  { key: "reports", icon: FileCheck2 },
  { key: "events", icon: CalendarDays },
  { key: "control", icon: Users },
  { key: "proposals", icon: ClipboardList },
  { key: "warnings", icon: ShieldAlert },
];

export default function CuratorPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") as Tab) || "overview";
  const setTab = (next: Tab) =>
    setParams((p) => {
      p.set("tab", next);
      return p;
    });
  const [filters, setFilters] = useState<ControlFilters>(EMPTY_FILTERS);
  const [warnPeople, setWarnPeople] = useState<HrPerson[] | null>(null);
  const [action, setAction] = useState<{ target: ActionTarget; kind: HrKind } | null>(null);
  const [personId, setPersonId] = useState<string | null>(null);

  const access = useQuery({ queryKey: ["hr", "me"], queryFn: hrApi.me });
  const data = useQuery({ queryKey: ["hr", "curator"], queryFn: hrApi.curatorOverview, staleTime: 60_000 });

  if (access.isError || data.isError) return <ErrorState message={t("curator.noAccess")} />;
  if (!access.data || !data.data) return <Skeleton className="h-96 w-full" />;
  const caps = access.data;
  const d = data.data;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3 rounded-xl bg-gradient-to-br from-emerald-700 to-teal-600 p-5 text-white">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-emerald-100">{t("curator.agency")}</p>
          <h1 className="mt-1 flex items-center gap-2 font-display text-2xl font-bold">
            <Landmark className="h-6 w-6" aria-hidden />
            {t("curator.title")}
          </h1>
          <p className="mt-1 text-sm text-emerald-50">
            {caps.codes === null ? t("hr.republicScope") : d.regions.map((r) => r.name).join(", ")}
          </p>
        </div>
        <div className="grid grid-cols-3 gap-3 text-center">
          <Mini label={t("curator.myWarnings")} value={d.mine.warnings} />
          <Mini label={t("curator.myProposals")} value={d.mine.proposals} />
          <Mini label={t("curator.proposalsDone")} value={d.mine.proposals_done} />
        </div>
      </header>

      <nav className="flex gap-1 overflow-x-auto rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1">
        {TABS.map(({ key, icon: Icon }) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={cn(
              "inline-flex shrink-0 items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition",
              tab === key ? "bg-emerald-600 text-white shadow-sm" : "text-[rgb(var(--text-muted))] hover:bg-[rgb(var(--surface-muted))]",
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {t(`curator.tabs.${key}`)}
            {key === "reports" && d.missing_reports.length > 0 && (
              <span className="rounded-full bg-red-500 px-1.5 text-[11px] font-bold text-white">{d.missing_reports.length}</span>
            )}
          </button>
        ))}
      </nav>

      {tab === "overview" && (
        <Overview
          d={d}
          onOpen={setPersonId}
          onUnit={(code, unit) => {
            setFilters({ ...EMPTY_FILTERS, region: code, unit });
            setTab("control");
          }}
        />
      )}
      {tab === "rating" && <Rating d={d} onOpen={setPersonId} />}
      {tab === "reports" && <Reports d={d} onOpen={setPersonId} onWarn={(rows) => setWarnPeople(rows)} canWarn={caps.can_warn} />}
      {tab === "events" && <Events d={d} />}
      {tab === "control" && (
        <HrControl
          access={caps}
          data={{ months: d.months, current_month: d.current_month, items: d.ranking, summary: d.summary }}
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
      {tab === "proposals" && <HrRequests access={caps} onOpen={setPersonId} />}
      {tab === "warnings" && <WarningsLog onOpen={setPersonId} />}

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

/** Viloyat ichida: tumanlar (Sektor B) va OTMlar (Sektor A) kesimida nazorat */
function UnitBreakdown({ units, onOpen, onUnit }: { units: CuratorUnit[]; onOpen: (id: string) => void; onUnit: (name: string) => void }) {
  const { t } = useTranslation();
  const [kind, setKind] = useState<"district" | "otm">("district");
  const list = units.filter((u) => u.kind === kind);
  const tone = (v: number | null) => (v === null ? "" : v >= 60 ? "text-emerald-700" : v >= 30 ? "text-amber-700" : "text-red-700");
  return (
    <div className="space-y-2" onClick={(e) => e.stopPropagation()}>
      <div className="flex flex-wrap items-center gap-1">
        {(["district", "otm"] as const).map((k) => (
          <button
            key={k}
            type="button"
            onClick={() => setKind(k)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition",
              kind === k ? "bg-emerald-600 text-white" : "bg-[rgb(var(--surface))] text-[rgb(var(--text-muted))] hover:text-emerald-700",
            )}
          >
            {k === "district" ? <MapPin className="h-3.5 w-3.5" aria-hidden /> : <GraduationCap className="h-3.5 w-3.5" aria-hidden />}
            {t(`curator.units.${k}`)} · {units.filter((u) => u.kind === k).length}
          </button>
        ))}
        <span className="ml-auto text-[11px] text-[rgb(var(--text-muted))]">{t("curator.units.hint")}</span>
      </div>
      {list.length === 0 ? (
        <p className="rounded-lg bg-[rgb(var(--surface))] px-3 py-4 text-center text-xs text-[rgb(var(--text-muted))]">{t("curator.units.empty")}</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
          <table className="w-full min-w-[640px] text-xs">
            <thead className="text-[10px] uppercase text-[rgb(var(--text-muted))]">
              <tr className="border-b border-[rgb(var(--border))]">
                <th className="px-3 py-2 text-left">{t(`curator.units.${kind}`)}</th>
                <th className="px-2 py-2 text-left">{t("curator.units.chief")}</th>
                <th className="px-2 py-2 text-right">{t("curator.units.staff")}</th>
                <th className="px-2 py-2 text-right">{t("hr.activePct")}</th>
                <th className="px-2 py-2 text-right">{t("curator.reportsShort")}</th>
                <th className="px-2 py-2 text-right">{t("hr.avgShort")}</th>
                <th className="px-2 py-2 text-right">{t("hr.status.demote")}</th>
                <th className="px-3 py-2 text-right">{t("curator.membersShort")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[rgb(var(--border))]">
              {list.map((u) => (
                <tr
                  key={u.id}
                  className={cn(u.staff ? "cursor-pointer hover:bg-emerald-50/60" : "text-[rgb(var(--text-muted))]")}
                  onClick={() => u.staff && onUnit(u.name)}
                  title={u.staff ? t("curator.units.open") : t("curator.units.noStaff")}
                >
                  <td className="px-3 py-2 font-semibold">{u.name}</td>
                  <td className="px-2 py-2">
                    {u.chief ? (
                      <button
                        type="button"
                        className="block max-w-[190px] truncate text-left text-brand-700 hover:underline"
                        onClick={(e) => {
                          e.stopPropagation();
                          if (u.chief_id) onOpen(u.chief_id);
                        }}
                      >
                        {u.chief}
                      </button>
                    ) : (
                      <span className={u.staff ? "text-amber-700" : ""}>{u.staff ? t("curator.units.noChief") : "—"}</span>
                    )}
                  </td>
                  <td className={cn("px-2 py-2 text-right", !u.staff && "font-semibold text-red-600")}>{u.staff}</td>
                  <td className={cn("px-2 py-2 text-right font-semibold", tone(u.active_pct))}>{u.active_pct === null ? "—" : `${u.active_pct}%`}</td>
                  <td className={cn("px-2 py-2 text-right", tone(u.report_pct))}>
                    {u.report_pct === null ? "—" : `${u.report_pct}%`}
                    {u.due > 0 && <span className="ml-1 text-[10px] text-[rgb(var(--text-muted))]">{u.submitted}/{u.due}</span>}
                  </td>
                  <td className="px-2 py-2 text-right">{u.average ?? "—"}</td>
                  <td className={cn("px-2 py-2 text-right", u.demote ? "font-semibold text-red-700" : "text-[rgb(var(--text-muted))]")}>{u.demote || "—"}</td>
                  <td className="px-3 py-2 text-right">{u.members}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Mini({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-white/15 px-3 py-2 backdrop-blur">
      <p className="font-display text-xl font-bold">{value}</p>
      <p className="text-[11px] leading-tight text-emerald-50">{label}</p>
    </div>
  );
}

function Card({ icon: Icon, label, value, hint, tone }: { icon: typeof Users; label: string; value: string | number; hint?: string; tone: string }) {
  return (
    <div className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
      <span className={cn("inline-flex h-9 w-9 items-center justify-center rounded-lg", tone)}>
        <Icon className="h-5 w-5" aria-hidden />
      </span>
      <p className="mt-3 font-display text-2xl font-bold">{value}</p>
      <p className="text-sm text-[rgb(var(--text-muted))]">{label}</p>
      {hint && <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{hint}</p>}
    </div>
  );
}

function pct(part: number, total: number) {
  return total ? Math.round((100 * part) / total) : 0;
}

// ------------------------------------------------------------------ umumiy
function Overview({ d, onOpen, onUnit }: { d: CuratorOverview; onOpen: (id: string) => void; onUnit: (code: string, unit: string) => void }) {
  const [open, setOpen] = useState<string | null>(d.summary.regions.length === 1 ? d.summary.regions[0].code : null);
  const { t, i18n } = useTranslation();
  const total = d.summary.total;
  const due = d.compliance.reduce((s, c) => s + c.due, 0);
  const submitted = d.compliance.reduce((s, c) => s + c.submitted, 0);
  const members = d.coverage.reduce((s, c) => s + c.members, 0);
  const newMembers = d.coverage.reduce((s, c) => s + c.new_members, 0);
  const units = d.coverage.reduce((s, c) => s + c.otm_total + c.district_total, 0);
  const staffed = d.coverage.reduce((s, c) => s + c.otm_staffed + c.district_staffed, 0);
  const tasks = d.compliance.reduce((s, c) => s + c.current_tasks, 0);
  const top = d.ranking.slice(0, 5);

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Card icon={Activity} label={t("curator.kpi.active")} value={`${total.active_pct}%`} hint={t("curator.kpi.activeHint", { ok: total.ok, total: total.total })} tone="bg-emerald-50 text-emerald-700" />
        <Card icon={FileCheck2} label={t("curator.kpi.reports", { month: monthLabel(d.last_month, i18n.language) })} value={`${pct(submitted, due)}%`} hint={`${submitted} / ${due}`} tone="bg-brand-50 text-brand-700" />
        <Card icon={CalendarDays} label={t("curator.kpi.events")} value={d.events.total} hint={t("curator.kpi.attendees", { count: d.events.attendees })} tone="bg-violet-50 text-violet-700" />
        <Card icon={ClipboardList} label={t("curator.kpi.tasks")} value={tasks} hint={t("hr.thisMonth")} tone="bg-amber-50 text-amber-700" />
        <Card icon={Users} label={t("curator.kpi.staff")} value={total.total} hint={`${t("hr.track.main")}: ${total.main} · A: ${total.A} · B: ${total.B}`} tone="bg-slate-100 text-slate-700" />
        <Card icon={UserPlus} label={t("curator.kpi.members")} value={members} hint={t("curator.kpi.newMembers", { count: newMembers })} tone="bg-sky-50 text-sky-700" />
        <Card icon={Building2} label={t("curator.kpi.coverage")} value={`${pct(staffed, units)}%`} hint={`${staffed} / ${units}`} tone="bg-teal-50 text-teal-700" />
        <Card icon={ShieldAlert} label={t("hr.status.demote")} value={total.demote} hint={t("curator.kpi.riskHint")} tone="bg-red-50 text-red-700" />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
        <section className="overflow-hidden rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
          <h3 className="border-b border-[rgb(var(--border))] px-4 py-3 font-display text-base font-bold">{t("curator.byRegion")}</h3>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead className="bg-[rgb(var(--surface-muted))] text-xs uppercase text-[rgb(var(--text-muted))]">
                <tr>
                  <th className="px-4 py-2 text-left">{t("hr.region")}</th>
                  <th className="px-2 py-2 text-right">{t("hr.activePct")}</th>
                  <th className="px-2 py-2 text-right">{t("curator.reportsShort")}</th>
                  <th className="px-2 py-2 text-right">{t("hr.avgShort")}</th>
                  <th className="px-2 py-2 text-right">{t("curator.membersShort")}</th>
                  <th className="px-4 py-2 text-right">{t("curator.coverageShort")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgb(var(--border))]">
                {d.summary.regions.map((row) => {
                  const comp = d.compliance.find((c) => c.code === row.code);
                  const cov = d.coverage.find((c) => c.code === row.code);
                  const unitsTotal = (cov?.otm_total ?? 0) + (cov?.district_total ?? 0);
                  const unitsStaffed = (cov?.otm_staffed ?? 0) + (cov?.district_staffed ?? 0);
                  const expanded = open === row.code;
                  const regionUnits = d.units.filter((u) => u.code === row.code);
                  return (
                    <Fragment key={row.code}>
                    <tr
                      className={cn("cursor-pointer hover:bg-[rgb(var(--surface-muted))]", expanded && "bg-emerald-50/60")}
                      onClick={() => setOpen(expanded ? null : row.code)}
                    >
                      <td className="px-4 py-2.5 font-semibold">
                        <span className="inline-flex items-center gap-1.5">
                          <ChevronRight className={cn("h-4 w-4 shrink-0 text-[rgb(var(--text-muted))] transition", expanded && "rotate-90 text-emerald-600")} aria-hidden />
                          {row.name}
                        </span>
                      </td>
                      <td className={cn("px-2 py-2.5 text-right font-semibold", row.active_pct >= 60 ? "text-emerald-700" : row.active_pct >= 30 ? "text-amber-700" : "text-red-700")}>
                        {row.total ? `${row.active_pct}%` : "—"}
                      </td>
                      <td className="px-2 py-2.5 text-right">{comp?.pct ?? "—"}{comp?.pct !== null && comp?.pct !== undefined ? "%" : ""}</td>
                      <td className="px-2 py-2.5 text-right">{row.average ?? "—"}</td>
                      <td className="px-2 py-2.5 text-right">{cov?.members ?? 0}</td>
                      <td className="px-4 py-2.5 text-right">{unitsTotal ? `${unitsStaffed}/${unitsTotal}` : "—"}</td>
                    </tr>
                    {expanded && (
                      <tr>
                        <td colSpan={6} className="bg-[rgb(var(--surface-muted))] px-3 py-3">
                          <UnitBreakdown units={regionUnits} onOpen={onOpen} onUnit={(name) => onUnit(row.code, name)} />
                        </td>
                      </tr>
                    )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        <section className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
          <h3 className="flex items-center gap-2 border-b border-[rgb(var(--border))] px-4 py-3 font-display text-base font-bold">
            <Crown className="h-4 w-4 text-gold-500" aria-hidden />
            {t("curator.topFive")}
          </h3>
          <ol className="divide-y divide-[rgb(var(--border))]">
            {top.map((row) => (
              <li key={row.user_id}>
                <button type="button" onClick={() => onOpen(row.user_id)} className="flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-[rgb(var(--surface-muted))]">
                  <span className="w-6 text-center font-display font-bold text-[rgb(var(--text-muted))]">{row.rank}</span>
                  <PersonAvatar name={row.full_name} avatar={row.avatar} size="sm" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold">{row.full_name}</span>
                    <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{row.position}</span>
                  </span>
                  <span className="font-display font-bold text-brand-700">{row.rating}</span>
                </button>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ faollik reytingi
function Rating({ d, onOpen }: { d: CuratorOverview; onOpen: (id: string) => void }) {
  const { t } = useTranslation();
  const [track, setTrack] = useState<"" | HrTrack>("");
  const [region, setRegion] = useState("");
  const rows = useMemo(
    () => d.ranking.filter((r) => (!track || r.track === track) && (!region || r.district === region)),
    [d.ranking, track, region],
  );
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <div className="inline-flex overflow-hidden rounded-md border border-[rgb(var(--border))]">
          {(["", "main", "A", "B"] as const).map((value) => (
            <button
              key={value || "all"}
              type="button"
              onClick={() => setTrack(value)}
              className={cn("h-9 px-3 text-sm font-medium", track === value ? "bg-emerald-600 text-white" : "hover:bg-[rgb(var(--surface-muted))]")}
            >
              {value ? t(`hr.track.${value}`) : t("hr.all")}
            </button>
          ))}
        </div>
        {d.regions.length > 1 && (
          <select className={cn(inputClass, "h-9 w-auto py-0 text-sm")} value={region} onChange={(e) => setRegion(e.target.value)}>
            <option value="">{t("hr.allRegions")}</option>
            {d.regions.map((r) => (
              <option key={r.code} value={r.code}>{r.name}</option>
            ))}
          </select>
        )}
        <p className="text-xs text-[rgb(var(--text-muted))]">{t("curator.ratingHint")}</p>
      </div>
      <div className="overflow-x-auto rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
        <table className="w-full min-w-[760px] text-sm">
          <thead className="bg-[rgb(var(--surface-muted))] text-xs uppercase text-[rgb(var(--text-muted))]">
            <tr>
              <th className="w-12 px-3 py-2 text-center">#</th>
              <th className="px-2 py-2 text-left">{t("hr.person")}</th>
              <th className="px-2 py-2 text-left">{t("hr.region")}</th>
              <th className="px-2 py-2 text-center">{t("hr.months3")}</th>
              <th className="px-2 py-2 text-right">{t("hr.avgShort")}</th>
              <th className="px-2 py-2 text-right">{t("hr.rating")}</th>
              <th className="px-4 py-2 text-left">{t("curator.state")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[rgb(var(--border))]">
            {rows.map((row, index) => (
              <tr key={row.user_id} className={cn("cursor-pointer hover:bg-[rgb(var(--surface-muted))]", index < 3 && "bg-gold-500/5")} onClick={() => onOpen(row.user_id)}>
                <td className="px-3 py-2 text-center font-display font-bold">
                  {index === 0 ? <Crown className="mx-auto h-4 w-4 text-gold-500" /> : index < 3 ? <Medal className="mx-auto h-4 w-4 text-slate-400" /> : index + 1}
                </td>
                <td className="px-2 py-2">
                  <span className="flex items-center gap-2.5">
                    <PersonAvatar name={row.full_name} avatar={row.avatar} size="sm" />
                    <span className="min-w-0">
                      <span className="block truncate font-semibold">{row.full_name}</span>
                      <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                        {row.position}
                        {row.unit_name ? ` · ${row.unit_name}` : ""}
                      </span>
                    </span>
                  </span>
                </td>
                <td className="px-2 py-2 text-xs">{row.region_name}</td>
                <td className="px-2 py-2"><div className="flex justify-center"><MonthBars months={row.months} /></div></td>
                <td className={cn("px-2 py-2 text-right font-bold", STATUS_STYLE[row.status].text)}>{row.average ?? "—"}</td>
                <td className="px-2 py-2 text-right font-display font-bold text-brand-700">{row.rating}</td>
                <td className="px-4 py-2"><StatusPill status={row.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ hisobot ijrosi
function Reports({
  d,
  onOpen,
  onWarn,
  canWarn,
}: {
  d: CuratorOverview;
  onOpen: (id: string) => void;
  onWarn: (rows: HrPerson[]) => void;
  canWarn: boolean;
}) {
  const { t, i18n } = useTranslation();
  const people = d.ranking.filter((r) => d.missing_reports.some((m) => m.user_id === r.user_id));
  return (
    <div className="grid gap-5 xl:grid-cols-[1fr_1.2fr]">
      <section className="space-y-2 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
        <h3 className="font-display text-base font-bold">{t("curator.complianceTitle", { month: monthLabel(d.last_month, i18n.language) })}</h3>
        {d.compliance.map((row) => (
          <div key={row.code}>
            <div className="flex justify-between text-sm">
              <span className="font-medium">{row.name}</span>
              <span className="text-[rgb(var(--text-muted))]">
                {row.submitted}/{row.due} {row.pct !== null && <b className="ml-1 text-[rgb(var(--text))]">{row.pct}%</b>}
              </span>
            </div>
            <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100">
              <span
                className={cn("block h-full rounded-full", (row.pct ?? 0) >= 80 ? "bg-emerald-500" : (row.pct ?? 0) >= 50 ? "bg-amber-400" : "bg-red-500")}
                style={{ width: `${row.pct ?? 0}%` }}
              />
            </div>
            <p className="mt-0.5 text-[11px] text-[rgb(var(--text-muted))]">{t("curator.currentSubmitted", { count: row.current_submitted })}</p>
          </div>
        ))}
      </section>
      <section className="rounded-xl border border-red-200 bg-[rgb(var(--surface))]">
        <div className="flex flex-wrap items-center gap-2 border-b border-red-100 px-4 py-3">
          <FileWarning className="h-4 w-4 text-red-600" aria-hidden />
          <h3 className="flex-1 font-display text-base font-bold text-red-700">{t("curator.missingTitle", { count: d.missing_reports.length })}</h3>
          {canWarn && people.length > 0 && (
            <button
              type="button"
              onClick={() => onWarn(people)}
              className="inline-flex h-8 items-center gap-1 rounded-md border border-amber-300 px-2.5 text-xs font-semibold text-amber-800 hover:bg-amber-50"
            >
              <ShieldAlert className="h-3.5 w-3.5" aria-hidden />
              {t("curator.warnAll")}
            </button>
          )}
        </div>
        {d.missing_reports.length === 0 ? (
          <p className="px-4 py-10 text-center text-sm text-emerald-700">{t("curator.allSubmitted")}</p>
        ) : (
          <ul className="max-h-[520px] divide-y divide-[rgb(var(--border))] overflow-y-auto">
            {d.missing_reports.map((row) => (
              <li key={row.user_id}>
                <button type="button" onClick={() => onOpen(row.user_id)} className="flex w-full items-center gap-3 px-4 py-2 text-left hover:bg-red-50/40">
                  <span className="h-2 w-2 rounded-full bg-red-500" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold">{row.full_name}</span>
                    <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                      {row.region_name} · {row.position}
                    </span>
                  </span>
                  <span className="text-xs text-[rgb(var(--text-muted))]">{t(`hr.track.${row.track}`)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

// ------------------------------------------------------------------ tadbirlar
function Events({ d }: { d: CuratorOverview }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as "uz" | "ru" | "en";
  const months = Object.entries(d.events.by_month);
  const max = Math.max(1, ...months.map(([, v]) => v));
  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
        <h3 className="mb-3 font-display text-base font-bold">{t("curator.eventsByMonth")}</h3>
        {months.length === 0 ? (
          <p className="py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("curator.noEvents")}</p>
        ) : (
          <div className="flex h-36 items-end gap-4">
            {months.map(([month, count]) => (
              <div key={month} className="flex flex-1 flex-col items-center gap-1">
                <span className="text-sm font-bold">{count}</span>
                <div className="flex h-24 w-full items-end">
                  <span className="w-full rounded-t-md bg-violet-500" style={{ height: `${(count / max) * 100}%` }} />
                </div>
                <span className="text-xs uppercase text-[rgb(var(--text-muted))]">{monthLabel(month, i18n.language)}</span>
              </div>
            ))}
          </div>
        )}
      </section>
      <section className="overflow-x-auto rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
        <table className="w-full min-w-[640px] text-sm">
          <thead className="bg-[rgb(var(--surface-muted))] text-xs uppercase text-[rgb(var(--text-muted))]">
            <tr>
              <th className="px-4 py-2 text-left">{t("hr.date")}</th>
              <th className="px-2 py-2 text-left">{t("curator.event")}</th>
              <th className="px-2 py-2 text-left">{t("hr.region")}</th>
              <th className="px-2 py-2 text-left">{t("curator.organizer")}</th>
              <th className="px-4 py-2 text-right">{t("curator.attendees")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[rgb(var(--border))]">
            {d.events.items.map((e) => (
              <tr key={e.id}>
                <td className="whitespace-nowrap px-4 py-2.5 text-xs">{formatDate(e.starts_at, lang)}</td>
                <td className="px-2 py-2.5">
                  <span className="font-semibold">{e.title}</span>
                  {e.location && <span className="block text-xs text-[rgb(var(--text-muted))]">{e.location}</span>}
                </td>
                <td className="px-2 py-2.5 text-xs">{e.region_name}</td>
                <td className="px-2 py-2.5 text-xs">{e.created_by}</td>
                <td className="px-4 py-2.5 text-right font-semibold">{e.attendees}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {d.empty_units.length > 0 && (
        <section className="rounded-xl border border-amber-200 bg-amber-50/40 p-4">
          <h3 className="mb-2 flex items-center gap-2 font-display text-base font-bold text-amber-800">
            <Building2 className="h-4 w-4" aria-hidden />
            {t("curator.emptyUnits", { count: d.empty_units.length })}
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {d.empty_units.map((u) => (
              <span key={u.id} className="rounded-full bg-white px-2.5 py-1 text-xs ring-1 ring-amber-200">
                {u.name}
                {d.regions.length > 1 && u.region_name ? ` · ${u.region_name}` : ""}
              </span>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
