import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Award, CheckCircle2, Clock, Download, XCircle } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Container } from "@/components/ui/Container";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, quizApi } from "@/lib/api";
import { cn, mediaUrl } from "@/lib/utils";
import type { QuizResult } from "@/types/quiz";

const LETTERS = ["A", "B", "C", "D"] as const;

function clock(seconds: number): string {
  const safe = Math.max(0, seconds);
  const mm = String(Math.floor(safe / 60)).padStart(2, "0");
  const ss = String(safe % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

/**
 * Test ishlash sahifasi: chapda savollar xaritasi, o'rtada savol,
 * tepada taymer. Vaqt tugasa javoblar avtomatik yuboriladi.
 */
export default function QuizTakePage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { id } = useParams();
  const quizId = Number(id);

  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [current, setCurrent] = useState(0);
  const [seconds, setSeconds] = useState<number | null>(null);
  const [result, setResult] = useState<QuizResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const submitted = useRef(false);

  // Test faqat «Boshlash» bosilganda boshlanadi. Avval sahifa ochilishi bilan
  // urinish yaratilardi — keyin qaytib kelinsa vaqt tugagan deb 0% yuborilardi.
  const info = useQuery({
    queryKey: ["quiz", quizId],
    queryFn: () => quizApi.detail(quizId),
    enabled: Number.isFinite(quizId),
    retry: false,
  });
  const attempt = useMutation({
    mutationFn: () => quizApi.start(quizId),
    onMutate: () => {
      submitted.current = false;
      setAnswers({});
      setCurrent(0);
      setSeconds(null);
      setResult(null);
      setError(null);
    },
  });

  const finish = useMutation({
    mutationFn: () => quizApi.finish(attempt.data!.attempt_id, answers),
    onSuccess: (data) => setResult(data),
    onError: (err) => setError(errorMessage(err)),
  });

  // Taymer — serverdan kelgan qolgan vaqtdan boshlanadi
  useEffect(() => {
    if (!attempt.data || result) return;
    setSeconds(attempt.data.seconds_left);
  }, [attempt.data, result]);

  useEffect(() => {
    if (seconds === null || result) return;
    if (seconds <= 0) {
      if (!submitted.current) {
        submitted.current = true;
        finish.mutate();
      }
      return;
    }
    const timer = setTimeout(() => setSeconds((value) => (value ?? 1) - 1), 1000);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seconds, result]);

  const questions = attempt.data?.questions ?? [];
  const answered = useMemo(() => Object.keys(answers).length, [answers]);
  const question = questions[current];

  // ------------------------------------------------------------- kirish
  if (!attempt.data) {
    if (info.isLoading) {
      return (
        <Container className="py-10">
          <Skeleton className="h-64" />
        </Container>
      );
    }
    const q = info.data;
    return (
      <Container className="py-10">
        <div className="surface mx-auto max-w-xl rounded-lg p-6 text-center sm:p-8">
          {info.isError || !q ? (
            <p className="text-sm text-red-600">{errorMessage(info.error)}</p>
          ) : (
            <>
              {q.direction_title && <p className="text-xs font-semibold uppercase tracking-wider text-brand-600">{q.direction_title}</p>}
              <h1 className="mt-1 font-display text-2xl font-bold">{q.title}</h1>
              {q.description && <p className="mt-2 text-sm text-[rgb(var(--text-muted))]">{q.description}</p>}
              <div className="mt-5 grid grid-cols-3 gap-2 text-center">
                {[
                  [Math.min(q.question_count, q.questions_total || q.question_count), t("quiz.questions")],
                  [q.time_limit, t("quiz.min")],
                  [`${q.pass_percent}%`, t("quiz.passMark")],
                ].map(([value, label]) => (
                  <div key={String(label)} className="rounded-lg bg-[rgb(var(--surface-muted))] px-2 py-3">
                    <p className="font-display text-xl font-bold">{value}</p>
                    <p className="text-xs text-[rgb(var(--text-muted))]">{label}</p>
                  </div>
                ))}
              </div>
              {q.my_attempts > 0 && (
                <p className="mt-4 text-xs text-[rgb(var(--text-muted))]">
                  {t("quiz.attempts", { count: q.my_attempts })}
                  {q.my_best_percent !== null && <> · {t("quiz.yourBest")}: <b>{q.my_best_percent}%</b></>}
                </p>
              )}
              <p className="mt-4 text-xs text-[rgb(var(--text-muted))]">{t("quiz.startHint", { min: q.time_limit })}</p>
              {attempt.isError && <p className="mt-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{errorMessage(attempt.error)}</p>}
              <button
                type="button"
                onClick={() => attempt.mutate()}
                disabled={attempt.isPending}
                className="mt-5 h-11 w-full rounded-md bg-brand-600 px-4 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
              >
                {attempt.isPending ? "…" : q.my_attempts > 0 ? t("quiz.retake") : t("quiz.start")}
              </button>
            </>
          )}
          <Link to="/tests" className="mt-4 inline-block text-sm font-medium text-brand-600 hover:underline">
            {t("quiz.backToList")}
          </Link>
        </div>
      </Container>
    );
  }

  // ------------------------------------------------------------- natija
  if (result) {
    return (
      <Container className="py-10">
        <div className="mx-auto max-w-2xl">
          <div
            className={cn(
              "surface rounded-lg p-8 text-center",
              result.passed ? "border-t-4 border-t-emerald-500" : "border-t-4 border-t-amber-500",
            )}
          >
            {result.passed ? (
              <CheckCircle2 className="mx-auto h-14 w-14 text-emerald-500" aria-hidden />
            ) : (
              <XCircle className="mx-auto h-14 w-14 text-amber-500" aria-hidden />
            )}

            <p className="mt-4 font-display text-4xl font-extrabold">{result.percent}%</p>
            <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
              {t("quiz.correctOf", { score: result.score, total: result.total })}
            </p>
            <p className="mt-4 text-sm">{result.detail}</p>

            {result.cert_code && (
              <div className="mt-6 space-y-3">
                {result.image_url && (
                  <img
                    src={mediaUrl(result.image_url) ?? undefined}
                    alt={t("quiz.certificate")}
                    className="w-full rounded-lg border border-[rgb(var(--border))]"
                  />
                )}
                <div className="flex flex-wrap justify-center gap-2">
                  <a
                    href={mediaUrl(result.image_url) ?? "#"}
                    download={`sertifikat_${result.cert_code}.png`}
                    className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    <Download className="h-4 w-4" aria-hidden />
                    {t("quiz.download")}
                  </a>
                  <Link
                    to={`/certificates/${result.cert_code}`}
                    className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium hover:border-brand-600 hover:text-brand-600"
                  >
                    <Award className="h-4 w-4" aria-hidden />
                    {t("quiz.openCertificate")}
                  </Link>
                </div>
              </div>
            )}

            <div className="mt-6 flex flex-wrap justify-center gap-2">
              <button
                type="button"
                onClick={() => navigate("/tests")}
                className="h-10 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium hover:border-brand-600 hover:text-brand-600"
              >
                {t("quiz.backToList")}
              </button>
              {!result.passed && (
                <button
                  type="button"
                  onClick={() => attempt.mutate()}
                  className="h-10 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white hover:bg-brand-700"
                >
                  {t("quiz.retake")}
                </button>
              )}
            </div>
          </div>
        </div>
      </Container>
    );
  }

  // ------------------------------------------------------------- test
  return (
    <Container className="py-6">
      {/* Yuqori panel: nomi, taymer, yakunlash */}
      <div className="surface mb-4 flex flex-wrap items-center justify-between gap-3 rounded-lg p-4">
        <div className="min-w-0">
          <h1 className="truncate font-display text-lg font-bold">{attempt.data?.title}</h1>
          <p className="text-xs text-[rgb(var(--text-muted))]">
            {t("quiz.passMark")}: {attempt.data?.pass_percent}%
          </p>
        </div>

        <span
          className={cn(
            "inline-flex items-center gap-2 rounded-full px-4 py-2 font-display text-lg font-bold tabular-nums",
            (seconds ?? 0) < 60 ? "bg-red-50 text-red-600" : "bg-[rgb(var(--surface-muted))]",
          )}
        >
          <Clock className="h-5 w-5" aria-hidden />
          {clock(seconds ?? 0)}
        </span>

        <div className="flex items-center gap-3">
          <span className="text-sm text-[rgb(var(--text-muted))]">
            {t("quiz.answered")}: <b className="text-[rgb(var(--text))]">{answered}</b>/
            {questions.length}
          </span>
          <button
            type="button"
            disabled={finish.isPending}
            onClick={() => {
              if (!window.confirm(t("quiz.confirmFinish", { left: questions.length - answered }))) {
                return;
              }
              submitted.current = true;
              finish.mutate();
            }}
            className="h-10 rounded-md border border-red-300 px-4 text-sm font-semibold text-red-600 transition-colors hover:bg-red-50 disabled:opacity-60"
          >
            {t("quiz.finishEarly")}
          </button>
        </div>
      </div>

      {error && <p className="mb-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)]">
        {/* Savollar xaritasi */}
        <aside className="surface h-fit rounded-lg p-4">
          <p className="mb-3 text-xs font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]">
            {t("quiz.map")}
          </p>
          <div className="grid grid-cols-4 gap-2 sm:grid-cols-5">
            {questions.map((item, index) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setCurrent(index)}
                className={cn(
                  "aspect-square rounded-md border text-sm font-semibold transition-colors",
                  index === current
                    ? "border-brand-600 bg-brand-600 text-white"
                    : answers[String(item.id)]
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                      : "border-[rgb(var(--border))] text-[rgb(var(--text-muted))] hover:border-brand-600",
                )}
              >
                {index + 1}
              </button>
            ))}
          </div>
          <p className="mt-3 flex items-center gap-3 text-[11px] text-[rgb(var(--text-muted))]">
            <span className="flex items-center gap-1">
              <span className="h-3 w-3 rounded border border-emerald-200 bg-emerald-50" />
              {t("quiz.answeredShort")}
            </span>
            <span className="flex items-center gap-1">
              <span className="h-3 w-3 rounded border border-[rgb(var(--border))]" />
              {t("quiz.emptyShort")}
            </span>
          </p>
        </aside>

        {/* Savol */}
        <section className="surface rounded-lg p-5">
          {question && (
            <>
              <div className="mb-4 flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-2">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-sm font-bold text-white">
                    {current + 1}
                  </span>
                  <span className="text-sm font-semibold">
                    {t("quiz.question")} <span className="text-[rgb(var(--text-muted))]">/ {questions.length}</span>
                  </span>
                </span>
                {question.topic && (
                  <span className="rounded bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-700">
                    {question.topic}
                  </span>
                )}
              </div>

              <p className="mb-5 text-base font-semibold leading-relaxed">{question.question_text}</p>

              <div className="space-y-3">
                {LETTERS.map((letter) => {
                  const text = question[`option_${letter.toLowerCase()}` as "option_a"];
                  const chosen = answers[String(question.id)] === letter;
                  return (
                    <button
                      key={letter}
                      type="button"
                      onClick={() =>
                        setAnswers((prev) => ({ ...prev, [String(question.id)]: letter }))
                      }
                      className={cn(
                        "flex w-full items-center gap-3 rounded-lg border p-4 text-left transition-colors",
                        chosen
                          ? "border-brand-600 bg-brand-50"
                          : "border-[rgb(var(--border))] hover:border-brand-400",
                      )}
                    >
                      <span
                        className={cn(
                          "flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-sm font-bold",
                          chosen
                            ? "bg-brand-600 text-white"
                            : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
                        )}
                      >
                        {letter}
                      </span>
                      <span className="text-sm">{text}</span>
                    </button>
                  );
                })}
              </div>

              <div className="mt-6 flex items-center justify-between">
                <button
                  type="button"
                  disabled={current === 0}
                  onClick={() => setCurrent((value) => Math.max(0, value - 1))}
                  className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium disabled:opacity-40"
                >
                  <ArrowLeft className="h-4 w-4" aria-hidden />
                  {t("quiz.prev")}
                </button>
                {current >= questions.length - 1 ? (
                  /* Oxirgi savol — tugma «Yakunlash»ga aylanadi */
                  <button
                    type="button"
                    disabled={finish.isPending}
                    onClick={() => {
                      if (answered < questions.length) {
                        if (!window.confirm(t("quiz.confirmFinish", { left: questions.length - answered }))) {
                          return;
                        }
                      }
                      submitted.current = true;
                      finish.mutate();
                    }}
                    className="inline-flex h-10 items-center gap-2 rounded-md bg-emerald-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-emerald-700 disabled:opacity-60"
                  >
                    <CheckCircle2 className="h-4 w-4" aria-hidden />
                    {t("quiz.finish")}
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => setCurrent((value) => Math.min(questions.length - 1, value + 1))}
                    className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white"
                  >
                    {t("quiz.next")}
                    <ArrowRight className="h-4 w-4" aria-hidden />
                  </button>
                )}
              </div>
            </>
          )}
        </section>
      </div>
    </Container>
  );
}
