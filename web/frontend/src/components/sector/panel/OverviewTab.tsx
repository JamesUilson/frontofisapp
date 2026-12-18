/** Sektor paneli — «Umumiy»: ko'rsatkichlar, viloyatlar / OTM-tumanlar kesimi. */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  BarChart3,
  Building2,
  CheckCircle2,
  Crown,
  Landmark,
  Layers,
  Pencil,
  Plus,
  Search,
  UserPlus,
  Users,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { PersonModal, type PersonDefaults } from "@/components/sector/panel/PersonModal";
import { Tile } from "@/components/sector/panel/shared";
import { PercentBar, ReportStatusChip } from "@/components/sector/SectorReportView";
import { Button } from "@/components/ui/Button";
import { Field, inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Switch } from "@/components/ui/Switch";
import { useRegions } from "@/hooks/useSite";
import { errorMessage, sectorsApi } from "@/lib/api";
import { percentText } from "@/lib/sectorReport";
import { cn } from "@/lib/utils";
import type { MySector, TeamUnit } from "@/types/sector";
import type { SectorReportStatus } from "@/types/sectorReport";

interface Props {
  me: MySector;
  /** Viloyat yoki birlik bo'yicha «Jamoa»ni ochish */
  onPeople: (filter: { region?: string; unit?: number }) => void;
}

function UnitModal({
  me,
  unit,
  open,
  onClose,
}: {
  me: MySector;
  unit: TeamUnit | null;
  open: boolean;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const { data: regions } = useRegions();
  const [name, setName] = useState(unit?.name ?? "");
  const [short, setShort] = useState(unit?.short_name ?? "");
  const [region, setRegion] = useState(unit?.region_code ?? (me.role === "sector_head" ? me.scope_codes[0] ?? "" : me.region_code ?? ""));
  const [active, setActive] = useState(unit?.is_active ?? true);
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () =>
      unit
        ? sectorsApi.updateMyUnit(unit.id, { name_uz: name.trim(), short_name: short.trim() || null, is_active: active })
        : sectorsApi.addMyUnit({ name_uz: name.trim(), short_name: short.trim() || null, region_code: region || null }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["my-sector"] });
      onClose();
    },
    onError: (err) => setError(errorMessage(err)),
  });
  const word = me.sector === "A" ? t("sector.otm") : t("sector.district");

  return (
    <Modal
      open={open}
      title={unit ? t("sectorPanel.editUnit", { unit: word }) : t("sectorPanel.addUnit", { unit: word })}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button loading={save.isPending} disabled={name.trim().length < 2} onClick={() => save.mutate()}>
            {t("common.save")}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
        {!unit && me.role === "sector_head" && (
          <Field label={t("sectorPanel.region")} required>
            <select className={inputClass} value={region} onChange={(event) => setRegion(event.target.value)}>
              {(regions ?? [])
                .filter((item) => me.scope_codes.includes(item.code))
                .map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.name}
                  </option>
                ))}
            </select>
          </Field>
        )}
        <Field label={t("sectorPanel.unitName")} required>
          <input className={inputClass} value={name} maxLength={255} onChange={(event) => setName(event.target.value)} />
        </Field>
        <Field label={t("sectorPanel.unitShort")} hint={t("sectorPanel.unitShortHint")}>
          <input className={inputClass} value={short} maxLength={64} onChange={(event) => setShort(event.target.value)} />
        </Field>
        {unit && (
          <Switch
            className="rounded-md border border-[rgb(var(--border))] px-3 py-2.5"
            label={t("sectorPanel.unitActive")}
            description={t("sectorPanel.unitActiveHint")}
            checked={active}
            onChange={setActive}
          />
        )}
      </div>
    </Modal>
  );
}

