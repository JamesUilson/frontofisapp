/**
 * Kursning yakuniy testi.
 *
 *  - «test» rejimi (asosiy): admin «Testlar» bo'limidagi 30 savollik test, vaqt
 *    cheklovi bilan; saytdagi boshqa testlar kabi javoblar oxirida tekshiriladi.
 *  - «practice» rejimi (zaxira, testga savol qo'shilmagan bo'lsa): darslardagi
 *    mashqlar, har bir javob serverda tekshiriladi.
 * O'tilsa — QR-kodli sertifikat.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Clock3, Download, ExternalLink, Flag, RotateCcw } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";

import "@/components/learn/learn.css";
import { ExerciseView, Rich, TypeTag, type CheckStatus } from "@/components/learn/Exercises";
import { FinalIntro } from "@/components/learn/FinalParts";
import { Icon3D } from "@/components/learn/Icon3D";
import { Confetti, FeedbackFooter, MascotPrompt, QuitDialog, TopBar, useMascotMood } from "@/components/learn/PlayerParts";
import { Hero, ScoreRing } from "@/components/learn/ResultParts";
import { Leopard } from "@/components/mascot/Leopard";
import { useIsMobile } from "@/hooks/useMediaQuery";
import { errorMessage, learnApi } from "@/lib/api";
import { initialValue, ready } from "@/lib/learnGrade";
import { play } from "@/lib/learnSound";
import { cn } from "@/lib/utils";
import type { ExamCheck, ExamResult, ExamStart, ExerciseValue } from "@/types/learn";

function Shell({ children }: { children: ReactNode }) {
  return <div className="learn-screen overflow-x-hidden bg-[#f7f9fc] font-sans text-ink-900">{children}</div>;
}

export default function ExamPlayer({ final = false }: { final?: boolean }) {
  const { t } = useTranslation();
  const { courseId } = useParams();
  const navigate = useNavigate();
  const [exam, setExam] = useState<ExamStart | null>(null);
  const [result, setResult] = useState<ExamResult | null>(null);
  const [quit, setQuit] = useState(false);
  const courses = useQuery({ queryKey: ["learn", "courses", "exam-info"], queryFn: learnApi.courses, staleTime: 60_000, enabled: !final });
  const finalInfo = useQuery({ queryKey: ["learn", "final"], queryFn: learnApi.final, enabled: final });
  const info = final
    ? finalInfo.data && { mode: "test" as const, questions: finalInfo.data.questions, minutes: finalInfo.data.minutes, pass_percent: finalInfo.data.pass_percent }
    : courses.data?.find((c) => c.id === Number(courseId))?.exam;
  const start = useMutation({
    mutationFn: () => (final ? learnApi.startFinal() : learnApi.startExam(Number(courseId))),
    onSuccess: (data) => {
      setExam(data);
      setResult(null);
    },
  });

  if (result) {
    return (
      <Shell>
        <ExamResultView result={result} onRetry={() => start.mutate()} retrying={start.isPending} />
      </Shell>
    );
  }
  if (exam) {
    return (
      <Shell>
        {exam.mode === "test" ? (
          <TestRun key={exam.exam_id} exam={exam} onQuit={() => setQuit(true)} onFinish={setResult} />
        ) : (
          <ExamRun key={exam.exam_id} exam={exam} onQuit={() => setQuit(true)} onFinish={setResult} />
        )}
        <QuitDialog open={quit} onStay={() => setQuit(false)} onQuit={() => navigate("/learn")} />
      </Shell>
    );
  }
  if (final) {
    if (!finalInfo.data) {
      return (
        <Shell>
          <div className="learn-screen flex items-center justify-center">
            {finalInfo.isError ? <p className="text-sm font-bold text-red-600">{errorMessage(finalInfo.error)}</p> : <Leopard anim="thinking" size={140} />}
          </div>
        </Shell>
      );
    }
    return (
      <FinalIntro
        info={finalInfo.data}
        starting={start.isPending}
        onStart={() => start.mutate()}
        facts={info ? <ExamFacts info={info} /> : null}
        error={start.isError ? <p className="w-full rounded-xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700">{errorMessage(start.error)}</p> : null}
      />
    );
  }
  return (
    <Shell>
      <div className="learn-screen mx-auto flex max-w-md flex-col items-center justify-center gap-4 px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-6 text-center">
        <Hero size={250} color="rgba(255, 205, 80, 0.4)">
          <Leopard anim={start.isError ? "thinking" : "confident"} size={160} />
        </Hero>
        <h1 className="-mt-4 flex items-center gap-2 font-display text-3xl font-black text-brand-700">
          <Icon3D name="trophy" size={40} shadow={false} /> {t("learn.examTitle")}
        </h1>
        <p className="text-slate-500">{info?.mode === "test" ? t("learn.testIntro") : t("learn.examIntro")}</p>
        {info && <ExamFacts info={info} />}
        {start.isError && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700">{errorMessage(start.error)}</p>}
        <button type="button" className="duo-btn gold w-full" onClick={() => start.mutate()} disabled={start.isPending}>
          {start.isPending ? "…" : t("learn.startExam")}
        </button>
        <Link to="/learn" className="duo-btn plain">{t("learn.backToPath")}</Link>
      </div>
    </Shell>
  );
}

function ExamFacts({ info }: { info: { questions: number; minutes: number; pass_percent: number } }) {
  const { t } = useTranslation();
  const facts = [
    { icon: "target" as const, value: info.questions, label: t("learn.factQuestions") },
    ...(info.minutes ? [{ icon: "clock" as const, value: info.minutes, label: t("learn.factMinutes") }] : []),
    { icon: "medal" as const, value: `${info.pass_percent}%`, label: t("learn.factPass") },
  ];
  return (
    <div className="grid w-full grid-cols-3 gap-2">
      {facts.map((f) => (
        <div key={f.label} className="rounded-2xl border-2 border-slate-200 bg-white px-2 py-3">
          <Icon3D name={f.icon} size={28} shadow={false} />
          <p className="mt-1 font-display text-xl font-black text-ink-900">{f.value}</p>
          <p className="text-[11px] font-bold uppercase leading-tight text-slate-400">{f.label}</p>
        </div>
      ))}
    </div>
  );
}

const LETTERS = ["A", "B", "C", "D"];

/** Yakuniy test: saytdagi oddiy testlar kabi — javoblar oxirida tekshiriladi, vaqt cheklangan. */
export function TestRun({ exam, onQuit, onFinish }: { exam: ExamStart; onQuit: () => void; onFinish: (r: ExamResult) => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const mobile = useIsMobile();
  const total = exam.items.length;
  const [pos, setPos] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const deadline = useRef(exam.time_limit ? Date.now() + exam.time_limit * 60_000 : 0);
  const [left, setLeft] = useState(exam.time_limit * 60);
  const item = exam.items[pos];
  const answered = Object.keys(answers).length;
  const navRef = useRef<HTMLDivElement>(null);

  const finish = useMutation({
    mutationFn: () => learnApi.finishExam(exam.exam_id, answers),
    onSuccess: (r) => {
      play(r.passed ? "finish" : "wrong");
      void queryClient.invalidateQueries({ queryKey: ["learn"] });
      onFinish(r);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  // Vaqt tugasa — javoblar avtomatik yuboriladi
  useEffect(() => {
    if (!deadline.current) return;
    const timer = window.setInterval(() => {
      const sec = Math.max(0, Math.round((deadline.current - Date.now()) / 1000));
      setLeft(sec);
      if (sec === 0 && !finish.isPending && !finish.isSuccess) finish.mutate();
    }, 1000);
    return () => window.clearInterval(timer);
  }, [finish]);

  const choose = useCallback(
    (index: number) => {
      if (!item) return;
      play("tap");
      setAnswers((a) => ({ ...a, [item.key!]: index }));
    },
    [item],
  );
  const go = useCallback((next: number) => setPos(Math.max(0, Math.min(total - 1, next))), [total]);
  const submit = useCallback(() => (answered < total ? setConfirm(true) : finish.mutate()), [answered, total, finish]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (confirm || finish.isPending) return;
      const k = event.key.toUpperCase();
      const n = ["1", "2", "3", "4"].indexOf(k) >= 0 ? Number(k) - 1 : LETTERS.indexOf(k);
      if (n >= 0 && n < 4) choose(n);
      else if (event.key === "ArrowRight" || event.key === "Enter") pos === total - 1 ? submit() : go(pos + 1);
      else if (event.key === "ArrowLeft") go(pos - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [choose, go, pos, total, submit, confirm, finish.isPending]);

  useEffect(() => {
    navRef.current?.querySelector<HTMLElement>(`[data-q="${pos}"]`)?.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" });
  }, [pos]);

  const mm = String(Math.floor(left / 60)).padStart(2, "0");
  const ss = String(left % 60).padStart(2, "0");
  const low = exam.time_limit > 0 && left <= 300;
  const selected = item ? answers[item.key!] : undefined;
  const mood = useMemo(() => (selected === undefined ? "thinking" : "happy"), [selected]);

  if (!item) return null;
  return (
    <div className="learn-screen flex flex-col">
      <TopBar
        progress={answered / total}
        onQuit={onQuit}
        combo={0}
        color="#c8a45c"
        right={
          exam.time_limit > 0 ? (
            <span className={cn("flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1 text-sm font-black tabular-nums", low ? "animate-pulse bg-red-100 text-red-600" : "bg-gold-500/15 text-gold-700")}>
              <Clock3 className="h-4 w-4" /> {mm}:{ss}
            </span>
          ) : undefined
        }
      />
      <div className="mx-auto w-full max-w-2xl flex-1 px-4 pb-6 pt-2 sm:pt-5">
        {/* Savollar navigatori */}
        <div ref={navRef} className="-mx-4 mb-4 flex gap-1.5 overflow-x-auto px-4 pb-1 [scrollbar-width:none] sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0">
          {exam.items.map((it, i) => {
            const done = answers[it.key!] !== undefined;
            return (
              <button
                key={it.key}
                type="button"
                data-q={i}
                onClick={() => go(i)}
                className={cn(
                  "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs font-black transition",
                  i === pos ? "bg-brand-600 text-white shadow-[0_3px_0_#0b3a75]" : done ? "bg-emerald-100 text-emerald-700" : "bg-white text-slate-400 ring-1 ring-slate-200",
                )}
                aria-label={`${i + 1}`}
              >
                {i + 1}
              </button>
            );
          })}
        </div>

        <div className="mb-3 flex items-center gap-3">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-gold-500/15 px-3 py-1 text-[11px] font-black uppercase tracking-wider text-gold-700">
            <Icon3D name="trophy" size={18} shadow={false} /> {t("learn.questionN", { n: pos + 1, count: total })}
          </span>
          <span className="ml-auto text-xs font-bold text-slate-400">{t("learn.answeredN", { n: answered, count: total })}</span>
        </div>
        <MascotPrompt anim={mood} onDone={() => undefined}>
          <h2 className="font-display text-[17px] font-black leading-snug sm:text-2xl">
            <Rich text={item.prompt} />
          </h2>
        </MascotPrompt>
        <div key={item.key} className="learn-pop grid gap-3">
          {(item.options ?? []).map((option, index) => {
            const on = selected === index;
            return (
              <button
                key={index}
                type="button"
                onClick={() => choose(index)}
                className={cn(
                  "flex min-h-[56px] w-full items-center gap-3 rounded-2xl border-2 bg-white px-3.5 py-3 text-left text-[15px] font-bold leading-snug transition-all duration-100 active:translate-y-[3px] sm:px-4",
                  on ? "border-brand-500 bg-brand-50 text-brand-700 shadow-[0_4px_0_#93c5fd]" : "border-slate-200 text-ink-900 shadow-[0_4px_0_#e2e8f0] hover:bg-slate-50",
                )}
              >
                <span className={cn("flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border-2 text-sm font-black", on ? "border-brand-500 bg-brand-500 text-white" : "border-slate-200 text-slate-400")}>
                  {LETTERS[index]}
                </span>
                <span className="flex-1">{option}</span>
              </button>
            );
          })}
        </div>
        {error && <p className="mt-5 rounded-xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700">{error}</p>}
      </div>

      <div className="learn-footer sticky bottom-0 z-30 border-t-2 border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-2xl items-center gap-3 px-4 py-3 sm:py-4">
          <button type="button" className="duo-btn ghost shrink-0 !px-4" onClick={() => go(pos - 1)} disabled={pos === 0} aria-label={t("learn.back")}>
            <ArrowLeft className="h-5 w-5" /> {!mobile && t("learn.back")}
          </button>
          {pos < total - 1 ? (
            <button type="button" className={cn("duo-btn flex-1", selected !== undefined && "green")} onClick={() => go(pos + 1)}>
              {selected === undefined ? t("learn.skipQuestion") : t("learn.next")} <ArrowRight className="h-5 w-5" />
            </button>
          ) : (
            <button type="button" className="duo-btn gold flex-1" onClick={submit} disabled={finish.isPending}>
              <Flag className="h-5 w-5" /> {finish.isPending ? "…" : t("learn.finishTest")}
            </button>
          )}
          {pos < total - 1 && answered === total && (
            <button type="button" className="duo-btn gold hidden shrink-0 sm:inline-flex" onClick={submit} disabled={finish.isPending}>
              <Flag className="h-5 w-5" /> {t("learn.finishTest")}
            </button>
          )}
        </div>
      </div>

      {confirm && (
        <div className="fixed inset-0 z-[80] flex items-end justify-center bg-black/40 sm:items-center sm:p-4">
          <div className="learn-pop w-full max-w-sm rounded-t-3xl bg-white p-6 text-center sm:rounded-3xl">
            <div className="flex justify-center">
              <Leopard anim="thinking" size={110} />
            </div>
            <h2 className="mt-2 font-display text-xl font-black">{t("learn.unansweredTitle", { count: total - answered })}</h2>
            <p className="mt-1 text-sm text-slate-500">{t("learn.unansweredText")}</p>
            <div className="mt-5 flex flex-col gap-3">
              <button
                type="button"
                className="duo-btn green"
                autoFocus
                onClick={() => {
                  setConfirm(false);
                  const first = exam.items.findIndex((it) => answers[it.key!] === undefined);
                  if (first >= 0) go(first);
                }}
              >
                {t("learn.goToUnanswered")}
              </button>
              <button
                type="button"
                className="duo-btn plain"
                onClick={() => {
                  setConfirm(false);
                  finish.mutate();
                }}
              >
                {t("learn.finishAnyway")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function ExamRun({ exam, onQuit, onFinish }: { exam: ExamStart; onQuit: () => void; onFinish: (r: ExamResult) => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [pos, setPos] = useState(0);
  const item = exam.items[pos];
  const [value, setValue] = useState<ExerciseValue>(() => initialValue(exam.items[0]));
  const [status, setStatus] = useState<CheckStatus>(null);
  const [feedback, setFeedback] = useState<ExamCheck | null>(null);
  const [combo, setCombo] = useState(0);
  const [correctCount, setCorrectCount] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const mood = useMascotMood(status, combo, item?.key ?? "");
  const busyRef = useRef(false);

  const check = useMutation({
    mutationFn: (v: ExerciseValue) => learnApi.checkExam(exam.exam_id, item.key!, v),
    onSuccess: (r) => {
      setFeedback(r);
      setStatus(r.correct ? "correct" : "wrong");
      if (r.correct) {
        setCorrectCount((c) => c + 1);
        setCombo((c) => {
          play(c + 1 >= 3 && (c + 1) % 3 === 0 ? "combo" : "correct");
          return c + 1;
        });
      } else {
        setCombo(0);
        play("wrong");
      }
    },
    onError: (err) => setError(errorMessage(err)),
  });
  const finish = useMutation({
    mutationFn: () => learnApi.finishExam(exam.exam_id),
    onSuccess: (r) => {
      play(r.passed ? "finish" : "wrong");
      void queryClient.invalidateQueries({ queryKey: ["learn"] });
      onFinish(r);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const doCheck = useCallback(() => {
    if (!item || status || busyRef.current || !ready(item, value)) return;
    busyRef.current = true;
    check.mutate(value, { onSettled: () => (busyRef.current = false) });
  }, [item, status, value, check]);

  const next = useCallback(() => {
    if (pos + 1 >= exam.items.length) {
      finish.mutate();
      return;
    }
    setPos(pos + 1);
    setValue(initialValue(exam.items[pos + 1]));
    setStatus(null);
    setFeedback(null);
  }, [pos, exam.items, finish]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Enter" || event.repeat) return;
      event.preventDefault();
      if (status) next();
      else doCheck();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [status, next, doCheck]);

  if (!item) return null;
  return (
    <div className="learn-screen flex flex-col">
      <TopBar
        progress={(pos + (status ? 1 : 0)) / exam.items.length}
        onQuit={onQuit}
        combo={combo}
        color="#c8a45c"
        right={<span className="flex shrink-0 items-center gap-1 text-xs font-black text-gold-600 sm:text-sm"><Icon3D name="trophy" size={20} shadow={false} /> {pos + 1}/{exam.items.length}</span>}
      />
      <div className="mx-auto w-full max-w-2xl flex-1 px-4 pb-6 pt-3 sm:pb-10 sm:pt-6" key={item.key}>
        <div className="mb-3 flex items-center gap-3">
          <TypeTag ex={item} />
          <span className="text-xs font-black uppercase tracking-wider text-gold-600">{t("learn.examBadge")}</span>
          <span className="ml-auto text-xs font-bold text-slate-400">✓ {correctCount}</span>
        </div>
        <MascotPrompt anim={mood.anim} onDone={mood.onDone}>
          <h2 className="font-display text-[17px] font-black leading-snug sm:text-2xl">
            <Rich text={item.prompt} />
          </h2>
        </MascotPrompt>
        <ExerciseView ex={item} value={value} setValue={setValue} status={status} mode="remote" />
        {error && <p className="mt-6 rounded-xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700">{error}</p>}
      </div>
      <FeedbackFooter
        status={status}
        praise={t("learn.praise.p1")}
        explain={feedback?.explain}
        correct={feedback?.correct_text}
        ready={ready(item, value)}
        busy={check.isPending || finish.isPending}
        canSkip={false}
        onCheck={doCheck}
        onSkip={() => undefined}
        onNext={next}
      />
    </div>
  );
}

export function ExamResultView({ result, onRetry, retrying }: { result: ExamResult; onRetry: () => void; retrying: boolean }) {
  const { t } = useTranslation();
  const mobile = useIsMobile();
  const image = result.image_url;
  return (
    <div className="learn-screen flex flex-col items-center justify-center gap-4 overflow-hidden px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-8 text-center sm:gap-5">
      {result.passed && <Confetti pieces={130} burst />}
      <Hero size={mobile ? 250 : 310} color={result.passed ? "rgba(255, 205, 80, 0.5)" : "rgba(148, 163, 184, 0.3)"}>
        <Leopard anim={result.passed ? "celebrate" : "thinking"} size={mobile ? 150 : 180} />
      </Hero>
      <h1 className={cn("learn-rise -mt-4 font-display text-[26px] font-black leading-tight sm:text-4xl", result.passed ? "text-brand-700" : "text-slate-700")} style={{ animationDelay: "150ms" }}>
        {result.passed ? (result.final ? t("learn.final.passed") : t("learn.examPassed")) : t("learn.examFailed")}
      </h1>
      <div className="learn-rise flex items-center gap-4" style={{ animationDelay: "300ms" }}>
        <ScoreRing percent={result.percent} pass={result.pass_percent} passed={result.passed} size={mobile ? 120 : 140} />
        <div className="text-left">
          <p className="font-display text-2xl font-black">
            {result.score} / {result.total}
          </p>
          <p className="text-sm font-bold text-slate-500">{t("learn.needPercent", { percent: result.pass_percent })}</p>
          <p className="mt-1 inline-flex items-center gap-1 rounded-full bg-gold-500/15 px-2.5 py-0.5 text-sm font-black text-gold-700">
            <Icon3D name="bolt" size={18} shadow={false} /> +{result.xp} XP
          </p>
        </div>
      </div>
      {result.passed && result.cert_code && (
        <div className="learn-rise w-full max-w-lg space-y-3" style={{ animationDelay: "1300ms" }}>
          {image && (
            <a href={`/certificates/${result.cert_code}`} className="learn-shine relative block overflow-hidden rounded-2xl border-4 border-gold-400 bg-white shadow-[0_10px_30px_rgba(200,164,92,0.45)]">
              <img src={image} alt={t("learn.certificate")} className="w-full" />
              <span className="absolute -right-2 -top-2 rotate-12">
                <Icon3D name="medal" size={mobile ? 52 : 64} className="learn-glow" />
              </span>
            </a>
          )}
          <div className="flex flex-col gap-3 sm:flex-row">
            <a href={`/certificates/${result.cert_code}`} className="duo-btn gold flex-1">
              <Icon3D name="medal" size={24} shadow={false} /> {t("learn.openCertificate")}
            </a>
            {image && (
              <a href={image} download={`sertifikat-${result.cert_code}.png`} className="duo-btn ghost flex-1">
                <Download className="h-5 w-5" /> {t("learn.download")}
              </a>
            )}
          </div>
          <p className="text-xs text-slate-400">
            {t("learn.certCode")}: <b>{result.cert_code}</b>
            {result.verify_url && (
              <a href={result.verify_url} className="ml-2 inline-flex items-center gap-1 text-brand-600 hover:underline">
                {t("learn.verify")} <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </p>
        </div>
      )}
      <div className="learn-rise flex w-full max-w-lg flex-col gap-3 sm:flex-row" style={{ animationDelay: result.passed ? "1500ms" : "700ms" }}>
        {!result.passed && (
          <button type="button" className="duo-btn gold flex-1" onClick={onRetry} disabled={retrying}>
            <RotateCcw className="h-5 w-5" /> {t("learn.retryExam")}
          </button>
        )}
        <Link to="/learn" className="duo-btn green flex-1">{t("learn.backToPath")}</Link>
      </div>
    </div>
  );
}
