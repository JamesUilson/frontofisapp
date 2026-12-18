import { ChevronDown, HelpCircle } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { PageSidebar } from "@/components/site/PageSidebar";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useFaq } from "@/hooks/useSite";
import { cn } from "@/lib/utils";

export default function FaqPage() {
  const { t } = useTranslation();
  const { data, isLoading } = useFaq();
  const [open, setOpen] = useState<number | null>(null);

  return (
    <Container className="py-10">
      <div className="grid gap-8 lg:grid-cols-4">
        <div className="lg:col-span-3">
        <h1 className="section-title mb-2">{t("site.faq.title")}</h1>
        <p className="mb-8 text-sm text-[rgb(var(--text-muted))]">{t("site.faq.subtitle")}</p>

        {isLoading ? (
          <div className="space-y-3">
            {Array.from({ length: 4 }).map((_, index) => (
              <Skeleton key={index} className="h-16" />
            ))}
          </div>
        ) : (data?.length ?? 0) === 0 ? (
          <EmptyState message={t("site.faq.empty")} />
        ) : (
          <ul className="space-y-3">
            {data?.map((item) => (
              <li key={item.id} className="surface overflow-hidden rounded-lg">
                <button
                  type="button"
                  onClick={() => setOpen(open === item.id ? null : item.id)}
                  className="flex w-full items-center gap-3 px-4 py-4 text-left"
                  aria-expanded={open === item.id}
                >
                  <HelpCircle className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
                  <span className="flex-1 font-medium">{item.question}</span>
                  <ChevronDown
                    className={cn("h-4 w-4 shrink-0 text-[rgb(var(--text-muted))] transition-transform", open === item.id && "rotate-180")}
                    aria-hidden
                  />
                </button>
                {open === item.id && item.answer && (
                  <div className="border-t border-[rgb(var(--border))] px-4 py-4 text-sm leading-relaxed text-[rgb(var(--text-muted))]">
                    {item.answer}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}

        <div className="surface mt-8 rounded-lg p-6 text-center">
          <p className="text-sm text-[rgb(var(--text-muted))]">{t("site.faq.noAnswer")}</p>
          <Link
            to="/reception"
            className="mt-3 inline-flex h-11 items-center rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
          >
            {t("nav.reception")}
          </Link>
        </div>
        </div>

        <PageSidebar className="lg:col-span-1" />
      </div>
    </Container>
  );
}
