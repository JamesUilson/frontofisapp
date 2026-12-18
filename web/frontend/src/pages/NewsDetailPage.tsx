import { ArrowLeft, CalendarDays, Eye } from "lucide-react";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { FilePreview } from "@/components/site/FilePreview";
import { LikeButton } from "@/components/site/LikeButton";
import { NewsCard } from "@/components/site/NewsCard";
import { ShareButton } from "@/components/site/ShareButton";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Container } from "@/components/ui/Container";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useNews, useNewsDetail } from "@/hooks/useSite";
import { trackPageView } from "@/lib/analytics";
import { formatDate, mediaUrl } from "@/lib/utils";
import { sanitizeHtml } from "@/lib/sanitize";

export default function NewsDetailPage() {
  const { slug } = useParams();
  const { t } = useTranslation();
  const lang = useLang();
  const { data, isLoading, isError, refetch } = useNewsDetail(slug);
  const isArticle = data?.category === "article";
  const related = useNews({ per_page: 4, category: isArticle ? "article" : undefined });

  useEffect(() => {
    if (!data) return;
    trackPageView(`/news/${data.slug}`, {
      title: data.title ?? undefined,
      contentType: data.category === "article" ? "article" : "news",
      contentId: data.id,
    });
  }, [data]);

  if (isError) {
    return (
      <Container className="py-16">
        <ErrorState onRetry={() => void refetch()} />
      </Container>
    );
  }

  const cover = mediaUrl(data?.cover_image);

  return (
    <Container className="py-10">
      <Link
        to={isArticle ? "/articles" : "/news"}
        className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-brand-600 hover:underline"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden />
        {isArticle ? t("site.articles.title") : t("news.title")}
      </Link>

      <div className="grid gap-10 lg:grid-cols-3">
        <article className="lg:col-span-2">
          {isLoading ? (
            <div className="space-y-4">
              <Skeleton className="h-8 w-3/4" />
              <Skeleton className="h-64 w-full" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-5/6" />
            </div>
          ) : (
            <>
              <h1 className="text-balance font-display text-2xl font-extrabold leading-tight sm:text-3xl">
                {data?.title}
              </h1>

              <div className="mt-3 flex flex-wrap items-center gap-4 text-sm text-[rgb(var(--text-muted))]">
                <span className="inline-flex items-center gap-1.5">
                  <CalendarDays className="h-4 w-4" aria-hidden />
                  {formatDate(data?.published_at, lang)}
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Eye className="h-4 w-4" aria-hidden />
                  {data?.views} {t("common.views")}
                </span>
                {data && <LikeButton type="news" id={data.id} initialLikes={data.likes} />}
                <ShareButton title={data?.title} />
              </div>

              {cover && (
                <img
                  src={cover}
                  alt=""
                  className="mt-6 w-full rounded-lg object-cover"
                  loading="eager"
                />
              )}

              {data?.file_path && (
                <div className="mt-6">
                  <FilePreview path={data.file_path} name={data.file_name} />
                </div>
              )}

              {data?.excerpt && (
                <p className="mt-6 border-l-4 border-gold-500 bg-[rgb(var(--surface))] p-4 text-base font-medium leading-relaxed">
                  {data.excerpt}
                </p>
              )}

              <div
                className="prose-content mt-6"
                // Kontent admin panel orqali kiritiladi (ishonchli manba)
                dangerouslySetInnerHTML={{ __html: sanitizeHtml(data?.body ?? "") }}
              />

              {(data?.gallery?.length ?? 0) > 0 && (
                <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-3">
                  {data?.gallery.map((image) => (
                    <img
                      key={image}
                      src={mediaUrl(image) ?? ""}
                      alt=""
                      loading="lazy"
                      className="h-32 w-full rounded-md object-cover"
                    />
                  ))}
                </div>
              )}
            </>
          )}
        </article>

        <aside>
          <h2 className="mb-4 font-display text-lg font-bold">
            {isArticle ? t("site.articles.title") : t("news.related")}
          </h2>
          <div className="space-y-4">
            {related.data?.items
              .filter((item) => item.slug !== slug)
              .slice(0, 4)
              .map((item) => (
                <NewsCard key={item.id} item={item} variant="compact" />
              ))}
          </div>
        </aside>
      </div>
    </Container>
  );
}
