import { ArrowLeft, Building2, Clock, Lock, Mail, MessageSquareText, Phone } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { NewsCard } from "@/components/site/NewsCard";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useArticles, useMember } from "@/hooks/useSite";
import { mediaUrl } from "@/lib/utils";
import { sanitizeHtml } from "@/lib/sanitize";

export default function MemberDetailPage() {
  const { t } = useTranslation();
  const { id } = useParams();
  const { data, isLoading, isError } = useMember(Number(id));
  const articles = useArticles(1, Number(id) || undefined);

  if (isLoading) {
    return (
      <Container className="py-10">
        <Skeleton className="h-64" />
      </Container>
    );
  }

  if (isError || !data) {
    return (
      <Container className="py-16">
        <EmptyState message={t("common.notFound")} />
      </Container>
    );
  }

  const photo = mediaUrl(data.photo);
  const own = articles.data?.items ?? [];

  return (
    <Container className="py-10">
      <Link to="/members" className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-brand-600 hover:underline">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        {t("site.members.title")}
      </Link>

      <div className="surface flex flex-col gap-6 rounded-lg p-6 sm:flex-row">
        {photo ? (
          <img src={photo} alt="" className="h-40 w-40 shrink-0 rounded-lg object-cover" />
        ) : (
          <div className="flex h-40 w-40 shrink-0 items-center justify-center rounded-lg bg-brand-50 font-display text-4xl font-black text-brand-600">
            {data.full_name.slice(0, 1)}
          </div>
        )}

        <div className="min-w-0 flex-1">
          <h1 className="font-display text-2xl font-extrabold">{data.full_name}</h1>
          <p className="mt-1 text-[rgb(var(--text-muted))]">{data.position}</p>

          <dl className="mt-4 grid gap-3 sm:grid-cols-2">
            {data.region_name && (
              <Link
                to={`/members?region=${data.region_code}`}
                className="flex items-center gap-2 text-sm font-medium hover:text-brand-600"
              >
                <Building2 className="h-4 w-4 text-brand-600" aria-hidden />
                {data.region_name}
              </Link>
            )}
            {data.reception_hours && (
              <div className="flex items-center gap-2 text-sm">
                <Clock className="h-4 w-4 text-brand-600" aria-hidden />
                {data.reception_hours}
              </div>
            )}
            {data.phone && (
              <a
                href={`tel:${data.phone}`}
                title={t("site.members.phonePrivate")}
                className="flex items-center gap-2 text-sm hover:text-brand-600"
              >
                <Phone className="h-4 w-4 text-brand-600" aria-hidden />
                {data.phone}
                <Lock className="h-3.5 w-3.5 text-[rgb(var(--text-muted))]" aria-hidden />
              </a>
            )}
            {data.email && (
              <a href={`mailto:${data.email}`} className="flex items-center gap-2 text-sm hover:text-brand-600">
                <Mail className="h-4 w-4 text-brand-600" aria-hidden />
                {data.email}
              </a>
            )}
          </dl>

          {data.bio && <div className="prose-content mt-5" dangerouslySetInnerHTML={{ __html: sanitizeHtml(data.bio) }} />}

          <Link
            to={`/reception?member=${data.id}`}
            className="mt-5 inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
          >
            <MessageSquareText className="h-4 w-4" aria-hidden />
            {t("site.members.ask")}
          </Link>
        </div>
      </div>

      {own.length > 0 && (
        <>
          <h2 className="section-title mb-5 mt-10">{t("site.articles.title")}</h2>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {own.map((article) => (
              <NewsCard
                key={article.id}
                item={{
                  id: article.id,
                  slug: article.slug,
                  category: "article",
                  title: article.title,
                  excerpt: article.excerpt,
                  cover_image: article.cover_image,
                  published_at: article.published_at,
                  views: article.views,
                  likes: article.likes,
                  has_file: article.has_file,
                  is_featured: false,
                }}
              />
            ))}
          </div>
        </>
      )}
    </Container>
  );
}
