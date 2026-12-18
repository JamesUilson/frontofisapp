/**
 * Interaktiv kurslar muharriri — matbuot xizmati (kontent) va bosh administrator.
 *
 * Chapda kurslar ro'yxati (statistika bilan), o'ngda tanlangan kurs: sozlamalar
 * va darslar. Dars oynasida — video (havola yoki yuklash), qisqa ma'lumot
 * kartalari va 7 turdagi mashqlar uchun forma (yoki to'g'ridan-to'g'ri JSON).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowUp,
  BarChart3,
  Braces,
  CheckCircle2,
  Eye,
  EyeOff,
  Film,
  GripVertical,
  Plus,
  Sparkles,
  Trash2,
  Upload,
  Users,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { COURSE_ICONS, CourseIcon, Icon3D, resolveIcon } from "@/components/learn/Icon3D";
import { Leopard } from "@/components/mascot/Leopard";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Switch } from "@/components/ui/Switch";
import { attendanceApi, errorMessage, learnAdminApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { AdminLearnCourse, AdminLearnLesson, Exercise, ExerciseType } from "@/types/learn";

const TYPES: ExerciseType[] = ["mcq", "tf", "match", "order", "fill", "input", "spot"];
const COLORS = ["#0a5aa8", "#7c3aed", "#16a34a", "#db2777", "#dc2626", "#0891b2", "#ca8a04", "#ea580c"];

const emptyCourse: Partial<AdminLearnCourse> = {
  slug: "",
  title: "",
  subtitle: "",
  description: "",
  color: COLORS[0],
  icon: "book",
  sort_order: 0,
  is_active: true,
  has_certificate: true,
  template_id: null,
  pass_percent: 80,
  exam_size: 30,
  points: 5,
};

function newId() {
  return `ex-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
}

function blankExercise(type: ExerciseType): Exercise {
  const base = { id: newId(), type, prompt: "", explain: "" };
  switch (type) {
    case "mcq":
      return { ...base, options: ["", "", ""], answer: 0 };
    case "tf":
      return { ...base, answer: true };
    case "match":
      return { ...base, pairs: [["", ""], ["", ""], ["", ""]] };
    case "order":
      return { ...base, items: ["", "", ""] };
    case "fill":
      return { ...base, text: "___", options: ["", ""], answer: [""] };
    case "input":
      return { ...base, answers: [""], hint: "", placeholder: "" };
    case "spot":
      return { ...base, segments: [{ t: "" }, { t: "" }, { t: "", flag: "" }] };
  }
}

export default function LearnAdminPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const courses = useQuery({ queryKey: ["admin", "learn", "courses"], queryFn: learnAdminApi.courses });
  const [selected, setSelected] = useState<number | "new" | null>(null);

  useEffect(() => {
    if (selected === null && courses.data?.length) setSelected(courses.data[0].id);
  }, [courses.data, selected]);

  const course = typeof selected === "number" ? courses.data?.find((c) => c.id === selected) : undefined;
  const totals = useMemo(() => {
    const list = courses.data ?? [];
    return {
      courses: list.length,
      lessons: list.reduce((s, c) => s + c.lessons, 0),
      exercises: list.reduce((s, c) => s + c.exercises, 0),
      learners: Math.max(0, ...list.map((c) => c.learners)),
      passed: list.reduce((s, c) => s + c.passed, 0),
    };
  }, [courses.data]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 rounded-2xl bg-gradient-to-br from-brand-800 to-brand-600 p-5 text-white sm:flex-row sm:items-center">
        <Leopard anim="laptop" size={110} />
        <div className="min-w-0 flex-1">
          <h1 className="font-display text-2xl font-black">{t("learnAdmin.title")}</h1>
          <p className="mt-1 text-sm text-white/80">{t("learnAdmin.subtitle")}</p>
          <div className="mt-3 flex flex-wrap gap-2 text-xs font-bold">
            <Stat label={t("learnAdmin.stat.courses")} value={totals.courses} />
            <Stat label={t("learnAdmin.stat.lessons")} value={totals.lessons} />
            <Stat label={t("learnAdmin.stat.exercises")} value={totals.exercises} />
            <Stat label={t("learnAdmin.stat.certified")} value={totals.passed} />
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/admin/learn-stats" className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2 text-sm font-bold text-brand-700 hover:bg-white/90">
            <BarChart3 className="h-4 w-4" /> {t("learnAdmin.stats")}
          </Link>
          <Link to="/learn" target="_blank" className="inline-flex items-center gap-2 rounded-lg bg-white/15 px-4 py-2 text-sm font-bold hover:bg-white/25">
            <Eye className="h-4 w-4" /> {t("learnAdmin.preview")}
          </Link>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-[320px_minmax(0,1fr)]">
        <aside className="space-y-2">
          <Button className="w-full" onClick={() => setSelected("new")}>
            <Plus className="h-4 w-4" /> {t("learnAdmin.newCourse")}
          </Button>
          {courses.data?.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setSelected(c.id)}
              className={cn(
                "flex w-full items-center gap-3 rounded-xl border-2 bg-[rgb(var(--surface))] p-3 text-left transition-colors",
                selected === c.id ? "border-brand-600" : "border-[rgb(var(--border))] hover:border-brand-300",
                !c.is_active && "opacity-60",
              )}
            >
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-2xl" style={{ background: `${c.color}22` }}>
                <CourseIcon icon={c.icon} size={30} />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-bold">{c.title}</span>
                <span className="block text-xs text-[rgb(var(--text-muted))]">
                  {t("learnAdmin.courseMeta", { lessons: c.lessons, exercises: c.exercises })}
                </span>
                <span className="mt-0.5 flex items-center gap-3 text-xs text-[rgb(var(--text-muted))]">
                  <span className="inline-flex items-center gap-1"><Users className="h-3 w-3" /> {c.learners}</span>
                  <span className="inline-flex items-center gap-1"><CheckCircle2 className="h-3 w-3" /> {c.passed}</span>
                  {c.videos > 0 && <span className="inline-flex items-center gap-1"><Film className="h-3 w-3" /> {c.videos}</span>}
                </span>
              </span>
              {!c.is_active && <EyeOff className="h-4 w-4 text-[rgb(var(--text-muted))]" />}
            </button>
          ))}
        </aside>

        <section className="min-w-0">
          {selected === "new" && (
            <CourseForm
              key="new"
              initial={emptyCourse}
              onSaved={(c) => {
                void queryClient.invalidateQueries({ queryKey: ["admin", "learn"] });
                setSelected(c.id);
              }}
            />
          )}
          {course && <CourseEditor key={course.id} course={course} onDeleted={() => setSelected(null)} />}
        </section>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <span className="rounded-full bg-white/15 px-3 py-1">
      {label}: <b>{value}</b>
    </span>
  );
}

// ------------------------------------------------------------------ kurs
function CourseEditor({ course, onDeleted }: { course: AdminLearnCourse; onDeleted: () => void }) {
  const { t } = useTranslation();
  const [tab, setTab] = useState<"lessons" | "settings">("lessons");
  return (
    <div className="rounded-2xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
      <div className="flex flex-wrap items-center gap-3 border-b border-[rgb(var(--border))] p-4">
        <span className="flex h-12 w-12 items-center justify-center rounded-xl text-white" style={{ background: course.color }}>
          <CourseIcon icon={course.icon} size={34} />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="truncate font-display text-lg font-bold">{course.title}</h2>
          <p className="text-xs text-[rgb(var(--text-muted))]">/{course.slug}</p>
        </div>
        <div className="inline-flex overflow-hidden rounded-lg border border-[rgb(var(--border))] text-sm font-semibold">
          {(["lessons", "settings"] as const).map((v) => (
            <button key={v} type="button" onClick={() => setTab(v)} className={cn("px-4 py-2", tab === v ? "bg-brand-600 text-white" : "hover:bg-[rgb(var(--surface-muted))]")}>
              {t(`learnAdmin.tab.${v}`)}
            </button>
          ))}
        </div>
      </div>
      <div className="p-4">
        <Link
          to="/admin/quizzes"
          className="mb-4 flex items-center gap-3 rounded-xl border-2 border-gold-400/60 bg-gold-500/10 p-3 transition hover:bg-gold-500/15"
        >
          <Icon3D name="trophy" size={36} shadow={false} />
          <span className="min-w-0 flex-1">
            <span className="block text-sm font-bold">{t("learnAdmin.finalTest", { count: course.exam_size })}</span>
            <span className="block text-xs text-[rgb(var(--text-muted))]">{t("learnAdmin.finalTestHint")}</span>
          </span>
          <span className="shrink-0 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-brand-700 shadow-sm">{t("learnAdmin.openTests")}</span>
        </Link>
        {tab === "lessons" ? <LessonList course={course} /> : <CourseForm initial={course} onDeleted={onDeleted} bare />}
      </div>
    </div>
  );
}

function CourseForm({
  initial,
  onSaved,
  onDeleted,
  bare,
}: {
  initial: Partial<AdminLearnCourse>;
  onSaved?: (c: AdminLearnCourse) => void;
  onDeleted?: () => void;
  bare?: boolean;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [form, setForm] = useState<Partial<AdminLearnCourse>>(initial);
  const [message, setMessage] = useState<string | null>(null);
  const templates = useQuery({ queryKey: ["admin", "cert-templates"], queryFn: attendanceApi.templates });
  const set = <K extends keyof AdminLearnCourse>(key: K, value: AdminLearnCourse[K]) => setForm((f) => ({ ...f, [key]: value }));

  const save = useMutation({
    mutationFn: () => learnAdminApi.saveCourse(initial.id ?? null, form),
    onSuccess: (c) => {
      setMessage(t("learnAdmin.saved"));
      void queryClient.invalidateQueries({ queryKey: ["admin", "learn"] });
      void queryClient.invalidateQueries({ queryKey: ["learn"] });
      onSaved?.(c);
    },
    onError: (e) => setMessage(errorMessage(e)),
  });
  const remove = useMutation({
    mutationFn: () => learnAdminApi.deleteCourse(initial.id!),
    onSuccess: (r) => {
      void queryClient.invalidateQueries({ queryKey: ["admin", "learn"] });
      if (r.deleted) onDeleted?.();
      else setMessage(t("learnAdmin.hiddenInstead"));
    },
    onError: (e) => setMessage(errorMessage(e)),
  });

  const body = (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-[1fr_200px]">
        <Field label={t("learnAdmin.f.title")} required>
          <input className={inputClass} value={form.title ?? ""} onChange={(e) => set("title", e.target.value)} />
        </Field>
        <Field label={t("learnAdmin.f.slug")} required hint="a-z, 0-9, -">
          <input
            className={inputClass}
            value={form.slug ?? ""}
            onChange={(e) => set("slug", e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "-"))}
          />
        </Field>
      </div>
      <Field label={t("learnAdmin.f.subtitle")}>
        <input className={inputClass} value={form.subtitle ?? ""} onChange={(e) => set("subtitle", e.target.value)} />
      </Field>
      <Field label={t("learnAdmin.f.description")}>
        <textarea className={textareaClass} value={form.description ?? ""} onChange={(e) => set("description", e.target.value)} />
      </Field>
      <Field label={t("learnAdmin.f.icon")}>
        <div className="flex flex-wrap gap-2">
          {COURSE_ICONS.map((name) => (
            <button
              key={name}
              type="button"
              onClick={() => set("icon", name)}
              className={cn(
                "flex h-14 w-14 items-center justify-center rounded-xl border-2 transition",
                resolveIcon(form.icon) === name ? "border-brand-600 bg-brand-50" : "border-[rgb(var(--border))] hover:border-brand-300",
              )}
              aria-label={name}
              title={name}
            >
              <Icon3D name={name} size={38} shadow={false} />
            </button>
          ))}
        </div>
      </Field>
      <div className="grid gap-4">
        <Field label={t("learnAdmin.f.color")}>
          <div className="flex flex-wrap items-center gap-2">
            {COLORS.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => set("color", c)}
                className={cn("h-9 w-9 rounded-full border-4", form.color === c ? "border-ink-900/60" : "border-transparent")}
                style={{ background: c }}
                aria-label={c}
              />
            ))}
            <input type="color" value={form.color ?? COLORS[0]} onChange={(e) => set("color", e.target.value)} className="h-9 w-12 cursor-pointer rounded" />
          </div>
        </Field>
      </div>
      <div className="grid gap-4 sm:grid-cols-4">
        <Field label={t("learnAdmin.f.passPercent")}>
          <input type="number" min={10} max={100} className={inputClass} value={form.pass_percent ?? 80} onChange={(e) => set("pass_percent", Number(e.target.value))} />
        </Field>
        <Field label={t("learnAdmin.f.examSize")}>
          <input type="number" min={3} max={50} className={inputClass} value={form.exam_size ?? 30} onChange={(e) => set("exam_size", Number(e.target.value))} />
        </Field>
        <Field label={t("learnAdmin.f.points")}>
          <input type="number" min={0} max={50} className={inputClass} value={form.points ?? 5} onChange={(e) => set("points", Number(e.target.value))} />
        </Field>
        <Field label={t("learnAdmin.f.order")}>
          <input type="number" className={inputClass} value={form.sort_order ?? 0} onChange={(e) => set("sort_order", Number(e.target.value))} />
        </Field>
      </div>
      <Field label={t("learnAdmin.f.template")} hint={t("learnAdmin.f.templateHint")}>
        <select className={inputClass} value={form.template_id ?? ""} onChange={(e) => set("template_id", e.target.value ? Number(e.target.value) : null)}>
          <option value="">{t("learnAdmin.f.templateAuto")}</option>
          {templates.data?.map((tpl) => (
            <option key={tpl.id} value={tpl.id}>{tpl.name}</option>
          ))}
        </select>
      </Field>
      <div className="grid gap-3 sm:grid-cols-2">
        <Switch checked={form.is_active ?? true} onChange={(v) => set("is_active", v)} label={t("learnAdmin.f.active")} description={t("learnAdmin.f.activeHint")} />
        <Switch checked={form.has_certificate ?? true} onChange={(v) => set("has_certificate", v)} label={t("learnAdmin.f.certificate")} description={t("learnAdmin.f.certificateHint")} />
      </div>
      {message && <p className="rounded-lg bg-[rgb(var(--surface-muted))] px-3 py-2 text-sm font-semibold">{message}</p>}
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => save.mutate()} loading={save.isPending} disabled={!form.title || !form.slug}>
          {t("learnAdmin.save")}
        </Button>
        {initial.id && (
          <Button
            variant="ghost"
            className="!text-red-600"
            loading={remove.isPending}
            onClick={() => window.confirm(t("learnAdmin.confirmDeleteCourse")) && remove.mutate()}
          >
            <Trash2 className="h-4 w-4" /> {t("learnAdmin.delete")}
          </Button>
        )}
      </div>
    </div>
  );
  if (bare) return body;
  return (
    <div className="rounded-2xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
      <h2 className="mb-4 font-display text-lg font-bold">{t("learnAdmin.newCourse")}</h2>
      {body}
    </div>
  );
}

// ------------------------------------------------------------------ darslar
function LessonList({ course }: { course: AdminLearnCourse }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const lessons = useQuery({ queryKey: ["admin", "learn", "lessons", course.id], queryFn: () => learnAdminApi.lessons(course.id) });
  const [editing, setEditing] = useState<AdminLearnLesson | "new" | null>(null);
  const reorder = useMutation({
    mutationFn: (ids: number[]) => learnAdminApi.reorder(course.id, ids),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["admin", "learn"] }),
  });

  const move = (index: number, delta: number) => {
    const list = [...(lessons.data ?? [])];
    const target = index + delta;
    if (target < 0 || target >= list.length) return;
    [list[index], list[target]] = [list[target], list[index]];
    queryClient.setQueryData(["admin", "learn", "lessons", course.id], list);
    reorder.mutate(list.map((l) => l.id));
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm text-[rgb(var(--text-muted))]">{t("learnAdmin.lessonsHint")}</p>
        <Button size="sm" onClick={() => setEditing("new")}>
          <Plus className="h-4 w-4" /> {t("learnAdmin.newLesson")}
        </Button>
      </div>
      {lessons.data?.length === 0 && (
        <div className="flex flex-col items-center gap-2 rounded-xl border-2 border-dashed border-[rgb(var(--border))] py-10 text-center">
          <Leopard anim="reading" size={100} />
          <p className="text-sm text-[rgb(var(--text-muted))]">{t("learnAdmin.noLessons")}</p>
        </div>
      )}
      <ol className="space-y-2">
        {lessons.data?.map((lesson, i) => (
          <li key={lesson.id} className={cn("flex items-center gap-3 rounded-xl border border-[rgb(var(--border))] p-3", !lesson.is_active && "opacity-60")}>
            <GripVertical className="h-4 w-4 shrink-0 text-[rgb(var(--text-muted))]" />
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full font-bold text-white" style={{ background: course.color }}>
              {i + 1}
            </span>
            <button type="button" className="min-w-0 flex-1 text-left" onClick={() => setEditing(lesson)}>
              <span className="block truncate font-semibold hover:text-brand-600">{lesson.title}</span>
              <span className="flex flex-wrap gap-x-3 text-xs text-[rgb(var(--text-muted))]">
                <span>{t("learnAdmin.exercisesN", { count: lesson.exercises.length })}</span>
                <span>{t("learnAdmin.cardsN", { count: lesson.guide.length })}</span>
                {lesson.video_url && <span className="inline-flex items-center gap-1"><Film className="h-3 w-3" /> {t("learnAdmin.video")}</span>}
                <span>{lesson.xp} XP</span>
              </span>
            </button>
            <div className="flex shrink-0 gap-1">
              <button type="button" className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))] disabled:opacity-30" disabled={i === 0} onClick={() => move(i, -1)} aria-label="↑">
                <ArrowUp className="h-4 w-4" />
              </button>
              <button type="button" className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))] disabled:opacity-30" disabled={i === (lessons.data?.length ?? 0) - 1} onClick={() => move(i, 1)} aria-label="↓">
                <ArrowDown className="h-4 w-4" />
              </button>
            </div>
          </li>
        ))}
      </ol>
      {editing && (
        <LessonModal
          courseId={course.id}
          lesson={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
        />
      )}
    </div>
  );
}

function LessonModal({ courseId, lesson, onClose }: { courseId: number; lesson: AdminLearnLesson | null; onClose: () => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [title, setTitle] = useState(lesson?.title ?? "");
  const [summary, setSummary] = useState(lesson?.summary ?? "");
  const [videoUrl, setVideoUrl] = useState(lesson?.video_url ?? "");
  const [xp, setXp] = useState(lesson?.xp ?? 10);
  const [active, setActive] = useState(lesson?.is_active ?? true);
  const [guide, setGuide] = useState(lesson?.guide ?? [{ h: "", p: "" }]);
  const [exercises, setExercises] = useState<Exercise[]>(lesson?.exercises ?? []);
  const [jsonMode, setJsonMode] = useState(false);
  const [json, setJson] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [uploading, setUploading] = useState<number | null>(null);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin", "learn"] });
    void queryClient.invalidateQueries({ queryKey: ["learn"] });
  };
  const save = useMutation({
    mutationFn: () =>
      learnAdminApi.saveLesson(courseId, lesson?.id ?? null, {
        title,
        summary,
        video_url: videoUrl || null,
        xp,
        is_active: active,
        guide: guide.filter((g) => g.h.trim() || g.p.trim()),
        exercises,
      }),
    onSuccess: () => {
      invalidate();
      onClose();
    },
    onError: (e) => setErrors([errorMessage(e)]),
  });
  const remove = useMutation({
    mutationFn: () => learnAdminApi.deleteLesson(lesson!.id),
    onSuccess: () => {
      invalidate();
      onClose();
    },
    onError: (e) => setErrors([errorMessage(e)]),
  });
  const check = useMutation({
    mutationFn: () => learnAdminApi.validate(exercises),
    onSuccess: (r) => setErrors(r.ok ? [] : r.errors),
  });

  const toggleJson = () => {
    if (!jsonMode) {
      setJson(JSON.stringify(exercises, null, 2));
      setJsonMode(true);
      return;
    }
    try {
      const parsed = JSON.parse(json);
      if (!Array.isArray(parsed)) throw new Error("[]");
      setExercises(parsed.map((ex: Exercise) => ({ ...ex, id: ex.id || newId() })));
      setJsonMode(false);
      setErrors([]);
    } catch {
      setErrors([t("learnAdmin.badJson")]);
    }
  };

  const upload = async (file: File) => {
    setUploading(0);
    setErrors([]);
    try {
      const r = await learnAdminApi.uploadVideo(file, setUploading);
      setVideoUrl(r.url);
    } catch (e) {
      setErrors([errorMessage(e)]);
    } finally {
      setUploading(null);
    }
  };

  const updateEx = (index: number, ex: Exercise) => setExercises((list) => list.map((x, i) => (i === index ? ex : x)));
  const moveEx = (index: number, delta: number) =>
    setExercises((list) => {
      const next = [...list];
      const target = index + delta;
      if (target < 0 || target >= next.length) return list;
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });

  return (
    <Modal
      open
      size="lg"
      title={lesson ? t("learnAdmin.editLesson") : t("learnAdmin.newLesson")}
      onClose={onClose}
      footer={
        <>
          {lesson && (
            <Button variant="ghost" className="mr-auto !text-red-600" loading={remove.isPending} onClick={() => window.confirm(t("learnAdmin.confirmDeleteLesson")) && remove.mutate()}>
              <Trash2 className="h-4 w-4" /> {t("learnAdmin.delete")}
            </Button>
          )}
          <Button variant="ghost" onClick={() => check.mutate()} loading={check.isPending} disabled={jsonMode}>
            <CheckCircle2 className="h-4 w-4" /> {t("learnAdmin.validate")}
          </Button>
          <Button onClick={() => save.mutate()} loading={save.isPending} disabled={!title.trim() || jsonMode}>
            {t("learnAdmin.save")}
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-[1fr_110px]">
          <Field label={t("learnAdmin.f.lessonTitle")} required>
            <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Field label="XP">
            <input type="number" min={1} max={100} className={inputClass} value={xp} onChange={(e) => setXp(Number(e.target.value))} />
          </Field>
        </div>
        <Field label={t("learnAdmin.f.summary")}>
          <input className={inputClass} value={summary} onChange={(e) => setSummary(e.target.value)} />
        </Field>

        {/* Video */}
        <Section title={t("learnAdmin.videoTitle")} hint={t("learnAdmin.videoHint")}>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input className={inputClass} placeholder="https://youtu.be/…" value={videoUrl} onChange={(e) => setVideoUrl(e.target.value)} />
            <label className={cn("inline-flex h-11 shrink-0 cursor-pointer items-center justify-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-semibold hover:bg-[rgb(var(--surface-muted))]", uploading !== null && "pointer-events-none opacity-60")}>
              <Upload className="h-4 w-4" />
              {uploading !== null ? `${uploading}%` : t("learnAdmin.uploadVideo")}
              <input type="file" accept="video/mp4,video/webm" className="hidden" onChange={(e) => e.target.files?.[0] && void upload(e.target.files[0])} />
            </label>
          </div>
        </Section>

        {/* Ma'lumot kartalari */}
        <Section title={t("learnAdmin.guideTitle")} hint={t("learnAdmin.guideHint")}>
          <div className="space-y-2">
            {guide.map((block, i) => (
              <div key={i} className="rounded-lg border border-[rgb(var(--border))] p-3">
                <div className="flex gap-2">
                  <input className={inputClass} placeholder={t("learnAdmin.f.cardTitle")} value={block.h} onChange={(e) => setGuide((g) => g.map((b, j) => (j === i ? { ...b, h: e.target.value } : b)))} />
                  <IconBtn onClick={() => setGuide((g) => g.filter((_, j) => j !== i))} label={t("learnAdmin.delete")}><Trash2 className="h-4 w-4" /></IconBtn>
                </div>
                <textarea className={cn(textareaClass, "mt-2 min-h-[80px]")} placeholder={t("learnAdmin.f.cardText")} value={block.p} onChange={(e) => setGuide((g) => g.map((b, j) => (j === i ? { ...b, p: e.target.value } : b)))} />
              </div>
            ))}
            <Button size="sm" variant="ghost" onClick={() => setGuide((g) => [...g, { h: "", p: "" }])}>
              <Plus className="h-4 w-4" /> {t("learnAdmin.addCard")}
            </Button>
          </div>
        </Section>

        {/* Mashqlar */}
        <Section
          title={t("learnAdmin.exercisesTitle", { count: exercises.length })}
          hint={t("learnAdmin.exercisesHint")}
          right={
            <Button size="sm" variant="ghost" onClick={toggleJson}>
              <Braces className="h-4 w-4" /> {jsonMode ? t("learnAdmin.applyJson") : "JSON"}
            </Button>
          }
        >
          {jsonMode ? (
            <textarea className={cn(textareaClass, "min-h-[360px] font-mono text-xs")} value={json} onChange={(e) => setJson(e.target.value)} spellCheck={false} />
          ) : (
            <div className="space-y-3">
              {exercises.map((ex, i) => (
                <ExerciseForm
                  key={ex.id}
                  index={i}
                  ex={ex}
                  onChange={(v) => updateEx(i, v)}
                  onRemove={() => setExercises((list) => list.filter((_, j) => j !== i))}
                  onMove={(d) => moveEx(i, d)}
                />
              ))}
              <div className="flex flex-wrap gap-2 rounded-xl border-2 border-dashed border-[rgb(var(--border))] p-3">
                <span className="flex items-center gap-1 text-sm font-semibold text-[rgb(var(--text-muted))]">
                  <Sparkles className="h-4 w-4" /> {t("learnAdmin.addExercise")}:
                </span>
                {TYPES.map((type) => (
                  <button key={type} type="button" onClick={() => setExercises((list) => [...list, blankExercise(type)])} className="rounded-full bg-brand-50 px-3 py-1 text-xs font-bold text-brand-700 hover:bg-brand-100">
                    + {t(`learn.types.${type}`)}
                  </button>
                ))}
              </div>
            </div>
          )}
        </Section>

        <Switch checked={active} onChange={setActive} label={t("learnAdmin.f.lessonActive")} />

        {errors.length > 0 && (
          <ul className="space-y-1 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">
            {errors.map((e, i) => <li key={i}>• {e}</li>)}
          </ul>
        )}
        {check.data?.ok && errors.length === 0 && (
          <p className="rounded-lg bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-700">✓ {t("learnAdmin.valid")}</p>
        )}
      </div>
    </Modal>
  );
}

