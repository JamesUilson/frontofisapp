/**
 * «Huquqingni bil» — Duolingo uslubidagi o'rganish yo'li.
 *
 * Har bir kurs — rangli bo'lim; darslar ilon-izi yo'lda tugunlar sifatida,
 * oxirida yakuniy imtihon (kubok). Yon panelda: streak, XP, kunlik maqsad va
 * haftalik reyting. Maskot — qor qoploni yo'l chetida turadi (telefonda ham).
 */
import { useQuery } from "@tanstack/react-query";
import { Award, BookOpen, Crown, Lock, LogIn, PlayCircle, Star, Trophy } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import "@/components/learn/learn.css";
import { FinalPathSection } from "@/components/learn/FinalParts";
import { CourseIcon, Icon3D } from "@/components/learn/Icon3D";
import { Leopard, type LeopardAnim } from "@/components/mascot/Leopard";
import { Container } from "@/components/ui/Container";
import { Skeleton } from "@/components/ui/Skeleton";
import { useIsMobile } from "@/hooks/useMediaQuery";
import { learnApi } from "@/lib/api";
import { cn, mediaUrl } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { LearnCourse, LearnProfile, LessonSummary } from "@/types/learn";

/** Ilon-izi: tugunlarning gorizontal siljishi (telefonda torroq) */
const WAVE = [0, 0.64, 1, 0.64, 0, -0.64, -1, -0.64];
const PATH_MASCOTS: LeopardAnim[] = ["reading", "thinking", "confident", "laptop", "happy", "start", "excited", "reading"];

export default function LearnPage() {
  const user = useAuthStore((s) => s.user);
  const courses = useQuery({ queryKey: ["learn", "courses", user?.user_id ?? "guest"], queryFn: learnApi.courses });
  const me = useQuery({ queryKey: ["learn", "me", user?.user_id], queryFn: learnApi.me, enabled: Boolean(user) });
  const final = useQuery({ queryKey: ["learn", "final", user?.user_id ?? "guest"], queryFn: learnApi.final });
  const currentRef = useRef<HTMLDivElement>(null);

  // Joriy (navbatdagi) dars
  let currentId: number | null = null;
  for (const course of courses.data ?? []) {
    const next = course.lessons.find((l) => !l.done);
    if (next && course.lessons.some((l) => l.done)) {
      currentId = next.id;
      break;
    }
  }
  useEffect(() => {
    if (currentId) currentRef.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [currentId]);

  return (
    <div className="overflow-x-hidden bg-[#f7f9fc]">
      <Container className="py-5 sm:py-8">
        <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_330px]">
          <div className="min-w-0">
            <Hero signedIn={Boolean(user)} />
            {user && <MobileStats data={me.data} />}
            {courses.isLoading && (
              <div className="mt-8 space-y-6">
                {[1, 2].map((i) => <Skeleton key={i} className="h-72 w-full rounded-3xl" />)}
              </div>
            )}
            <div className="mx-auto mt-6 max-w-[620px] space-y-10 sm:mt-8 sm:space-y-12">
              {courses.data?.map((course, index) => (
                <CourseSection
                  key={course.id}
                  course={course}
                  index={index}
                  signedIn={Boolean(user)}
                  currentId={currentId}
                  currentRef={currentRef}
                />
              ))}
              {courses.data && courses.data.length > 0 && <FinalPathSection info={final.data} signedIn={Boolean(user)} />}
            </div>
          </div>
          <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
            {user ? <StatsCard data={me.data} className="hidden lg:block" /> : <GuestCard />}
            <Leaderboard />
            <HowItWorks />
          </aside>
        </div>
      </Container>
    </div>
  );
}

function Hero({ signedIn }: { signedIn: boolean }) {
  const { t } = useTranslation();
  const mobile = useIsMobile();
  return (
    <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-brand-800 via-brand-600 to-brand-500 px-5 pb-5 pt-4 text-white sm:p-8">
      <div className="absolute -right-10 -top-10 h-48 w-48 rounded-full bg-white/10" aria-hidden />
      <div className="absolute -bottom-16 right-24 h-40 w-40 rounded-full bg-gold-500/20" aria-hidden />
      <div className="relative flex items-center gap-3 sm:gap-5">
        <div className="min-w-0 flex-1">
          <p className="text-[11px] font-black uppercase tracking-[0.2em] text-gold-400 sm:text-xs">{t("learn.heroKicker")}</p>
          <h1 className="mt-1 font-display text-[22px] font-black leading-tight sm:text-4xl">{t("learn.heroTitle")}</h1>
          <p className="mt-2 hidden max-w-lg text-white/85 sm:block">{t("learn.heroText")}</p>
        </div>
        <Leopard anim="start" size={mobile ? 104 : 160} label={t("learn.mascotName")} className="-mb-2 mr-4 sm:mr-6" />
      </div>
      <p className="relative mt-2 text-sm text-white/85 sm:hidden">{t("learn.heroText")}</p>
      {!signedIn && (
        <Link to="/login" state={{ from: "/learn" }} className="duo-btn gold relative mt-4 w-full sm:w-auto">
          <LogIn className="h-5 w-5" /> {t("learn.loginToStart")}
        </Link>
      )}
    </section>
  );
}

