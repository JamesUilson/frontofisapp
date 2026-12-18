import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { publicApi } from "@/lib/api";
import { sanitizeHtml } from "@/lib/sanitize";

interface PageData {
  slug: string;
  title: string | null;
  body: string | null;
  cover_image: string | null;
}

export default function StaticPage() {
  const params = useParams();
  const lang = useLang();
  const slug = params["*"] ? `${params.slug ?? ""}` : (params.slug ?? "");

  const { data, isLoading, isError } = useQuery<PageData>({
    queryKey: ["page", lang, slug],
    queryFn: () => publicApi.page(slug, lang) as Promise<PageData>,
    enabled: Boolean(slug),
    retry: false,
  });

  return (
    <Container className="py-10">
      {isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-8 w-1/2" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
        </div>
      ) : isError || !data ? (
        <EmptyState message="Sahifa hozircha to'ldirilmagan" />
      ) : (
        <article className="mx-auto max-w-3xl">
          <h1 className="section-title mb-6">{data.title}</h1>
          <div className="prose-content" dangerouslySetInnerHTML={{ __html: sanitizeHtml(data.body ?? "") }} />
        </article>
      )}
    </Container>
  );
}
