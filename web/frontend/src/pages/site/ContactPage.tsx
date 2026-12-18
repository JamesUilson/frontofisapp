import { Clock, Mail, MapPin, MessageSquareText, Phone } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Container } from "@/components/ui/Container";
import { Skeleton } from "@/components/ui/Skeleton";
import { useLanding, usePage } from "@/hooks/useSite";
import { sanitizeHtml } from "@/lib/sanitize";

export default function ContactPage() {
  const { t } = useTranslation();
  const { data, isLoading } = useLanding();
  const page = usePage("contact");
  const settings = data?.settings ?? {};

  return (
    <Container className="py-10">
      <h1 className="section-title mb-8">{t("footer.contacts")}</h1>

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            {(page.data as { body?: string } | undefined)?.body && (
              <div
                className="prose-content surface rounded-lg p-6"
                dangerouslySetInnerHTML={{ __html: sanitizeHtml((page.data as { body?: string }).body ?? "") }}
              />
            )}

            <div className="surface grid gap-4 rounded-lg p-6 sm:grid-cols-2">
              {settings.address && (
                <div className="flex gap-3">
                  <MapPin className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
                  <span>
                    <span className="block text-xs font-semibold uppercase text-[rgb(var(--text-muted))]">
                      {t("footer.address")}
                    </span>
                    <span className="text-sm">{settings.address}</span>
                  </span>
                </div>
              )}
              {settings.phone && (
                <div className="flex gap-3">
                  <Phone className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
                  <span>
                    <span className="block text-xs font-semibold uppercase text-[rgb(var(--text-muted))]">
                      {t("profile.phone")}
                    </span>
                    <a href={`tel:${settings.phone}`} className="text-sm hover:text-brand-600">
                      {settings.phone}
                    </a>
                  </span>
                </div>
              )}
              {settings.hotline && (
                <div className="flex gap-3">
                  <Phone className="h-5 w-5 shrink-0 text-gold-500" aria-hidden />
                  <span>
                    <span className="block text-xs font-semibold uppercase text-[rgb(var(--text-muted))]">
                      {t("footer.hotline")}
                    </span>
                    <a href={`tel:${settings.hotline}`} className="text-sm font-bold hover:text-brand-600">
                      {settings.hotline}
                    </a>
                  </span>
                </div>
              )}
              {settings.email && (
                <div className="flex gap-3">
                  <Mail className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
                  <span>
                    <span className="block text-xs font-semibold uppercase text-[rgb(var(--text-muted))]">
                      {t("profile.email")}
                    </span>
                    <a href={`mailto:${settings.email}`} className="text-sm hover:text-brand-600">
                      {settings.email}
                    </a>
                  </span>
                </div>
              )}
              {settings.work_hours && (
                <div className="flex gap-3">
                  <Clock className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
                  <span>
                    <span className="block text-xs font-semibold uppercase text-[rgb(var(--text-muted))]">
                      {t("footer.workHours")}
                    </span>
                    <span className="text-sm">{settings.work_hours}</span>
                  </span>
                </div>
              )}
            </div>
          </div>

          <aside className="surface flex flex-col justify-center gap-3 rounded-lg p-6 text-center">
            <MessageSquareText className="mx-auto h-10 w-10 text-brand-600" aria-hidden />
            <h2 className="font-display text-lg font-bold">{t("nav.reception")}</h2>
            <p className="text-sm text-[rgb(var(--text-muted))]">{t("reception.subtitle")}</p>
            <Link
              to="/reception"
              className="mt-2 inline-flex h-11 items-center justify-center rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
            >
              {t("home.receptionButton")}
            </Link>
          </aside>
        </div>
      )}
    </Container>
  );
}
