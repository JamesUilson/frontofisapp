import { useQuery } from "@tanstack/react-query";
import { Building2, CheckCircle2, CircleDashed, ClipboardCheck, FileText, Landmark, Search, UserCheck } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { sectorsApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { SectorBlock, SectorLetter } from "@/types/sector";

interface Props {
  sector: SectorLetter;
  /** Tanlangan viloyat kodi; bo'sh — butun respublika */
  regionCode: string;
  onSelectRegion: (code: string) => void;
}

function Stat({ icon: Icon, label, value, tone = "brand" }: {
  icon: typeof Landmark;
  label: string;
  value: string | number;
  tone?: "brand" | "emerald" | "amber";
}) {
  const tones = {
    brand: "bg-brand-50 text-brand-600",
    emerald: "bg-emerald-50 text-emerald-600",
    amber: "bg-amber-50 text-amber-600",
  };
  return (
    <div className="surface flex items-center gap-3 rounded-lg p-4">
      <span className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-lg", tones[tone])}>
        <Icon className="h-5 w-5" aria-hidden />
      </span>
      <div className="min-w-0">
        <p className="font-display text-xl font-extrabold leading-none tabular-nums">{value}</p>
        <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{label}</p>
      </div>
    </div>
  );
}

function Bar({ value }: { value: number }) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
      <div
        className={cn("h-full rounded-full", value >= 80 ? "bg-emerald-500" : value >= 40 ? "bg-amber-500" : "bg-brand-400")}
        style={{ width: `${Math.min(100, value)}%` }}
      />
    </div>
  );
}

/**
 * Front-ofislar sahifasidagi «Sektor A — OTMlar» va «Sektor B — tumanlar».
 *
 * Faqat birlik nomlari va avtomatik hisoblangan statistika ko'rsatiladi —
 * sektor xodimlarining ism-familiyasi saytda oshkor qilinmaydi.
 */
