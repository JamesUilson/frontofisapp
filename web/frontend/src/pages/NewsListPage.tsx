import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { NewsCard } from "@/components/site/NewsCard";
import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { EmptyState, ErrorState } from "@/components/ui/ErrorState";
import { CardSkeleton } from "@/components/ui/Skeleton";
import { useNews } from "@/hooks/useSite";
import { cn } from "@/lib/utils";

// A'zolar maqolalari alohida sahifada (/articles) ko'rsatiladi
const CATEGORIES = ["all", "news", "events", "press", "interview"] as const;

export default function NewsListPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();

  const category = params.get("category") ?? "all";
  const query = params.get("q") ?? "";
  const page = Number(params.get("page") ?? 1);

  const { data, isLoading, isError, refetch } = useNews({
    category: category === "all" ? undefined : category,
    q: query || undefined,
    page,
    per_page: 12,
  });

  const update = (patch: Record<string, string | undefined>) => {
    const next = new URLSearchParams(params);
    Object.entries(patch).forEach(([key, value]) => {
      if (value === undefined || value === "" || value === "all") next.delete(key);
      else next.set(key, value);
    });
    if (!("page" in patch)) next.delete("page");
    setParams(next);
  };

  return (
    <Container className="py-10">
      <h1 className="section-title mb-6">{t("news.title")}</h1>

      <div className="mb-8 flex flex-wrap gap-2">
        {CATEGORIES.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => update({ category: item })}
            className={cn(
              "rounded-full border border-[rgb(var(--border))] px-4 py-1.5 text-sm font-medium transition-colors",
              category === item
                ? "border-brand-600 bg-brand-600 text-white"
                : "bg-[rgb(var(--surface))] text-[rgb(var(--text))] hover:border-brand-600 hover:text-brand-600",
            )}
          >
            {t(`news.categories.${item}`)}
          </button>
        ))}
      </div>

      {query && (
        <p className="mb-4 text-sm text-[rgb(var(--text-muted))]">
          «{query}» — {data?.total ?? 0}
        </p>
      )}

      {isError ? (
        <ErrorState onRetry={() => void refetch()} />
      ) : isLoading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      ) : (data?.items.length ?? 0) === 0 ? (
        <EmptyState message={t("news.empty")} />
      ) : (
        <>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {data?.items.map((item) => (
              <NewsCard key={item.id} item={item} />
            ))}
          </div>

          {(data?.pages ?? 1) > 1 && (
            <div className="mt-10 flex items-center justify-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => update({ page: String(page - 1) })}
              >
                ←
              </Button>
              <span className="px-3 text-sm text-[rgb(var(--text-muted))]">
                {t("common.page")} {page} / {data?.pages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= (data?.pages ?? 1)}
                onClick={() => update({ page: String(page + 1) })}
              >
                →
              </Button>
            </div>
          )}
        </>
      )}
    </Container>
  );
}
