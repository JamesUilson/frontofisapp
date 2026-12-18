import { ChevronRight } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Container } from "@/components/ui/Container";
import { Skeleton } from "@/components/ui/Skeleton";
import { useLanding } from "@/hooks/useSite";

export default function SitemapPage() {
  const { t } = useTranslation();
  const { data, isLoading } = useLanding();

  return (
    <Container className="py-10">
      <h1 className="section-title mb-8">{t("nav.sitemap")}</h1>

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {(data?.menu ?? []).map((section) => (
            <section key={section.id} className="surface rounded-lg p-5">
              <Link to={section.url} className="font-display text-base font-bold hover:text-brand-600">
                {section.title}
              </Link>
              <ul className="mt-3 space-y-2">
                {section.children.map((child) => (
                  <li key={child.id}>
                    <Link
                      to={child.url}
                      className="inline-flex items-center gap-1.5 text-sm text-[rgb(var(--text-muted))] transition-colors hover:text-brand-600"
                    >
                      <ChevronRight className="h-3.5 w-3.5" aria-hidden />
                      {child.title}
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))}

          <section className="surface rounded-lg p-5">
            <p className="font-display text-base font-bold">{t("site.sitemap.services")}</p>
            <ul className="mt-3 space-y-2">
              {[
                { to: "/reception", label: t("nav.reception") },
                { to: "/faq", label: t("site.faq.title") },
                { to: "/documents", label: t("site.documents.title") },
                { to: "/members", label: t("site.members.title") },
                { to: "/events", label: t("site.events.title") },
                { to: "/gallery", label: t("site.gallery.title") },
                { to: "/video", label: t("site.video.title") },
                { to: "/articles", label: t("site.articles.title") },
                { to: "/login", label: t("common.login") },
              ].map((item) => (
                <li key={item.to}>
                  <Link
                    to={item.to}
                    className="inline-flex items-center gap-1.5 text-sm text-[rgb(var(--text-muted))] transition-colors hover:text-brand-600"
                  >
                    <ChevronRight className="h-3.5 w-3.5" aria-hidden />
                    {item.label}
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </Container>
  );
}