function Section({ title, hint, right, children }: { title: string; hint?: string; right?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="rounded-xl bg-[rgb(var(--surface-muted))] p-4">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h3 className="font-display font-bold">{title}</h3>
          {hint && <p className="text-xs text-[rgb(var(--text-muted))]">{hint}</p>}
        </div>
        {right}
      </div>
      {children}
    </section>
  );
}

function IconBtn({ onClick, label, children, disabled }: { onClick: () => void; label: string; children: React.ReactNode; disabled?: boolean }) {
  return (
    <button type="button" onClick={onClick} disabled={disabled} aria-label={label} title={label} className="shrink-0 rounded-md p-2 text-[rgb(var(--text-muted))] hover:bg-[rgb(var(--surface))] hover:text-red-600 disabled:opacity-30">
      {children}
    </button>
  );
}

/** Satrlar ro'yxati (variantlar, elementlar) — qo'shish/o'chirish bilan. */
function ListEditor({
  values,
  onChange,
  min,
  max,
  placeholder,
  marker,
}: {
  values: string[];
  onChange: (v: string[]) => void;
  min: number;
  max: number;
  placeholder: (i: number) => string;
  marker?: (i: number) => React.ReactNode;
}) {
  const { t } = useTranslation();
  return (
    <div className="space-y-2">
      {values.map((v, i) => (
        <div key={i} className="flex items-center gap-2">
          {marker?.(i)}
          <input className={inputClass} value={v} placeholder={placeholder(i)} onChange={(e) => onChange(values.map((x, j) => (j === i ? e.target.value : x)))} />
          <IconBtn onClick={() => onChange(values.filter((_, j) => j !== i))} label={t("learnAdmin.delete")} disabled={values.length <= min}>
            <Trash2 className="h-4 w-4" />
          </IconBtn>
        </div>
      ))}
      {values.length < max && (
        <button type="button" className="text-xs font-bold text-brand-600 hover:underline" onClick={() => onChange([...values, ""])}>
          + {t("learnAdmin.addRow")}
        </button>
      )}
    </div>
  );
}

