import { useQuery } from "@tanstack/react-query";
import { Eye, Globe, Heart, MousePointerClick, Smartphone, Users } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { DonutChart } from "@/components/charts/DonutChart";
import { HorizontalBars } from "@/components/charts/HorizontalBars";
import { MultiLineChart } from "@/components/charts/MultiLineChart";
import { Button } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { adminApi } from "@/lib/api";
import { cn, formatNumber } from "@/lib/utils";

interface DailyPoint {
  day: string;
  label: string;
  views: number;
  visitors: number;
}

interface PageRow {
  path: string;
  title: string;
  views: number;
  visitors: number;
}

interface ContentRow {
  id: number;
  slug: string;
  title: string;
  category: string;
  views: number;
  total_views: number;
  likes: number;
}

interface Totals {
  views: number;
  visitors: number;
  today_views: number;
  today_visitors: number;
  week_views: number;
  week_visitors: number;
  avg_daily: number;
  likes: number;
}

export default function TrafficPage() {
  const { t } = useTranslation();
  const [days, setDays] = useState(30);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["admin-traffic", days],
    queryFn: () => adminApi.traffic(days),
  });

  if (isError) return <ErrorState onRetry={() => void refetch()} />;
  if (isLoading || !data) {
    return (
      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-28" />
          ))}
        </div>
        <Skeleton className="h-80" />
      </div>
    );
  }

  const totals = data.totals as unknown as Totals;
  const daily = (data.daily ?? []) as unknown as DailyPoint[];
  const pages = (data.top_pages ?? []) as unknown as PageRow[];
  const content = (data.top_content ?? []) as unknown as ContentRow[];
  const devices = (data.devices ?? []) as { label: string; value: number }[];
  const languages = (data.languages ?? []) as { label: string; value: number }[];
  const referrers = (data.referrers ?? []) as { label: string; value: number }[];

  const cards = [
    { key: "today", icon: Eye, value: totals.today_views, hint: `${totals.today_visitors} ${t("admin.traffic.visitors")}` },
    { key: "week", icon: Users, value: totals.week_views, hint: `${totals.week_visitors} ${t("admin.traffic.visitors")}` },
    { key: "period", icon: MousePointerClick, value: totals.views, hint: `${totals.visitors} ${t("admin.traffic.visitors")}` },
    { key: "likes", icon: Heart, value: totals.likes, hint: t("admin.traffic.likesHint") },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.traffic.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("admin.traffic.subtitle")}</p>
        </div>

        <div className="flex rounded-md border border-[rgb(var(--border))] p-0.5">
          {[7, 30, 90].map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setDays(item)}
              className={cn(
                "rounded px-3 py-1.5 text-xs font-medium transition-colors",
                days === item ? "bg-brand-600 text-white" : "text-[rgb(var(--text-muted))] hover:text-brand-600",
              )}
            >
              {item} {t("admin.traffic.days")}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map(({ key, icon: Icon, value, hint }) => (
          <div key={key} className="surface rounded-xl p-4">
            <div className="flex items-start justify-between gap-2">
              <span className="text-sm text-[rgb(var(--text-muted))]">{t(`admin.traffic.cards.${key}`)}</span>
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                <Icon className="h-4.5 w-4.5" aria-hidden />
              </span>
            </div>
            <p className="mt-2 font-display text-2xl font-extrabold leading-none">{formatNumber(value)}</p>
            <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{hint}</p>
          </div>
        ))}
      </div>

      <section className="surface rounded-xl p-5">
        <h2 className="font-display text-base font-bold">{t("admin.traffic.dynamics")}</h2>
        <p className="mb-3 text-xs text-[rgb(var(--text-muted))]">
          {t("admin.traffic.avgDaily", { value: totals.avg_daily })}
        </p>
        <MultiLineChart
          labels={daily.map((point) => point.label)}
          series={[
            { key: "views", label: t("admin.traffic.views"), color: "#004387", values: daily.map((p) => p.views) },
            { key: "visitors", label: t("admin.traffic.visitors"), color: "#1d9e75", values: daily.map((p) => p.visitors) },
          ]}
        />
      </section>

      <div className="grid gap-4 lg:grid-cols-3">
        <section className="surface rounded-xl p-5 lg:col-span-2">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.traffic.topPages")}</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[rgb(var(--border))] text-xs uppercase tracking-wide text-[rgb(var(--text-muted))]">
                  <th className="py-2 text-left">{t("admin.traffic.page")}</th>
                  <th className="py-2 text-right">{t("admin.traffic.views")}</th>
                  <th className="py-2 text-right">{t("admin.traffic.visitors")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgb(var(--border))]">
                {pages.map((row) => (
                  <tr key={row.path}>
                    <td className="py-2.5">
                      <p className="font-medium">{row.title}</p>
                      <p className="font-mono text-xs text-[rgb(var(--text-muted))]">{row.path}</p>
                    </td>
                    <td className="py-2.5 text-right font-semibold">{formatNumber(row.views)}</td>
                    <td className="py-2.5 text-right text-[rgb(var(--text-muted))]">{formatNumber(row.visitors)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <div className="space-y-4">
          <section className="surface rounded-xl p-5">
            <h2 className="mb-3 flex items-center gap-2 font-display text-base font-bold">
              <Smartphone className="h-4 w-4 text-brand-600" aria-hidden />
              {t("admin.traffic.devices")}
            </h2>
            <DonutChart data={devices} size={140} unit={t("admin.traffic.views")} />
          </section>

          <section className="surface rounded-xl p-5">
            <h2 className="mb-3 flex items-center gap-2 font-display text-base font-bold">
              <Globe className="h-4 w-4 text-brand-600" aria-hidden />
              {t("admin.traffic.languages")}
            </h2>
            <HorizontalBars rows={languages.map((item) => ({ label: item.label, value: item.value }))} />
          </section>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="surface rounded-xl p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.traffic.topContent")}</h2>
          {content.length === 0 ? (
            <p className="py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("admin.content.empty")}</p>
          ) : (
            <ul className="divide-y divide-[rgb(var(--border))]">
              {content.map((row) => (
                <li key={row.id} className="flex items-start gap-3 py-2.5">
                  <span className="min-w-0 flex-1">
                    <Link to={`/news/${row.slug}`} className="block truncate text-sm font-medium hover:text-brand-600">
                      {row.title}
                    </Link>
                    <span className="text-xs text-[rgb(var(--text-muted))]">
                      {t(`news.categories.${row.category}`, row.category)}
                    </span>
                  </span>
                  <span className="flex shrink-0 items-center gap-3 text-xs text-[rgb(var(--text-muted))]">
                    <span className="inline-flex items-center gap-1">
                      <Eye className="h-3.5 w-3.5" aria-hidden />
                      {row.views}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Heart className="h-3.5 w-3.5" aria-hidden />
                      {row.likes}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="surface rounded-xl p-5">
          <h2 className="mb-4 font-display text-base font-bold">{t("admin.traffic.referrers")}</h2>
          {referrers.length === 0 ? (
            <p className="py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("admin.content.empty")}</p>
          ) : (
            <HorizontalBars
              rows={referrers.map((item) => ({
                label: item.label === "—" ? t("admin.traffic.direct") : item.label.replace(/^https?:\/\//, ""),
                value: item.value,
              }))}
            />
          )}
        </section>
      </div>

      <div className="flex justify-end">
        <Button variant="outline" size="sm" onClick={() => void refetch()}>
          {t("common.retry")}
        </Button>
      </div>
    </div>
  );
}
