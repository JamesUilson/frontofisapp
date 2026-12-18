/**
 * Interaktiv kurslar statistikasi: necha kishi o'qiyapti, qaysi darsda
 * to'xtab qolishyapti, qaysi savollar qiyin, hududlar kesimi va Excel hisobot.
 */
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, Download, Settings2 } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { DonutChart } from "@/components/charts/DonutChart";
import { HorizontalBars } from "@/components/charts/HorizontalBars";
import { KpiCard } from "@/components/charts/KpiCard";
import { MultiLineChart } from "@/components/charts/MultiLineChart";
import { CourseIcon, Icon3D } from "@/components/learn/Icon3D";
import { Leopard } from "@/components/mascot/Leopard";
import { Button } from "@/components/ui/Button";
import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, learnAdminApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { LearnStats } from "@/types/learn";

const PERIODS = [7, 30, 90, 365];

function Card({ title, hint, children, className, right }: { title: string; hint?: string; children: React.ReactNode; className?: string; right?: React.ReactNode }) {
  return (
    <section className={cn("rounded-2xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4 sm:p-5", className)}>
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-base font-bold">{title}</h2>
          {hint && <p className="text-xs text-[rgb(var(--text-muted))]">{hint}</p>}
        </div>
        {right}
      </div>
      {children}
    </section>
  );
}

function shortDate(iso: string) {
  const [, m, d] = iso.split("-");
  return `${d}.${m}`;
}

function when(iso: string) {
  return iso.replace("T", " ").slice(5).replace("-", ".");
}

