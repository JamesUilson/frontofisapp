import { useQuery } from "@tanstack/react-query";
import { CalendarRange, Download, FileText, ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";

import { PageSidebar } from "@/components/site/PageSidebar";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { usePage } from "@/hooks/useSite";
import { publicReportsApi } from "@/lib/api";
import { formatDate, mediaUrl } from "@/lib/utils";
import { sanitizeHtml } from "@/lib/sanitize";

const MONTHS = {
  uz: ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"],
  ru: ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"],
  en: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
} as const;

/** «2026-09» → «2026-yil sentabr»; boshqa ko'rinishdagi davr o'zgarmaydi. */
function periodLabel(period: string | null, lang: string): string | null {
  if (!period) return null;
  const match = /^(\d{4})-(\d{2})$/.exec(period);
  if (!match) return period;
  const names = MONTHS[(lang as keyof typeof MONTHS) in MONTHS ? (lang as keyof typeof MONTHS) : "uz"];
  const month = names[Number(match[2]) - 1];
  if (!month) return period;
  return lang === "uz" ? `${match[1]}-yil ${month}` : `${month} ${match[1]}`;
}

/** Ko'rsatkichlar tartibi va nomi */
const STAT_KEYS = ["reports", "events", "participants", "materials", "certificates", "messages", "answered"] as const;

/**
 * «Faoliyat → Hisobotlar» — front-ofislarning davriy hisobotlari.
 *
 * Yuqoridagi kirish matni CMS sahifasidan olinadi (matbuot xizmati
 * tahrirlaydi), ro'yxat esa e'lon qilingan hisobotlardan. Nazorat organi
 * qabul qilgan oylik hisobot shu yerda avtomatik paydo bo'ladi.
 */
export default function ReportsPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const intro = usePage("activity/reports");
  const reports = useQuery({
    queryKey: ["public-reports", lang],
    queryFn: () => publicReportsApi.list(lang),
  });

  const page = intro.data as { title?: string | null; body?: string | null } | undefined;

  return (
    <Container className="py-10">
      <div className="grid gap-8 lg:grid-cols-4">
        <div className="space-y-6 lg:col-span-3">
          <header>
            <h1 className="section-title mb-3">{page?.title || t("publicReports.title")}</h1>
            {page?.body ? (
              <div className="prose-content text-[rgb(var(--text-muted))]" dangerouslySetInnerHTML={{ __html: sanitizeHtml(page.body) }} />
            ) : (
              <p className="text-sm text-[rgb(var(--text-muted))]">{t("publicReports.subtitle")}</p>
            )}
          </header>

          {reports.isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-32" />
              <Skeleton className="h-32" />
            </div>
          ) : (reports.data?.length ?? 0) === 0 ? (
            <EmptyState message={t("publicReports.empty")} />
          ) : (
            <ul className="space-y-4">
              {reports.data?.map((item) => {
                const stats = STAT_KEYS.filter((key) => typeof item.stats?.[key] === "number");
                const file = mediaUrl(item.file_path);
                return (
                  <li key={item.id} className="surface rounded-lg border-l-4 border-l-brand-600 p-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex min-w-0 items-start gap-3">
                        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                          <FileText className="h-5 w-5" aria-hidden />
                        </span>
                        <div className="min-w-0">
                          <h2 className="font-display text-lg font-bold leading-snug">{item.title}</h2>
                          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[rgb(var(--text-muted))]">
                            {item.period && (
                              <span className="inline-flex items-center gap-1">
                                <CalendarRange className="h-3.5 w-3.5" aria-hidden />
                                {periodLabel(item.period, lang)}
                              </span>
                            )}
                            {item.published_at && <span>{formatDate(item.published_at, lang)}</span>}
                            {item.source === "agency" && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700">
                                <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
                                {t("publicReports.verified")}
                              </span>
                            )}
                          </p>
                        </div>
                      </div>
                      {file && (
                        <a
                          href={file}
                          target="_blank"
                          rel="noreferrer noopener"
                          className="inline-flex h-9 shrink-0 items-center gap-2 rounded-md bg-brand-600 px-3 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
                        >
                          <Download className="h-4 w-4" aria-hidden />
                          {t("publicReports.download")}
                        </a>
                      )}
                    </div>

                    {item.summary && (
                      <p className="mt-3 whitespace-pre-line text-sm leading-relaxed">{item.summary}</p>
                    )}

                    {stats.length > 0 && (
                      <dl className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                        {stats.map((key) => (
                          <div key={key} className="rounded-md bg-[rgb(var(--surface-muted))] px-3 py-2">
                            <dt className="text-[11px] text-[rgb(var(--text-muted))]">{t(`publicReports.stats.${key}`)}</dt>
                            <dd className="font-display text-lg font-extrabold leading-tight tabular-nums">
                              {item.stats?.[key]}
                            </dd>
                          </div>
                        ))}
                      </dl>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
        <PageSidebar className="lg:col-span-1" />
      </div>
    </Container>
  );
}