/** Telefonda yo'l tepasida ixcham ko'rsatkichlar */
function MobileStats({ data }: { data?: LearnProfile }) {
  const { t } = useTranslation();
  const goal = data?.daily_goal ?? 30;
  const daily = data?.daily_xp ?? 0;
  return (
    <div className="mt-4 rounded-2xl border-2 border-slate-200 bg-white p-3 lg:hidden">
      <div className="grid grid-cols-3 divide-x-2 divide-slate-100 text-center">
        <MiniStat icon="flame" value={data?.streak ?? 0} label={t("learn.streak")} dim={!data?.streak} />
        <MiniStat icon="bolt" value={data?.xp ?? 0} label="XP" />
        <MiniStat icon="medal" value={data?.certificates ?? 0} label={t("learn.certificates")} />
      </div>
      <div className="mt-3 flex items-center gap-2">
        <Icon3D name="target" size={22} shadow={false} />
        <div className="h-3 flex-1 overflow-hidden rounded-full bg-slate-200">
          <span className="block h-full rounded-full bg-gradient-to-r from-gold-400 to-gold-500 transition-all" style={{ width: `${Math.min(100, (100 * daily) / goal)}%` }} />
        </div>
        <span className="text-xs font-black text-slate-500">{Math.min(daily, goal)}/{goal}</span>
      </div>
    </div>
  );
}

function MiniStat({ icon, value, label, dim }: { icon: "flame" | "bolt" | "medal"; value: number; label: string; dim?: boolean }) {
  return (
    <div className="px-1">
      <p className={cn("flex items-center justify-center gap-1 font-display text-xl font-black", dim && "opacity-50 grayscale")}>
        <Icon3D name={icon} size={24} shadow={false} /> {value}
      </p>
      <p className="truncate text-[10px] font-bold uppercase text-slate-400">{label}</p>
    </div>
  );
}

function CourseSection({
  course,
  index,
  signedIn,
  currentId,
  currentRef,
}: {
  course: LearnCourse;
  index: number;
  signedIn: boolean;
  currentId: number | null;
  currentRef: React.RefObject<HTMLDivElement>;
}) {
  const { t } = useTranslation();
  const mobile = useIsMobile();
  const [open, setOpen] = useState<number | null>(null);
  const doneCount = course.lessons.filter((l) => l.done).length;
  const firstOpen = course.lessons.findIndex((l) => !l.done);
  // Juft bo'limlarda yo'l o'ngga, toqlarida chapga egiladi; maskot qarama-qarshi tomonda
  const dir = index % 2 ? -1 : 1;
  const amp = mobile ? 52 : 74;
  const offsetAt = (i: number) => Math.round(WAVE[i % WAVE.length] * amp * dir);
  const mascotSize = mobile ? 104 : 140;

  return (
    <section>
      <div className="relative overflow-hidden rounded-3xl p-4 text-white shadow-[0_5px_0_rgba(0,0,0,0.18)] sm:p-5" style={{ background: course.color }}>
        <div className="absolute -right-5 -top-5 opacity-[0.14] sm:-right-2" aria-hidden>
          <CourseIcon icon={course.icon} size={mobile ? 96 : 120} />
        </div>
        <div className="relative flex items-center gap-3">
          <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white/95 shadow-[0_3px_0_rgba(0,0,0,0.15)]">
            <CourseIcon icon={course.icon} size={40} />
          </span>
          <div className="min-w-0">
            <p className="text-[11px] font-black uppercase tracking-wider text-white/80">
              {t("learn.section", { n: index + 1 })} · {doneCount}/{course.lessons.length}
              {course.cert_code && <> · ✓ {t("learn.certified")}</>}
            </p>
            <h2 className="font-display text-lg font-black leading-tight sm:text-2xl">{course.title}</h2>
          </div>
        </div>
        {course.subtitle && <p className="relative mt-2 text-sm text-white/85">{course.subtitle}</p>}
        <div className="relative mt-3 h-2.5 overflow-hidden rounded-full bg-white/25">
          <span className="block h-full rounded-full bg-white transition-all" style={{ width: `${(100 * doneCount) / Math.max(1, course.lessons.length)}%` }} />
        </div>
      </div>

      <div className="relative flex flex-col items-center gap-[54px] pb-4 pt-[72px] sm:gap-14">
        {course.lessons.map((lesson, li) => {
          const state = lesson.done ? "done" : li === firstOpen ? "current" : "locked";
          return (
            <div key={lesson.id} ref={lesson.id === currentId ? currentRef : undefined}>
              <LessonNode
                lesson={lesson}
                index={li}
                total={course.lessons.length}
                state={state}
                color={course.color}
                offset={offsetAt(li)}
                open={open === lesson.id}
                setOpen={(v) => setOpen(v ? lesson.id : null)}
                signedIn={signedIn}
              />
            </div>
          );
        })}
        <ExamNode course={course} offset={offsetAt(course.lessons.length)} signedIn={signedIn} />
        {/* Maskot — yo'lning bo'sh tomonida, telefonda ham ko'rinadi */}
        <div
          className="pointer-events-none absolute"
          style={{ top: mobile ? 70 : 64, [dir > 0 ? "left" : "right"]: mobile ? -4 : 8 }}
        >
          <div className="learn-float">
            <Leopard anim={course.cert_code ? "celebrate" : PATH_MASCOTS[index % PATH_MASCOTS.length]} size={mascotSize} flip={dir < 0} />
          </div>
          <span className="mx-auto -mt-1 block h-2.5 w-2/3 rounded-full bg-slate-900/10 blur-[2px]" aria-hidden />
        </div>
      </div>
    </section>
  );
}

