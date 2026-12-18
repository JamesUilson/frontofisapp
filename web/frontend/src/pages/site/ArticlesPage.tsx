import { Eye, FileText, Heart } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { CardSkeleton } from "@/components/ui/Skeleton";
import { useArticles } from "@/hooks/useSite";
import { formatDate, mediaUrl } from "@/lib/utils";

export default function ArticlesPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const [page, setPage] = useState(1);
  const { data, isLoading } = useArticles(page);

  return (
    <Container className="py-10">
      <h1 className="section-title mb-2">{t("site.articles.title")}</h1>
      <p className="mb-8 text-sm text-[rgb(var(--text-muted))]">{t("site.articles.subtitle")}</p>

      {isLoading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      ) : (data?.items.length ?? 0) === 0 ? (
        <EmptyState message={t("site.articles.empty")} />
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {data?.items.map((article) => {
            const cover = mediaUrl(article.cover_image);
            const photo = mediaUrl(article.author_photo);
            return (
              <Link
                key={article.id}
                to={`/news/${article.slug}`}
                className="surface group flex flex-col overflow-hidden rounded-lg transition-all hover:-translate-y-0.5 hover:shadow-card"
              >
                {cover ? (
                  <img src={cover} alt="" loading="lazy" className="h-44 w-full object-cover transition-transform duration-500 group-hover:scale-105" />
                ) : (
                  <span className="flex h-44 w-full items-center justify-center bg-gradient-to-br from-brand-600 to-brand-400 font-display text-3xl font-black text-white/25">
                    FO
                  </span>
                )}

                <span className="flex flex-1 flex-col p-4">
                  <span className="flex items-center gap-3 text-xs text-[rgb(var(--text-muted))]">
                    <span>{formatDate(article.published_at, lang)}</span>
                    {article.views > 0 && (
                      <span className="inline-flex items-center gap-1">
                        <Eye className="h-3.5 w-3.5" aria-hidden />
                        {article.views}
                      </span>
                    )}
                    {article.likes > 0 && (
                      <span className="inline-flex items-center gap-1">
                        <Heart className="h-3.5 w-3.5" aria-hidden />
                        {article.likes}
                      </span>
                    )}
                    {article.has_file && <FileText className="h-3.5 w-3.5 text-brand-600" aria-hidden />}
                  </span>
                  <span className="mt-1.5 line-clamp-3 font-display text-[15px] font-bold leading-snug transition-colors group-hover:text-brand-600">
                    {article.title}
                  </span>

                  {article.author_name && (
                    <span className="mt-auto flex items-center gap-2 pt-4">
                      {photo ? (
                        <img src={photo} alt="" className="h-7 w-7 rounded-full object-cover" />
                      ) : (
                        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand-50 text-[11px] font-bold text-brand-600">
                          {article.author_name.slice(0, 1)}
                        </span>
                      )}
                      <span className="truncate text-xs font-medium">{article.author_name}</span>
                    </span>
                  )}
                </span>
              </Link>
            );
          })}
        </div>
      )}

      {(data?.pages ?? 1) > 1 && (
        <div className="mt-8 flex justify-center gap-2">
          <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm disabled:opacity-40">←</button>
          <span className="px-3 py-1.5 text-sm text-[rgb(var(--text-muted))]">{page} / {data?.pages}</span>
          <button type="button" disabled={page >= (data?.pages ?? 1)} onClick={() => setPage(page + 1)} className="rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm disabled:opacity-40">→</button>
        </div>
      )}
    </Container>
  );
}
