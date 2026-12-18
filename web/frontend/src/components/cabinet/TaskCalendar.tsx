import { ChevronLeft, ChevronRight, FileText } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";
import type { Task } from "@/types/cabinet";

/** Kunni `YYYY-MM-DD` ko'rinishida beradi (mahalliy vaqt bo'yicha). */
function key(date: Date): string {
  const month = `${date.getMonth() + 1}`.padStart(2, "0");
  const day = `${date.getDate()}`.padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

/** Oyning katakchalari: oldingi va keyingi oydan to'ldirib, 6 qatorga keltiradi. */
function monthGrid(view: Date): Date[] {
  const first = new Date(view.getFullYear(), view.getMonth(), 1);
  const start = new Date(first);
  start.setDate(first.getDate() - first.getDay()); // yakshanbadan boshlanadi
  return Array.from({ length: 42 }, (_, index) => {
    const day = new Date(start);
    day.setDate(start.getDate() + index);
    return day;
  });
}

/** Topshiriq holatiga qarab chip rangi. */
function chipTone(task: Task): string {
  if (task.my_status === "approved") return "bg-emerald-50 text-emerald-700 ring-emerald-200";
  if (task.my_status === "submitted") return "bg-sky-50 text-sky-700 ring-sky-200";
  if (task.is_overdue) return "bg-rose-50 text-rose-700 ring-rose-200";
  if (task.priority === "urgent" || task.priority === "high")
    return "bg-amber-50 text-amber-800 ring-amber-200";
  return "bg-brand-50 text-brand-700 ring-brand-200";
}

interface Props {
  tasks: Task[];
  onOpen: (task: Task) => void;
}

/**
 * Topshiriqlar kalendari — muddati bo'yicha oylik ko'rinish.
 *
 * Chap tarafda oy katakchalari (har bir kunda o'sha kunga muddati
 * belgilangan topshiriqlar), o'ng tarafda kichik kalendar va tanlangan
 * kunning to'liq ro'yxati.
 */
export function TaskCalendar({ tasks, onOpen }: Props) {
  const { t } = useTranslation();
  const today = new Date();
  const [view, setView] = useState(() => new Date(today.getFullYear(), today.getMonth(), 1));
  const [selected, setSelected] = useState<string>(key(today));

  const byDay = useMemo(() => {
    const map = new Map<string, Task[]>();
    for (const task of tasks) {
      if (!task.deadline) continue;
      const day = String(task.deadline).slice(0, 10);
      map.set(day, [...(map.get(day) ?? []), task]);
    }
    return map;
  }, [tasks]);

  const days = useMemo(() => monthGrid(view), [view]);
  const weekdays = t("taskCalendar.weekdays", { returnObjects: true }) as string[];
  const monthLabel = view.toLocaleDateString(undefined, { month: "long", year: "numeric" });
  const selectedTasks = byDay.get(selected) ?? [];
  const withoutDeadline = tasks.filter((task) => !task.deadline);

  const shift = (months: number) =>
    setView(new Date(view.getFullYear(), view.getMonth() + months, 1));

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_280px]">
      {/* ------------------------------------------------ asosiy kalendar */}
      <section className="surface overflow-hidden rounded-lg">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[rgb(var(--border))] p-3">
          <button
            type="button"
            onClick={() => {
              setView(new Date(today.getFullYear(), today.getMonth(), 1));
              setSelected(key(today));
            }}
            className="rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600"
          >
            {t("taskCalendar.today")}
          </button>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => shift(-1)}
              className="rounded-md border border-[rgb(var(--border))] p-1.5 transition-colors hover:border-brand-600 hover:text-brand-600"
              aria-label={t("taskCalendar.prev")}
            >
              <ChevronLeft className="h-4 w-4" aria-hidden />
            </button>
            <span className="font-display text-base font-bold capitalize">{monthLabel}</span>
            <button
              type="button"
              onClick={() => shift(1)}
              className="rounded-md border border-[rgb(var(--border))] p-1.5 transition-colors hover:border-brand-600 hover:text-brand-600"
              aria-label={t("taskCalendar.next")}
            >
              <ChevronRight className="h-4 w-4" aria-hidden />
            </button>
          </div>

          <span className="text-xs text-[rgb(var(--text-muted))]">
            {t("taskCalendar.countHint", { count: tasks.length })}
          </span>
        </div>

        <div className="grid grid-cols-7 border-b border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))]">
          {weekdays.map((day) => (
            <span
              key={day}
              className="px-2 py-2 text-center text-xs font-semibold text-[rgb(var(--text-muted))]"
            >
              {day}
            </span>
          ))}
        </div>

        <div className="grid grid-cols-7">
          {days.map((day) => {
            const dayKey = key(day);
            const items = byDay.get(dayKey) ?? [];
            const isOther = day.getMonth() !== view.getMonth();
            const isToday = dayKey === key(today);

            return (
              <button
                key={dayKey}
                type="button"
                onClick={() => setSelected(dayKey)}
                className={cn(
                  "min-h-[62px] border-b border-r border-[rgb(var(--border))] p-1 text-left align-top transition-colors sm:min-h-[92px] sm:p-1.5",
                  isOther && "bg-[rgb(var(--surface-muted))]/60",
                  selected === dayKey && "ring-2 ring-inset ring-brand-500",
                )}
              >
                <span
                  className={cn(
                    "inline-flex h-6 min-w-6 items-center justify-center rounded-full px-1.5 text-xs font-semibold",
                    isToday
                      ? "bg-brand-600 text-white"
                      : isOther
                        ? "text-[rgb(var(--text-muted))]"
                        : "text-[rgb(var(--text))]",
                  )}
                >
                  {day.getDate()}
                </span>

                <span className="mt-1 block space-y-1">
                  {items.slice(0, 2).map((task) => (
                    <span
                      key={task.task_id}
                      onClick={(event) => {
                        event.stopPropagation();
                        onOpen(task);
                      }}
                      className={cn(
                        "block truncate rounded px-1 py-0.5 text-[10px] font-medium ring-1 sm:px-1.5 sm:text-[11px]",
                        chipTone(task),
                      )}
                      title={task.title}
                    >
                      {task.task_type === "report" ? "📄 " : ""}
                      {task.title}
                    </span>
                  ))}
                  {items.length > 2 && (
                    <span className="block px-1.5 text-[11px] text-[rgb(var(--text-muted))]">
                      +{items.length - 2}
                    </span>
                  )}
                </span>
              </button>
            );
          })}
        </div>
      </section>

      {/* ------------------------------------------------------ yon panel */}
      <aside className="space-y-4">
        <div className="surface rounded-lg p-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-sm font-semibold capitalize">{monthLabel}</span>
            <span className="flex gap-1">
              <button
                type="button"
                onClick={() => shift(-1)}
                className="rounded p-1 hover:text-brand-600"
                aria-label={t("taskCalendar.prev")}
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden />
              </button>
              <button
                type="button"
                onClick={() => shift(1)}
                className="rounded p-1 hover:text-brand-600"
                aria-label={t("taskCalendar.next")}
              >
                <ChevronRight className="h-3.5 w-3.5" aria-hidden />
              </button>
            </span>
          </div>

          <div className="grid grid-cols-7 gap-0.5 text-center">
            {weekdays.map((day) => (
              <span key={day} className="py-1 text-[10px] text-[rgb(var(--text-muted))]">
                {day.slice(0, 2)}
              </span>
            ))}
            {days.map((day) => {
              const dayKey = key(day);
              const has = (byDay.get(dayKey) ?? []).length > 0;
              return (
                <button
                  key={`mini-${dayKey}`}
                  type="button"
                  onClick={() => setSelected(dayKey)}
                  className={cn(
                    "relative rounded-full py-1 text-[11px] transition-colors hover:bg-brand-50",
                    day.getMonth() !== view.getMonth() && "text-[rgb(var(--text-muted))]/60",
                    dayKey === key(today) && "bg-brand-600 font-bold text-white hover:bg-brand-700",
                    selected === dayKey && dayKey !== key(today) && "bg-brand-50 font-semibold",
                  )}
                >
                  {day.getDate()}
                  {has && dayKey !== key(today) && (
                    <span className="absolute inset-x-0 -bottom-0.5 mx-auto h-1 w-1 rounded-full bg-brand-500" />
                  )}
                </button>
              );
            })}
          </div>
        </div>

        <div className="surface rounded-lg p-4">
          <p className="mb-2 font-display text-sm font-bold">
            {new Date(`${selected}T00:00:00`).toLocaleDateString(undefined, {
              day: "numeric",
              month: "long",
            })}
          </p>

          {selectedTasks.length === 0 ? (
            <p className="text-sm text-[rgb(var(--text-muted))]">{t("taskCalendar.noTasks")}</p>
          ) : (
            <ul className="space-y-2">
              {selectedTasks.map((task) => (
                <li key={task.task_id}>
                  <button
                    type="button"
                    onClick={() => onOpen(task)}
                    className={cn(
                      "w-full rounded-md px-2.5 py-2 text-left text-sm ring-1 transition-transform hover:-translate-y-0.5",
                      chipTone(task),
                    )}
                  >
                    <span className="block font-semibold leading-snug">{task.title}</span>
                    <span className="mt-0.5 block text-xs opacity-80">
                      {task.points} {t("tasks.points")}
                      {task.task_type === "report" ? ` · ${t("taskCalendar.reportTask")}` : ""}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {withoutDeadline.length > 0 && (
          <div className="surface rounded-lg p-4">
            <p className="mb-2 flex items-center gap-1.5 font-display text-sm font-bold">
              <FileText className="h-4 w-4 text-[rgb(var(--text-muted))]" aria-hidden />
              {t("taskCalendar.noDeadline")}
            </p>
            <ul className="space-y-1.5">
              {withoutDeadline.map((task) => (
                <li key={task.task_id}>
                  <button
                    type="button"
                    onClick={() => onOpen(task)}
                    className="w-full truncate rounded px-2 py-1.5 text-left text-sm hover:bg-[rgb(var(--surface-muted))]"
                  >
                    {task.title}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </aside>
    </div>
  );
}