function LessonNode({
  lesson,
  index,
  total,
  state,
  color,
  offset,
  open,
  setOpen,
  signedIn,
}: {
  lesson: LessonSummary;
  index: number;
  total: number;
  state: "done" | "current" | "locked";
  color: string;
  offset: number;
  open: boolean;
  setOpen: (value: boolean) => void;
  signedIn: boolean;
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (event: PointerEvent) => !ref.current?.contains(event.target as Node) && setOpen(false);
    document.addEventListener("pointerdown", close);
    return () => document.removeEventListener("pointerdown", close);
  }, [open, setOpen]);

  const locked = state === "locked";
  const nodeColor = locked ? "#d5dde8" : color;
  const NodeIcon = locked ? Lock : state === "done" ? (lesson.stars === 3 ? Crown : Star) : lesson.has_video ? PlayCircle : BookOpen;
  const popColor = locked ? "#64748b" : color;
  return (
    <div ref={ref} className="relative flex flex-col items-center" style={{ transform: `translateX(${offset}px)`, zIndex: open ? 20 : 1 }}>
      {state === "current" && !open && (
        <div className="learn-bob absolute -top-11 whitespace-nowrap rounded-xl border-2 border-slate-200 bg-white px-3 py-1.5 text-xs font-black uppercase tracking-wider shadow-sm" style={{ color }}>
          {t("learn.start")}
          <span className="absolute -bottom-1.5 left-1/2 h-3 w-3 -translate-x-1/2 rotate-45 border-b-2 border-r-2 border-slate-200 bg-white" />
        </div>
      )}
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-label={`${lesson.title}${locked ? ` (${t("learn.locked")})` : ""}`}
        className={cn(
          "relative flex h-[70px] w-[76px] items-center justify-center rounded-[50%] transition-transform active:translate-y-[6px]",
          state === "current" && "learn-ring",
        )}
        style={{
          background: nodeColor,
          boxShadow: `0 7px 0 color-mix(in srgb, ${nodeColor} 62%, #000)`,
          ["--depth" as string]: `color-mix(in srgb, ${nodeColor} 62%, #000)`,
        }}
      >
        <NodeIcon className={cn("h-8 w-8", locked ? "text-slate-400" : "text-white", state === "done" && !locked && NodeIcon === Star && "fill-white")} strokeWidth={2.4} />
        {state === "done" && <span className="absolute inset-[6px] rounded-[50%] border-[3px] border-white/35" aria-hidden />}
      </button>
      {state === "done" && (
        <div className="mt-2.5 flex gap-0.5">
          {[1, 2, 3].map((i) => (
            <Icon3D key={i} name="star" size={18} shadow={false} className={i <= lesson.stars ? "" : "opacity-25 grayscale"} />
          ))}
        </div>
      )}
      {open && (
        <div className="absolute top-[88px]" style={{ transform: `translateX(${-offset * 0.6}px)` }}>
        <div className="learn-pop relative w-[min(16rem,calc(100vw-2.5rem))] rounded-2xl p-4 text-white shadow-pop" style={{ background: popColor }}>
          <span className="absolute -top-2 h-4 w-4 -translate-x-1/2 rotate-45" style={{ background: popColor, left: `calc(50% + ${offset * 0.6}px)` }} />
          <h3 className="font-display text-base font-black leading-snug">{lesson.title}</h3>
          <p className="mt-1 text-xs text-white/85">
            {t("learn.lessonN", { n: index + 1, count: total })} · {t("learn.exercisesN", { count: lesson.exercises })}
            {lesson.has_video && ` · ${t("learn.video")}`}
          </p>
          {locked ? (
            <p className="mt-3 rounded-xl bg-white/15 px-3 py-2 text-xs font-bold">{t("learn.lockedHint")}</p>
          ) : (
            <button
              type="button"
              className="duo-btn ghost mt-3 w-full !min-h-[46px] !text-sm"
              style={{ color }}
              onClick={() => navigate(signedIn ? `/learn/lesson/${lesson.id}` : "/login", { state: { from: "/learn" } })}
            >
              {state === "done" ? t("learn.repeat") : t("learn.startXp", { xp: lesson.xp })}
            </button>
          )}
        </div>
        </div>
      )}
    </div>
  );
}