export function OverviewTab({ me, onPeople }: Props) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [person, setPerson] = useState<PersonDefaults | null>(null);
  const [unitModal, setUnitModal] = useState<{ unit: TeamUnit | null } | null>(null);
  const [query, setQuery] = useState("");
  const [onlyEmpty, setOnlyEmpty] = useState(false);
  const unitWord = me.sector === "A" ? t("sector.otm") : t("sector.district");
  const totals = me.totals;

  const units = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return me.units.filter(
      (unit) =>
        (!onlyEmpty || !unit.chief) &&
        (!needle ||
          unit.name.toLowerCase().includes(needle) ||
          (unit.chief?.full_name ?? "").toLowerCase().includes(needle)),
    );
  }, [me.units, query, onlyEmpty]);

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Tile icon={me.sector === "A" ? Landmark : Building2} label={t("sector.unitsTotal", { unit: unitWord })} value={totals.units ?? 0} />
        <Tile icon={Layers} label={t("sector.coverage")} value={`${totals.coverage ?? 0}%`} hint={t("sectorPanel.coveredHint", { count: totals.covered ?? 0 })} />
        <Tile icon={Users} label={t("sectorPanel.people")} value={totals.people ?? 0} hint={t("sectorPanel.chiefsHint", { count: totals.chiefs ?? 0 })} />
        <Tile
          icon={CheckCircle2}
          tone={(totals.reports_submitted ?? 0) >= (totals.reports_expected ?? 0) && (totals.reports_expected ?? 0) > 0 ? "emerald" : "amber"}
          label={t("sectorPanel.reportsFor", { month: me.report_month })}
          value={`${totals.reports_submitted ?? 0}/${totals.reports_expected ?? 0}`}
          hint={t("sectorPanel.avgKpi", { value: percentText(totals.avg_kpi ?? null) })}
        />
      </div>

      {/* Bosh koordinator: jamoa ijrosi */}
      {me.role === "sector_chief" && me.team && (
        <section className="surface rounded-xl p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 font-display text-base font-bold">
              <Crown className="h-5 w-5 text-amber-500" aria-hidden />
              {t("sectorReport.teamProgress")} · {me.team.month}
            </h2>
            <span className="rounded-full bg-brand-50 px-3 py-1 text-sm font-bold text-brand-700">
              {me.team.done} / {me.team.total}
            </span>
          </div>
          <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{t("sectorReport.teamRule")}</p>
          {me.team.missing.length > 0 && (
            <p className="mt-3 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">
              <b>{t("sectorPanel.notSubmittedYet")}:</b> {me.team.missing.map((item) => item.full_name ?? item.user_id).join(", ")}
            </p>
          )}
        </section>
      )}

      {/* Bosh muvofiqlashtiruvchi: viloyatlar kesimi */}
      {me.role === "sector_head" && (
        <section className="surface overflow-hidden rounded-lg">
          <h2 className="flex items-center gap-2 border-b border-[rgb(var(--border))] px-4 py-3 font-display text-base font-bold">
            <BarChart3 className="h-5 w-5 text-brand-600" aria-hidden />
            {t("sector.byRegion")}
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px] text-sm">
              <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs text-[rgb(var(--text-muted))]">
                <tr>
                  <th className="px-4 py-2 font-medium">{t("sector.region")}</th>
                  <th className="px-4 py-2 font-medium">{t("sector.lead")}</th>
                  <th className="px-4 py-2 font-medium">{t("sector.unitsShort", { unit: unitWord })}</th>
                  <th className="px-4 py-2 font-medium">{t("sectorPanel.chiefs")}</th>
                  <th className="px-4 py-2 font-medium">{t("sectorPanel.reportsShort")}</th>
                  <th className="px-4 py-2 font-medium">{t("sectorReport.kpiDone")}</th>
                </tr>
              </thead>
              <tbody>
                {me.regions.map((region) => (
                  <tr key={region.code} className="border-t border-[rgb(var(--border))]">
                    <td className="px-4 py-2.5">
                      <button type="button" onClick={() => onPeople({ region: region.code })} className="font-medium text-brand-700 hover:underline">
                        {region.name}
                      </button>
                    </td>
                    <td className="px-4 py-2.5">
                      {region.lead ? (
                        <div>
                          <p className="font-medium">{region.lead.full_name}</p>
                          <p className="text-xs text-[rgb(var(--text-muted))]">{region.lead.phone ?? region.lead.user_id}</p>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setPerson({ role: "sector_lead", region_code: region.code })}
                          className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold text-red-600 hover:bg-red-50"
                        >
                          <UserPlus className="h-3.5 w-3.5" aria-hidden />
                          {t("sectorPanel.assignLead")}
                        </button>
                      )}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums">
                      {region.units_covered} / {region.units_total}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums">{region.chiefs}</td>
                    <td className="px-4 py-2.5 tabular-nums">
                      {region.reports_submitted} / {region.people}
                    </td>
                    <td className="px-4 py-2.5">
                      <PercentBar value={region.avg_kpi} className="w-36" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* OTM / tumanlar */}
      <section className="surface overflow-hidden rounded-lg">
        <div className="flex flex-col gap-3 border-b border-[rgb(var(--border))] px-4 py-3 sm:flex-row sm:items-center">
          <h2 className="flex-1 font-display text-base font-bold">{t("sector.teamTitle", { unit: me.sector === "A" ? t("sector.otmPlural") : t("sector.districtPlural") })}</h2>
          {me.role !== "sector_chief" && (
            <>
              <label className="relative sm:w-56">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                <input className={cn(inputClass, "h-9 pl-9")} value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t("common.search")} />
              </label>
              <label className="inline-flex items-center gap-2 text-sm">
                <input type="checkbox" checked={onlyEmpty} onChange={(event) => setOnlyEmpty(event.target.checked)} className="h-4 w-4 accent-brand-600" />
                {t("sectorPanel.noChiefOnly")}
              </label>
            </>
          )}
          {me.can_manage_units && (
            <Button size="sm" variant="outline" onClick={() => setUnitModal({ unit: null })}>
              <Plus className="h-4 w-4" aria-hidden />
              {t("sectorPanel.addUnit", { unit: unitWord })}
            </Button>
          )}
        </div>
        {units.length === 0 ? (
          <p className="px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">{t("sector.noUnits")}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] text-sm">
              <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs text-[rgb(var(--text-muted))]">
                <tr>
                  <th className="px-4 py-2 font-medium">{unitWord}</th>
                  <th className="px-4 py-2 font-medium">{t("roles.sector_chief")}</th>
                  <th className="px-4 py-2 font-medium">{t("sectorPanel.coordinators")}</th>
                  <th className="px-4 py-2 font-medium">{t("sectorPanel.reportsShort")}</th>
                  <th className="px-4 py-2" />
                </tr>
              </thead>
              <tbody>
                {units.map((unit) => (
                  <tr key={unit.id} className="border-t border-[rgb(var(--border))] align-top">
                    <td className="px-4 py-2.5">
                      <button type="button" onClick={() => onPeople({ unit: unit.id })} className="text-left font-medium text-brand-700 hover:underline">
                        {unit.name}
                      </button>
                      {me.role === "sector_head" && unit.region_code && (
                        <p className="text-xs text-[rgb(var(--text-muted))]">{me.regions.find((r) => r.code === unit.region_code)?.name}</p>
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      {unit.chief ? (
                        <div>
                          <p className="font-medium">{unit.chief.full_name}</p>
                          <div className="mt-0.5 flex items-center gap-2">
                            <ReportStatusChip status={(unit.chief.report_status as SectorReportStatus | null) ?? null} />
                          </div>
                        </div>
                      ) : me.manage_roles.includes("sector_chief") ? (
                        <button
                          type="button"
                          onClick={() => setPerson({ role: "sector_chief", unit_id: unit.id, region_code: unit.region_code })}
                          className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold text-red-600 hover:bg-red-50"
                        >
                          <UserPlus className="h-3.5 w-3.5" aria-hidden />
                          {t("sectorPanel.assignChief")}
                        </button>
                      ) : (
                        <span className="text-xs font-semibold text-red-600">{t("sectorPanel.noChief")}</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      {unit.coordinators.length === 0 ? (
                        <span className="text-xs text-[rgb(var(--text-muted))]">—</span>
                      ) : (
                        <ul className="space-y-0.5">
                          {unit.coordinators.slice(0, me.role === "sector_chief" ? 50 : 3).map((member) => (
                            <li key={member.user_id} className="flex items-center gap-2 text-xs">
                              <span className="truncate">{member.full_name}</span>
                              {member.position && <span className="truncate text-[rgb(var(--text-muted))]">· {member.position}</span>}
                              <ReportStatusChip status={(member.report_status as SectorReportStatus | null) ?? null} />
                            </li>
                          ))}
                          {me.role !== "sector_chief" && unit.coordinators.length > 3 && (
                            <li className="text-xs text-brand-600">+{unit.coordinators.length - 3}</li>
                          )}
                        </ul>
                      )}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums">
                      {unit.submitted} / {unit.people}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <div className="inline-flex gap-0.5">
                        {me.manage_roles.includes("sector_coord") && (
                          <button
                            type="button"
                            onClick={() => setPerson({ role: "sector_coord", unit_id: unit.id, region_code: unit.region_code })}
                            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                            title={t("sectorPanel.addPerson")}
                          >
                            <UserPlus className="h-4 w-4" aria-hidden />
                          </button>
                        )}
                        {me.can_manage_units && (
                          <button
                            type="button"
                            onClick={() => setUnitModal({ unit })}
                            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                            title={t("common.edit")}
                          >
                            <Pencil className="h-4 w-4" aria-hidden />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <PersonModal
        open={person !== null}
        me={me}
        defaults={person ?? undefined}
        onClose={() => setPerson(null)}
        onSaved={() => {
          void queryClient.invalidateQueries({ queryKey: ["my-sector"] });
          void queryClient.invalidateQueries({ queryKey: ["sector-people"] });
        }}
      />
      {unitModal && <UnitModal me={me} unit={unitModal.unit} open onClose={() => setUnitModal(null)} />}
    </div>
  );
}
