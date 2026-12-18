import { Download, ExternalLink, FileText, Search } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { PageSidebar } from "@/components/site/PageSidebar";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { useDocuments } from "@/hooks/useSite";
import { cn, mediaUrl } from "@/lib/utils";

/**
 * Tarqatma materiallar — bukletlar, qo'llanmalar, plakatlar.
 *
 * Materiallar admin panelning «Tarqatma materiallar» bo'limidan qo'shiladi
 * (bosh koordinator va kontent koordinatori).
 */
export default function MaterialsPage() {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const { data, isLoading } = useDocuments("material");

  const items = (data ?? []).filter((item) =>
    query ? (item.title ?? "").toLowerCase().includes(query.toLowerCase()) : true,
  );

  return (
    <Container className="py-10">
      <div className="grid gap-8 lg:grid-cols-4">
        <div className="lg:col-span-3">
          <h1 className="section-title mb-2">{t("site.materials.title")}</h1>
          <p className="mb-6 text-sm text-[rgb(var(--text-muted))]">
            {t("site.materials.subtitle")}
          </p>

          <label className="relative mb-6 block sm:w-80">
            <span className="sr-only">{t("common.search")}</span>
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]"
              aria-hidden
            />
            <input
              className={cn(inputClass, "pl-9")}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={t("site.materials.searchPlaceholder")}
            />
          </label>

          {isLoading && (
            <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
              <Skeleton className="h-80" />
              <Skeleton className="h-80" />
              <Skeleton className="h-80" />
            </div>
          )}

          {!isLoading && items.length === 0 && <EmptyState message={t("site.materials.empty")} />}

          <ul className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            {items.map((item) => (
              <li key={item.id} className="surface flex flex-col overflow-hidden rounded-lg">
                {/* Flayer ko'rinishi — muqova rasmi butun kartaning tepasida */}
                {mediaUrl(item.cover_image) ? (
                  <a
                    href={mediaUrl(item.file_path ?? item.cover_image) ?? undefined}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="group block aspect-[3/4] overflow-hidden bg-[rgb(var(--surface-muted))]"
                  >
                    <img
                      src={mediaUrl(item.cover_image) ?? ""}
                      alt={item.title ?? ""}
                      loading="lazy"
                      className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                    />
                  </a>
                ) : (
                  <span className="flex aspect-[3/4] items-center justify-center bg-brand-50">
                    <FileText className="h-14 w-14 text-brand-300" aria-hidden />
                  </span>
                )}

                <div className="flex flex-1 flex-col p-5">
                <h2 className="font-semibold leading-snug">{item.title}</h2>
                {item.description && (
                  <p className="mt-2 line-clamp-3 text-sm text-[rgb(var(--text-muted))]">
                    {item.description}
                  </p>
                )}

                <div className="mt-auto flex flex-wrap gap-2 pt-4">
                  {item.file_path && (
                    <a
                      href={mediaUrl(item.file_path) ?? undefined}
                      download
                      className="inline-flex h-9 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
                    >
                      <Download className="h-4 w-4" aria-hidden />
                      {t("site.materials.download")}
                    </a>
                  )}
                  {item.external_url && (
                    <a
                      href={item.external_url}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="inline-flex h-9 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600"
                    >
                      <ExternalLink className="h-4 w-4" aria-hidden />
                      {t("site.materials.open")}
                    </a>
                  )}
                </div>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <PageSidebar />
      </div>
    </Container>
  );
}
