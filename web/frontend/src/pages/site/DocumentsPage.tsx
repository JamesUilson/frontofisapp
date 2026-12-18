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

const TYPES = ["all", "qonun", "farmon", "qaror", "nizom"] as const;

export default function DocumentsPage() {
  const { t } = useTranslation();
  const [type, setType] = useState<(typeof TYPES)[number]>("all");
  const [query, setQuery] = useState("");
  const { data, isLoading } = useDocuments(type === "all" ? undefined : type);

  const documents = (data ?? []).filter((item) =>
    query ? (item.title ?? "").toLowerCase().includes(query.toLowerCase()) : true,
  );

  return (
    <Container className="py-10">
      <div className="grid gap-8 lg:grid-cols-4">
        <div className="lg:col-span-3">
      <h1 className="section-title mb-2">{t("site.documents.title")}</h1>
      <p className="mb-8 text-sm text-[rgb(var(--text-muted))]">{t("site.documents.subtitle")}</p>

      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap gap-2">
          {TYPES.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setType(item)}
              className={cn(
                "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
                type === item
                  ? "border-brand-600 bg-brand-600 text-white"
                  : "border-[rgb(var(--border))] bg-[rgb(var(--surface))] hover:border-brand-600 hover:text-brand-600",
              )}
            >
              {item === "all" ? t("common.all") : t(`site.documents.types.${item}`)}
            </button>
          ))}
        </div>

        <label className="relative sm:w-72">
          <span className="sr-only">{t("common.search")}</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
          <input
            className={cn(inputClass, "pl-9")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("site.documents.searchPlaceholder")}
          />
        </label>
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-24" />
          ))}
        </div>
      ) : documents.length === 0 ? (
        <EmptyState message={t("site.documents.empty")} />
      ) : (
        <ul className="space-y-3">
          {documents.map((item) => (
            <li key={item.id} className="surface flex flex-wrap items-start gap-4 rounded-lg p-4">
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                <FileText className="h-5 w-5" aria-hidden />
              </span>

              <div className="min-w-0 flex-1">
                <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-[rgb(var(--text-muted))]">
                  <span className="rounded bg-[rgb(var(--surface-muted))] px-2 py-0.5 font-semibold uppercase">
                    {t(`site.documents.types.${item.doc_type}`, item.doc_type)}
                  </span>
                  {item.number && <span className="font-mono">{item.number}</span>}
                  {item.adopted_date && <span>{item.adopted_date}</span>}
                </div>
                <h2 className="font-display text-base font-bold leading-snug">{item.title}</h2>
                {item.description && (
                  <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{item.description}</p>
                )}
              </div>

              <div className="flex shrink-0 gap-2">
                {item.file_path && (
                  <a
                    href={mediaUrl(item.file_path) ?? "#"}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="inline-flex items-center gap-1.5 rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm hover:border-brand-600 hover:text-brand-600"
                  >
                    <Download className="h-4 w-4" aria-hidden />
                    {t("site.documents.download")}
                  </a>
                )}
                {item.external_url && (
                  <a
                    href={item.external_url}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="inline-flex items-center gap-1.5 rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm hover:border-brand-600 hover:text-brand-600"
                  >
                    <ExternalLink className="h-4 w-4" aria-hidden />
                    lex.uz
                  </a>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
        </div>

        <PageSidebar className="lg:col-span-1" />
      </div>
    </Container>
  );
}