function ExerciseForm({
  ex,
  index,
  onChange,
  onRemove,
  onMove,
}: {
  ex: Exercise;
  index: number;
  onChange: (ex: Exercise) => void;
  onRemove: () => void;
  onMove: (delta: number) => void;
}) {
  const { t } = useTranslation();
  const set = (patch: Partial<Exercise>) => onChange({ ...ex, ...patch });
  const blanks = (ex.text ?? "").split("___").length - 1;
  const fillAnswers = Array.isArray(ex.answer) ? (ex.answer as string[]) : [];

  return (
    <div className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
      <div className="mb-3 flex items-center gap-2">
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand-600 text-xs font-bold text-white">{index + 1}</span>
        <span className="rounded-full bg-gold-100 px-2.5 py-0.5 text-xs font-bold text-gold-800">{t(`learn.types.${ex.type}`)}</span>
        <span className="ml-auto flex gap-1">
          <IconBtn onClick={() => onMove(-1)} label="↑"><ArrowUp className="h-4 w-4" /></IconBtn>
          <IconBtn onClick={() => onMove(1)} label="↓"><ArrowDown className="h-4 w-4" /></IconBtn>
          <IconBtn onClick={onRemove} label={t("learnAdmin.delete")}><Trash2 className="h-4 w-4" /></IconBtn>
        </span>
      </div>
      <div className="space-y-3">
        <Field label={t("learnAdmin.f.prompt")} hint={t("learnAdmin.f.promptHint")}>
          <input className={inputClass} value={ex.prompt} onChange={(e) => set({ prompt: e.target.value })} />
        </Field>

        {ex.type === "mcq" && (
          <Field label={t("learnAdmin.f.options")} hint={t("learnAdmin.f.optionsHint")}>
            <ListEditor
              values={ex.options ?? []}
              min={2}
              max={6}
              onChange={(options) => set({ options, answer: Math.min(Number(ex.answer ?? 0), options.length - 1) })}
              placeholder={(i) => `${t("learnAdmin.f.option")} ${i + 1}`}
              marker={(i) => (
                <input type="radio" name={`ans-${ex.id}`} checked={ex.answer === i} onChange={() => set({ answer: i })} className="h-5 w-5 accent-emerald-600" aria-label={t("learnAdmin.f.correct")} />
              )}
            />
          </Field>
        )}

        {ex.type === "tf" && (
          <div className="flex gap-2">
            {[true, false].map((v) => (
              <button key={String(v)} type="button" onClick={() => set({ answer: v })} className={cn("flex-1 rounded-lg border-2 py-2 text-sm font-bold", ex.answer === v ? "border-emerald-500 bg-emerald-50 text-emerald-700" : "border-[rgb(var(--border))]")}>
                {v ? t("learn.true") : t("learn.false")}
              </button>
            ))}
          </div>
        )}

        {ex.type === "match" && (
          <Field label={t("learnAdmin.f.pairs")} hint={t("learnAdmin.f.pairsHint")}>
            <div className="space-y-2">
              {(ex.pairs ?? []).map((pair, i) => (
                <div key={i} className="flex items-center gap-2">
                  <input className={inputClass} value={pair[0]} placeholder={t("learnAdmin.f.left")} onChange={(e) => set({ pairs: (ex.pairs ?? []).map((p, j) => (j === i ? [e.target.value, p[1]] : p)) })} />
                  <span className="text-[rgb(var(--text-muted))]">↔</span>
                  <input className={inputClass} value={pair[1]} placeholder={t("learnAdmin.f.right")} onChange={(e) => set({ pairs: (ex.pairs ?? []).map((p, j) => (j === i ? [p[0], e.target.value] : p)) })} />
                  <IconBtn onClick={() => set({ pairs: (ex.pairs ?? []).filter((_, j) => j !== i) })} label={t("learnAdmin.delete")} disabled={(ex.pairs ?? []).length <= 3}>
                    <Trash2 className="h-4 w-4" />
                  </IconBtn>
                </div>
              ))}
              {(ex.pairs ?? []).length < 6 && (
                <button type="button" className="text-xs font-bold text-brand-600 hover:underline" onClick={() => set({ pairs: [...(ex.pairs ?? []), ["", ""]] })}>
                  + {t("learnAdmin.addRow")}
                </button>
              )}
            </div>
          </Field>
        )}

        {ex.type === "order" && (
          <Field label={t("learnAdmin.f.items")} hint={t("learnAdmin.f.itemsHint")}>
            <ListEditor values={ex.items ?? []} min={3} max={7} onChange={(items) => set({ items })} placeholder={(i) => `${i + 1}.`} />
          </Field>
        )}

        {ex.type === "fill" && (
          <>
            <Field label={t("learnAdmin.f.fillText")} hint={t("learnAdmin.f.fillHint")}>
              <textarea
                className={cn(textareaClass, "min-h-[70px]")}
                value={ex.text ?? ""}
                onChange={(e) => {
                  const count = e.target.value.split("___").length - 1;
                  set({ text: e.target.value, answer: Array.from({ length: count }, (_, i) => fillAnswers[i] ?? "") });
                }}
              />
            </Field>
            <Field label={t("learnAdmin.f.wordBank")}>
              <ListEditor values={ex.options ?? []} min={2} max={8} onChange={(options) => set({ options })} placeholder={(i) => `${t("learnAdmin.f.word")} ${i + 1}`} />
            </Field>
            {blanks > 0 && (
              <div className="grid gap-2 sm:grid-cols-2">
                {Array.from({ length: blanks }, (_, i) => (
                  <Field key={i} label={t("learnAdmin.f.blankN", { n: i + 1 })}>
                    <select className={inputClass} value={fillAnswers[i] ?? ""} onChange={(e) => set({ answer: Array.from({ length: blanks }, (_, j) => (j === i ? e.target.value : fillAnswers[j] ?? "")) })}>
                      <option value="">—</option>
                      {(ex.options ?? []).filter(Boolean).map((o) => <option key={o} value={o}>{o}</option>)}
                    </select>
                  </Field>
                ))}
              </div>
            )}
          </>
        )}

        {ex.type === "input" && (
          <>
            <Field label={t("learnAdmin.f.answers")} hint={t("learnAdmin.f.answersHint")}>
              <ListEditor values={ex.answers ?? []} min={1} max={8} onChange={(answers) => set({ answers })} placeholder={() => t("learnAdmin.f.answer")} />
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={t("learnAdmin.f.hint")}>
                <input className={inputClass} value={ex.hint ?? ""} onChange={(e) => set({ hint: e.target.value })} />
              </Field>
              <Field label={t("learnAdmin.f.placeholder")}>
                <input className={inputClass} value={ex.placeholder ?? ""} onChange={(e) => set({ placeholder: e.target.value })} />
              </Field>
            </div>
          </>
        )}

        {ex.type === "spot" && (
          <Field label={t("learnAdmin.f.segments")} hint={t("learnAdmin.f.segmentsHint")}>
            <div className="space-y-2">
              {(ex.segments ?? []).map((seg, i) => {
                const flagged = seg.flag !== undefined;
                const update = (patch: Partial<typeof seg>) => set({ segments: (ex.segments ?? []).map((s, j) => (j === i ? { ...s, ...patch } : s)) });
                return (
                  <div key={i} className={cn("rounded-lg border p-2", flagged ? "border-red-300 bg-red-50/50" : "border-[rgb(var(--border))]")}>
                    <div className="flex items-center gap-2">
                      <input className={inputClass} value={seg.t} placeholder={`${t("learnAdmin.f.segment")} ${i + 1}`} onChange={(e) => update({ t: e.target.value })} />
                      <label className="flex shrink-0 items-center gap-1 text-xs font-bold text-red-600">
                        <input
                          type="checkbox"
                          checked={flagged}
                          onChange={(e) => set({ segments: (ex.segments ?? []).map((s, j) => (j === i ? (e.target.checked ? { ...s, flag: "" } : { t: s.t }) : s)) })}
                          className="h-4 w-4 accent-red-600"
                        />
                        {t("learnAdmin.f.flag")}
                      </label>
                      <IconBtn onClick={() => set({ segments: (ex.segments ?? []).filter((_, j) => j !== i) })} label={t("learnAdmin.delete")} disabled={(ex.segments ?? []).length <= 3}>
                        <Trash2 className="h-4 w-4" />
                      </IconBtn>
                    </div>
                    {flagged && (
                      <input className={cn(inputClass, "mt-2")} value={seg.flag} placeholder={t("learnAdmin.f.flagWhy")} onChange={(e) => update({ flag: e.target.value })} />
                    )}
                  </div>
                );
              })}
              <button type="button" className="text-xs font-bold text-brand-600 hover:underline" onClick={() => set({ segments: [...(ex.segments ?? []), { t: "" }] })}>
                + {t("learnAdmin.addRow")}
              </button>
            </div>
          </Field>
        )}

        <Field label={t("learnAdmin.f.explain")} hint={t("learnAdmin.f.explainHint")}>
          <textarea className={cn(textareaClass, "min-h-[60px]")} value={ex.explain ?? ""} onChange={(e) => set({ explain: e.target.value })} />
        </Field>
      </div>
    </div>
  );
}
