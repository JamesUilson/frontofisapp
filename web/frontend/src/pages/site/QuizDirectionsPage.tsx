import { useQuery } from "@tanstack/react-query";
import { Award, ChevronLeft, Clock, FileQuestion, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";

import { LearnBanner } from "@/components/learn/LearnBanner";
import { DirectionCard, directionColor } from "@/components/site/DirectionCard";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { CardSkeleton } from "@/components/ui/Skeleton";
import { quizApi } from "@/lib/api";
import { useAuthStore } from "@/store/auth";

/**
 * Yo'nalishlar va ular bo'yicha testlar.
 *
 * Avval yo'nalish kartalari ko'rinadi (kiberjinoyatchilik, narkotika, …),
 * kartani bosgach — o'sha yo'nalishdagi testlar. Belgilangan foizdan
 * yuqori natija ko'rsatilsa sertifikat beriladi.
 */
export default function QuizDirectionsPage() {
  const { t } = useTranslation();
  const user = useAuthStore((state) => state.user);
  const [params, setParams] = useSearchParams();
  const [active, setActive] = useState<string>(params.get("direction") ?? "");

  // Kabinetdagi «Testlar» bo'limidan ?direction=... bilan kelinadi
  useEffect(() => {
    setActive(params.get("direction") ?? "");
  }, [params]);

  const select = (slug: string) => {
    setActive(slug);
    if (slug) setParams({ direction: slug });
    else setParams({});
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const directions = useQuery({
    queryKey: ["quiz-directions"],
    queryFn: quizApi.directions,
  });
  const quizzes = useQuery({
    queryKey: ["quizzes", active],
    queryFn: () => quizApi.list(active ? { direction: active } : {}),
    enabled: Boolean(active),
  });

  const current = directions.data?.find((item) => item.slug === active);
  const currentIndex = directions.data?.findIndex((item) => item.slug === active) ?? 0;

  // ------------------------------------------------------- yo'nalishlar ro'yxati
  if (!active) {
    return (
      <Container className="py-10">
        <h1 className="section-title mb-2">{t("quiz.title")}</h1>
        <p className="mb-8 max-w-3xl text-sm text-[rgb(var(--text-muted))]">{t("quiz.subtitle")}</p>
        <LearnBanner className="mb-10" />

        {directions.isLoading ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 6 }).map((_, index) => (
              <CardSkeleton key={index} />
            ))}
          </div>
        ) : (directions.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("quiz.empty")} />
        ) : (
          <>
            <p className="mb-4 text-sm text-[rgb(var(--text-muted))]">
              {t("quiz.directionsFound", { count: directions.data?.length ?? 0 })}
            </p>
            <div className="grid auto-rows-fr gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {directions.data?.map((item, index) => (
                <DirectionCard
                  key={item.slug}
                  item={item}
                  index={index}
                  onSelect={() => select(item.slug)}
                  actionLabel={t("quiz.more")}
                  testsLabel={t("quiz.testsWord")}
                />
              ))}
            </div>
          </>
        )}
      </Container>
    );
  }

  // ------------------------------------------------- tanlangan yo'nalish testlari
  return (
    <Container className="py-10">
      <button
        type="button"
        onClick={() => select("")}
        className="mb-5 inline-flex items-center gap-1.5 text-sm font-medium text-[rgb(var(--text-muted))] transition-colors hover:text-brand-600"
      >
        <ChevronLeft className="h-4 w-4" aria-hidden />
        {t("quiz.allDirections")}
      </button>

      {current && (
        <div
          className="mb-8 overflow-hidden rounded-xl p-6 text-white"
          style={{ background: directionColor(current, currentIndex) }}
        >
          <h1 className="font-display text-2xl font-extrabold">{current.title}</h1>
          {current.description && (
            <p className="mt-2 max-w-3xl text-sm text-white/85">{current.description}</p>
          )}
        </div>
      )}

      {quizzes.isLoading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      ) : (quizzes.data?.length ?? 0) === 0 ? (
        <EmptyState message={t("quiz.empty")} />
      ) : (
        <div className="grid auto-rows-fr gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {quizzes.data?.map((quiz) => (
            <article key={quiz.id} className="surface flex flex-col rounded-lg p-5">
              <div className="mb-2 flex flex-wrap items-center gap-2">
                {quiz.has_certificate && (
                  <span className="inline-flex items-center gap-1 rounded bg-brand-50 px-2 py-0.5 text-xs font-semibold text-brand-700">
                    <Award className="h-3.5 w-3.5" aria-hidden />
                    {t("quiz.withCertificate")}
                  </span>
                )}
                {quiz.my_passed && (
                  <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700">
                    <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
                    {t("quiz.passed")}
                  </span>
                )}
              </div>

              <h2 className="font-display text-base font-bold leading-snug">{quiz.title}</h2>
              {quiz.description && (
                <p className="mt-1 line-clamp-3 text-sm text-[rgb(var(--text-muted))]">
                  {quiz.description}
                </p>
              )}

              <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
                <div className="rounded-md bg-[rgb(var(--surface-muted))] p-2">
                  <dt className="flex items-center justify-center gap-1 text-[11px] text-[rgb(var(--text-muted))]">
                    <Clock className="h-3 w-3" aria-hidden />
                    {t("quiz.time")}
                  </dt>
                  <dd className="font-display text-sm font-bold">
                    {quiz.time_limit} {t("quiz.min")}
                  </dd>
                </div>
                <div className="rounded-md bg-[rgb(var(--surface-muted))] p-2">
                  <dt className="flex items-center justify-center gap-1 text-[11px] text-[rgb(var(--text-muted))]">
                    <FileQuestion className="h-3 w-3" aria-hidden />
                    {t("quiz.questions")}
                  </dt>
                  <dd className="font-display text-sm font-bold">{quiz.question_count}</dd>
                </div>
                <div className="rounded-md bg-[rgb(var(--surface-muted))] p-2">
                  <dt className="flex items-center justify-center gap-1 text-[11px] text-[rgb(var(--text-muted))]">
                    <Award className="h-3 w-3" aria-hidden />
                    {t("quiz.passMark")}
                  </dt>
                  <dd className="font-display text-sm font-bold">{quiz.pass_percent}%</dd>
                </div>
              </dl>

              {quiz.my_best_percent !== null && (
                <p className="mt-3 text-xs text-[rgb(var(--text-muted))]">
                  {t("quiz.yourBest")}: <b className="text-brand-600">{quiz.my_best_percent}%</b>
                  {quiz.my_attempts > 0 && ` · ${t("quiz.attempts", { count: quiz.my_attempts })}`}
                </p>
              )}

              <div className="mt-auto pt-4">
                {user ? (
                  <Link
                    to={`/tests/${quiz.id}`}
                    className="inline-flex h-10 w-full items-center justify-center rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
                  >
                    {quiz.my_passed ? t("quiz.retake") : t("quiz.start")}
                  </Link>
                ) : (
                  <div className="space-y-2">
                    <Link
                      to="/login"
                      className="inline-flex h-10 w-full items-center justify-center rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
                    >
                      {t("quiz.loginToStart")}
                    </Link>
                    <Link
                      to="/register"
                      className="inline-flex h-10 w-full items-center justify-center rounded-md border border-[rgb(var(--border))] px-4 text-sm font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
                    >
                      {t("quiz.registerToStart")}
                    </Link>
                  </div>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </Container>
  );
}
