import {
  AlertTriangle,
  CalendarClock,
  Lock,
  CalendarDays,
  List,
  Play,
  Search,
  Send,
  Undo2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";

import { TaskCalendar } from "@/components/cabinet/TaskCalendar";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState } from "@/components/ui/ErrorState";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { PriorityBadge, StatusBadge } from "@/components/ui/StatusBadge";
import { Skeleton } from "@/components/ui/Skeleton";
import { useTaskActions, useTaskStats, useTasks } from "@/hooks/useCabinet";
import { errorMessage } from "@/lib/api";
import { cn, formatDate, mediaUrl } from "@/lib/utils";
import { CATEGORY_TONE, TASK_CATEGORIES } from "@/lib/taskCategories";
import type { Task } from "@/types/cabinet";

const FILTERS = ["all", "pending", "in_progress", "submitted", "approved", "overdue", "closed"] as const;

export default function TasksPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const [params, setParams] = useSearchParams();

  const filter = (params.get("status") ?? "all") as (typeof FILTERS)[number];
  const [view, setView] = useState<"calendar" | "list">("calendar");
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [active, setActive] = useState<Task | null>(null);
  const [comment, setComment] = useState("");
  const [file, setFile] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data, isLoading, isError, refetch } = useTasks({
    status: filter === "all" ? undefined : filter,
    q: query || undefined,
  });
  const { data: stats } = useTaskStats();
  // Mavzu bo'yicha toifa — ro'yxat ichida filtrlanadi
  const tasks = (data ?? []).filter((task) => !category || (task.category ?? "other") === category);
  const usedCategories = TASK_CATEGORIES.filter((key) =>
    (data ?? []).some((task) => (task.category ?? "other") === key),
  );
  const actions = useTaskActions();

  const openTask = (task: Task) => {
    setActive(task);
    setComment(task.my_comment ?? "");
    setFile(task.my_file ?? null);
    setError(null);
  };

  // Bildirishnomadagi havola (`?task=...`) bo'yicha topshiriqni ochamiz
  useEffect(() => {
    const wanted = params.get("task");
    if (!wanted || !data) return;
    const found = data.find((item) => item.task_id === wanted);
    if (found) openTask(found);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params, data]);

  const run = async (fn: () => Promise<unknown>) => {
    setError(null);
    try {
      await fn();
      await refetch();
      setActive(null);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("tasks.title")}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("tasks.subtitle")}</p>
      </div>

      {stats && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: t("tasks.stats.total"), value: stats.total, tone: "" },
            { label: t("tasks.stats.active"), value: stats.pending + stats.in_progress, tone: "text-amber-600" },
            { label: t("tasks.stats.submitted"), value: stats.submitted + stats.approved, tone: "text-emerald-600" },
            { label: t("tasks.stats.overdue"), value: stats.overdue, tone: "text-red-600" },
          ].map((item) => (
            <div key={item.label} className="surface rounded-lg p-4">
              <p className="text-sm text-[rgb(var(--text-muted))]">{item.label}</p>
              <p className={cn("mt-1 font-display text-2xl font-extrabold", item.tone)}>{item.value}</p>
            </div>
          ))}
        </div>
      )}

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap gap-2">
          {FILTERS.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setParams(item === "all" ? {} : { status: item })}
              className={cn(
                "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
                filter === item
                  ? "border-brand-600 bg-brand-600 text-white"
                  : "border-[rgb(var(--border))] bg-[rgb(var(--surface))] hover:border-brand-600 hover:text-brand-600",
              )}
            >
              {item === "all" ? t("common.all") : item === "closed" ? t("tasks.closed") : t(`status.${item}`)}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          {/* Ko'rinish: kalendar yoki ro'yxat */}
          <div className="flex overflow-hidden rounded-md border border-[rgb(var(--border))]">
            {(
              [
                { key: "calendar", icon: CalendarDays, label: t("taskCalendar.viewCalendar") },
                { key: "list", icon: List, label: t("taskCalendar.viewList") },
              ] as const
            ).map((item) => (
              <button
                key={item.key}
                type="button"
                onClick={() => setView(item.key)}
                className={cn(
                  "inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium transition-colors",
                  view === item.key
                    ? "bg-brand-600 text-white"
                    : "hover:text-brand-600",
                )}
              >
                <item.icon className="h-4 w-4" aria-hidden />
                <span className="hidden sm:inline">{item.label}</span>
              </button>
            ))}
          </div>

          {usedCategories.length > 1 && (
            <select
              className={cn(inputClass, "h-9 w-auto")}
              value={category}
              onChange={(event) => setCategory(event.target.value)}
              aria-label={t("taskCategories.label")}
            >
              <option value="">{t("taskCategories.all")}</option>
              {usedCategories.map((key) => (
                <option key={key} value={key}>
                  {t(`taskCategories.${key}`)}
                </option>
              ))}
            </select>
          )}

          <label className="relative sm:w-64">
          <span className="sr-only">{t("common.search")}</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
          <input
            className={cn(inputClass, "pl-9")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("tasks.searchPlaceholder")}
          />
          </label>
        </div>
      </div>

      {isError ? (
        <ErrorState onRetry={() => void refetch()} />
      ) : isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-24" />
          ))}
        </div>
      ) : tasks.length === 0 ? (
        <EmptyState message={t("tasks.empty")} />
      ) : view === "calendar" ? (
        <TaskCalendar tasks={tasks} onOpen={openTask} />
      ) : (
        <div className="space-y-3">
          {tasks.map((task) => (
            <article
              key={task.task_id}
              className={cn(
                "surface cursor-pointer rounded-lg p-4 transition-all hover:-translate-y-0.5 hover:shadow-card",
                task.is_overdue && "border-l-4 border-l-red-500",
              )}
              onClick={() => openTask(task)}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <div className="mb-1.5 flex flex-wrap items-center gap-2">
                    <PriorityBadge priority={task.priority} />
                    <StatusBadge status={task.my_status} />
                    {task.category && task.category !== "other" && (
                      <span className={cn("rounded-full px-2 py-0.5 text-[11px] font-semibold", CATEGORY_TONE[task.category])}>
                        {t(`taskCategories.${task.category}`)}
                      </span>
                    )}
                    {task.is_closed && !["submitted", "approved"].includes(task.my_status) ? (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-red-600">
                        <Lock className="h-3.5 w-3.5" aria-hidden />
                        {t("tasks.closed")}
                      </span>
                    ) : (
                      task.is_overdue && (
                        <span className="inline-flex items-center gap-1 text-xs font-semibold text-red-600">
                          <AlertTriangle className="h-3.5 w-3.5" aria-hidden />
                          {t("status.overdue")}
                        </span>
                      )
                    )}
                  </div>
                  <h2 className="font-display text-base font-bold leading-snug">{task.title}</h2>
                  {task.description && (
                    <p className="mt-1 line-clamp-2 text-sm text-[rgb(var(--text-muted))]">
                      {task.description}
                    </p>
                  )}
                </div>

                <div className="shrink-0 text-right">
                  <p className="font-display text-lg font-extrabold text-brand-600">
                    {task.points} <span className="text-xs font-medium">{t("tasks.points")}</span>
                  </p>
                  {task.deadline && (
                    <p
                      className={cn(
                        "mt-1 inline-flex items-center gap-1 text-xs",
                        task.is_overdue ? "text-red-600" : "text-[rgb(var(--text-muted))]",
                      )}
                    >
                      <CalendarClock className="h-3.5 w-3.5" aria-hidden />
                      {formatDate(task.deadline, lang)}
                    </p>
                  )}
                </div>
              </div>

              {task.my_status === "in_progress" && (
                <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
                  <div className="h-full bg-brand-600" style={{ width: `${task.my_progress}%` }} />
                </div>
              )}

              {task.my_status === "approved" && task.my_score !== null && (
                <p className="mt-3 rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                  {t("tasks.scored", { score: task.my_score })}
                  {task.reviewer_comment ? ` — ${task.reviewer_comment}` : ""}
                </p>
              )}
            </article>
          ))}
        </div>
      )}

      <Modal
        open={active !== null}
        title={active?.title ?? ""}
        onClose={() => setActive(null)}
        size="lg"
        footer={
          active && (
            <>
              <Button variant="ghost" type="button" onClick={() => setActive(null)}>
                {t("common.close")}
              </Button>

              {active.my_status === "pending" && !active.is_closed && (
                <Button
                  loading={actions.start.isPending}
                  onClick={() => void run(() => actions.start.mutateAsync(active.task_id))}
                >
                  <Play className="h-4 w-4" aria-hidden />
                  {t("tasks.start")}
                </Button>
              )}

              {(active.my_status === "in_progress" || active.my_status === "rejected") && !active.is_closed && (
                <Button
                  disabled={!active.quiz_passed}
                  loading={actions.submit.isPending}
                  onClick={() =>
                    void run(() =>
                      actions.submit.mutateAsync({
                        taskId: active.task_id,
                        comment: comment || undefined,
                        file_path: file || undefined,
                      }),
                    )
                  }
                >
                  <Send className="h-4 w-4" aria-hidden />
                  {t("tasks.submit")}
                </Button>
              )}

              {active.my_status === "submitted" && !active.is_closed && (
                <Button
                  variant="outline"
                  loading={actions.cancel.isPending}
                  onClick={() => void run(() => actions.cancel.mutateAsync(active.task_id))}
                >
                  <Undo2 className="h-4 w-4" aria-hidden />
                  {t("tasks.cancel")}
                </Button>
              )}
            </>
          )
        }
      >
        {active && (
          <div className="space-y-4">
            {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

            {/* Muddat tugagan — javob qabul qilinmaydi */}
            {active.is_closed && !["submitted", "approved"].includes(active.my_status) && (
              <p className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
                <Lock className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                {t("tasks.closedHint")}
              </p>
            )}

            <div className="flex flex-wrap items-center gap-2">
              {active.category && active.category !== "other" && (
                <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-semibold", CATEGORY_TONE[active.category])}>
                  {t(`taskCategories.${active.category}`)}
                </span>
              )}
              <PriorityBadge priority={active.priority} />
              <StatusBadge status={active.my_status} />
              {active.task_type === "report" && (
                <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                  {t("taskCalendar.reportTask")}
                </span>
              )}
              <span className="text-sm text-[rgb(var(--text-muted))]">
                {t("tasks.points")}: <b className="text-brand-600">{active.points}</b>
              </span>
              {active.deadline && (
                <span className={cn("text-sm", active.is_overdue ? "text-red-600" : "text-[rgb(var(--text-muted))]")}>
                  {t("tasks.deadline")}: {formatDate(active.deadline, lang)}
                  {active.days_left !== null &&
                    ` (${
                      active.days_left < 0
                        ? t("cabinet.overdueDays", { count: Math.abs(active.days_left) })
                        : t("cabinet.daysLeft", { count: active.days_left })
                    })`}
                </span>
              )}
            </div>

            {active.description && (
              <div className="whitespace-pre-wrap rounded-md bg-[rgb(var(--surface-muted))] p-4 text-sm leading-relaxed">
                {active.description}
              </div>
            )}

            {/* Test sharti: o'tilmaguncha topshirib bo'lmaydi */}
            {active.quiz_id && (
              <div
                className={cn(
                  "rounded-md border p-4 text-sm",
                  active.quiz_passed
                    ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                    : "border-amber-200 bg-amber-50 text-amber-900",
                )}
              >
                <p className="font-semibold">
                  {active.quiz_passed ? t("tasks.quizDone") : t("tasks.quizRequired")}
                </p>
                <p className="mt-1">
                  «{active.quiz_title}» — {t("quiz.passMark")}: {active.quiz_min_percent}%
                  {active.quiz_best_percent !== null &&
                    ` · ${t("quiz.yourBest")}: ${active.quiz_best_percent}%`}
                </p>
                {!active.quiz_passed && (
                  <Link
                    to={`/tests/${active.quiz_id}`}
                    className="mt-3 inline-flex h-9 items-center rounded-md bg-brand-600 px-3 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    {t("tasks.goToQuiz")}
                  </Link>
                )}
              </div>
            )}

            {active.attachment && (
              <a
                href={mediaUrl(active.attachment) ?? "#"}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center gap-2 text-sm font-medium text-brand-600 hover:underline"
              >
                {t("tasks.attachment")}
              </a>
            )}

            {active.assigned_by_name && (
              <p className="text-sm text-[rgb(var(--text-muted))]">
                {t("tasks.assignedBy")}: {active.assigned_by_name}
              </p>
            )}

            {(active.my_status === "in_progress" || active.my_status === "rejected") && !active.is_closed && (
              <>
                <Field label={t("tasks.yourComment")} hint={t("tasks.commentHint")}>
                  <textarea
                    className={textareaClass}
                    value={comment}
                    onChange={(event) => setComment(event.target.value)}
                  />
                </Field>
                <Field
                  label={t("tasks.attachResult")}
                  hint={active.task_type === "report" ? t("taskCalendar.reportHint") : undefined}
                >
                  <FileUpload value={file} onChange={setFile} />
                </Field>
              </>
            )}

            {active.my_status === "submitted" && (
              <div className="rounded-md bg-indigo-50 p-4 text-sm text-indigo-900">
                <p className="font-semibold">{t("tasks.waitingReview")}</p>
                {active.my_comment && <p className="mt-2">{active.my_comment}</p>}
              </div>
            )}

            {active.my_status === "approved" && active.my_score !== null && (
              <div className="rounded-md border border-emerald-200 bg-emerald-50 p-4">
                <p className="flex items-center justify-between font-display text-base font-bold text-emerald-800">
                  <span>{t("tasks.scoreTitle")}</span>
                  <span>{active.my_score}/20</span>
                </p>
                {active.my_score_detail && (
                  <div className="mt-2 grid grid-cols-2 gap-2 text-sm text-emerald-900 sm:grid-cols-4">
                    {Object.entries(active.my_score_detail).map(([key, value]) => (
                      <span key={key}>
                        {t(`reports.criteria.${key}`)}: {value}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}

            {active.reviewer_comment && (
              <div className="rounded-md bg-[rgb(var(--surface-muted))] p-4 text-sm">
                <p className="mb-1 font-semibold">{t("tasks.reviewerComment")}</p>
                {active.reviewer_comment}
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
