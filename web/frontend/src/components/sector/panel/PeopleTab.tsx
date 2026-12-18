/** Sektor paneli — «Jamoa»: xodimlar ro'yxati, rol va lavozim, boshqaruv. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, KeyRound, Pencil, Phone, Search, UserMinus, UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { PersonModal, type PersonDefaults } from "@/components/sector/panel/PersonModal";
import { RoleBadge } from "@/components/sector/panel/shared";
import { PercentBar, ReportStatusChip } from "@/components/sector/SectorReportView";
import { Button } from "@/components/ui/Button";
import { inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useRegions } from "@/hooks/useSite";
import { errorMessage, sectorsApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { MySector, TeamMember } from "@/types/sector";
import type { SectorReportStatus } from "@/types/sectorReport";

interface Props {
  me: MySector;
  initialRegion?: string;
  initialUnit?: number | null;
}

export function PeopleTab({ me, initialRegion = "", initialUnit = null }: Props) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const { data: regions } = useRegions();
  const [region, setRegion] = useState(initialRegion);
  const [unit, setUnit] = useState<number | "">(initialUnit ?? "");
  const [role, setRole] = useState("");
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [modal, setModal] = useState<{ person: TeamMember | null; defaults?: PersonDefaults } | null>(null);
  const [demoting, setDemoting] = useState<TeamMember | null>(null);
  const [reason, setReason] = useState("");
  const [password, setPassword] = useState<{ user_id: string; password: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => setRegion(initialRegion), [initialRegion]);
  useEffect(() => setUnit(initialUnit ?? ""), [initialUnit]);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [query]);

  const people = useQuery({
    queryKey: ["sector-people", { region, unit, role, debounced }],
    queryFn: () =>
      sectorsApi.people({
        region: region || undefined,
        unit_id: unit || undefined,
        role: role || undefined,
        q: debounced || undefined,
      }),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["sector-people"] });
    void queryClient.invalidateQueries({ queryKey: ["my-sector"] });
  };

  const reset = useMutation({
    mutationFn: (userId: string) => sectorsApi.resetPassword(userId),
    onSuccess: (result) => setPassword(result),
    onError: (err) => setError(errorMessage(err)),
  });
  const demote = useMutation({
    mutationFn: () => sectorsApi.demote(demoting!.user_id, reason.trim() || null),
    onSuccess: () => {
      setDemoting(null);
      setReason("");
      refresh();
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const canManage = me.manage_roles.length > 0;
  const regionOptions = (regions ?? []).filter((item) => me.scope_codes.includes(item.code));
  const unitOptions = me.units.filter((item) => !region || item.region_code === region);
  const lowerRoles = ["sector_lead", "sector_chief", "sector_coord"].filter((value) =>
    me.role === "sector_head" ? true : me.role === "sector_lead" ? value !== "sector_lead" : value === "sector_coord",
  );
  const rows = people.data ?? [];

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        {me.role === "sector_head" && (
          <select className={cn(inputClass, "h-9 w-auto")} value={region} onChange={(event) => { setRegion(event.target.value); setUnit(""); }}>
            <option value="">{t("sectorReport.filters.allRegions")}</option>
            {regionOptions.map((item) => (
              <option key={item.code} value={item.code}>
                {item.name}
              </option>
            ))}
          </select>
        )}
        {me.role !== "sector_chief" && (
          <select className={cn(inputClass, "h-9 w-auto max-w-[16rem]")} value={unit} onChange={(event) => setUnit(Number(event.target.value) || "")}>
            <option value="">{me.sector === "A" ? t("sectorPanel.allOtm") : t("sectorPanel.allDistricts")}</option>
            {unitOptions.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        )}
        {lowerRoles.length > 1 && (
          <select className={cn(inputClass, "h-9 w-auto")} value={role} onChange={(event) => setRole(event.target.value)}>
            <option value="">{t("sectorReport.filters.allRoles")}</option>
            {lowerRoles.map((value) => (
              <option key={value} value={value}>
                {t(`roles.${value}`)}
              </option>
            ))}
          </select>
        )}
        <label className="relative min-w-[12rem] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
          <input className={cn(inputClass, "h-9 pl-9")} value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t("common.search")} />
        </label>
        {canManage && (
          <Button size="sm" onClick={() => setModal({ person: null, defaults: { region_code: region || undefined, unit_id: unit || undefined } })}>
            <UserPlus className="h-4 w-4" aria-hidden />
            {t("sectorPanel.addPerson")}
          </Button>
        )}
      </div>

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {people.isLoading ? (
        <Skeleton className="h-72" />
      ) : rows.length === 0 ? (
        <p className="surface rounded-lg px-4 py-12 text-center text-sm text-[rgb(var(--text-muted))]">{t("sectorPanel.noPeople")}</p>
      ) : (
        <div className="surface overflow-x-auto rounded-lg">
          <table className="w-full min-w-[860px] text-sm">
            <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs text-[rgb(var(--text-muted))]">
              <tr>
                <th className="px-4 py-2 font-medium">{t("sectorPanel.person")}</th>
                <th className="px-3 py-2 font-medium">{t("sectorPanel.roleAndPosition")}</th>
                <th className="px-3 py-2 font-medium">{me.sector === "A" ? t("sector.otm") : t("sector.district")}</th>
                <th className="px-3 py-2 font-medium">{t("sector.rating")}</th>
                <th className="px-3 py-2 font-medium">{t("sectorPanel.reportFor", { month: me.report_month })}</th>
                <th className="px-3 py-2" />
              </tr>
            </thead>
            <tbody>
              {rows.map((person) => (
                <tr key={person.user_id} className="border-t border-[rgb(var(--border))] align-top">
                  <td className="px-4 py-2.5">
                    <p className="font-medium">{person.full_name ?? person.user_id}</p>
                    <p className="flex items-center gap-1 text-xs text-[rgb(var(--text-muted))]">
                      {person.phone ? (
                        <>
                          <Phone className="h-3 w-3" aria-hidden />
                          {person.phone}
                        </>
                      ) : (
                        <span className="font-mono">{person.user_id}</span>
                      )}
                    </p>
                  </td>
                  <td className="px-3 py-2.5">
                    <RoleBadge role={person.role} />
                    <p className="mt-1 text-xs">{person.position ?? <span className="text-[rgb(var(--text-muted))]">{t("sectorPanel.noPosition")}</span>}</p>
                  </td>
                  <td className="px-3 py-2.5">
                    <p className="text-sm">{person.unit_name ?? "—"}</p>
                    {me.role === "sector_head" && <p className="text-xs text-[rgb(var(--text-muted))]">{person.region_name}</p>}
                  </td>
                  <td className="px-3 py-2.5 font-display font-bold text-brand-600">{person.rating.toFixed(2)}</td>
                  <td className="px-3 py-2.5">
                    <ReportStatusChip status={(person.report_status as SectorReportStatus | null) ?? null} />
                    {person.kpi_percent !== null && <PercentBar value={person.kpi_percent} className="mt-1 w-32" />}
                  </td>
                  <td className="px-3 py-2.5 text-right">
                    {person.can_manage && (
                      <div className="inline-flex gap-0.5">
                        <button type="button" onClick={() => setModal({ person })} className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600" title={t("common.edit")}>
                          <Pencil className="h-4 w-4" aria-hidden />
                        </button>
                        <button
                          type="button"
                          onClick={() => window.confirm(t("sectorPanel.confirmReset", { name: person.full_name })) && reset.mutate(person.user_id)}
                          className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                          title={t("sectorPanel.resetPassword")}
                        >
                          <KeyRound className="h-4 w-4" aria-hidden />
                        </button>
                        <button type="button" onClick={() => setDemoting(person)} className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600" title={t("sectorPanel.demote")}>
                          <UserMinus className="h-4 w-4" aria-hidden />
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <PersonModal
        open={modal !== null}
        me={me}
        person={modal?.person ?? null}
        defaults={modal?.defaults}
        onClose={() => setModal(null)}
        onSaved={refresh}
      />

      <Modal
        open={demoting !== null}
        title={t("sectorPanel.demoteTitle", { name: demoting?.full_name ?? "" })}
        onClose={() => setDemoting(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDemoting(null)}>
              {t("common.cancel")}
            </Button>
            <Button className="bg-red-600 hover:bg-red-700" loading={demote.isPending} onClick={() => demote.mutate()}>
              {t("sectorPanel.demote")}
            </Button>
          </>
        }
      >
        <p className="mb-3 text-sm text-[rgb(var(--text-muted))]">{t("sectorPanel.demoteHint")}</p>
        <textarea className={textareaClass} value={reason} onChange={(event) => setReason(event.target.value)} placeholder={t("sectorPanel.demoteReason")} maxLength={1000} />
      </Modal>

      <Modal open={password !== null} title={t("admin.users.passwordTitle")} onClose={() => setPassword(null)}>
        {password && (
          <div className="space-y-4 text-center">
            <p className="text-sm text-[rgb(var(--text-muted))]">
              ID: <b className="font-mono">{password.user_id}</b>
            </p>
            <div className="flex items-center justify-center gap-2">
              <code className="rounded bg-brand-50 px-4 py-2 font-mono text-lg font-bold text-brand-700">{password.password}</code>
              <button type="button" onClick={() => void navigator.clipboard?.writeText(password.password)} className="rounded-md border border-[rgb(var(--border))] p-2 hover:border-brand-600 hover:text-brand-600" title={t("admin.users.copy")}>
                <Copy className="h-4 w-4" aria-hidden />
              </button>
            </div>
            <p className="text-xs text-amber-700">{t("admin.users.passwordWarning")}</p>
          </div>
        )}
      </Modal>
    </div>
  );
}
