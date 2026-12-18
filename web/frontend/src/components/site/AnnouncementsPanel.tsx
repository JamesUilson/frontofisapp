import { Bell, FileDown } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { formatDate, mediaUrl, stripHtml } from "@/lib/utils";
import { cn } from "@/lib/utils";
import type { Announcement } from "@/types/api";

const TONE: Record<string, string> = {
  info: "border-l-brand-500",
  warning: "border-l-amber-500",
  urgent: "border-l-red-500",
};

export function AnnouncementsPanel({ items }: { items: Announcement[] }) {
  const { t } = useTranslation();
  const lang = useLang();

  return (
    <aside className="surface flex h-full flex-col overflow-hidden rounded-lg">
      <div className="flex items-center gap-2 border-b border-[rgb(var(--border))] bg-brand-600 px-4 py-3 text-white">
        <Bell className="h-4 w-4" aria-hidden />
        <h2 className="font-display text-sm font-bold uppercase tracking-wide">
          {t("home.announcements")}
        </h2>
      </div>

      {items.length === 0 ? (
        <p className="p-6 text-center text-sm text-[rgb(var(--text-muted))]">
          {t("common.notFound")}
        </p>
      ) : (
        <ul className="flex-1 divide-y divide-[rgb(var(--border))] overflow-y-auto">
          {items.map((item) => (
            <li
              key={item.id}
              className={cn("border-l-4 px-4 py-3", TONE[item.type] ?? TONE.info)}
            >
              <p className="text-sm font-semibold leading-snug text-[rgb(var(--text))]">
                {item.title}
              </p>
              {item.body && (
                <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-[rgb(var(--text-muted))]">
                  {stripHtml(item.body, 120)}
                </p>
              )}
              <div className="mt-2 flex items-center justify-between">
                <span className="text-xs text-[rgb(var(--text-muted))]">
                  {formatDate(item.created_at, lang)}
                </span>
                {item.file_path && (
                  <a
                    href={mediaUrl(item.file_path) ?? "#"}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline"
                  >
                    <FileDown className="h-3.5 w-3.5" aria-hidden />
                    PDF
                  </a>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
