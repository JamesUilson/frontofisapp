import { useState } from "react";
import { useTranslation } from "react-i18next";

import { BarChart } from "@/components/charts/BarChart";
import { MapMetricSwitch, RegionMap } from "@/components/site/RegionMap";
import { Container } from "@/components/ui/Container";
import { Skeleton } from "@/components/ui/Skeleton";
import { useLanding, useRegionMap } from "@/hooks/useSite";

export default function StatisticsPage() {
  const { t } = useTranslation();
  const { data, isLoading } = useLanding();
  const regions = useRegionMap();
  const [metric, setMetric] = useState<"members" | "employees" | "offices">("employees");

  return (
    <Container className="py-10">
      <h1 className="section-title mb-2">{t("site.statistics.title")}</h1>
      <p className="mb-8 text-sm text-[rgb(var(--text-muted))]">{t("site.statistics.subtitle")}</p>

      {isLoading ? (
        <Skeleton className="h-40" />
      ) : (
        <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {(data?.stats ?? []).map((stat) => (
            <div key={stat.key} className="surface rounded-lg p-5">
              <p className="text-sm text-[rgb(var(--text-muted))]">{stat.label}</p>
              <p className="mt-1 font-display text-3xl font-extrabold">
                {stat.value}
                {stat.suffix}
              </p>
            </div>
          ))}
        </div>
      )}

      <section className="surface mb-8 rounded-lg p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-base font-bold">{t("site.map.title")}</h2>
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
        {regions.isLoading ? <Skeleton className="h-72" /> : <RegionMap regions={regions.data ?? []} metric={metric} />}
      </section>

      <section className="surface rounded-lg p-5">
        <h2 className="mb-4 font-display text-base font-bold">{t("site.statistics.byRegion")}</h2>
        {regions.isLoading ? (
          <Skeleton className="h-56" />
        ) : (
          <BarChart
            data={(regions.data ?? []).map((row) => ({ label: row.name, value: row[metric] }))}
            height={260}
          />
        )}
      </section>
    </Container>
  );
}