export default function LearnStatsPage() {
  const { t } = useTranslation();
  const role = useAuthStore((s) => s.user?.role);
  const [days, setDays] = useState(30);
  const [courseId, setCourseId] = useState<number | null>(null);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const stats = useQuery({ queryKey: ["admin", "learn", "stats", days, courseId], queryFn: () => learnAdminApi.stats(days, courseId) });
  const allCourses = useQuery({ queryKey: ["admin", "learn", "stats", days, null], queryFn: () => learnAdminApi.stats(days, null), enabled: courseId !== null });
  const courseOptions = (courseId === null ? stats.data : allCourses.data)?.courses ?? [];
  const canEdit = role === "content" || role === "debugger";

  const download = async () => {
    setExporting(true);
    setExportError(null);
    try {
      await learnAdminApi.exportStats(days, courseId);
    } catch (e) {
      setExportError(errorMessage(e));
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 rounded-2xl bg-gradient-to-br from-brand-800 to-brand-600 p-5 text-white lg:flex-row lg:items-center">
        <div className="flex min-w-0 flex-1 items-center gap-3">
          <Leopard anim="laptop" size={96} />
          <div className="min-w-0">
            <h1 className="font-display text-xl font-black sm:text-2xl">{t("learnStats.title")}</h1>
            <p className="mt-1 text-sm text-white/80">{t("learnStats.subtitle")}</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex overflow-hidden rounded-lg bg-white/15 text-sm font-semibold">
            {PERIODS.map((p) => (
              <button key={p} type="button" onClick={() => setDays(p)} className={cn("px-3 py-2", days === p ? "bg-white text-brand-700" : "hover:bg-white/10")}>
                {t("learnStats.days", { count: p })}
              </button>
            ))}
          </div>
          <select
            className={cn(inputClass, "h-10 w-auto min-w-[180px] border-white/20 bg-white/15 text-white [&>option]:text-ink-900")}
            value={courseId ?? ""}
            onChange={(e) => setCourseId(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">{t("learnStats.allCourses")}</option>
            {courseOptions.map((c) => (
              <option key={c.id} value={c.id}>{c.title}</option>
            ))}
          </select>
          <Button variant="ghost" className="!bg-white !text-brand-700" onClick={download} loading={exporting}>
            <Download className="h-4 w-4" /> Excel
          </Button>
          {canEdit && (
            <Link to="/admin/learn" className="inline-flex h-10 items-center gap-2 rounded-lg bg-white/15 px-3 text-sm font-semibold hover:bg-white/25">
              <Settings2 className="h-4 w-4" /> {t("learnStats.manage")}
            </Link>
          )}
        </div>
      </div>
      {exportError && <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{exportError}</p>}

      {stats.isLoading && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-28 rounded-2xl" />)}
        </div>
      )}
      {stats.isError && <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(stats.error)}</p>}
      {stats.data && <StatsBody data={stats.data} />}
    </div>
  );
}

function StatsBody({ data }: { data: LearnStats }) {
  const { t } = useTranslation();
  const s = data.totals;
  const daily = data.daily;
  const [openCourse, setOpenCourse] = useState<number | null>(data.courses.length === 1 ? data.courses[0].id : null);

  const labels = daily.map((d) => shortDate(d.date));
  const regions = useMemo(
    () =>
      data.regions
        .filter((r) => r.learners > 0 || r.code)
        .map((r) => ({
          label: r.name ?? t("learnStats.noRegion"),
          value: r.learners,
          hint: t("learnStats.regionHint", { lessons: r.lessons, certs: r.certificates }),
        })),
    [data.regions, t],
  );

  if (s.learners === 0) {
    return (
      <div className="flex flex-col items-center gap-3 rounded-2xl border-2 border-dashed border-[rgb(var(--border))] py-14 text-center">
        <Leopard anim="sleeping" size={130} />
        <p className="font-display text-lg font-bold">{t("learnStats.emptyTitle")}</p>
        <p className="max-w-md text-sm text-[rgb(var(--text-muted))]">{t("learnStats.emptyText")}</p>
      </div>
    );
  }

  return (
    <>
      {/* KPI */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label={t("learnStats.kpi.learners")} value={String(s.learners)} trend={daily.map((d) => d.learners)} />
        <KpiCard label={t("learnStats.kpi.active", { days: data.days })} value={String(s.active_period)} trend={daily.map((d) => d.learners)} color="#1d9e75" />
        <KpiCard label={t("learnStats.kpi.lessons")} value={String(s.lessons_completed)} trend={daily.map((d) => d.lessons)} color="#c8a45c" />
        <KpiCard label={t("learnStats.kpi.certificates")} value={String(s.certificates)} trend={daily.map((d) => d.passed)} color="#7f77dd" />
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
        <Mini icon="flame" label={t("learnStats.mini.today")} value={s.active_today} />
        <Mini icon="flame" label={t("learnStats.mini.week")} value={s.active_7d} />
        <Mini icon="rocket" label={t("learnStats.mini.new", { days: data.days })} value={s.new_period} />
        <Mini icon="target" label={t("learnStats.mini.accuracy")} value={`${s.avg_accuracy}%`} />
        <Mini icon="star" label={t("learnStats.mini.perfect")} value={s.perfect} />
        <Mini icon="trophy" label={t("learnStats.mini.exams")} value={`${s.exams_passed}/${s.exams}`} hint={`${s.pass_rate}%`} />
        <Mini icon="clock" label={t("learnStats.mini.time")} value={t("learnStats.minutes", { n: s.avg_minutes })} />
        <Mini icon="bolt" label="XP" value={s.total_xp.toLocaleString("ru-RU")} />
      </div>

      {/* Dinamika */}
      <Card title={t("learnStats.dynamics")} hint={t("learnStats.dynamicsHint")}>
        <MultiLineChart
          labels={labels}
          series={[
            { key: "lessons", label: t("learnStats.series.lessons"), color: "#004387", values: daily.map((d) => d.lessons) },
            { key: "learners", label: t("learnStats.series.learners"), color: "#1d9e75", values: daily.map((d) => d.learners) },
            { key: "exams", label: t("learnStats.series.exams"), color: "#c8a45c", values: daily.map((d) => d.exams) },
          ]}
        />
      </Card>

      {/* Kurslar */}
      <Card title={t("learnStats.courses")} hint={t("learnStats.coursesHint")}>
        <div className="space-y-3">
          {data.courses.map((c) => {
            const open = openCourse === c.id;
            const steps = [
              { label: t("learnStats.funnel.started"), value: c.learners },
              { label: t("learnStats.funnel.finished"), value: c.finished },
              { label: t("learnStats.funnel.exam"), value: c.exam_takers },
              { label: t("learnStats.funnel.passed"), value: c.passed },
            ];
            return (
              <div key={c.id} className="overflow-hidden rounded-xl border border-[rgb(var(--border))]">
                <button type="button" onClick={() => setOpenCourse(open ? null : c.id)} className="flex w-full flex-col gap-3 p-3 text-left hover:bg-[rgb(var(--surface-muted))] lg:flex-row lg:items-center">
                  <span className="flex min-w-0 items-center gap-3 lg:w-72">
                    <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl" style={{ background: `${c.color}18` }}>
                      <CourseIcon icon={c.icon} size={32} />
                    </span>
                    <span className="min-w-0">
                      <span className="block truncate font-semibold">{c.title}</span>
                      <span className="block text-xs text-[rgb(var(--text-muted))]">
                        {t("learnStats.courseLine", { completion: c.completion, pass: c.pass_rate, avg: c.avg_percent })}
                      </span>
                    </span>
                  </span>
                  <span className="grid flex-1 grid-cols-4 gap-2">
                    {steps.map((step) => (
                      <span key={step.label} className="min-w-0">
                        <span className="flex items-baseline justify-between gap-1 text-[11px] text-[rgb(var(--text-muted))]">
                          <span className="truncate">{step.label}</span>
                          <b className="text-sm text-[rgb(var(--text))]">{step.value}</b>
                        </span>
                        <span className="mt-1 block h-2 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
                          <span className="block h-full rounded-full" style={{ width: `${c.learners ? Math.max(3, (100 * step.value) / c.learners) : 0}%`, background: c.color }} />
                        </span>
                      </span>
                    ))}
                  </span>
                  <ChevronDown className={cn("hidden h-5 w-5 shrink-0 text-[rgb(var(--text-muted))] transition-transform lg:block", open && "rotate-180")} />
                </button>
                {open && (
                  <div className="border-t border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))] p-3">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="text-left text-xs text-[rgb(var(--text-muted))]">
                          <th className="py-1.5 font-medium">{t("learnStats.lesson")}</th>
                          <th className="w-1/3 py-1.5 font-medium">{t("learnStats.completedBy")}</th>
                          <th className="py-1.5 text-right font-medium">{t("learnStats.attempts")}</th>
                          <th className="py-1.5 text-right font-medium">{t("learnStats.accuracy")}</th>
                          <th className="hidden py-1.5 text-right font-medium sm:table-cell">{t("learnStats.stars")}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {c.lessons.map((lesson, i) => (
                          <tr key={lesson.id} className="border-t border-[rgb(var(--border))]">
                            <td className="py-2 pr-2">
                              <span className="mr-1.5 text-xs text-[rgb(var(--text-muted))]">{i + 1}.</span>
                              {lesson.title}
                            </td>
                            <td className="py-2 pr-2">
                              <span className="flex items-center gap-2">
                                <span className="h-2 flex-1 overflow-hidden rounded-full bg-[rgb(var(--surface))]">
                                  <span className="block h-full rounded-full bg-brand-600" style={{ width: `${c.learners ? (100 * lesson.completed) / c.learners : 0}%` }} />
                                </span>
                                <b className="w-8 text-right">{lesson.completed}</b>
                              </span>
                            </td>
                            <td className="py-2 text-right">{lesson.attempts}</td>
                            <td className={cn("py-2 text-right font-semibold", lesson.avg_accuracy && lesson.avg_accuracy < 60 ? "text-red-600" : "")}>
                              {lesson.completed ? `${lesson.avg_accuracy}%` : "—"}
                            </td>
                            <td className="hidden py-2 text-right sm:table-cell">{lesson.completed ? `${lesson.avg_stars} ★` : "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </Card>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <Card title={t("learnStats.regions")} hint={t("learnStats.regionsHint")}>
          <HorizontalBars rows={regions} />
        </Card>
        <Card title={t("learnStats.roles")} hint={t("learnStats.rolesHint")}>
          <DonutChart data={data.roles.map((r) => ({ label: t(`roles.${r.role}`, { defaultValue: r.role }), value: r.count }))} />
        </Card>
      </div>

      {/* Qiyin savollar */}
      <Card title={t("learnStats.hardest")} hint={t("learnStats.hardestHint")}>
        {data.hardest.length === 0 ? (
          <p className="py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("learnStats.hardestEmpty")}</p>
        ) : (
          <ol className="space-y-2">
            {data.hardest.map((h, i) => (
              <li key={`${h.lesson_id}-${h.ex_id}`} className="flex items-center gap-3 rounded-xl border border-[rgb(var(--border))] p-3">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-red-50 text-sm font-bold text-red-600">{i + 1}</span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold leading-snug">{h.prompt.replace(/\*\*/g, "")}</span>
                  <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                    {h.course} · {h.lesson} · {t(`learn.types.${h.type}`)}
                  </span>
                </span>
                <span className="shrink-0 text-right">
                  <span className={cn("block font-display text-lg font-bold", h.rate >= 50 ? "text-red-600" : h.rate >= 30 ? "text-amber-600" : "text-emerald-600")}>{h.rate}%</span>
                  <span className="block text-[11px] text-[rgb(var(--text-muted))]">{t("learnStats.wrongOf", { wrong: h.wrong, shown: h.shown })}</span>
                </span>
              </li>
            ))}
          </ol>
        )}
      </Card>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <Card title={t("learnStats.top")} hint={t("learnStats.topHint")}>
          <div className="-mx-1 overflow-x-auto">
            <table className="w-full min-w-[560px] text-sm">
              <thead>
                <tr className="text-left text-xs text-[rgb(var(--text-muted))]">
                  <th className="px-1 py-1.5 font-medium">#</th>
                  <th className="px-1 py-1.5 font-medium">{t("learnStats.person")}</th>
                  <th className="px-1 py-1.5 text-right font-medium">XP</th>
                  <th className="px-1 py-1.5 text-right font-medium">{t("learnStats.lessonsShort")}</th>
                  <th className="px-1 py-1.5 text-right font-medium">{t("learnStats.certsShort")}</th>
                  <th className="px-1 py-1.5 text-right font-medium">{t("learnStats.lastActive")}</th>
                </tr>
              </thead>
              <tbody>
                {data.top.map((p, i) => (
                  <tr key={p.user_id} className="border-t border-[rgb(var(--border))]">
                    <td className="px-1 py-2 text-[rgb(var(--text-muted))]">{i + 1}</td>
                    <td className="px-1 py-2">
                      <span className="block font-semibold">{p.name}</span>
                      <span className="block text-xs text-[rgb(var(--text-muted))]">
                        {p.role ? t(`roles.${p.role}`, { defaultValue: p.role }) : ""}
                        {p.region ? ` · ${p.region}` : ""}
                      </span>
                    </td>
                    <td className="px-1 py-2 text-right font-semibold text-gold-600">{p.xp}</td>
                    <td className="px-1 py-2 text-right">{p.lessons}</td>
                    <td className="px-1 py-2 text-right">{p.certificates}</td>
                    <td className="px-1 py-2 text-right text-xs text-[rgb(var(--text-muted))]">{p.last_active ? when(p.last_active) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <Card title={t("learnStats.recent")}>
          <ul className="space-y-2">
            {data.recent.map((r, i) => (
              <li key={i} className="flex items-center gap-3">
                <Icon3D name={r.kind === "exam" ? (r.passed ? "medal" : "trophy") : "book"} size={28} shadow={false} className={r.kind === "exam" && !r.passed ? "opacity-50 grayscale" : ""} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold">{r.name}</span>
                  <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                    {r.kind === "exam"
                      ? t(r.passed ? "learnStats.examPassed" : "learnStats.examFailed", { title: r.title, value: r.value })
                      : t("learnStats.lessonDone", { title: r.title, value: r.value })}
                  </span>
                </span>
                <span className="shrink-0 text-[11px] text-[rgb(var(--text-muted))]">{when(r.at)}</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  );
}

function Mini({ icon, label, value, hint }: { icon: "flame" | "rocket" | "target" | "star" | "trophy" | "clock" | "bolt"; label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-3">
      <Icon3D name={icon} size={26} shadow={false} />
      <p className="mt-1.5 font-display text-lg font-bold leading-none">
        {value}
        {hint && <span className="ml-1 text-xs font-semibold text-emerald-600">{hint}</span>}
      </p>
      <p className="mt-1 text-[11px] leading-tight text-[rgb(var(--text-muted))]">{label}</p>
    </div>
  );
}
