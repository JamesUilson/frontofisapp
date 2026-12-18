import { useQuery } from "@tanstack/react-query";
import { Building2, Landmark, Trophy, Users } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";

import { DistrictMap, DistrictPanel } from "@/components/site/DistrictMap";
import { RegionMap } from "@/components/site/RegionMap";
import { SectorsSection } from "@/components/site/SectorsSection";
import { Container } from "@/components/ui/Container";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Skeleton } from "@/components/ui/Skeleton";
import { useRegionMap } from "@/hooks/useSite";
import { sectorsApi } from "@/lib/api";
import { cn } from "@/lib/utils";

export default function OfficesPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const { data: regions, isLoading } = useRegionMap();
  const [params, setParams] = useSearchParams();
  const region = params.get("region") ?? "";
  const district = params.get("district");
  // Viloyat tanlanganda — tumanlar xaritasi va Sektor B jamoalari
  const districtMap = useQuery({
    queryKey: ["district-map", region, lang],
    queryFn: () => sectorsApi.districtMap(region, lang),
    enabled: Boolean(region),
    staleTime: 5 * 60_000,
  });
  // Bo'lim: asosiy tarkib, Sektor A (OTMlar) yoki Sektor B (tumanlar)
  const tabParam = params.get("tab");
  // Bo'lim: Sektor A (OTMlar) yoki Sektor B (tumanlar); eski «main» havolalari — Sektor A
  const tab: "A" | "B" = tabParam === "B" ? "B" : "A";

  const active = regions?.find((item) => item.code === region);
  const update = (next: { region?: string; tab?: string; district?: string | null }) => {
    const values: Record<string, string> = {};
    const nextRegion = next.region ?? region;
    const nextTab = next.tab ?? tab;
    // Viloyat almashsa — tanlangan tuman tozalanadi
    const nextDistrict = next.district !== undefined ? next.district : next.region !== undefined ? null : district;
    if (nextRegion) values.region = nextRegion;
    if (nextTab === "B") values.tab = nextTab;
    if (nextRegion && nextDistrict) values.district = nextDistrict;
    setParams(values, { replace: next.district !== undefined });
  };
  const setDistrict = (key: string | null) => update({ district: key });
  const setRegion = (code: string) => update({ region: code });

  return (
    <Container className="py-10">
      <h1 className="section-title mb-2">{t("home.offices")}</h1>
      <p className="mb-6 text-sm text-[rgb(var(--text-muted))]">{t("home.officesSubtitle")}</p>

      <div className="mb-8 grid gap-5 lg:grid-cols-5">
        <div className="surface rounded-lg p-4 lg:col-span-3">
          {region && districtMap.data?.view_box ? (
            <DistrictMap
              data={districtMap.data}
              selected={district}
              onSelect={setDistrict}
              onBack={() => setRegion("")}
            />
          ) : isLoading || (region && districtMap.isLoading) ? (
            <Skeleton className="h-72 w-full" />
          ) : (
            <>
              <RegionMap
                regions={regions ?? []}
                activeCode={region || null}
                metric="offices"
                onSelect={(code) => setRegion(code === region ? "" : code)}
              />
              <p className="mt-2 text-xs text-[rgb(var(--text-muted))]">{t("site.map.hint")}</p>
            </>
          )}
        </div>

        <div className="lg:col-span-2">
          <div className="surface h-full rounded-lg p-4">
            <h2 className="mb-3 font-display text-base font-bold">
              {active ? active.name : t("common.all")}
            </h2>

            <dl className="mb-4 grid grid-cols-3 gap-2 text-center">
              {[
                { label: t("site.map.offices"), value: active?.offices ?? (regions ?? []).reduce((s, r) => s + r.offices, 0) },
                { label: t("site.map.employees"), value: active?.employees ?? (regions ?? []).reduce((s, r) => s + r.employees, 0) },
                { label: t("site.map.members"), value: active?.members ?? (regions ?? []).reduce((s, r) => s + r.members, 0) },
              ].map((item) => (
                <div key={item.label} className="rounded-md bg-[rgb(var(--surface-muted))] py-2">
                  <dd className="font-display text-lg font-extrabold leading-none">{item.value}</dd>
                  <dt className="mt-1 text-[11px] text-[rgb(var(--text-muted))]">{item.label}</dt>
                </div>
              ))}
            </dl>

            <div className="grid gap-2">
              <Link
                to={region ? `/rating?region=${region}` : "/rating"}
                className="flex h-10 items-center justify-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
              >
                <Trophy className="h-4 w-4" aria-hidden />
                {t("site.coordinators.title")}
              </Link>
              <Link
                to={region ? `/members?region=${region}` : "/members"}
                className="flex h-10 items-center justify-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
              >
                <Users className="h-4 w-4" aria-hidden />
                {t("site.members.title")}
              </Link>
            </div>

            {region && districtMap.data ? (
              <div className="mt-5 border-t border-[rgb(var(--border))] pt-4">
                <DistrictPanel data={districtMap.data} selected={district} onSelect={setDistrict} />
              </div>
            ) : (
              <div className="mt-4 flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() => setRegion("")}
                  className={cn(
                    "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                    !region
                      ? "border-brand-600 bg-brand-600 text-white"
                      : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
                  )}
                >
                  {t("common.all")}
                </button>
                {regions?.map((item) => (
                  <button
                    key={item.code}
                    type="button"
                    onClick={() => setRegion(item.code)}
                    className={cn(
                      "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                      region === item.code
                        ? "border-brand-600 bg-brand-600 text-white"
                        : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
                    )}
                  >
                    {item.name}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Sektorlar: A — OTMlar, B — tumanlar */}
      <h2 className="mb-3 font-display text-xl font-bold">{t("sector.sectionTitle")}</h2>
      <div className="mb-5 flex flex-wrap items-center gap-2 border-b border-[rgb(var(--border))]">
        {(
          [
            { key: "A" as const, icon: Landmark, label: t("sector.tabA") },
            { key: "B" as const, icon: Building2, label: t("sector.tabB") },
          ]
        ).map(({ key, icon: Icon, label }) => (
          <button
            key={key}
            type="button"
            onClick={() => update({ tab: key })}
            aria-pressed={tab === key}
            className={cn(
              "-mb-px inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-semibold transition-colors",
              tab === key
                ? "border-brand-600 text-brand-700"
                : "border-transparent text-[rgb(var(--text-muted))] hover:text-brand-600",
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {label}
          </button>
        ))}
        {region && active && (
          <span className="ml-auto pb-2 text-sm text-[rgb(var(--text-muted))]">{active.name}</span>
        )}
      </div>

      <SectorsSection sector={tab} regionCode={region} onSelectRegion={setRegion} />
    </Container>
  );
}