function ExamNode({ course, offset, signedIn }: { course: LearnCourse; offset: number; signedIn: boolean }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const ready = course.done;
  const lit = ready || Boolean(course.cert_code);
  return (
    <div className="flex flex-col items-center" style={{ transform: `translateX(${offset}px)` }}>
      <button
        type="button"
        disabled={!ready}
        onClick={() => (course.cert_code ? navigate(`/certificates/${course.cert_code}`) : navigate(signedIn ? `/learn/exam/${course.id}` : "/login"))}
        className={cn("relative flex h-[84px] w-[92px] items-center justify-center rounded-[50%] transition-transform active:translate-y-[6px]", ready && !course.cert_code && "learn-ring")}
        style={{
          background: lit ? "linear-gradient(180deg,#f3d58a,#c8a45c)" : "#e2e8f0",
          boxShadow: `0 7px 0 ${lit ? "#8a6d33" : "#cbd5e1"}`,
          ["--depth" as string]: lit ? "#8a6d33" : "#cbd5e1",
        }}
        aria-label={t("learn.exam")}
      >
        {course.cert_code ? <Award className="h-10 w-10 text-white" strokeWidth={2.4} /> : <Trophy className={cn("h-10 w-10", lit ? "text-white" : "text-slate-400")} strokeWidth={2.4} />}
      </button>
      <p className="mt-3 text-xs font-black uppercase tracking-wider text-slate-500">
        {course.cert_code ? t("learn.certificateReady") : ready ? t("learn.examReady") : t("learn.examLocked")}
      </p>
      {!course.cert_code && course.exam?.mode === "test" && (
        <p className="text-xs font-semibold text-slate-400">
          {t("learn.examMeta", { questions: course.exam.questions, minutes: course.exam.minutes })}
        </p>
      )}
      {course.exam_best !== null && !course.cert_code && <p className="text-xs text-slate-400">{t("learn.bestResult", { percent: course.exam_best })}</p>}
    </div>
  );
}

// ------------------------------------------------------------------ yon panel
function StatsCard({ data, className }: { data?: LearnProfile; className?: string }) {
  const { t } = useTranslation();
  const goal = data?.daily_goal ?? 30;
  const daily = data?.daily_xp ?? 0;
  return (
    <section className={cn("rounded-3xl border-2 border-slate-200 bg-white p-5", className)}>
      <div className="grid grid-cols-3 gap-2 text-center">
        <div>
          <p className={cn("flex items-center justify-center gap-1 font-display text-2xl font-black", !data?.streak && "opacity-50 grayscale")}>
            <Icon3D name="flame" size={30} shadow={false} /> {data?.streak ?? 0}
          </p>
          <p className="text-[11px] font-bold uppercase text-slate-400">{t("learn.streak")}</p>
        </div>
        <div>
          <p className="flex items-center justify-center gap-1 font-display text-2xl font-black text-gold-600">
            <Icon3D name="bolt" size={30} shadow={false} /> {data?.xp ?? 0}
          </p>
          <p className="text-[11px] font-bold uppercase text-slate-400">XP</p>
        </div>
        <div>
          <p className="flex items-center justify-center gap-1 font-display text-2xl font-black text-brand-600">
            <Icon3D name="medal" size={30} shadow={false} /> {data?.certificates ?? 0}
          </p>
          <p className="text-[11px] font-bold uppercase text-slate-400">{t("learn.certificates")}</p>
        </div>
      </div>
      <div className="mt-5">
        <div className="flex items-center justify-between text-sm font-black">
          <span className="flex items-center gap-1.5"><Icon3D name="target" size={22} shadow={false} /> {t("learn.dailyGoal")}</span>
          <span className="text-slate-500">{Math.min(daily, goal)}/{goal} XP</span>
        </div>
        <div className="mt-2 h-3.5 overflow-hidden rounded-full bg-slate-200">
          <span className="block h-full rounded-full bg-gradient-to-r from-gold-400 to-gold-500 transition-all" style={{ width: `${Math.min(100, (100 * daily) / goal)}%` }} />
        </div>
        <p className="mt-2 text-xs text-slate-400">
          {daily >= goal ? t("learn.goalDoneToday") : t("learn.goalLeft", { xp: goal - daily })}
        </p>
      </div>
    </section>
  );
}

