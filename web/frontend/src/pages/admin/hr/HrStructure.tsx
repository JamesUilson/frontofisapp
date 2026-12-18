/**
 * HR — hududning tashkiliy tuzilmasi (daraxt ko'rinishida).
 *
 * Viloyat bosh koordinatori → viloyat apparati → Sektor A (OTM) / Sektor B (tumanlar)
 * → sektor rahbari → birliklar → lavozimlar. Har bir o'rin — kim egallagan yoki bo'sh.
 * HR bo'sh o'ringa shu yerning o'zida odam tayinlaydi: a'zo (kadr so'rovi orqali)
 * yoki hududdagi mavjud koordinatorni boshqa o'ringa o'tkazadi.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Building2,
  CheckCircle2,
  ChevronDown,
  Crown,
  GraduationCap,
  Info,
  Landmark,
  MapPin,
  Plus,
  Search,
  UserPlus,
  Users,
} from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, hrApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { HrAccess, HrSlotPerson, HrStructure as Tree, HrStructureSlot, HrStructureUnit } from "@/types/hr";

import { PersonAvatar, STATUS_STYLE } from "./hrUi";

type Assign = { slot: HrStructureSlot; where: string };

export function HrStructure({ access, onOpen }: { access: HrAccess; onOpen: (userId: string) => void }) {
  const { t } = useTranslation();
  const regions = useQuery({ queryKey: ["hr", "structure", "regions"], queryFn: hrApi.structureRegions, staleTime: 60_000 });
  const [code, setCode] = useState<string>(access.regions.length === 1 ? access.regions[0].code : "");
  const [vacantOnly, setVacantOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [assign, setAssign] = useState<Assign | null>(null);

  useEffect(() => {
    if (!code && regions.data?.length) setCode(regions.data[0].code);
  }, [code, regions.data]);

  const tree = useQuery({
    queryKey: ["hr", "structure", code],
    queryFn: () => hrApi.structure(code),
    enabled: Boolean(code),
  });

  return (
    <div className="space-y-4">
      {/* ----------------------------------------------------- hudud tanlash */}
      {regions.isLoading && <Skeleton className="h-16 w-full" />}
      {regions.data && regions.data.length > 1 && (
        <div className="flex gap-2 overflow-x-auto pb-1">
          {regions.data.map((region) => (
            <button
              key={region.code}
              type="button"
              onClick={() => setCode(region.code)}
              className={cn(
                "flex shrink-0 flex-col items-start rounded-xl border px-3 py-2 text-left transition",
                code === region.code
                  ? "border-brand-600 bg-brand-600 text-white shadow-sm"
                  : "border-[rgb(var(--border))] bg-[rgb(var(--surface))] hover:border-brand-300",
              )}
            >
              <span className="text-sm font-semibold">{region.name}</span>
              <span className={cn("text-[11px]", code === region.code ? "text-white/80" : "text-[rgb(var(--text-muted))]")}>
                {t("hr.structure.peopleN", { count: region.people })}
                {!region.has_head && <span className="ml-1 font-semibold text-amber-500">· {t("hr.structure.noHead")}</span>}
              </span>
            </button>
          ))}
        </div>
      )}

      {tree.isLoading && <Skeleton className="h-[480px] w-full" />}
      {tree.isError && <ErrorState onRetry={() => void tree.refetch()} />}
      {tree.data && (
        <>
          <Toolbar data={tree.data} vacantOnly={vacantOnly} setVacantOnly={setVacantOnly} search={search} setSearch={setSearch} />
          <TreeView
            data={tree.data}
            vacantOnly={vacantOnly}
            search={search.trim().toLowerCase()}
            onOpen={onOpen}
            onAssign={tree.data.can_assign ? (slot, where) => setAssign({ slot, where }) : undefined}
          />
          <AssignModal target={assign} tree={tree.data} onClose={() => setAssign(null)} />
        </>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ toolbar */
function Toolbar({
  data,
  vacantOnly,
  setVacantOnly,
  search,
  setSearch,
}: {
  data: Tree;
  vacantOnly: boolean;
  setVacantOnly: (v: boolean) => void;
  search: string;
  setSearch: (v: string) => void;
}) {
  const { t } = useTranslation();
  const { slots, filled, people } = data.stats;
  const pct = slots ? Math.round((filled / slots) * 100) : 0;
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-3">
      <div className="flex min-w-[220px] flex-1 items-center gap-3">
        <div className="relative h-12 w-12 shrink-0">
          <svg viewBox="0 0 36 36" className="h-12 w-12 -rotate-90">
            <circle cx="18" cy="18" r="15.5" fill="none" stroke="rgb(var(--surface-muted))" strokeWidth="4" />
            <circle
              cx="18"
              cy="18"
              r="15.5"
              fill="none"
              stroke="currentColor"
              strokeWidth="4"
              strokeLinecap="round"
              strokeDasharray={`${(pct / 100) * 97.4} 97.4`}
              className="text-brand-600"
            />
          </svg>
          <span className="absolute inset-0 flex items-center justify-center text-[11px] font-bold">{pct}%</span>
        </div>
        <div>
          <p className="font-display text-base font-bold">{data.region.name}</p>
          <p className="text-xs text-[rgb(var(--text-muted))]">
            {t("hr.structure.filledOf", { filled, total: slots })} · {t("hr.structure.peopleN", { count: people })}
          </p>
        </div>
      </div>
      <label className="relative min-w-[200px] flex-1 sm:max-w-xs">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
        <input
          className={cn(inputClass, "pl-9")}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t("hr.structure.search")}
        />
      </label>
      <button
        type="button"
        onClick={() => setVacantOnly(!vacantOnly)}
        className={cn(
          "inline-flex items-center gap-2 rounded-xl border px-3 py-2 text-sm font-medium transition",
          vacantOnly ? "border-amber-400 bg-amber-50 text-amber-800" : "border-[rgb(var(--border))] hover:bg-[rgb(var(--surface-muted))]",
        )}
      >
        <span className={cn("h-2.5 w-2.5 rounded-full border-2", vacantOnly ? "border-amber-500 bg-amber-400" : "border-slate-300")} />
        {t("hr.structure.vacantOnly")}
      </button>
    </div>
  );
}

