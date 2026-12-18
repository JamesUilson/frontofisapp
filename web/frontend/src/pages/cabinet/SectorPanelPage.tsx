/**
 * Sektor paneli — bosh muvofiqlashtiruvchi, viloyat muvofiqlashtiruvchisi
 * va sektor bosh koordinatori uchun yagona boshqaruv joyi:
 *
 *   Umumiy · Jamoa · Hisobotlar · KPI · Topshiriqlar · Reyting
 */
import { useQuery } from "@tanstack/react-query";
import { BarChart3, ClipboardList, FileText, LayoutGrid, Target, Users } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { KpiTab } from "@/components/sector/panel/KpiTab";
import { OverviewTab } from "@/components/sector/panel/OverviewTab";
import { PeopleTab } from "@/components/sector/panel/PeopleTab";
import { RatingTab } from "@/components/sector/panel/RatingTab";
import { TasksTab } from "@/components/sector/panel/TasksTab";
import { SectorReportsBoard } from "@/components/sector/SectorReportsBoard";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, sectorsApi } from "@/lib/api";
import { cn } from "@/lib/utils";

const TABS = [
  { key: "overview", icon: LayoutGrid },
  { key: "people", icon: Users },
  { key: "reports", icon: FileText },
  { key: "kpi", icon: Target },
  { key: "tasks", icon: ClipboardList },
  { key: "rating", icon: BarChart3 },
] as const;
type TabKey = (typeof TABS)[number]["key"];

export default function SectorPanelPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const tab = (TABS.some((item) => item.key === params.get("tab")) ? params.get("tab") : "overview") as TabKey;
  const [peopleFilter, setPeopleFilter] = useState<{ region?: string; unit?: number }>({});

  const { data, isLoading, isError, error } = useQuery({ queryKey: ["my-sector"], queryFn: sectorsApi.mine });

  const go = (key: TabKey) => {
    const next = new URLSearchParams(params);
    if (key === "overview") next.delete("tab");
    else next.set("tab", key);
    setParams(next, { replace: true });
  };

  if (isLoading) return <Skeleton className="h-96" />;
  if (isError || !data) {
    return <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(error)}</p>;
  }

  const title =
    data.deputy
      ? t(`admin.users.deputyShort${data.sector}`)
      : data.role === "sector_head"
      ? t("sectorPanel.titleHead")
      : data.role === "sector_lead"
        ? t("sectorPanel.titleLead", { region: data.region_name ?? "" })
        : t("sectorPanel.titleChief", { unit: data.units[0]?.name ?? "" });
  const lowerRoles =
    data.role === "sector_head"
      ? ["sector_lead", "sector_chief", "sector_coord"]
      : data.role === "sector_lead"
        ? ["sector_chief", "sector_coord"]
        : ["sector_coord"];

  return (
    <div className="space-y-5">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-brand-600">{data.sector_title}</p>
        <h1 className="font-display text-xl font-extrabold sm:text-2xl">{title}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("sector.reportMonth", { month: data.report_month })}</p>
      </div>

      <nav className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-1" aria-label={t("sectorPanel.tabsLabel")}>
        {TABS.map(({ key, icon: Icon }) => (
          <button
            key={key}
            type="button"
            onClick={() => go(key)}
            aria-current={tab === key ? "page" : undefined}
            className={cn(
              "inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-semibold transition-colors",
              tab === key
                ? "bg-brand-600 text-white shadow-sm"
                : "bg-[rgb(var(--surface))] text-[rgb(var(--text-muted))] ring-1 ring-[rgb(var(--border))] hover:text-brand-600",
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {t(`sectorPanel.tab.${key}`)}
            {key === "reports" && data.todo_reports > 0 && (
              <span className={cn("rounded-full px-1.5 text-[11px] font-bold", tab === key ? "bg-white/25" : "bg-amber-100 text-amber-800")}>
                {data.todo_reports}
              </span>
            )}
          </button>
        ))}
      </nav>

      {tab === "overview" && (
        <OverviewTab
          me={data}
          onPeople={(filter) => {
            setPeopleFilter(filter);
            go("people");
          }}
        />
      )}
      {tab === "people" && <PeopleTab me={data} initialRegion={peopleFilter.region ?? ""} initialUnit={peopleFilter.unit ?? null} />}
      {tab === "reports" && (
        <SectorReportsBoard regionCodes={data.role === "sector_head" ? data.scope_codes : undefined} roles={lowerRoles} />
      )}
      {tab === "kpi" && <KpiTab />}
      {tab === "tasks" && <TasksTab me={data} />}
      {tab === "rating" && <RatingTab me={data} />}
    </div>
  );
}