function GuestCard() {
  const { t } = useTranslation();
  return (
    <section className="rounded-3xl border-2 border-slate-200 bg-white p-5 text-center">
      <div className="flex justify-center">
        <Leopard anim="confident" size={110} />
      </div>
      <h3 className="mt-2 font-display text-lg font-black">{t("learn.guestTitle")}</h3>
      <p className="mt-1 text-sm text-slate-500">{t("learn.guestText")}</p>
      <div className="mt-4 flex flex-col gap-2">
        <Link to="/register" className="duo-btn green">{t("learn.register")}</Link>
        <Link to="/login" state={{ from: "/learn" }} className="duo-btn ghost">{t("learn.login")}</Link>
      </div>
    </section>
  );
}

function Leaderboard() {
  const { t } = useTranslation();
  const [scope, setScope] = useState<"week" | "all">("week");
  const board = useQuery({ queryKey: ["learn", "board", scope], queryFn: () => learnApi.leaderboard(scope) });
  return (
    <section className="rounded-3xl border-2 border-slate-200 bg-white p-4 sm:p-5">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-display text-base font-black">
          <Icon3D name="trophy" size={24} shadow={false} /> {t("learn.leaderboard")}
        </h3>
        <div className="inline-flex overflow-hidden rounded-lg border border-slate-200 text-xs font-bold">
          {(["week", "all"] as const).map((v) => (
            <button key={v} type="button" onClick={() => setScope(v)} className={cn("px-2.5 py-1.5", scope === v ? "bg-brand-600 text-white" : "text-slate-500")}>
              {t(`learn.scope.${v}`)}
            </button>
          ))}
        </div>
      </div>
      {board.data?.length === 0 && <p className="py-4 text-center text-sm text-slate-400">{t("learn.boardEmpty")}</p>}
      <ol className="space-y-1">
        {board.data?.slice(0, 10).map((row) => (
          <li key={row.rank} className={cn("flex items-center gap-3 rounded-xl px-2 py-1.5", row.me && "bg-brand-50")}>
            <span className="flex w-7 justify-center font-display font-black text-slate-400">
              {row.rank <= 3 ? <Icon3D name="medal" size={22} shadow={false} className={row.rank === 2 ? "grayscale" : row.rank === 3 ? "sepia" : ""} /> : row.rank}
            </span>
            {mediaUrl(row.avatar) ? (
              <img src={mediaUrl(row.avatar)!} alt="" className="h-8 w-8 rounded-full object-cover" />
            ) : (
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100 text-xs font-black text-brand-700">{row.name.charAt(0)}</span>
            )}
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-bold">{row.name}</span>
              {row.region && <span className="block truncate text-[11px] text-slate-400">{row.region}</span>}
            </span>
            <span className="text-sm font-black text-gold-600">{row.xp} XP</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function HowItWorks() {
  const { t } = useTranslation();
  const steps: { key: string; icon: "play" | "target" | "flame" | "medal" }[] = [
    { key: "step1", icon: "play" },
    { key: "step2", icon: "target" },
    { key: "step3", icon: "flame" },
    { key: "step4", icon: "medal" },
  ];
  return (
    <section className="rounded-3xl border-2 border-dashed border-slate-300 p-4 sm:p-5">
      <h3 className="font-display text-base font-black">{t("learn.howTitle")}</h3>
      <ol className="mt-3 space-y-3">
        {steps.map((s) => (
          <li key={s.key} className="flex items-center gap-3 text-sm text-slate-600">
            <Icon3D name={s.icon} size={30} shadow={false} />
            {t(`learn.how.${s.key}`)}
          </li>
        ))}
      </ol>
    </section>
  );
}