/* ------------------------------------------------------------------- daraxt */
function matches(slot: HrStructureSlot, search: string): boolean {
  if (!search) return true;
  if (slot.title.toLowerCase().includes(search)) return true;
  return slot.people.some((p) => p.name.toLowerCase().includes(search) || (p.phone ?? "").includes(search));
}

function visible(slot: HrStructureSlot, vacantOnly: boolean, search: string): boolean {
  if (vacantOnly && slot.people.length > 0 && !slot.multi) return false;
  return matches(slot, search);
}

function TreeView({
  data,
  vacantOnly,
  search,
  onOpen,
  onAssign,
}: {
  data: Tree;
  vacantOnly: boolean;
  search: string;
  onOpen: (id: string) => void;
  onAssign?: (slot: HrStructureSlot, where: string) => void;
}) {
  const { t } = useTranslation();
  const apparatus = data.apparatus.filter((s) => visible(s, vacantOnly, search));
  const filtering = vacantOnly || Boolean(search);

  return (
    <div className="rounded-2xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-3 sm:p-5">
      {/* ildiz */}
      <div className="mx-auto max-w-md">
        <SlotCard slot={data.head} root where={data.region.name} onOpen={onOpen} onAssign={onAssign} icon={<Crown className="h-4 w-4" />} />
      </div>
      <div className="mx-auto h-6 w-px bg-brand-200" aria-hidden />

      <div className="grid gap-4 lg:grid-cols-3">
        <Branch
          icon={<Landmark className="h-4 w-4" />}
          title={t("hr.structure.apparatus")}
          subtitle={t("hr.structure.filledOf", {
            filled: data.apparatus.filter((s) => s.people.length).length,
            total: data.apparatus.length,
          })}
          tone="brand"
        >
          {apparatus.length === 0 ? (
            <Empty />
          ) : (
            apparatus.map((slot) => (
              <Leaf key={slot.key}>
                <SlotCard slot={slot} where={t("hr.structure.apparatus")} onOpen={onOpen} onAssign={onAssign} />
              </Leaf>
            ))
          )}
        </Branch>

        {data.sectors.map((sector) => {
          const units = sector.units
            .map((unit) => ({ unit, slots: unit.slots.filter((s) => visible(s, vacantOnly, search)) }))
            .filter(({ unit, slots }) => slots.length > 0 || (!filtering && unit.slots.length === 0) || (search && unit.name.toLowerCase().includes(search)));
          const showLead = visible(sector.lead, vacantOnly, search);
          return (
            <Branch
              key={sector.sector}
              icon={sector.sector === "A" ? <GraduationCap className="h-4 w-4" /> : <MapPin className="h-4 w-4" />}
              title={sector.title}
              subtitle={t("hr.structure.unitsN", { count: sector.units.length })}
              tone={sector.sector === "A" ? "violet" : "teal"}
            >
              {showLead && (
                <Leaf>
                  <SlotCard slot={sector.lead} where={sector.title} onOpen={onOpen} onAssign={onAssign} icon={<Crown className="h-3.5 w-3.5" />} />
                </Leaf>
              )}
              {units.length === 0 && !showLead && <Empty />}
              {sector.units.length === 0 && <p className="pl-5 text-xs text-[rgb(var(--text-muted))]">{t("hr.structure.noUnits")}</p>}
              {units.map(({ unit, slots }) => (
                <Leaf key={unit.id}>
                  <UnitNode
                    unit={unit}
                    slots={slots}
                    forceOpen={filtering}
                    onOpen={onOpen}
                    onAssign={onAssign}
                  />
                </Leaf>
              ))}
            </Branch>
          );
        })}
      </div>

      <Legend />
    </div>
  );
}