export function SectorsSection({ sector, regionCode, onSelectRegion }: Props) {
  const { t } = useTranslation();
  const lang = useLang();
  const [query, setQuery] = useState("");
  const kindKey = sector === "A" ? "otm" : "district";
  const unitWord = sector === "A" ? t("sector.otm") : t("sector.district");
  const unitsWord = sector === "A" ? t("sector.otmPlural") : t("sector.districtPlural");

  const overview = useQuery({
    queryKey: ["sectors-overview", lang],
    queryFn: () => sectorsApi.overview(lang),
    enabled: !regionCode,
  });
  const region = useQuery({
    queryKey: ["sectors-region", regionCode, lang],
    queryFn: () => sectorsApi.region(regionCode, lang),
    enabled: Boolean(regionCode),
  });

  const block: SectorBlock | undefined = region.data?.[kindKey];
  const items = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return (block?.items ?? []).filter(
      (item) => !needle || item.name.toLowerCase().includes(needle) || (item.short_name ?? "").toLowerCase().includes(needle),
    );
  }, [block, query]);

  // ------------------------------------------------ butun respublika kesimi
  if (!regionCode) {
    if (overview.isLoading || !overview.data) return <Skeleton className="h-72" />;
    const data = overview.data;
    const total = sector === "A" ? data.otm_total : data.district_total;
    const covered = sector === "A" ? data.otm_covered : data.district_covered;
    const coverage = total ? Math.round((covered / total) * 1000) / 10 : 0;

    return (
      <div className="space-y-5">
        <p className="text-sm text-[rgb(var(--text-muted))]">{t(sector === "A" ? "sector.aboutA" : "sector.aboutB")}</p>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
          <Stat icon={sector === "A" ? Landmark : Building2} label={t("sector.unitsTotal", { unit: unitsWord })} value={total} />
          <Stat icon={UserCheck} tone="emerald" label={t("sector.covered")} value={covered} />
          <Stat icon={CheckCircle2} tone="amber" label={t("sector.coverage")} value={`${coverage}%`} />
        </div>

        <div className="surface overflow-hidden rounded-lg">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-sm">
              <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs text-[rgb(var(--text-muted))]">
                <tr>
                  <th className="px-4 py-2.5 font-medium">{t("sector.region")}</th>
                  <th className="px-4 py-2.5 font-medium">{unitsWord}</th>
                  <th className="px-4 py-2.5 font-medium">{t("sector.covered")}</th>
                  <th className="w-48 px-4 py-2.5 font-medium">{t("sector.coverage")}</th>
                </tr>
              </thead>
              <tbody>
                {data.regions.map((row) => {
                  const rowTotal = sector === "A" ? row.otm_total : row.district_total;
                  const rowCovered = sector === "A" ? row.otm_covered : row.district_covered;
                  const rowCoverage = rowTotal ? Math.round((rowCovered / rowTotal) * 1000) / 10 : 0;
                  return (
                    <tr
                      key={row.code}
                      onClick={() => onSelectRegion(row.code)}
                      className="cursor-pointer border-t border-[rgb(var(--border))] transition-colors hover:bg-brand-50/50"
                    >
                      <td className="px-4 py-2.5 font-medium text-brand-700">{row.name}</td>
                      <td className="px-4 py-2.5 tabular-nums">{rowTotal}</td>
                      <td className="px-4 py-2.5 tabular-nums">{rowCovered}</td>
                      <td className="px-4 py-2.5">
                        <div className="flex items-center gap-2">
                          <Bar value={rowCoverage} />
                          <span className="w-12 text-right text-xs font-semibold tabular-nums">{rowCoverage}%</span>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
        <p className="text-xs text-[rgb(var(--text-muted))]">{t("sector.pickRegion")}</p>
      </div>
    );
  }

  // ------------------------------------------------------- bitta viloyat
  if (region.isLoading || !block) return <Skeleton className="h-72" />;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat icon={sector === "A" ? Landmark : Building2} label={t("sector.unitsTotal", { unit: unitsWord })} value={block.total} />
        <Stat icon={UserCheck} tone="emerald" label={t("sector.covered")} value={`${block.covered} · ${block.coverage}%`} />
        <Stat icon={FileText} label={t("sector.reportsAccepted")} value={block.reports} />
        <Stat icon={ClipboardCheck} tone="amber" label={t("sector.tasksDone")} value={block.tasks_done} />
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <p className="flex-1 text-sm">
          <span className="font-semibold">{t("sector.leadStatus")}: </span>
          {block.has_lead ? (
            <span className="text-emerald-700">{t("sector.leadAssigned")}</span>
          ) : (
            <span className="text-[rgb(var(--text-muted))]">{t("sector.leadMissing")}</span>
          )}
        </p>
        {block.items.length > 8 && (
          <label className="relative sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
            <input
              className={cn(inputClass, "pl-9")}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={t("sector.searchUnit", { unit: unitWord })}
            />
          </label>
        )}
      </div>

      {block.items.length === 0 ? (
        <p className="surface rounded-lg px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">
          {t(sector === "A" ? "sector.emptyA" : "sector.emptyB")}
        </p>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {items.map((item) => (
            <li key={item.id} className="surface flex flex-col gap-3 rounded-lg p-4">
              <div className="flex items-start gap-3">
                <span
                  className={cn(
                    "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg",
                    item.covered ? "bg-emerald-50 text-emerald-600" : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
                  )}
                >
                  {sector === "A" ? <Landmark className="h-4.5 w-4.5" aria-hidden /> : <Building2 className="h-4.5 w-4.5" aria-hidden />}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold leading-snug">{item.name}</p>
                  {item.short_name && <p className="text-xs text-[rgb(var(--text-muted))]">{item.short_name}</p>}
                </div>
              </div>
              <div className="mt-auto flex items-center justify-between gap-2 border-t border-[rgb(var(--border))] pt-3 text-xs">
                {item.covered ? (
                  <span className="inline-flex items-center gap-1 font-semibold text-emerald-700">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden />
                    {t("sector.hasCoordinator")}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[rgb(var(--text-muted))]">
                    <CircleDashed className="h-3.5 w-3.5" aria-hidden />
                    {t("sector.noCoordinator")}
                  </span>
                )}
                <span className="text-[rgb(var(--text-muted))]">
                  {t("sector.reportsShort", { count: item.reports })} · {t("sector.tasksShort", { count: item.tasks_done })}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
