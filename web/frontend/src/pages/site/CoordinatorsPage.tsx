import { Award, ClipboardCheck, FileText, Search, Trophy } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";

import { HonorBoardWidget } from "@/components/cabinet/HonorBoard";
import { RegionMap } from "@/components/site/RegionMap";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { inputClass } from "@/components/ui/Field";
import { CrownMark, MeritChip } from "@/components/ui/Merit";
import { Skeleton } from "@/components/ui/Skeleton";
import { useCoordinators, useRegionMap } from "@/hooks/useSite";
import { cn, mediaUrl } from "@/lib/utils";
import type { CoordinatorItem } from "@/types/api";

const LEVEL_STYLE: Record<CoordinatorItem["level"], string> = {
  excellent: "bg-emerald-50 text-emerald-700",
  good: "bg-sky-50 text-sky-700",
  average: "bg-amber-50 text-amber-700",
  low: "bg-rose-50 text-rose-700",
};

const MEDAL = ["text-amber-500", "text-slate-400", "text-orange-400"];

function initials(name: string) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export default function CoordinatorsPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const region = params.get("region");
  const [query, setQuery] = useState("");

  const { data: regions } = useRegionMap();
  const { data, isLoading } = useCoordinators(region ?? undefined);

  const rows = useMemo(() => {
    const list = data ?? [];
    if (!query.trim()) return list;
    const needle = query.trim().toLowerCase();
    return list.filter(
      (row) =>
        row.full_name.toLowerCase().includes(needle) ||
        (row.region_name ?? "").toLowerCase().includes(needle),
    );
  }, [data, query]);

  const average = rows.length
    ? Math.round((rows.reduce((sum, row) => sum + row.rating, 0) / rows.length) * 100) / 100
    : 0;

  const setRegion = (code: string | null) => setParams(code ? { region: code } : {});

  return (
    <Container className="py-10">
      <h1 className="section-title mb-2">{t("site.coordinators.title")}</h1>
      <p className="mb-8 text-sm text-[rgb(var(--text-muted))]">{t("site.coordinators.subtitle")}</p>

      <HonorBoardWidget className="mb-8 max-w-2xl" />

      <div className="grid gap-6 lg:grid-cols-5">
        {/* Xarita — hudud tanlash */}
        <section className="lg:col-span-2">
          <div className="surface rounded-lg p-4">
            <h2 className="mb-3 font-display text-base font-bold">{t("site.map.title")}</h2>
            <RegionMap
              regions={regions ?? []}
              activeCode={region}
              metric="employees"
              onSelect={(code) => setRegion(code === region ? null : code)}
            />
            <p className="mt-3 text-xs text-[rgb(var(--text-muted))]">{t("site.map.hint")}</p>
          </div>

          <div className="surface mt-4 grid grid-cols-2 gap-4 rounded-lg p-4">
            <div>
              <p className="text-xs text-[rgb(var(--text-muted))]">{t("site.coordinators.count")}</p>
              <p className="font-display text-2xl font-extrabold">{rows.length}</p>
            </div>
            <div>
              <p className="text-xs text-[rgb(var(--text-muted))]">{t("site.coordinators.average")}</p>
              <p className="font-display text-2xl font-extrabold">{average}</p>
            </div>
          </div>
        </section>

        {/* Reyting jadvali */}
        <section className="lg:col-span-3">
          <div className="mb-4 flex flex-wrap items-center gap-3">
            <label className="relative min-w-0 flex-1">
              <span className="sr-only">{t("common.search")}</span>
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]"
                aria-hidden
              />
              <input
                className={cn(inputClass, "pl-9")}
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={t("site.coordinators.searchPlaceholder")}
              />
            </label>
            {region && (
              <button
                type="button"
                onClick={() => setRegion(null)}
                className="text-sm font-medium text-brand-600 hover:underline"
              >
                {t("site.map.reset")}
              </button>
            )}
          </div>

          {isLoading ? (
            <div className="space-y-2">
              {Array.from({ length: 8 }).map((_, index) => (
                <Skeleton key={index} className="h-16" />
              ))}
            </div>
          ) : rows.length === 0 ? (
            <EmptyState message={t("site.coordinators.empty")} />
          ) : (
            <ol className="space-y-2">
              {rows.map((row, index) => {
                const photo = mediaUrl(row.avatar);
                return (
                  <li
                    key={row.user_id}
                    className="surface flex items-center gap-3 rounded-lg p-3 transition-shadow hover:shadow-card"
                  >
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center font-display text-sm font-bold">
                      {index < 3 ? (
                        <Trophy className={cn("h-5 w-5", MEDAL[index])} aria-hidden />
                      ) : (
                        <span className="text-[rgb(var(--text-muted))]">{index + 1}</span>
                      )}
                    </span>

                    <span
                      className={cn(
                        "relative shrink-0 rounded-full",
                        row.crowned && "ring-2 ring-amber-400 ring-offset-2 ring-offset-[rgb(var(--surface))]",
                      )}
                    >
                      {photo ? (
                        <img src={photo} alt="" loading="lazy" className="h-11 w-11 rounded-full object-cover" />
                      ) : (
                        <span className="flex h-11 w-11 items-center justify-center rounded-full bg-brand-50 font-display text-sm font-bold text-brand-600">
                          {initials(row.full_name)}
                        </span>
                      )}
                      {row.crowned && <CrownMark size="md" />}
                    </span>

                    <div className="min-w-0 flex-1">
                      <p className="flex min-w-0 items-center gap-2 font-semibold">
                        <span className="truncate">{row.full_name}</span>
                        <MeritChip count={row.award_count ?? 0} crowned={row.crowned} />
                      </p>
                      <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[rgb(var(--text-muted))]">
                        {row.region_name && (
                          <Link to={`/offices?region=${row.region_code}`} className="hover:text-brand-600">
                            {row.region_name}
                          </Link>
                        )}
                        <span className="inline-flex items-center gap-1">
                          <FileText className="h-3.5 w-3.5" aria-hidden />
                          {row.reports_count}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <ClipboardCheck className="h-3.5 w-3.5" aria-hidden />
                          {row.tasks_completed}
                        </span>
                      </div>
                    </div>

                    <div className="shrink-0 text-right">
                      <p className="font-display text-lg font-extrabold">{row.rating}</p>
                      <span
                        className={cn(
                          "inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-medium",
                          LEVEL_STYLE[row.level],
                        )}
                      >
                        <Award className="h-3 w-3" aria-hidden />
                        {t(`rating.levels.${row.level}`)}
                      </span>
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </section>
      </div>
    </Container>
  );
}