const TONES = {
  brand: "bg-brand-50 text-brand-700 ring-brand-200",
  violet: "bg-violet-50 text-violet-700 ring-violet-200",
  teal: "bg-teal-50 text-teal-700 ring-teal-200",
};

function Branch({
  icon,
  title,
  subtitle,
  tone,
  children,
}: {
  icon: ReactNode;
  title: string;
  subtitle: string;
  tone: keyof typeof TONES;
  children: ReactNode;
}) {
  return (
    <section className="min-w-0">
      <div className={cn("flex items-center gap-2 rounded-xl px-3 py-2 ring-1", TONES[tone])}>
        {icon}
        <div className="min-w-0">
          <p className="truncate text-sm font-bold">{title}</p>
          <p className="text-[11px] opacity-80">{subtitle}</p>
        </div>
      </div>
      <ul className="ml-4 mt-1 space-y-2 border-l-2 border-dashed border-[rgb(var(--border))] pt-2">{children}</ul>
    </section>
  );
}

function Leaf({ children }: { children: ReactNode }) {
  return (
    <li className="relative pl-4">
      <span className="absolute left-0 top-5 h-0.5 w-3 bg-[rgb(var(--border))]" aria-hidden />
      {children}
    </li>
  );
}

function Empty() {
  const { t } = useTranslation();
  return <li className="pl-4 text-xs text-[rgb(var(--text-muted))]">{t("hr.structure.nothing")}</li>;
}

