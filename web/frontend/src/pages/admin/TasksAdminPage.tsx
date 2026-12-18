import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ClipboardList, Pencil, Plus, Trash2, Users } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { BulkBar } from "@/components/admin/BulkBar";
import { Column, DataTable, Pagination } from "@/components/admin/DataTable";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { PriorityBadge, StatusBadge } from "@/components/ui/StatusBadge";
import { Skeleton } from "@/components/ui/Skeleton";
import { useBulk } from "@/hooks/useBulk";
import { useRegions } from "@/hooks/useSite";
import { adminApi, errorMessage } from "@/lib/api";
import { cn, formatDate, formatDateTime, mediaUrl } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import { CATEGORY_TONE, TASK_CATEGORIES } from "@/lib/taskCategories";
import type { AdminTask, Submission, TaskPayload } from "@/types/admin";

const EMPTY: TaskPayload = {
  title: "",
  description: "",
  assigned_to: "all",
  deadline: "",
  points: 5,
  priority: "medium",
  task_type: "regular",
  category: "other",
  quiz_id: null,
  attachment: null,
};

/** Baho mezonlari — hisobotlar bilan bir xil */
const CRITERIA = ["faollik", "tashabbus", "intizom", "tasir"] as const;

export default function TasksAdminPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const queryClient = useQueryClient();
  const me = useAuthStore((state) => state.user);
  const isSuper = me?.role === "debugger";
  const { data: regions } = useRegions();

  const [params, setParams] = useSearchParams();
  // Bildirishnomadagi havola: /admin/tasks?task=TASK-… → javoblar bo'limi
  const taskFilter = params.get("task");
  // Javoblar bo'limi uchun holat filtri: kutilmoqda / baholangan / qaytarilgan
  const [subStatus, setSubStatus] = useState<"submitted" | "approved" | "rejected" | "all">(
    "submitted",
  );
  const tab = params.get("tab") === "submissions" || taskFilter ? "submissions" : "tasks";

  const [page, setPage] = useState(1);
  /** Mavzu bo'yicha filtr */
  const [category, setCategory] = useState("");
  const [form, setForm] = useState<TaskPayload | null>(null);
  /** Tahrirlanayotgan topshiriq (null — yangi topshiriq) */
  const [editingId, setEditingId] = useState<string | null>(null);
  const [review, setReview] = useState<Submission | null>(null);
  // Baho hisobotlardagi kabi 4 mezon bo'yicha qo'yiladi (har biri 0–5)
  const [scores, setScores] = useState<Record<string, number>>({
    faollik: 3, tashabbus: 3, intizom: 3, tasir: 3,
  });
  const [reviewComment, setReviewComment] = useState("");
  const score = CRITERIA.reduce((sum, key) => sum + (scores[key] ?? 0), 0);
  const [error, setError] = useState<string | null>(null);

  const tasks = useQuery({
    queryKey: ["admin-tasks", page, category],
    queryFn: () => adminApi.tasks({ page, category: category || undefined }),
    enabled: tab === "tasks",
  });

  const submissions = useQuery({
    queryKey: ["admin-submissions", page, taskFilter, subStatus],
    queryFn: () =>
      adminApi.submissions({
        status: taskFilter ? "all" : subStatus,
        task_id: taskFilter || undefined,
        page,
      }),
    enabled: tab === "submissions",
  });

  const quizList = useQuery({
    queryKey: ["admin-quizzes-select"],
    queryFn: () => adminApi.quizzes(),
  });

  const users = useQuery({
    queryKey: ["admin-users-select"],
    queryFn: () => adminApi.users({ per_page: 100, role: "user" }),
  });

  const bulk = useBulk("tasks", ["admin-tasks", "admin-submissions"]);

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-tasks"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-submissions"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
  };

  const createTask = useMutation({
    mutationFn: adminApi.createTask,
    onSuccess: () => {
      refresh();
      setForm(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const updateTask = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<TaskPayload> }) =>
      adminApi.updateTask(id, payload),
    onSuccess: () => {
      refresh();
      setForm(null);
      setEditingId(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const startEdit = (row: AdminTask) => {
    setError(null);
    setEditingId(row.task_id);
    setForm({
      title: row.title,
      description: row.description ?? "",
      assigned_to: row.assigned_to ?? "all",
      deadline: row.deadline ? row.deadline.slice(0, 10) : "",
      points: row.points,
      priority: row.priority,
      task_type: row.task_type ?? "regular",
      category: row.category ?? "other",
      quiz_id: row.quiz_id ?? null,
      attachment: row.attachment,
    });
  };

  const closeForm = () => {
    setForm(null);
    setEditingId(null);
  };

  const removeTask = useMutation({
    mutationFn: adminApi.deleteTask,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const reviewSubmission = useMutation({
    mutationFn: ({ id, approved }: { id: number; approved: boolean }) =>
      adminApi.reviewSubmission(id, {
        faollik: scores.faollik,
        tashabbus: scores.tashabbus,
        intizom: scores.intizom,
        tasir: scores.tasir,
        comment: reviewComment || undefined,
        approved,
      }),
    onSuccess: () => {
      refresh();
      setReview(null);
      setReviewComment("");
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const taskColumns: Column<AdminTask>[] = [
    {
      key: "title",
      header: t("admin.tasks.task"),
      render: (row) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{row.title}</p>
          <p className="flex flex-wrap items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]">
            <span className="truncate font-mono">{row.task_id}</span>
            {row.category && row.category !== "other" && (
              <span className={cn("rounded-full px-2 py-0.5 text-[10px] font-semibold", CATEGORY_TONE[row.category])}>
                {t(`taskCategories.${row.category}`)}
              </span>
            )}
            {row.is_closed && (
              <span className="rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-semibold text-red-700">
                {t("tasks.closed")}
              </span>
            )}
          </p>
        </div>
      ),
    },
    {
      key: "assigned",
      header: t("admin.tasks.assignedTo"),
      hideOnMobile: true,
      render: (row) => (
        <span className="inline-flex items-center gap-1.5 text-sm">
          <Users className="h-3.5 w-3.5 text-[rgb(var(--text-muted))]" aria-hidden />
          {row.assigned_to_label}
          <span className="text-xs text-[rgb(var(--text-muted))]">({row.target_count})</span>
        </span>
      ),
    },
    { key: "priority", header: t("admin.tasks.priority"), render: (row) => <PriorityBadge priority={row.priority} /> },
    {
      key: "points",
      header: t("tasks.points"),
      render: (row) => <span className="font-display font-bold text-brand-600">{row.points}</span>,
    },
    {
      key: "progress",
      header: t("admin.tasks.progress"),
      render: (row) => (
        <span className="text-xs">
          <b className="text-emerald-600">{row.submissions_approved}</b> / {row.submissions_total} ·{" "}
          {row.submissions_pending > 0 && (
            <b className="text-amber-600">
              {row.submissions_pending} {t("admin.tasks.waiting")}
            </b>
          )}
        </span>
      ),
    },
    {
      key: "deadline",
      header: t("tasks.deadline"),
      hideOnMobile: true,
      render: (row) => <span className="text-xs">{row.deadline ? formatDate(row.deadline, lang) : "—"}</span>,
    },
    {
      key: "actions",
      header: "",
      className: "text-right",
      render: (row) => (
        <div className="flex justify-end gap-1">
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              startEdit(row);
            }}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
            title={t("common.edit")}
            aria-label={t("common.edit")}
          >
            <Pencil className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              if (window.confirm(t("admin.tasks.confirmDelete", { title: row.title }))) {
                removeTask.mutate(row.task_id);
              }
            }}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
            title={t("common.delete")}
            aria-label={t("common.delete")}
          >
            <Trash2 className="h-4 w-4" aria-hidden />
          </button>
        </div>
      ),
    },
  ];

  const submissionColumns: Column<Submission>[] = [
    {
      key: "user",
      header: t("admin.reports.employee"),
      render: (row) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{row.full_name ?? row.user_id}</p>
          <p className="truncate text-xs text-[rgb(var(--text-muted))]">{row.district}</p>
        </div>
      ),
    },
    { key: "task", header: t("admin.tasks.task"), render: (row) => <span className="text-sm">{row.task_title}</span> },
    {
      key: "comment",
      header: t("tasks.yourComment"),
      hideOnMobile: true,
      render: (row) => (
        <span className="line-clamp-2 text-xs text-[rgb(var(--text-muted))]">{row.comment ?? "—"}</span>
      ),
    },
    { key: "status", header: t("admin.users.status"), render: (row) => <StatusBadge status={row.status} /> },
    {
      key: "date",
      header: t("admin.reports.date"),
      hideOnMobile: true,
      render: (row) => <span className="text-xs">{formatDateTime(row.created_at, lang)}</span>,
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.tasks.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("admin.tasks.subtitle")}</p>
        </div>
        <Button
          size="sm"
          onClick={() => {
            setError(null);
            setEditingId(null);
            setForm({ ...EMPTY });
          }}
        >
          <Plus className="h-4 w-4" aria-hidden />
          {t("admin.tasks.new")}
        </Button>
      </div>

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      <div className="flex gap-2 border-b border-[rgb(var(--border))]">
        {(["tasks", "submissions"] as const).map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => {
              setParams(item === "tasks" ? {} : { tab: "submissions" });
              setPage(1);
            }}
            className={cn(
              "-mb-px border-b-2 px-4 py-2.5 text-sm font-medium transition-colors",
              tab === item
                ? "border-brand-600 text-brand-600"
                : "border-transparent text-[rgb(var(--text-muted))] hover:text-brand-600",
            )}
          >
            {item === "tasks" ? (
              <span className="inline-flex items-center gap-1.5">
                <ClipboardList className="h-4 w-4" aria-hidden />
                {t("admin.tasks.tabTasks")}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4" aria-hidden />
                {t("admin.tasks.tabSubmissions")}
                {(submissions.data?.total ?? 0) > 0 && (
                  <span className="rounded-full bg-amber-500 px-1.5 text-[10px] font-bold text-white">
                    {submissions.data?.total}
                  </span>
                )}
              </span>
            )}
          </button>
        ))}
      </div>

      {tab === "tasks" && (
        <div className="flex flex-wrap gap-2">
          {["", ...TASK_CATEGORIES].map((key) => (
            <button
              key={key || "all"}
              type="button"
              onClick={() => {
                setCategory(key);
                setPage(1);
              }}
              className={cn(
                "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                category === key
                  ? "border-brand-600 bg-brand-600 text-white"
                  : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
              )}
            >
              {key ? t(`taskCategories.${key}`) : t("taskCategories.all")}
            </button>
          ))}
        </div>
      )}

      {tab === "submissions" && !taskFilter && (
        <div className="flex flex-wrap gap-2">
          {(["submitted", "approved", "rejected", "all"] as const).map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => {
                setSubStatus(item);
                setPage(1);
              }}
              className={cn(
                "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
                subStatus === item
                  ? "border-brand-600 bg-brand-600 text-white"
                  : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
              )}
            >
              {item === "all" ? t("common.all") : t(`admin.tasks.subStatus.${item}`)}
            </button>
          ))}
        </div>
      )}

      {taskFilter && (
        <p className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-brand-50 px-4 py-2.5 text-sm text-brand-800">
          <span>
            {t("admin.tasks.filteredByTask")}: <b className="font-mono">{taskFilter}</b>
          </span>
          <button
            type="button"
            onClick={() => setParams({ tab: "submissions" })}
            className="font-medium underline"
          >
            {t("admin.tasks.showAllSubmissions")}
          </button>
        </p>
      )}

      {tab === "tasks" ? (
        tasks.isLoading ? (
          <Skeleton className="h-96" />
        ) : (
          <>
            <DataTable
              columns={taskColumns}
              rows={tasks.data?.items ?? []}
              rowKey={(row) => row.task_id}
              empty={t("admin.tasks.empty")}
              selectable
              selected={bulk.selected}
              onSelectedChange={bulk.setSelected}
            />
            <Pagination page={page} pages={tasks.data?.pages ?? 1} onChange={setPage} />

            <BulkBar
              count={bulk.selected.length}
              total={tasks.data?.items.length}
              loading={bulk.isPending}
              onClear={bulk.clear}
              onSelectAll={() => bulk.setSelected((tasks.data?.items ?? []).map((row) => row.task_id))}
              onAction={bulk.run}
              actions={[
                {
                  key: "delete",
                  label: t("common.delete"),
                  tone: "danger",
                  confirm: t("admin.bulk.confirmDelete", { count: bulk.selected.length }),
                },
              ]}
            />
          </>
        )
      ) : submissions.isLoading ? (
        <Skeleton className="h-96" />
      ) : (
        <>
          <DataTable
            columns={submissionColumns}
            rows={submissions.data?.items ?? []}
            rowKey={(row) => row.id}
            onRowClick={(row) => {
              setReview(row);
              // Avval baholangan bo'lsa — o'sha mezonlar bilan ochamiz
              setScores({
                faollik: row.faollik || 3,
                tashabbus: row.tashabbus || 3,
                intizom: row.intizom || 3,
                tasir: row.tasir || 3,
              });
              setReviewComment(row.reviewer_comment ?? "");
              setError(null);
            }}
            empty={t("admin.tasks.noSubmissions")}
          />
          <Pagination page={page} pages={submissions.data?.pages ?? 1} onChange={setPage} />
        </>
      )}

      {/* Topshiriq yaratish */}
      <Modal
        open={form !== null}
        title={editingId ? t("admin.tasks.editTitle") : t("admin.tasks.newTitle")}
        onClose={closeForm}
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={closeForm}>
              {t("common.cancel")}
            </Button>
            <Button
              form="task-form"
              type="submit"
              loading={editingId ? updateTask.isPending : createTask.isPending}
            >
              {editingId ? t("common.save") : t("admin.tasks.create")}
            </Button>
          </>
        }
      >
        {form && (
          <form
            id="task-form"
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError(null);
              if (editingId) {
                // Kimga biriktirilgani o'zgarmaydi — qolgan maydonlar yangilanadi
                const { assigned_to: _target, ...rest } = form;
                void _target;
                updateTask.mutate({
                  id: editingId,
                  payload: {
                    ...rest,
                    description: rest.description || null,
                    deadline: rest.deadline || null,
                    attachment: rest.attachment || null,
                  },
                });
                return;
              }
              createTask.mutate({ ...form, deadline: form.deadline || null });
            }}
          >
            {error && (
              <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
            )}
            {editingId && (
              <p className="rounded-md bg-brand-50 px-4 py-3 text-xs text-brand-800">
                {t("admin.tasks.editHint")}
              </p>
            )}

            <Field label={t("admin.tasks.taskTitle")} required>
              <input
                className={inputClass}
                value={form.title}
                onChange={(event) => setForm({ ...form, title: event.target.value })}
              />
            </Field>

            <Field label={t("admin.tasks.taskDescription")}>
              <textarea
                className={textareaClass}
                value={form.description ?? ""}
                onChange={(event) => setForm({ ...form, description: event.target.value })}
              />
            </Field>

            <Field label={t("taskCategories.label")} hint={t("taskCategories.hint")}>
              <select
                className={inputClass}
                value={form.category ?? "other"}
                onChange={(event) => setForm({ ...form, category: event.target.value })}
              >
                {TASK_CATEGORIES.map((key) => (
                  <option key={key} value={key}>
                    {t(`taskCategories.${key}`)}
                  </option>
                ))}
              </select>
            </Field>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("admin.tasks.assignedTo")} required hint={t("admin.tasks.assignHint")}>
                <select
                  className={inputClass}
                  value={form.assigned_to}
                  disabled={Boolean(editingId)}
                  onChange={(event) => setForm({ ...form, assigned_to: event.target.value })}
                >
                  <option value="all">{t("admin.tasks.allEmployees")}</option>

                  {/* Rol bo'yicha — topshiriq faqat shu roldagilarga ko'rinadi
                      va faqat ularning baliga ta'sir qiladi */}
                  <optgroup label={t("admin.tasks.byRole")}>
                    <option value="role:user">{t("admin.tasks.roleUser")}</option>
                    <option value="role:member">{t("admin.tasks.roleMember")}</option>
                    {isSuper && (
                      <>
                        <option value="role:admin">{t("admin.tasks.roleAdmin")}</option>
                        <option value="role:republic">{t("admin.tasks.roleRepublic")}</option>
                        <option value="role:content">{t("admin.tasks.roleContent")}</option>
                        <option value="role:hr_head">{t("admin.tasks.roleHrHead")}</option>
                        <option value="role:hr">{t("admin.tasks.roleHr")}</option>
                        <option value="role:curator">{t("admin.tasks.roleCurator")}</option>
                      </>
                    )}
                  </optgroup>

                  {/* Sektorlar: A — OTMlar, B — tumanlar */}
                  {(["A", "B"] as const).map((letter) => (
                    <optgroup key={letter} label={t(`sector.title${letter}`)}>
                      <option value={`sector:${letter}`}>{t("sector.targetAll", { sector: letter })}</option>
                      <option value={`sector:${letter}:coord`}>
                        {t(letter === "A" ? "sector.targetCoordA" : "sector.targetCoordB")}
                      </option>
                      <option value={`sector:${letter}:lead`}>{t("sector.targetLead", { sector: letter })}</option>
                      {isSuper && (
                        <option value={`sector:${letter}:head`}>{t("sector.targetHead", { sector: letter })}</option>
                      )}
                    </optgroup>
                  ))}

                  {isSuper &&
                    regions?.map((region) => (
                      <option key={region.code} value={`district:${region.code}`}>
                        {t("admin.tasks.districtPrefix")}: {region.name}
                      </option>
                    ))}
                  {!isSuper && me?.district && (
                    <option value={`district:${me.district}`}>{t("admin.tasks.myDistrict")}</option>
                  )}
                  <optgroup label={t("admin.tasks.individual")}>
                    {users.data?.items.map((user) => (
                      <option key={user.user_id} value={user.user_id}>
                        {user.full_name} ({user.user_id})
                      </option>
                    ))}
                  </optgroup>
                </select>
              </Field>

              <Field label={t("tasks.deadline")}>
                <input
                  className={inputClass}
                  type="date"
                  value={form.deadline ?? ""}
                  onChange={(event) => setForm({ ...form, deadline: event.target.value })}
                />
              </Field>

              <Field label={`${t("tasks.points")}: ${form.points}`} hint={t("admin.tasks.pointsHint")}>
                <input
                  type="range"
                  min={0}
                  max={20}
                  value={form.points}
                  onChange={(event) => setForm({ ...form, points: Number(event.target.value) })}
                  className="w-full accent-brand-600"
                />
              </Field>

              <Field label={t("admin.tasks.priority")}>
                <select
                  className={inputClass}
                  value={form.priority}
                  onChange={(event) => setForm({ ...form, priority: event.target.value })}
                >
                  {["low", "medium", "high", "urgent"].map((item) => (
                    <option key={item} value={item}>
                      {t(`priority.${item}`)}
                    </option>
                  ))}
                </select>
              </Field>

              {/* Test sharti: topshirishdan oldin o'tish kerak */}
              <Field label={t("admin.tasks.quiz")} hint={t("admin.tasks.quizHint")}>
                <select
                  className={inputClass}
                  value={form.quiz_id ?? ""}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      quiz_id: event.target.value ? Number(event.target.value) : null,
                    })
                  }
                >
                  <option value="">{t("admin.tasks.noQuiz")}</option>
                  {quizList.data?.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.title} ({item.pass_percent}%)
                    </option>
                  ))}
                </select>
              </Field>

              {/* Oylik hisobot turi — javob hisobotlar bo'limiga ham tushadi */}
              <Field label={t("admin.tasks.type")} hint={t("admin.tasks.typeHint")}>
                <select
                  className={inputClass}
                  value={form.task_type ?? "regular"}
                  onChange={(event) => setForm({ ...form, task_type: event.target.value })}
                >
                  <option value="regular">{t("admin.tasks.typeRegular")}</option>
                  <option value="report">{t("admin.tasks.typeReport")}</option>
                </select>
              </Field>
            </div>

            <Field label={t("admin.tasks.attachment")}>
              <FileUpload
                value={form.attachment ?? null}
                onChange={(path) => setForm({ ...form, attachment: path })}
              />
            </Field>
          </form>
        )}
      </Modal>

      {/* Javobni baholash */}
      <Modal
        open={review !== null}
        title={review ? `${review.full_name ?? review.user_id} — ${review.task_title ?? ""}` : ""}
        onClose={() => setReview(null)}
        footer={
          review && (
            <>
              <Button variant="ghost" onClick={() => setReview(null)}>
                {t("common.cancel")}
              </Button>
              {(review.status !== "approved" || me?.role === "debugger") && (
                <>
                  <Button
                    variant="outline"
                    className="text-red-600"
                    loading={reviewSubmission.isPending}
                    onClick={() => reviewSubmission.mutate({ id: review.id, approved: false })}
                  >
                    {t("admin.tasks.sendBack")}
                  </Button>
                  <Button
                    loading={reviewSubmission.isPending}
                    onClick={() => reviewSubmission.mutate({ id: review.id, approved: true })}
                  >
                    {review.status === "approved"
                      ? t("admin.reports.saveRating")
                      : t("admin.tasks.approve")}{" "}
                    ({score})
                  </Button>
                </>
              )}
            </>
          )
        }
      >
        {review && (
          <div className="space-y-4">
            {/* Allaqachon baholangan bo'lsa — buni aniq ko'rsatamiz */}
            {review.status === "approved" && (
              <p className="rounded-md border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">
                {t("admin.tasks.alreadyRated", { score: review.score ?? 0 })}{" "}
                {me?.role === "debugger"
                  ? t("admin.tasks.regradeHint")
                  : t("admin.tasks.regradeLocked")}
              </p>
            )}

            {review.comment && (
              <div>
                <p className="mb-1 text-xs font-bold uppercase text-[rgb(var(--text-muted))]">
                  {t("tasks.yourComment")}
                </p>
                <p className="whitespace-pre-wrap rounded-md bg-[rgb(var(--surface-muted))] p-3 text-sm">
                  {review.comment}
                </p>
              </div>
            )}

            {review.file_path && (
              <a
                href={mediaUrl(review.file_path) ?? "#"}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center gap-2 text-sm font-medium text-brand-600 hover:underline"
              >
                {t("tasks.attachment")}
              </a>
            )}

            {/* Hisobotlardagi bilan bir xil mezonlar */}
            <div className="space-y-3 rounded-md border border-[rgb(var(--border))] p-4">
              <p className="flex items-center justify-between text-sm font-semibold">
                <span>{t("admin.tasks.criteriaTitle")}</span>
                <span className="font-display text-lg text-brand-600">{score}/20</span>
              </p>
              {CRITERIA.map((key) => (
                <div key={key}>
                  <div className="mb-1 flex justify-between text-sm">
                    <span>{t(`reports.criteria.${key}`)}</span>
                    <span className="font-bold text-brand-600">{scores[key]}/5</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={5}
                    value={scores[key]}
                    onChange={(event) => setScores({ ...scores, [key]: Number(event.target.value) })}
                    className="w-full accent-brand-600"
                  />
                </div>
              ))}
              <p className="text-xs text-[rgb(var(--text-muted))]">{t("admin.tasks.scoreHint")}</p>
            </div>

            <Field label={t("admin.reports.comment")}>
              <textarea
                className={textareaClass}
                value={reviewComment}
                onChange={(event) => setReviewComment(event.target.value)}
              />
            </Field>
          </div>
        )}
      </Modal>
    </div>
  );
}
