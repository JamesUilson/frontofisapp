import { BadgeCheck, CalendarDays, MapPin, UserPlus } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { EventsCalendar } from "@/components/site/EventsCalendar";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useEvents } from "@/hooks/useSite";
import { formatDate, formatDateTime, stripHtml } from "@/lib/utils";

export default function EventsPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const [selectedDate, setSelectedDate] = useState<string | null>(null);
  const { data, isLoading } = useEvents({ limit: 200 });

  const events = (data ?? []).filter((event) =>
    selectedDate ? event.starts_at?.slice(0, 10) === selectedDate : true,
  );

  return (
    <Container className="py-10">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="section-title mb-2">{t("site.events.title")}</h1>
          <p className="text-sm text-[rgb(var(--text-muted))]">{t("site.events.subtitle")}</p>
        </div>
        <Link
          to="/events/status"
          className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
        >
          <BadgeCheck className="h-4 w-4" aria-hidden />
          {t("eventReg.statusTitle")}
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-1">
          <EventsCalendar events={data ?? []} selectedDate={selectedDate} onSelectDate={setSelectedDate} />
          {selectedDate && (
            <p className="mt-3 text-center text-sm text-[rgb(var(--text-muted))]">
              {formatDate(selectedDate, lang)} —{" "}
              <button type="button" onClick={() => setSelectedDate(null)} className="text-brand-600 hover:underline">
                {t("common.all")}
              </button>
            </p>
          )}
        </div>

        <div className="lg:col-span-2">
          {isLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 4 }).map((_, index) => (
                <Skeleton key={index} className="h-28" />
              ))}
            </div>
          ) : events.length === 0 ? (
            <EmptyState message={t("site.events.empty")} />
          ) : (
            <ul className="space-y-3">
              {events.map((event) => {
                const date = new Date(event.starts_at);
                return (
                  <li key={event.id} className="surface flex gap-4 rounded-lg p-4">
                    <span className="flex h-16 w-16 shrink-0 flex-col items-center justify-center rounded-lg bg-brand-600 text-white">
                      <span className="font-display text-xl font-extrabold leading-none">{date.getDate()}</span>
                      <span className="mt-0.5 text-[11px] uppercase">
                        {new Intl.DateTimeFormat(lang === "ru" ? "ru-RU" : lang === "en" ? "en-GB" : "uz-UZ", {
                          month: "short",
                        }).format(date)}
                      </span>
                    </span>

                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <h2 className="font-display text-base font-bold leading-snug">{event.title}</h2>
                        {event.registration_open && (
                          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700 ring-1 ring-emerald-200">
                            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" aria-hidden />
                            {t("eventReg.open")}
                          </span>
                        )}
                      </div>
                      {event.description && (
                        <p className="mt-1 line-clamp-2 text-sm text-[rgb(var(--text-muted))]">
                          {stripHtml(event.description, 160)}
                        </p>
                      )}
                      <div className="mt-2 flex flex-wrap gap-4 text-xs text-[rgb(var(--text-muted))]">
                        <span className="inline-flex items-center gap-1.5">
                          <CalendarDays className="h-3.5 w-3.5" aria-hidden />
                          {formatDateTime(event.starts_at, lang)}
                        </span>
                        {event.location && (
                          <span className="inline-flex items-center gap-1.5">
                            <MapPin className="h-3.5 w-3.5" aria-hidden />
                            {event.location}
                          </span>
                        )}
                      </div>
                      {event.registration_open && (
                        <Link
                          to={`/events/${event.id}/register`}
                          className="mt-3 inline-flex h-9 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-brand-700"
                        >
                          <UserPlus className="h-4 w-4" aria-hidden />
                          {t("eventReg.registerButton")}
                        </Link>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </Container>
  );
}
