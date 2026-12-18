/**
 * Dars o'yinchisi (Duolingo uslubi):
 *   1) kirish — video dars va qo'llanma kartalari (maskot kitob o'qiydi)
 *   2) mashqlar — «Tekshirish» → yashil/qizil panel, xato mashq oxirga qaytadi
 *   3) natija — yulduzlar, XP, aniqlik, vaqt → streak ekrani
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, BookOpen, PlayCircle } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";

import "@/components/learn/learn.css";
import { ExerciseView, Rich, TypeTag, type CheckStatus } from "@/components/learn/Exercises";
import { CourseIcon, Icon3D } from "@/components/learn/Icon3D";
import { Confetti, FeedbackFooter, MascotPrompt, QuitDialog, TopBar, useMascotMood } from "@/components/learn/PlayerParts";
import { Hero, StarRow, StatCard, useCountUp } from "@/components/learn/ResultParts";
import { Leopard } from "@/components/mascot/Leopard";
import { useIsMobile } from "@/hooks/useMediaQuery";
import { errorMessage, learnApi } from "@/lib/api";
import { correctText, grade, initialValue, ready } from "@/lib/learnGrade";
import { play } from "@/lib/learnSound";
import { cn, embedUrl } from "@/lib/utils";
import type { Exercise, ExerciseValue, LessonDetail, LessonResult } from "@/types/learn";

const PRAISE_KEYS = ["p1", "p2", "p3", "p4", "p5", "p6", "p7"];
const VIDEO_UNLOCK_SECONDS = 30;

export default function LessonPlayer() {
  const { t } = useTranslation();
  const { id } = useParams();
  const lessonId = Number(id);
  const lesson = useQuery({ queryKey: ["learn", "lesson", lessonId], queryFn: () => learnApi.lesson(lessonId), retry: false });

  if (lesson.isError) {
    return (
      <Shell>
        <div className="mx-auto flex max-w-md flex-col items-center gap-4 px-4 py-20 text-center">
          <Leopard anim="thinking" size={150} />
          <h1 className="font-display text-2xl font-black">{t("learn.lockedTitle")}</h1>
          <p className="text-slate-500">{errorMessage(lesson.error)}</p>
          <Link to="/learn" className="duo-btn">{t("learn.backToPath")}</Link>
        </div>
      </Shell>
    );
  }
  if (!lesson.data) {
    return (
      <Shell>
        <div className="learn-screen flex items-center justify-center">
          <Leopard anim="reading" size={140} />
        </div>
      </Shell>
    );
  }
  return <Player key={lesson.data.id} lesson={lesson.data} />;
}

function Shell({ children }: { children: ReactNode }) {
  return <div className="learn-screen overflow-x-hidden bg-[#f7f9fc] font-sans text-ink-900">{children}</div>;
}

type Stage = "intro" | "play" | "result" | "streak";

function Player({ lesson }: { lesson: LessonDetail }) {
  const hasIntro = Boolean(lesson.video_url) || lesson.guide.length > 0;
  const [stage, setStage] = useState<Stage>(hasIntro ? "intro" : "play");
  const [result, setResult] = useState<LessonResult | null>(null);
  const [quit, setQuit] = useState(false);
  const navigate = useNavigate();

  return (
    <Shell>
      {stage === "intro" && <Intro lesson={lesson} onStart={() => setStage("play")} onQuit={() => setQuit(true)} />}
      {stage === "play" && (
        <Exercises
          lesson={lesson}
          onQuit={() => setQuit(true)}
          onFinish={(r) => {
            setResult(r);
            setStage("result");
          }}
        />
      )}
      {stage === "result" && result && (
        <Result lesson={lesson} result={result} onNext={() => (result.streak_extended ? setStage("streak") : navigate("/learn"))} />
      )}
      {stage === "streak" && result && <Streak days={result.streak} onNext={() => navigate("/learn")} />}
      <QuitDialog open={quit} onStay={() => setQuit(false)} onQuit={() => navigate("/learn")} />
    </Shell>
  );
}

// ------------------------------------------------------------------ kirish: video + qo'llanma
function Intro({ lesson, onStart, onQuit }: { lesson: LessonDetail; onStart: () => void; onQuit: () => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const embed = embedUrl(lesson.video_url);
  const isFile = Boolean(embed && /\.(mp4|webm|ogg)(\?|$)/i.test(embed));
  const needsVideo = Boolean(embed) && !lesson.video_done && !lesson.done;
  const [watched, setWatched] = useState(!needsVideo);
  const [left, setLeft] = useState(VIDEO_UNLOCK_SECONDS);
  const [card, setCard] = useState(0);
  const guide = lesson.guide;
  const mobile = useIsMobile();
  const touchX = useRef(0);

  // YouTube/Vimeo — tugaganini bilib bo'lmaydi, shuning uchun kamida 30 soniya ko'rish
  useEffect(() => {
    if (watched || isFile || !embed) return;
    const timer = window.setInterval(() => setLeft((v) => (v <= 1 ? 0 : v - 1)), 1000);
    return () => window.clearInterval(timer);
  }, [watched, isFile, embed]);
  useEffect(() => {
    if (!watched && !isFile && left === 0) setWatched(true);
  }, [left, watched, isFile]);

  const markVideo = useMutation({
    mutationFn: () => learnApi.videoDone(lesson.id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["learn", "lesson", lesson.id] }),
  });
  const start = () => {
    if (embed && !lesson.video_done) markVideo.mutate();
    onStart();
  };

  return (
    <div className="learn-screen flex flex-col">
      <TopBar progress={0.02} onQuit={onQuit} combo={0} color={lesson.course.color} />
      <div className="mx-auto w-full max-w-3xl flex-1 px-4 pb-6 pt-3 sm:pb-10 sm:pt-4">
        <div className="mb-5 flex items-center gap-3 sm:mb-6 sm:gap-4">
          <Leopard anim="reading" size={mobile ? 86 : 120} />
          <div className="min-w-0">
            <p className="flex items-center gap-1.5 text-[11px] font-black uppercase tracking-wider sm:text-xs" style={{ color: lesson.course.color }}>
              <CourseIcon icon={lesson.course.icon} size={20} />
              <span className="truncate">{lesson.course.title}</span>
            </p>
            <p className="text-[11px] font-bold text-slate-400 sm:text-xs">{t("learn.lessonN", { n: lesson.index, count: lesson.count })}</p>
            <h1 className="font-display text-xl font-black leading-tight sm:text-3xl">{lesson.title}</h1>
            {lesson.summary && <p className="mt-1 text-sm text-slate-500 sm:text-base">{lesson.summary}</p>}
          </div>
        </div>

        {embed && (
          <section className="-mx-4 mb-5 overflow-hidden border-y-2 border-slate-200 bg-black sm:mx-0 sm:mb-6 sm:rounded-3xl sm:border-2 sm:shadow-[0_4px_0_#e2e8f0]">
            {isFile ? (
              <video
                src={embed}
                controls
                playsInline
                className="aspect-video w-full"
                onTimeUpdate={(event) => {
                  const v = event.currentTarget;
                  if (v.duration && v.currentTime / v.duration >= 0.9) setWatched(true);
                }}
                onEnded={() => setWatched(true)}
              />
            ) : (
              <iframe
                src={embed}
                title={lesson.title}
                className="aspect-video w-full"
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
              />
            )}
          </section>
        )}

        {guide.length > 0 && (
          <section className="mb-6">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="flex items-center gap-2 font-display text-lg font-black">
                <BookOpen className="h-5 w-5 text-brand-600" />
                {t("learn.guide")}
              </h2>
              <span className="text-sm font-bold text-slate-400">
                {card + 1} / {guide.length}
              </span>
            </div>
            <div
              key={card}
              className="learn-pop rounded-3xl border-2 border-slate-200 bg-white p-5 shadow-[0_4px_0_#e2e8f0] sm:p-6"
              onTouchStart={(e) => (touchX.current = e.touches[0].clientX)}
              onTouchEnd={(e) => {
                const dx = e.changedTouches[0].clientX - touchX.current;
                if (dx < -50 && card < guide.length - 1) setCard(card + 1);
                if (dx > 50 && card > 0) setCard(card - 1);
              }}
            >
              <h3 className="font-display text-lg font-black leading-snug sm:text-xl" style={{ color: lesson.course.color }}>
                <Rich text={guide[card].h} />
              </h3>
              <p className="mt-2 text-base leading-relaxed text-slate-700 sm:text-[17px]">
                <Rich text={guide[card].p} />
              </p>
            </div>
            <div className="mt-3 flex items-center justify-center gap-1.5">
              {guide.map((_, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => setCard(i)}
                  className={cn("h-2.5 rounded-full transition-all", i === card ? "w-8 bg-brand-600" : "w-2.5 bg-slate-300")}
                  aria-label={`${i + 1}`}
                />
              ))}
            </div>
          </section>
        )}
      </div>

      <div className="learn-footer sticky bottom-0 z-30 border-t-2 border-slate-200 bg-white/95 backdrop-blur">
        {!watched && (
          <p className="mx-auto max-w-3xl px-4 pt-2 text-center text-xs font-bold text-slate-400 sm:text-left sm:text-sm">
            {isFile ? t("learn.watchVideo") : t("learn.watchVideoSeconds", { count: left })}
          </p>
        )}
        <div className="mx-auto flex max-w-3xl items-center gap-3 px-4 py-3 sm:py-5">
          {guide.length > 0 && card > 0 && (
            <button type="button" className="duo-btn ghost shrink-0 !px-4" onClick={() => setCard(card - 1)}>
              {t("learn.back")}
            </button>
          )}
          <div className="hidden flex-1 sm:block" />
          {guide.length > 0 && card < guide.length - 1 ? (
            <button type="button" className="duo-btn flex-1 sm:flex-none" onClick={() => setCard(card + 1)}>
              {t("learn.next")} <ArrowRight className="h-4 w-4" />
            </button>
          ) : (
            <button type="button" className="duo-btn green flex-1 sm:flex-none" disabled={!watched} onClick={start}>
              <PlayCircle className="h-5 w-5" /> {t("learn.startExercises")}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ mashqlar
function Exercises({ lesson, onQuit, onFinish }: { lesson: LessonDetail; onQuit: () => void; onFinish: (r: LessonResult) => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const total = lesson.exercises.length;
  const [queue, setQueue] = useState(() => lesson.exercises.map((ex) => ({ ex, key: `${ex.id}#0` })));
  const [pos, setPos] = useState(0);
  const [value, setValue] = useState<ExerciseValue>(() => initialValue(lesson.exercises[0]));
  const [status, setStatus] = useState<CheckStatus>(null);
  const [solved, setSolved] = useState(0);
  const [combo, setCombo] = useState(0);
  const [praise, setPraise] = useState("");
  const [error, setError] = useState<string | null>(null);
  const answers = useRef<Record<string, ExerciseValue>>({});
  const missed = useRef(new Set<string>());
  const wrongTaps = useRef(0);
  const started = useRef(Date.now());
  const current = queue[pos];
  const ex: Exercise | undefined = current?.ex;
  const mood = useMascotMood(status, combo, current?.key ?? "");

  const finish = useMutation({
    mutationFn: () =>
      learnApi.complete(lesson.id, {
        answers: answers.current as Record<string, unknown>,
        mistakes: [...missed.current],
        seconds: Math.round((Date.now() - started.current) / 1000),
      }),
    onSuccess: (r) => {
      play("finish");
      void queryClient.invalidateQueries({ queryKey: ["learn"] });
      onFinish(r);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const check = useCallback(
    (v: ExerciseValue = value, forceWrong = false) => {
      if (!ex || status) return;
      let ok = !forceWrong && grade(ex, v);
      if (ex.type === "match" && wrongTaps.current > 1) ok = false;
      if (ok) {
        answers.current[ex.id] = v;
        setSolved((s) => s + 1);
        setStatus("correct");
        setPraise(t(`learn.praise.${PRAISE_KEYS[Math.floor(Math.random() * PRAISE_KEYS.length)]}`));
        setCombo((c) => {
          const n = c + 1;
          play(n >= 3 && n % 3 === 0 ? "combo" : "correct");
          return n;
        });
      } else {
        missed.current.add(ex.id);
        setStatus("wrong");
        setCombo(0);
        play("wrong");
        // Xato mashq navbat oxiriga qaytadi — to'g'ri yechilmaguncha
        setQueue((q) => [...q, { ex, key: `${ex.id}#${q.length}` }]);
      }
    },
    [ex, status, value, t],
  );

  const next = useCallback(() => {
    if (pos + 1 >= queue.length) {
      finish.mutate();
      return;
    }
    const nx = queue[pos + 1].ex;
    setPos(pos + 1);
    setValue(initialValue(nx));
    setStatus(null);
    wrongTaps.current = 0;
  }, [pos, queue, finish]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Enter" || event.repeat) return;
      if (status) {
        event.preventDefault();
        next();
      } else if (ex && ready(ex, value)) {
        event.preventDefault();
        check();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [status, next, check, ex, value]);

  if (!ex) return null;
  const retry = !current.key.endsWith("#0");

  return (
    <div className="learn-screen flex flex-col">
      <TopBar progress={solved / total} onQuit={onQuit} combo={combo} />
      <div className="mx-auto w-full max-w-2xl flex-1 px-4 pb-6 pt-3 sm:pb-10 sm:pt-6" key={current.key}>
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <TypeTag ex={ex} />
          {retry && <span className="text-xs font-black uppercase tracking-wider text-orange-500">↺ {t("learn.previousMistake")}</span>}
        </div>
        <MascotPrompt anim={mood.anim} onDone={mood.onDone}>
          <h2 className="font-display text-[17px] font-black leading-snug sm:text-2xl">
            <Rich text={ex.prompt} />
          </h2>
        </MascotPrompt>
        <ExerciseView
          ex={ex}
          value={value}
          setValue={setValue}
          status={status}
          mode="local"
          onComplete={(v) => check(v)}
          onWrongTap={() => {
            wrongTaps.current += 1;
            play("wrong");
          }}
        />
        {error && (
          <p className="mt-6 rounded-xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700">
            {error}{" "}
            <button type="button" className="underline" onClick={() => finish.mutate()}>
              {t("learn.retry")}
            </button>
          </p>
        )}
      </div>
      <FeedbackFooter
        status={status}
        praise={praise}
        explain={ex.explain}
        correct={correctText(ex)}
        ready={ready(ex, value)}
        busy={finish.isPending}
        canSkip={ex.type !== "match"}
        onCheck={() => check()}
        onSkip={() => check(value, true)}
        onNext={next}
      />
    </div>
  );
}

// ------------------------------------------------------------------ natija
export function Result({ lesson, result, onNext }: { lesson: LessonDetail; result: LessonResult; onNext: () => void }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const mobile = useIsMobile();
  const [goalWidth, setGoalWidth] = useState(0);
  const goalPct = Math.min(100, (100 * result.daily_xp) / Math.max(1, result.daily_goal));
  useEffect(() => {
    const timer = window.setTimeout(() => setGoalWidth(goalPct), 1500);
    return () => window.clearTimeout(timer);
  }, [goalPct]);
  return (
    <div className="learn-screen flex flex-col items-center justify-center gap-4 overflow-hidden px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-8 text-center sm:gap-5">
      <Confetti pieces={result.perfect ? 110 : 60} burst={result.perfect || result.stars >= 2} />
      <Hero size={mobile ? 250 : 320} color={result.perfect ? "rgba(255, 205, 80, 0.45)" : "rgba(120, 190, 255, 0.35)"}>
        <Leopard anim={result.perfect ? "celebrate" : "happy"} size={mobile ? 150 : 190} />
      </Hero>
      <h1 className="learn-rise -mt-4 font-display text-[26px] font-black leading-tight text-brand-700 sm:text-4xl" style={{ animationDelay: "150ms" }}>
        {result.perfect ? t("learn.perfectLesson") : t("learn.lessonDone")}
      </h1>
      <StarRow stars={result.stars} start={450} />
      <div className="grid w-full max-w-md grid-cols-3 gap-2 sm:gap-3">
        <StatCard icon="bolt" label={t("learn.xpEarned")} value={result.xp} prefix="+" tone="#e8a80c" delay={1300} />
        <StatCard icon="target" label={t("learn.accuracy")} value={result.accuracy} suffix="%" tone="#22c55e" delay={1450} />
        <StatCard
          icon="clock"
          label={t("learn.time")}
          value={result.seconds}
          format={(n) => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`}
          tone="#0ea5e9"
          delay={1600}
        />
      </div>
      <div className="learn-rise w-full max-w-md rounded-2xl border-2 border-slate-200 bg-white px-4 py-3 text-left" style={{ animationDelay: "1750ms" }}>
        <div className="flex items-center justify-between text-sm font-black">
          <span className="flex items-center gap-1.5"><Icon3D name="target" size={22} shadow={false} /> {t("learn.dailyGoal")}</span>
          <span>{Math.min(result.daily_xp, result.daily_goal)} / {result.daily_goal} XP</span>
        </div>
        <div className="mt-2 h-3.5 overflow-hidden rounded-full bg-slate-200">
          <span className="learn-shine block h-full rounded-full bg-gradient-to-r from-gold-400 to-gold-500 transition-[width] duration-1000 ease-out" style={{ width: `${goalWidth}%` }} />
        </div>
        {result.goal_reached && (
          <p className="mt-2 flex items-center gap-1.5 text-sm font-bold text-emerald-600">
            <Icon3D name="check" size={18} shadow={false} /> {t("learn.goalReached")}
          </p>
        )}
      </div>
      {result.course_done && (
        <div className="learn-rise flex w-full max-w-md items-center gap-3 rounded-2xl border-2 border-gold-400 bg-gold-500/10 px-4 py-3 text-left text-sm font-bold text-gold-700" style={{ animationDelay: "1900ms" }}>
          <Icon3D name="trophy" size={36} shadow={false} className="learn-glow" />
          {t("learn.courseDoneHint")}
        </div>
      )}
      <div className="learn-rise flex w-full max-w-md flex-col gap-3 sm:flex-row" style={{ animationDelay: "2000ms" }}>
        {result.course_done && (
          <button type="button" className="duo-btn gold flex-1" onClick={() => navigate(`/learn/exam/${lesson.course.id}`)}>
            <Icon3D name="trophy" size={24} shadow={false} /> {t("learn.takeExam")}
          </button>
        )}
        <button type="button" className="duo-btn green flex-1" onClick={onNext} autoFocus>
          {t("learn.continue")}
        </button>
      </div>
    </div>
  );
}

export function Streak({ days, onNext }: { days: number; onNext: () => void }) {
  const { t } = useTranslation();
  const mobile = useIsMobile();
  const week = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
  const today = (new Date().getDay() + 6) % 7;
  const shown = useCountUp(days, 700, 700, Math.max(0, days - 1));
  useEffect(() => {
    const timer = window.setTimeout(() => play("combo"), 900);
    return () => window.clearTimeout(timer);
  }, []);
  return (
    <div className="learn-screen flex flex-col items-center justify-center gap-3 overflow-hidden bg-gradient-to-b from-orange-50 to-[#f7f9fc] px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-8 text-center sm:gap-4">
      <Confetti pieces={40} burst />
      <Hero size={mobile ? 240 : 300} color="rgba(255, 140, 40, 0.35)">
        <div className="learn-pop">
          <Icon3D name="flame" size={mobile ? 120 : 150} className="learn-flicker learn-glow" />
        </div>
      </Hero>
      <p key={shown} className="learn-pop -mt-6 font-display text-7xl font-black text-orange-500 drop-shadow-[0_4px_0_#fed7aa] sm:text-8xl">
        {shown}
      </p>
      <h1 className="learn-rise font-display text-2xl font-black text-orange-600" style={{ animationDelay: "300ms" }}>
        {t("learn.dayStreak")}
      </h1>
      <p className="learn-rise max-w-sm text-slate-500" style={{ animationDelay: "450ms" }}>
        {t("learn.streakText")}
      </p>
      <div className="learn-rise flex w-full max-w-sm justify-between gap-1 rounded-2xl border-2 border-orange-100 bg-white px-3 py-3 sm:gap-2 sm:px-4" style={{ animationDelay: "600ms" }}>
        {week.map((d, i) => {
          const on = i <= today && today - i < days;
          return (
            <div key={d} className="flex flex-col items-center gap-1 text-[11px] font-black text-slate-400 sm:text-xs">
              {t(`learn.week.${d}`)}
              <span
                className={cn("learn-pop relative flex h-8 w-8 items-center justify-center rounded-full sm:h-9 sm:w-9", on ? "bg-gradient-to-b from-orange-400 to-orange-500 text-white shadow-[0_3px_0_#c2410c]" : "bg-slate-200")}
                style={{ animationDelay: `${800 + i * 90}ms` }}
              >
                {i === today && on && <span className="learn-burst" style={{ animationDelay: "1500ms", ["--burst" as string]: "#fb923c" }} />}
                {on ? "✓" : ""}
              </span>
            </div>
          );
        })}
      </div>
      <div className="learn-rise mt-3 w-full max-w-sm" style={{ animationDelay: "900ms" }}>
        <button type="button" className="duo-btn green w-full" onClick={onNext} autoFocus>
          {t("learn.continue")}
        </button>
      </div>
    </div>
  );
}
