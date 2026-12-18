/** Menyudagi statik sahifalar (about/mission, activity/directions, ...) uchun universal ko'rinish. */
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router-dom";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { PageSidebar } from "@/components/site/PageSidebar";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { usePage } from "@/hooks/useSite";
import { formatDate, mediaUrl } from "@/lib/utils";
import { sanitizeHtml } from "@/lib/sanitize";

interface PageData {
  slug: string;
  title: string | null;
  body: string | null;
  cover_image: string | null;
  updated_at: string;
}

export default function CmsPageView() {
  const { t } = useTranslation();
  const lang = useLang();
  const location = useLocation();
  const slug = location.pathname.replace(/^\/+|\/+$/g, "");
  const { data, isLoading, isError } = usePage(slug);

  const page = data as PageData | undefined;
  const cover = mediaUrl(page?.cover_image);

  return (
    <Container className="py-10">
      <div className="grid gap-8 lg:grid-cols-4">
        <div className="lg:col-span-3">
      {isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
          <Skeleton className="h-4 w-4/6" />
        </div>
      ) : isError || !page ? (
        <EmptyState message={t("site.page.empty")} />
      ) : (
        <article className="surface rounded-lg border-l-4 border-l-brand-600 p-6 sm:p-8">
          <h1 className="section-title mb-3">{page.title}</h1>
          <p className="mb-6 text-xs text-[rgb(var(--text-muted))]">
            {t("site.page.updated")}: {formatDate(page.updated_at, lang)}
          </p>
          {cover && <img src={cover} alt="" className="mb-6 w-full rounded-lg object-cover" />}
          <div className="prose-content" dangerouslySetInnerHTML={{ __html: sanitizeHtml(page.body ?? "") }} />
        </article>
      )}
        </div>

        <PageSidebar className="lg:col-span-1" />
      </div>
    </Container>
  );
}
