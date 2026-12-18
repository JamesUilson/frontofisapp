/**
 * «Guvohnomam» sahifasidagi tadbir arizalari va volontyor bedjiklari.
 */
import { useQuery } from "@tanstack/react-query";
import { CalendarDays, Download, IdCard } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { blobErrorMessage, eventRegApi } from "@/lib/api";
import { STATUS_TONE } from "@/lib/eventReg";
import { cn } from "@/lib/utils";

export function EventBadgesSection() {
  const { t } = useTranslation();
  const lang = useLang();
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { data } = useQuery({ queryKey: ["my-event-applications", lang], queryFn: () => eventRegApi.mine(lang) });
  const items = data ?? [];
  if (items.length === 0) return null;

  return (
    <section>
      <h2 className="mb-3 flex items-center gap-2 font-display text-base font-bold">
        <IdCard className="h-5 w-5 text-brand-600" aria-hidden />
        {t("eventReg.myTitle")}
        <span className="rounded-full bg-brand-50 px-2 py-0.5 text-xs font-semibold text-brand-700">{items.length}</span>
      </h2>
      {error && <p className="mb-3 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
      <ul className="grid gap-4 sm:grid-cols-2">
        {items.map((item) => (
          <li key={item.id} className="surface flex flex-col rounded-lg p-4">
            <div className="flex items-start justify-between gap-3">
              <p className="font-semibold leading-snug">{item.event.title}</p>
              <span className={cn("shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold ring-1", STATUS_TONE[item.status])}>
                {t(`eventReg.status.${item.status}`)}
              </span>
            </div>
            <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]">
              <CalendarDays className="h-3.5 w-3.5" aria-hidden />
              {item.event.date_text}
              <span className="font-mono">· {item.code}</span>
            </p>
            {item.reject_reason && <p className="mt-2 text-xs text-red-700">{item.reject_reason}</p>}
            <div className="mt-auto pt-3">
              {item.badge_available ? (
                <Button
                  size="sm"
                  loading={busy === item.id}
                  onClick={async () => {
                    setBusy(item.id);
                    setError(null);
                    try {
                      await eventRegApi.myBadge(item.id, `bedjik-${item.badge_id}.pdf`);
                    } catch (err) {
                      setError(await blobErrorMessage(err));
                    } finally {
                      setBusy(null);
                    }
                  }}
                >
                  <Download className="h-4 w-4" aria-hidden />
                  {t("eventReg.downloadBadge")} · {item.badge_id}
                </Button>
              ) : item.status === "pending" ? (
                <p className="text-xs text-[rgb(var(--text-muted))]">{t("eventReg.statusHint.pending")}</p>
              ) : null}
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-[rgb(var(--text-muted))]">
        <Link to="/events" className="font-semibold text-brand-600 hover:underline">
          {t("eventReg.moreEvents")}
        </Link>
      </p>
    </section>
  );
}
