/** Tadbirlar kalendari — oy bo'yicha, tadbir bor kunlar belgilanadi. */
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";
import type { EventItem } from "@/types/api";

const WEEKDAYS_UZ = ["Du", "Se", "Cho", "Pay", "Ju", "Sha", "Ya"];

export function EventsCalendar({
  events,
  onSelectDate,
  selectedDate,
}: {
  events: EventItem[];
  onSelectDate?: (date: string | null) => void;
  selectedDate?: string | null;
}) {
  const { t, i18n } = useTranslation();
  const [cursor, setCursor] = useState(() => new Date());

  const eventDays = useMemo(() => {
    const map = new Map<string, number>();
    events.forEach((event) => {
      const key = event.starts_at?.slice(0, 10);
      if (key) map.set(key, (map.get(key) ?? 0) + 1);
    });
    return map;
  }, [events]);

  const year = cursor.getFullYear();
  const month = cursor.getMonth();
  const first = new Date(year, month, 1);
  const startOffset = (first.getDay() + 6) % 7; // dushanbadan boshlanadi
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const today = new Date().toISOString().slice(0, 10);

  const cells: (number | null)[] = [
    ...Array.from({ length: startOffset }, () => null),
    ...Array.from({ length: daysInMonth }, (_, index) => index + 1),
  ];
  while (cells.length % 7 !== 0) cells.push(null);

  const monthLabel = new Intl.DateTimeFormat(i18n.language === "ru" ? "ru-RU" : i18n.language === "en" ? "en-GB" : "uz-UZ", {
    month: "long",
    year: "numeric",
  }).format(first);

  return (
    <div className="surface rounded-lg p-4">
      <div className="mb-3 flex items-center justify-between">
        <p className="text-sm font-semibold capitalize text-brand-700">{monthLabel}</p>
        <div className="flex gap-1">
          <button
            type="button"
            onClick={() => setCursor(new Date(year, month - 1, 1))}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] transition-colors hover:bg-[rgb(var(--surface-muted))] hover:text-brand-600"
            aria-label={t("common.back")}
          >
            <ChevronLeft className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            onClick={() => setCursor(new Date(year, month + 1, 1))}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] transition-colors hover:bg-[rgb(var(--surface-muted))] hover:text-brand-600"
            aria-label={t("common.more")}
          >
            <ChevronRight className="h-4 w-4" aria-hidden />
          </button>
        </div>
      </div>

      <div className="mb-1 grid grid-cols-7 gap-1 text-center">
        {WEEKDAYS_UZ.map((day) => (
          <span key={day} className="text-[11px] font-semibold text-[rgb(var(--text-muted))]">
            {day}
          </span>
        ))}
      </div>

      <div className="grid grid-cols-7 gap-1">
        {cells.map((day, index) => {
          if (day === null) return <span key={`empty-${index}`} className="h-9" />;

          const key = `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
          const count = eventDays.get(key) ?? 0;
          const isToday = key === today;
          const isSelected = key === selectedDate;

          return (
            <button
              key={key}
              type="button"
              onClick={() => onSelectDate?.(isSelected ? null : key)}
              className={cn(
                "relative flex h-9 items-center justify-center rounded-md text-sm transition-colors",
                count > 0
                  ? "bg-brand-50 font-semibold text-brand-700 hover:bg-brand-100"
                  : "text-[rgb(var(--text))] hover:bg-[rgb(var(--surface-muted))]",
                isToday && "ring-1 ring-gold-500",
                isSelected && "bg-brand-600 text-white hover:bg-brand-700",
              )}
            >
              {day}
              {count > 0 && !isSelected && (
                <span className="absolute bottom-1 h-1 w-1 rounded-full bg-brand-600" aria-hidden />
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
