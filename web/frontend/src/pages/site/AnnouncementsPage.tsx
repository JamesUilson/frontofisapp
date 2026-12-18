import { Bell, FileDown } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { publicApi } from "@/lib/api";
import { cn, formatDate, mediaUrl } from "@/lib/utils";

const TONE: Record<string, string> = {
  info: "border-l-brand-600",
  warning: "border-l-amber-500",
  urgent: "border-l-red-500",
};

export default function AnnouncementsPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const { data, isLoading } = useQuery({
    queryKey: ["announcements", lang],
    queryFn: () => publicApi.announcements(lang, 50),
  });

  return (
    <Container className="py-10">
      <h1 className="section-title mb-8">{t("home.announcements")}</h1>

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-24" />
          ))}
        </div>
      ) : (data?.length ?? 0) === 0 ? (
        <EmptyState message={t("common.notFound")} />
      ) : (
        <ul className="space-y-3">
          {data?.map((item) => (
            <li key={item.id} className={cn("surface rounded-lg border-l-4 p-5", TONE[item.type] ?? TONE.info)}>
              <div className="mb-1 flex items-center gap-2 text-xs text-[rgb(var(--text-muted))]">
                <Bell className="h-3.5 w-3.5" aria-hidden />
                {formatDate(item.created_at, lang)}
              </div>
              <h2 className="font-display text-base font-bold">{item.title}</h2>
              {item.body && <p className="mt-2 text-sm leading-relaxed text-[rgb(var(--text-muted))]">{item.body}</p>}
              {item.file_path && (
                <a
                  href={mediaUrl(item.file_path) ?? "#"}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="mt-3 inline-flex items-center gap-1.5 text-sm font-medium text-brand-600 hover:underline"
                >
                  <FileDown className="h-4 w-4" aria-hidden />
                  {t("reports.file")}
                </a>
              )}
            </li>
          ))}
        </ul>
      )}
    </Container>
  );
}
