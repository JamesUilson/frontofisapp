import { LayoutGrid, Map as MapIcon, MapPin, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { MemberCard } from "@/components/site/MemberCard";
import { MapLegend, MapMetricSwitch, RegionMap } from "@/components/site/RegionMap";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { inputClass } from "@/components/ui/Field";
import { CardSkeleton, Skeleton } from "@/components/ui/Skeleton";
import { useMembers, useRegionMap } from "@/hooks/useSite";
import { cn } from "@/lib/utils";

type View = "list" | "map";

export default function MembersPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const region = params.get("region");
  const [query, setQuery] = useState("");
  const [view, setView] = useState<View>("list");
  const [metric, setMetric] = useState<"members" | "employees" | "offices">("members");

  const { data: regions, isLoading: mapLoading } = useRegionMap();
  const { data: members, isLoading } = useMembers({
    region_code: region ?? undefined,
    q: query || undefined,
  });

  const activeRegion = regions?.find((item) => item.code === region);

  /** Hudud tanlanmagan bo'lsa — a'zolar viloyatlar bo'yicha guruhlanadi. */
  const groups = useMemo(() => {
    const list = members ?? [];
    if (region) return [{ code: region, name: activeRegion?.name ?? "", items: list }];

    const byCode = new Map<string, typeof list>();
    for (const member of list) {
      const key = member.region_code ?? "—";
      byCode.set(key, [...(byCode.get(key) ?? []), member]);
    }
    return (regions ?? [])
      .filter((item) => byCode.has(item.code))
      .map((item) => ({ code: item.code, name: item.name, items: byCode.get(item.code) ?? [] }))
      .concat(
        byCode.has("—")
          ? [{ code: "—", name: t("site.members.noRegion"), items: byCode.get("—") ?? [] }]
          : [],
      );
  }, [members, region, regions, activeRegion, t]);

  const setRegion = (code: string | null) => setParams(code ? { region: code } : {});

  return (
    <Container className="py-10">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="section-title mb-2">{t("site.members.title")}</h1>
          <p className="text-sm text-[rgb(var(--text-muted))]">{t("site.members.subtitle")}</p>
        </div>

        <div className="flex items-center gap-1 rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1">
          {(
            [
              { key: "list" as const, icon: LayoutGrid, label: t("site.members.viewList") },
              { key: "map" as const, icon: MapIcon, label: t("site.members.viewMap") },
            ]
          ).map(({ key, icon: Icon, label }) => (
            <button
              key={key}
              type="button"
              onClick={() => setView(key)}
              aria-pressed={view === key}
              className={cn(
                "inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-sm font-medium transition-colors",
                view === key ? "bg-brand-600 text-white" : "hover:text-brand-600",
              )}
            >
              <Icon className="h-4 w-4" aria-hidden />
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Qidiruv va hudud filtri — boshqaruv panelidagi kabi bir qatorda */}
      <div className="mb-6 flex flex-col gap-3 sm:flex-row">
        <label className="relative block flex-1 sm:max-w-md">
          <span className="sr-only">{t("common.search")}</span>
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]"
            aria-hidden
          />
          <input
            className={cn(inputClass, "pl-9")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("site.members.searchPlaceholder")}
          />
        </label>

        <label className="relative block sm:w-72">
          <span className="sr-only">{t("site.members.regionFilter")}</span>
          <MapPin
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]"
            aria-hidden
          />
          <select
            className={cn(inputClass, "pl-9", region && "border-brand-600 text-brand-700")}
            value={region ?? ""}
            onChange={(event) => setRegion(event.target.value || null)}
            aria-label={t("site.members.regionFilter")}
          >
            <option value="">{t("site.members.allRegions")}</option>
            {regions?.map((item) => (
              <option key={item.code} value={item.code}>
                {item.members > 0 ? `${item.name} (${item.members})` : item.name}
              </option>
            ))}
          </select>
        </label>
      </div>

      {view === "map" ? (
        <div className="surface rounded-lg p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <MapLegend
              labels={{
                none: t("site.map.legendNone"),
                has: t("site.map.legendHas"),
                selected: t("site.map.legendSelected"),
              }}
            />
            <MapMetricSwitch
              metric={metric}
              onChange={setMetric}
              labels={{
                members: t("site.map.members"),
                employees: t("site.map.employees"),
                offices: t("site.map.offices"),
              }}
            />
          </div>
          {mapLoading ? (
            <Skeleton className="h-72 w-full" />
          ) : (
            <RegionMap
              regions={regions ?? []}
              activeCode={region}
              metric={metric}
              onSelect={(code) => setRegion(code === region ? null : code)}
            />
          )}
          <p className="mt-3 text-xs text-[rgb(var(--text-muted))]">{t("site.map.hint")}</p>
        </div>
      ) : isLoading ? (
        <div className="grid auto-rows-fr gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      ) : (members?.length ?? 0) === 0 ? (
        <EmptyState message={t("site.members.empty")} />
      ) : (
        <div className="space-y-10">
          {groups.map((group) => (
            <section key={group.code}>
              {!region && (
                <h2 className="mb-4 flex items-center gap-3 font-display text-lg font-bold">
                  {group.name}
                  <span className="rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-700">
                    {group.items.length}
                  </span>
                </h2>
              )}
              <div className="grid auto-rows-fr gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {group.items.map((member) => (
                  <MemberCard key={member.id} member={member} />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </Container>
  );
}
