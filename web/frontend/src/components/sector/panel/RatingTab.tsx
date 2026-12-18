/** Sektor paneli — reyting: OTM/tumanlar indeksi, viloyatlar va xodimlar. */
import { useQuery } from "@tanstack/react-query";
import { Award, Medal, Trophy } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { RoleBadge, recentMonths } from "@/components/sector/panel/shared";
import { PercentBar } from "@/components/sector/SectorReportView";
import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, sectorsApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { MySector } from "@/types/sector";

function Place({ index }: { index: number }) {
  if (index === 0) return <Trophy className="h-5 w-5 text-amber-500" aria-label="1" />;
  if (index === 1) return <Medal className="h-5 w-5 text-slate-400" aria-label="2" />;
  if (index === 2) return <Award className="h-5 w-5 text-orange-500" aria-label="3" />;
  return <span className="w-5 text-center text-sm font-bold text-[rgb(var(--text-muted))]">{index + 1}</span>;
}

export function RatingTab({ me }: { me: MySector }) {
  const { t } = useTranslation();
  const months = recentMonths(6, 1);
  const [month, setMonth] = useState(months[0]);
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["sector-rating", month],
    queryFn: () => sectorsApi.rating(month),
  });
  const unitWord = me.sector === "A" ? t("sector.otmPlural") : t("sector.districtPlural");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <select className={cn(inputClass, "h-9 w-auto")} value={month} onChange={(event) => setMonth(event.target.value)}>
          {months.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
        <p className="text-xs text-[rgb(var(--text-muted))]">{t("sectorPanel.rating.formula")}</p>
      </div>

      {isLoading ? (
        <Skeleton className="h-80" />
      ) : isError || !data ? (
        <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(error)}</p>
      ) : (
        <>
          {data.regions.length > 0 && (
            <section className="surface overflow-hidden rounded-lg">
              <h3 className="border-b border-[rgb(var(--border))] px-4 py-3 font-display text-base font-bold">{t("sectorPanel.rating.regions")}</h3>
              {data.regions.map((region, index) => (
                <div key={region.code} className="grid grid-cols-[2rem_1fr_auto] items-center gap-3 border-b border-[rgb(var(--border))] px-4 py-2.5 last:border-b-0 sm:grid-cols-[2rem_1fr_8rem_10rem]">
                  <Place index={index} />
                  <span className="font-medium">{region.name}</span>
                  <span className="text-right text-sm tabular-nums sm:text-left">
                    {region.reports_submitted}/{region.people}
                  </span>
                  <PercentBar value={region.avg_kpi} className="col-span-3 sm:col-span-1" />
                </div>
              ))}
            </section>
          )}

          <section className="surface overflow-hidden rounded-lg">
            <h3 className="border-b border-[rgb(var(--border))] px-4 py-3 font-display text-base font-bold">
              {t("sectorPanel.rating.units", { unit: unitWord })}
            </h3>
            {data.units.length === 0 ? (
              <p className="px-4 py-8 text-center text-sm text-[rgb(var(--text-muted))]">{t("sectorPanel.rating.empty")}</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[680px] text-sm">
                  <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs text-[rgb(var(--text-muted))]">
                    <tr>
                      <th className="w-12 px-4 py-2" />
                      <th className="px-3 py-2 font-medium">{me.sector === "A" ? t("sector.otm") : t("sector.district")}</th>
                      <th className="px-3 py-2 font-medium">{t("sectorPanel.reportsShort")}</th>
                      <th className="px-3 py-2 font-medium">{t("sectorReport.kpiDone")}</th>
                      <th className="px-3 py-2 font-medium">{t("sectorReport.score")}</th>
                      <th className="px-3 py-2 font-medium">{t("sectorPanel.rating.index")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.units.map((unit, index) => (
                      <tr key={unit.id} className="border-t border-[rgb(var(--border))]">
                        <td className="px-4 py-2.5">
                          <Place index={index} />
                        </td>
                        <td className="px-3 py-2.5">
                          <p className="font-medium">{unit.name}</p>
                          {me.role === "sector_head" && <p className="text-xs text-[rgb(var(--text-muted))]">{unit.region_name}</p>}
                        </td>
                        <td className="px-3 py-2.5 tabular-nums">
                          {unit.submitted}/{unit.people}
                        </td>
                        <td className="px-3 py-2.5">
                          <PercentBar value={unit.avg_kpi} className="w-32" />
                        </td>
                        <td className="px-3 py-2.5 tabular-nums">{unit.avg_score ?? "—"}</td>
                        <td className="px-3 py-2.5">
                          <span className="rounded-full bg-brand-600 px-2.5 py-1 font-display text-sm font-bold text-white">{unit.index}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="surface overflow-hidden rounded-lg">
            <h3 className="border-b border-[rgb(var(--border))] px-4 py-3 font-display text-base font-bold">{t("sectorPanel.rating.people")}</h3>
            {data.people.slice(0, 30).map((person, index) => (
              <div key={person.user_id} className="grid grid-cols-[2rem_1fr_auto] items-center gap-3 border-b border-[rgb(var(--border))] px-4 py-2.5 last:border-b-0">
                <Place index={index} />
                <div className="min-w-0">
                  <p className="truncate font-medium">{person.full_name ?? person.user_id}</p>
                  <p className="flex items-center gap-2 truncate text-xs text-[rgb(var(--text-muted))]">
                    <RoleBadge role={person.role} />
                    <span className="truncate">{person.unit_name ?? person.region_name}</span>
                  </p>
                </div>
                <span className="font-display text-lg font-extrabold text-brand-600">{person.rating.toFixed(2)}</span>
              </div>
            ))}
          </section>
        </>
      )}
    </div>
  );
}