function UnitNode({
  unit,
  slots,
  forceOpen,
  onOpen,
  onAssign,
}: {
  unit: HrStructureUnit;
  slots: HrStructureSlot[];
  forceOpen: boolean;
  onOpen: (id: string) => void;
  onAssign?: (slot: HrStructureSlot, where: string) => void;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const expanded = open || forceOpen;
  const pct = unit.total ? Math.round((unit.filled / unit.total) * 100) : 0;
  return (
    <div className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
      <button type="button" onClick={() => setOpen(!open)} className="flex w-full items-center gap-2 px-3 py-2 text-left">
        <Building2 className="h-4 w-4 shrink-0 text-[rgb(var(--text-muted))]" aria-hidden />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold" title={unit.name}>{unit.short_name || unit.name}</p>
          <div className="mt-1 flex items-center gap-2">
            <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
              <span
                className={cn("block h-full rounded-full", pct >= 80 ? "bg-emerald-500" : pct >= 40 ? "bg-amber-400" : "bg-red-400")}
                style={{ width: `${pct}%` }}
              />
            </span>
            <span className="shrink-0 text-[11px] text-[rgb(var(--text-muted))]">
              {unit.filled}/{unit.total} · {t("hr.structure.peopleN", { count: unit.people })}
            </span>
          </div>
        </div>
        <ChevronDown className={cn("h-4 w-4 shrink-0 transition", expanded && "rotate-180")} aria-hidden />
      </button>
      {expanded && (
        <ul className="ml-5 space-y-2 border-l-2 border-dashed border-[rgb(var(--border))] pb-3 pr-2 pt-1">
          {slots.map((slot) => (
            <Leaf key={slot.key}>
              <SlotCard slot={slot} where={unit.name} compact onOpen={onOpen} onAssign={onAssign} />
            </Leaf>
          ))}
        </ul>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------- o'rin */
function SlotCard({
  slot,
  where,
  root,
  compact,
  icon,
  onOpen,
  onAssign,
}: {
  slot: HrStructureSlot;
  where: string;
  root?: boolean;
  compact?: boolean;
  icon?: ReactNode;
  onOpen: (id: string) => void;
  onAssign?: (slot: HrStructureSlot, where: string) => void;
}) {
  const { t } = useTranslation();
  const vacant = slot.people.length === 0;
  return (
    <div
      className={cn(
        "rounded-xl border p-2.5 transition",
        vacant ? "border-dashed border-amber-300 bg-amber-50/40" : "border-[rgb(var(--border))] bg-[rgb(var(--surface))]",
        root && !vacant && "border-brand-300 bg-gradient-to-br from-brand-50 to-white shadow-sm",
      )}
    >
      <div className="flex items-center gap-1.5">
        {icon && <span className="text-brand-600">{icon}</span>}
        <p className={cn("min-w-0 flex-1 truncate font-semibold", root ? "text-sm" : "text-[13px]")} title={slot.title}>
          {slot.title}
        </p>
        {slot.multi && slot.people.length > 0 && (
          <span className="rounded-full bg-[rgb(var(--surface-muted))] px-1.5 text-[10px] font-bold text-[rgb(var(--text-muted))]">
            {slot.people.length}
          </span>
        )}
        {onAssign && (vacant || slot.multi) && (
          <button
            type="button"
            onClick={() => onAssign(slot, where)}
            className={cn(
              "inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold transition",
              vacant ? "bg-amber-500 text-white hover:bg-amber-600" : "text-brand-700 hover:bg-brand-50",
            )}
            title={t("hr.structure.assign")}
          >
            {vacant ? <UserPlus className="h-3.5 w-3.5" aria-hidden /> : <Plus className="h-3.5 w-3.5" aria-hidden />}
            {vacant && t("hr.structure.assign")}
          </button>
        )}
      </div>
      {vacant ? (
        <p className="mt-1 text-[11px] text-amber-700">{t("hr.structure.vacant")}</p>
      ) : (
        <ul className={cn("mt-1.5 space-y-1", compact && slot.people.length > 4 && "max-h-48 overflow-y-auto pr-1")}>
          {slot.people.map((person) => (
            <PersonChip key={person.user_id} person={person} onOpen={onOpen} />
          ))}
        </ul>
      )}
    </div>
  );
}

function PersonChip({ person, onOpen }: { person: HrSlotPerson; onOpen: (id: string) => void }) {
  const { t } = useTranslation();
  const style = STATUS_STYLE[person.status] ?? STATUS_STYLE.new;
  return (
    <li>
      <button
        type="button"
        onClick={() => onOpen(person.user_id)}
        className="flex w-full items-center gap-2 rounded-lg px-1 py-0.5 text-left hover:bg-[rgb(var(--surface-muted))]"
      >
        <span className="relative">
          <PersonAvatar name={person.name} avatar={person.avatar} size="sm" />
          <span className={cn("absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full ring-2 ring-white", style.dot)} aria-hidden />
        </span>
        <span className="min-w-0 flex-1 truncate text-[13px]">{person.name}</span>
        <span
          className={cn("shrink-0 rounded-md px-1.5 text-[11px] font-bold tabular-nums", style.soft, style.text)}
          title={t("hr.structure.scoreHint", { avg: person.average ?? "—", now: person.current ?? "—" })}
        >
          {person.current ?? "—"}
        </span>
      </button>
    </li>
  );
}

function Legend() {
  const { t } = useTranslation();
  return (
    <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-[rgb(var(--border))] pt-3 text-[11px] text-[rgb(var(--text-muted))]">
      {(["ok", "warn", "demote", "new"] as const).map((status) => (
        <span key={status} className="inline-flex items-center gap-1.5">
          <span className={cn("h-2 w-2 rounded-full", STATUS_STYLE[status].dot)} />
          {t(`hr.status.${status}`)}
        </span>
      ))}
      <span className="inline-flex items-center gap-1.5">
        <span className="h-3 w-5 rounded border border-dashed border-amber-400 bg-amber-50" />
        {t("hr.structure.vacant")}
      </span>
      <span>· {t("hr.structure.legendScore")}</span>
    </div>
  );
}

/* ------------------------------------------------------------ tayinlash */
type Pick = { user_id: string; name: string; avatar: string | null; note: string; kind: "member" | "staff" };

function AssignModal({ target, tree, onClose }: { target: Assign | null; tree: Tree; onClose: () => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"member" | "staff">("member");
  const [q, setQ] = useState("");
  const [picked, setPicked] = useState<Pick | null>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const open = Boolean(target);

  useEffect(() => {
    if (open) {
      setTab("member");
      setQ("");
      setPicked(null);
      setReason("");
      setError(null);
      setDone(null);
    }
  }, [open, target?.slot.key]);

  const candidates = useQuery({
    queryKey: ["hr", "candidates", tree.region.code, q],
    queryFn: () => hrApi.candidates(tree.region.code, q),
    enabled: open && tab === "member",
    staleTime: 30_000,
  });

  const staff = useMemo(() => {
    const all: { person: HrSlotPerson; title: string }[] = [];
    const add = (slot: HrStructureSlot) => slot.people.forEach((person) => all.push({ person, title: slot.title }));
    add(tree.head);
    tree.apparatus.forEach(add);
    tree.sectors.forEach((sector) => {
      add(sector.lead);
      sector.units.forEach((unit) => unit.slots.forEach(add));
    });
    const seen = new Set<string>();
    const needle = q.trim().toLowerCase();
    return all.filter(({ person }) => {
      if (seen.has(person.user_id)) return false;
      seen.add(person.user_id);
      if (target?.slot.people.some((p) => p.user_id === person.user_id)) return false;
      return !needle || person.name.toLowerCase().includes(needle);
    });
  }, [tree, q, target]);

  const save = useMutation({
    mutationFn: () =>
      hrApi.structureAssign({ ...target!.slot.slot, user_id: picked!.user_id, reason: reason.trim() || undefined }),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ["hr"] });
      setDone(result.done ? t("hr.structure.doneMoved", { name: picked?.name }) : t("hr.structure.doneRequest", { name: picked?.name }));
    },
    onError: (err) => setError(errorMessage(err)),
  });

  if (!target) return null;
  const { slot, where } = target;

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title={t("hr.structure.assignTitle", { title: slot.title })}
      footer={
        done ? (
          <Button onClick={onClose}>{t("common.close")}</Button>
        ) : (
          <>
            <Button variant="ghost" onClick={onClose}>{t("common.cancel")}</Button>
            <Button disabled={!picked} loading={save.isPending} onClick={() => save.mutate()}>
              <UserPlus className="h-4 w-4" aria-hidden />
              {t("hr.structure.assign")}
            </Button>
          </>
        )
      }
    >
      {done ? (
        <div className="flex flex-col items-center gap-3 py-6 text-center">
          <CheckCircle2 className="h-12 w-12 text-emerald-500" aria-hidden />
          <p className="max-w-sm text-sm">{done}</p>
        </div>
      ) : (
        <div className="space-y-4">
          <p className="flex items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]">
            <MapPin className="h-3.5 w-3.5" aria-hidden />
            {tree.region.name} · {where}
          </p>

          <div className="flex gap-1 rounded-xl bg-[rgb(var(--surface-muted))] p-1">
            {(["member", "staff"] as const).map((key) => (
              <button
                key={key}
                type="button"
                onClick={() => {
                  setTab(key);
                  setPicked(null);
                }}
                className={cn(
                  "flex flex-1 items-center justify-center gap-1.5 rounded-lg py-1.5 text-sm font-medium transition",
                  tab === key ? "bg-[rgb(var(--surface))] shadow-sm" : "text-[rgb(var(--text-muted))]",
                )}
              >
                {key === "member" ? <UserPlus className="h-4 w-4" aria-hidden /> : <Users className="h-4 w-4" aria-hidden />}
                {t(`hr.structure.from.${key}`)}
              </button>
            ))}
          </div>

          <label className="relative block">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
            <input className={cn(inputClass, "pl-9")} value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("hr.structure.searchPerson")} />
          </label>

          <ul className="max-h-64 space-y-1 overflow-y-auto rounded-xl border border-[rgb(var(--border))] p-1">
            {tab === "member" && candidates.isLoading && <Skeleton className="h-24 w-full" />}
            {tab === "member" &&
              candidates.data?.map((c) => (
                <PickRow
                  key={c.user_id}
                  active={picked?.user_id === c.user_id}
                  onPick={() =>
                    setPicked({ user_id: c.user_id, name: c.full_name ?? c.user_id, avatar: c.avatar, note: "", kind: "member" })
                  }
                  name={c.full_name ?? c.user_id}
                  avatar={c.avatar}
                  meta={
                    <>
                      {t("hr.structure.rating", { value: c.rating })}
                      {c.was_coordinator && <span className="ml-1.5 rounded bg-sky-50 px-1 text-sky-700">{t("hr.structure.wasCoordinator")}</span>}
                    </>
                  }
                />
              ))}
            {tab === "member" && candidates.data?.length === 0 && <EmptyRow />}
            {tab === "staff" &&
              staff.map(({ person, title }) => (
                <PickRow
                  key={person.user_id}
                  active={picked?.user_id === person.user_id}
                  onPick={() => setPicked({ user_id: person.user_id, name: person.name, avatar: person.avatar, note: title, kind: "staff" })}
                  name={person.name}
                  avatar={person.avatar}
                  meta={t("hr.structure.nowAt", { title })}
                />
              ))}
            {tab === "staff" && staff.length === 0 && <EmptyRow />}
          </ul>

          <Field label={t("hr.structure.reason")}>
            <textarea className={textareaClass} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} placeholder={t("hr.structure.reasonPh")} />
          </Field>

          <p className="flex items-start gap-2 rounded-xl bg-sky-50 p-3 text-xs text-sky-800">
            <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            {tab === "member"
              ? tree.direct
                ? t("hr.structure.hintMemberDirect")
                : t("hr.structure.hintMemberRequest")
              : tree.direct
                ? t("hr.structure.hintStaffDirect")
                : t("hr.structure.hintStaffRegional")}
          </p>
          {error && <p className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        </div>
      )}
    </Modal>
  );
}

function PickRow({
  name,
  avatar,
  meta,
  active,
  onPick,
}: {
  name: string;
  avatar: string | null;
  meta: ReactNode;
  active: boolean;
  onPick: () => void;
}) {
  return (
    <li>
      <button
        type="button"
        onClick={onPick}
        className={cn(
          "flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-left transition",
          active ? "bg-brand-600 text-white" : "hover:bg-[rgb(var(--surface-muted))]",
        )}
      >
        <PersonAvatar name={name} avatar={avatar} size="sm" />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-medium">{name}</span>
          <span className={cn("block truncate text-[11px]", active ? "text-white/80" : "text-[rgb(var(--text-muted))]")}>{meta}</span>
        </span>
        {active && <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden />}
      </button>
    </li>
  );
}

function EmptyRow() {
  const { t } = useTranslation();
  return <li className="p-4 text-center text-xs text-[rgb(var(--text-muted))]">{t("hr.structure.noCandidates")}</li>;
}
