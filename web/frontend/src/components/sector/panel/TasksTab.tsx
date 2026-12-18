/** Sektor paneli — topshiriq berish va javoblarni baholash. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, CheckCircle2, ClipboardList, Paperclip, Plus, Send, Trash2, XCircle } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useRegions } from "@/hooks/useSite";
import { errorMessage, sectorsApi } from "@/lib/api";
import { CRITERIA, stamp } from "@/lib/sectorReport";
import { TASK_CATEGORIES } from "@/lib/taskCategories";
import { cn, mediaUrl } from "@/lib/utils";
import type { MySector, SectorSubmission, SectorTaskPayload } from "@/types/sector";

const LEVELS: Record<string, ("lead" | "chief" | "coord")[]> = {
  sector_head: ["lead", "chief", "coord"],
  sector_lead: ["chief", "coord"],
  sector_chief: ["coord"],
};

export function TasksTab({ me }: { me: MySector }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const { data: regions } = useRegions();
  const levels = LEVELS[me.role] ?? ["coord"];
  const [creating, setCreating] = useState(false);
  const [target, setTarget] = useState<"level" | "person">("level");
  const [form, setForm] = useState<SectorTaskPayload>({
    title: "",
    description: "",
    deadline: "",
    points: 5,
    priority: "medium",
    category: "other",
    level: levels[levels.length - 1],
    region_code: "",
    unit_id: null,
    user_id: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [reviewing, setReviewing] = useState<SectorSubmission | null>(null);
  const [scores, setScores] = useState<Record<string, number>>({ faollik: 1, tashabbus: 1, intizom: 1, tasir: 1 });
  const [comment, setComment] = useState("");

  const tasks = useQuery({ queryKey: ["sector-tasks"], queryFn: sectorsApi.tasks });
  const submissions = useQuery({ queryKey: ["sector-submissions"], queryFn: () => sectorsApi.submissions({ status: "submitted" }) });
  const people = useQuery({
    queryKey: ["sector-people", { all: true }],
    queryFn: () => sectorsApi.people(),
    enabled: creating && target === "person",
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["sector-tasks"] });
    void queryClient.invalidateQueries({ queryKey: ["sector-submissions"] });
  };

  const create = useMutation({
    mutationFn: () =>
      sectorsApi.createTask({
        title: form.title.trim(),
        description: form.description?.trim() || null,
        deadline: form.deadline || null,
        points: form.points,
        priority: form.priority,
        category: form.category,
        ...(target === "person"
          ? { user_id: form.user_id, level: null }
          : { level: form.level, region_code: form.region_code || null, unit_id: form.unit_id || null }),
      }),
    onSuccess: () => {
      refresh();
      setCreating(false);
      setForm({ ...form, title: "", description: "", deadline: "", user_id: "" });
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const remove = useMutation({
    mutationFn: (taskId: string) => sectorsApi.deleteTask(taskId),
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const review = useMutation({
    mutationFn: (approved: boolean) =>
      sectorsApi.reviewSubmission(reviewing!.id, {
        faollik: scores.faollik,
        tashabbus: scores.tashabbus,
        intizom: scores.intizom,
        tasir: scores.tasir,
        comment: comment.trim() || null,
        approved,
      }),
    onSuccess: () => {
      refresh();
      setReviewing(null);
      setComment("");
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const regionOptions = (regions ?? []).filter((item) => me.scope_codes.includes(item.code));
  const unitOptions = me.units.filter((unit) => !form.region_code || unit.region_code === form.region_code);
  const limitedHead = me.role === "sector_head" && me.scope_codes.length < 14;
  const pending = submissions.data ?? [];

  return (
    <div className="space-y-5">
      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {/* Baholash kutayotgan javoblar */}
      {pending.length > 0 && (
        <section className="rounded-xl border-2 border-amber-300 bg-amber-50/60 p-4">
          <h3 className="mb-2 font-display text-sm font-bold text-amber-900">
            {t("sectorPanel.tasks.awaiting", { count: pending.length })}
          </h3>
          <div className="space-y-2">
            {pending.map((row) => (
              <button
                key={row.id}
                type="button"
                onClick={() => {
                  setReviewing(row);
                  setScores({ faollik: 1, tashabbus: 1, intizom: 1, tasir: 1 });
                  setComment("");
                }}
                className="flex w-full flex-wrap items-center gap-3 rounded-lg bg-white px-3 py-2.5 text-left text-sm shadow-sm hover:ring-2 hover:ring-amber-300"
              >
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-medium">{row.full_name ?? row.user_id}</span>
                  <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                    {row.task_title} {row.unit_name && `· ${row.unit_name}`}
                  </span>
                </span>
                <span className="text-xs text-[rgb(var(--text-muted))]">{stamp(row.created_at)}</span>
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Yangi topshiriq */}
      {creating ? (
        <section className="surface space-y-4 rounded-xl p-4 sm:p-5">
          <h3 className="font-display text-base font-bold">{t("sectorPanel.tasks.new")}</h3>
          <Field label={t("sectorPanel.tasks.title")} required>
            <input className={inputClass} value={form.title} maxLength={255} onChange={(event) => setForm({ ...form, title: event.target.value })} />
          </Field>
          <Field label={t("sectorPanel.tasks.description")}>
            <textarea className={cn(textareaClass, "min-h-[80px]")} value={form.description ?? ""} maxLength={5000} onChange={(event) => setForm({ ...form, description: event.target.value })} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-4">
            <Field label={t("sectorPanel.tasks.deadline")}>
              <input type="date" className={inputClass} value={form.deadline ?? ""} onChange={(event) => setForm({ ...form, deadline: event.target.value })} />
            </Field>
            <Field label={t("sectorPanel.tasks.points")}>
              <input type="number" min={0} max={20} className={inputClass} value={form.points} onChange={(event) => setForm({ ...form, points: Math.max(0, Math.min(20, Number(event.target.value) || 0)) })} />
            </Field>
            <Field label={t("sectorPanel.tasks.priority")}>
              <select className={inputClass} value={form.priority} onChange={(event) => setForm({ ...form, priority: event.target.value })}>
                {["low", "medium", "high", "urgent"].map((value) => (
                  <option key={value} value={value}>
                    {t(`priority.${value}`)}
                  </option>
                ))}
              </select>
            </Field>
            <Field label={t("sectorPanel.tasks.category")}>
              <select className={inputClass} value={form.category} onChange={(event) => setForm({ ...form, category: event.target.value })}>
                {TASK_CATEGORIES.map((value) => (
                  <option key={value} value={value}>
                    {t(`taskCategories.${value}`)}
                  </option>
                ))}
              </select>
            </Field>
          </div>

          <div className="rounded-lg border border-[rgb(var(--border))] p-3">
            <div className="mb-3 inline-flex rounded-md border border-[rgb(var(--border))] p-1">
              {(["level", "person"] as const).map((key) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setTarget(key)}
                  className={cn("rounded px-3 py-1.5 text-sm font-medium", target === key ? "bg-brand-600 text-white" : "hover:text-brand-600")}
                >
                  {t(`sectorPanel.tasks.target.${key}`)}
                </button>
              ))}
            </div>
            {target === "level" ? (
              <div className="grid gap-3 sm:grid-cols-3">
                <Field label={t("sectorPanel.tasks.whom")}>
                  <select className={inputClass} value={form.level ?? ""} onChange={(event) => setForm({ ...form, level: event.target.value as SectorTaskPayload["level"] })}>
                    {levels.map((value) => (
                      <option key={value} value={value}>
                        {t(`sectorPanel.tasks.level.${value}`)}
                      </option>
                    ))}
                  </select>
                </Field>
                {me.role === "sector_head" && (
                  <Field label={t("sectorPanel.region")} hint={limitedHead ? t("sectorPanel.tasks.regionRequired") : undefined}>
                    <select className={inputClass} value={form.region_code ?? ""} onChange={(event) => setForm({ ...form, region_code: event.target.value, unit_id: null })}>
                      {!limitedHead && <option value="">{t("sectorReport.filters.allRegions")}</option>}
                      {limitedHead && <option value="">—</option>}
                      {regionOptions.map((item) => (
                        <option key={item.code} value={item.code}>
                          {item.name}
                        </option>
                      ))}
                    </select>
                  </Field>
                )}
                {me.role !== "sector_chief" && form.level !== "lead" && (
                  <Field label={me.sector === "A" ? t("sector.otm") : t("sector.district")}>
                    <select className={inputClass} value={form.unit_id ?? ""} onChange={(event) => setForm({ ...form, unit_id: Number(event.target.value) || null })}>
                      <option value="">{t("sectorPanel.tasks.allUnits")}</option>
                      {unitOptions.map((unit) => (
                        <option key={unit.id} value={unit.id}>
                          {unit.name}
                        </option>
                      ))}
                    </select>
                  </Field>
                )}
              </div>
            ) : (
              <Field label={t("sectorPanel.person")}>
                <select className={inputClass} value={form.user_id ?? ""} onChange={(event) => setForm({ ...form, user_id: event.target.value })}>
                  <option value="">—</option>
                  {(people.data ?? []).map((person) => (
                    <option key={person.user_id} value={person.user_id}>
                      {person.full_name} · {t(`roles.${person.role}`)}
                      {person.unit_name ? ` · ${person.unit_name}` : ""}
                    </option>
                  ))}
                </select>
              </Field>
            )}
          </div>

          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setCreating(false)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={create.isPending}
              disabled={form.title.trim().length < 3 || (target === "person" && !form.user_id)}
              onClick={() => {
                setError(null);
                create.mutate();
              }}
            >
              <Send className="h-4 w-4" aria-hidden />
              {t("sectorPanel.tasks.send")}
            </Button>
          </div>
        </section>
      ) : (
        <Button onClick={() => setCreating(true)}>
          <Plus className="h-4 w-4" aria-hidden />
          {t("sectorPanel.tasks.new")}
        </Button>
      )}

      {/* Berilgan topshiriqlar */}
      <section>
        <h3 className="mb-2 font-display text-base font-bold">{t("sectorPanel.tasks.mine")}</h3>
        {tasks.isLoading ? (
          <Skeleton className="h-40" />
        ) : (tasks.data ?? []).length === 0 ? (
          <p className="surface rounded-lg px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">{t("sectorPanel.tasks.empty")}</p>
        ) : (
          <div className="surface overflow-hidden rounded-lg">
            {(tasks.data ?? []).map((task) => (
              <div key={task.task_id} className="flex flex-wrap items-center gap-3 border-b border-[rgb(var(--border))] px-4 py-3 last:border-b-0">
                <ClipboardList className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className={cn("font-medium", task.status === "cancelled" && "line-through opacity-60")}>{task.title}</p>
                  <p className="text-xs text-[rgb(var(--text-muted))]">
                    {task.assigned_to_label} · {task.points} {t("sectorPanel.tasks.pointsShort")}
                    {task.deadline && (
                      <>
                        {" · "}
                        <CalendarDays className="inline h-3 w-3" aria-hidden /> {task.deadline}
                      </>
                    )}
                  </p>
                </div>
                <span className="text-xs tabular-nums text-[rgb(var(--text-muted))]">
                  {t("sectorPanel.tasks.progress", {
                    done: task.submissions_approved,
                    pending: task.submissions_pending,
                    total: task.target_count,
                  })}
                </span>
                {task.status !== "cancelled" && (
                  <button
                    type="button"
                    onClick={() => window.confirm(t("sectorPanel.tasks.confirmDelete")) && remove.mutate(task.task_id)}
                    className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                    title={t("common.delete")}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      <Modal
        open={reviewing !== null}
        title={reviewing ? `${reviewing.full_name ?? reviewing.user_id} — ${reviewing.task_title ?? ""}` : ""}
        onClose={() => setReviewing(null)}
        footer={
          <>
            <Button variant="outline" className="text-red-600" loading={review.isPending} onClick={() => review.mutate(false)}>
              <XCircle className="h-4 w-4" aria-hidden />
              {t("sectorPanel.tasks.returnBack")}
            </Button>
            <Button loading={review.isPending} onClick={() => review.mutate(true)}>
              <CheckCircle2 className="h-4 w-4" aria-hidden />
              {t("sectorPanel.tasks.accept")}
            </Button>
          </>
        }
      >
        {reviewing && (
          <div className="space-y-4">
            {reviewing.comment && <p className="whitespace-pre-line rounded-md bg-[rgb(var(--surface-muted))] p-3 text-sm">{reviewing.comment}</p>}
            {reviewing.file_path && (
              <a href={mediaUrl(reviewing.file_path) ?? "#"} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-600 hover:underline">
                <Paperclip className="h-4 w-4" aria-hidden />
                {t("sectorPanel.tasks.file")}
              </a>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              {CRITERIA.map((key) => (
                <div key={key}>
                  <div className="mb-1 flex justify-between text-sm">
                    <span>{t(`reports.criteria.${key}`)}</span>
                    <span className="font-bold text-brand-600">{scores[key]}/5</span>
                  </div>
                  <input type="range" min={0} max={5} value={scores[key]} onChange={(event) => setScores({ ...scores, [key]: Number(event.target.value) })} className="w-full accent-brand-600" />
                </div>
              ))}
            </div>
            <textarea className={cn(textareaClass, "min-h-[70px]")} value={comment} onChange={(event) => setComment(event.target.value)} placeholder={t("sectorReport.commentOptional")} />
          </div>
        )}
      </Modal>
    </div>
  );
}
