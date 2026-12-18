import { useQuery } from "@tanstack/react-query";
import { Award, CheckCircle2, ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { LearnBanner } from "@/components/learn/LearnBanner";
import { DirectionCard } from "@/components/site/DirectionCard";
import { EmptyState } from "@/components/ui/ErrorState";
import { CardSkeleton } from "@/components/ui/Skeleton";
import { quizApi } from "@/lib/api";
import { formatDate } from "@/lib/utils";

/**
 * Kabinetdagi «Testlar» bo'limi.
 *
 * A'zo ro'yxatdan o'tgach kabinetga tushadi — testlarni shu yerdan topadi.
 * Yo'nalish kartasi bosilsa saytdagi test sahifasiga o'tadi.
 */
export default function CabinetQuizzesPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const directions = useQuery({ queryKey: ["quiz-directions"], queryFn: quizApi.directions });
  const attempts = useQuery({ queryKey: ["my-quiz-attempts"], queryFn: quizApi.myAttempts });

  const passed = (attempts.data ?? []).filter((item) => item.passed);

  return (
    <div className="space-y-8">
      <header>
        <h1 className="section-title mb-1">{t("quiz.title")}</h1>
        <p className="text-sm text-[rgb(var(--text-muted))]">{t("quiz.cabinetSubtitle")}</p>
      </header>

      <LearnBanner />

      {/* ------------------------------------------------------- yo'nalishlar */}
      {directions.isLoading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      ) : (directions.data?.length ?? 0) === 0 ? (
        <EmptyState message={t("quiz.empty")} />
      ) : (
        <div className="grid auto-rows-fr gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {directions.data?.map((item, index) => (
            <DirectionCard
              key={item.slug}
              item={item}
              index={index}
              onSelect={() => navigate(`/tests?direction=${item.slug}`)}
              actionLabel={t("quiz.more")}
              testsLabel={t("quiz.testsWord")}
            />
          ))}
        </div>
      )}

      {/* ---------------------------------------------------- mening natijalarim */}
      <section>
        <h2 className="mb-3 font-display text-lg font-bold">{t("quiz.myResults")}</h2>
        {attempts.isLoading ? (
          <CardSkeleton />
        ) : (attempts.data?.length ?? 0) === 0 ? (
          <EmptyState message={t("quiz.noAttempts")} />
        ) : (
          <div className="surface overflow-x-auto rounded-lg">
            <table className="w-full min-w-[520px] text-sm">
              <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs uppercase text-[rgb(var(--text-muted))]">
                <tr>
                  <th className="px-4 py-3">{t("quiz.test")}</th>
                  <th className="px-4 py-3">{t("quiz.result")}</th>
                  <th className="px-4 py-3">{t("quiz.date")}</th>
                  <th className="px-4 py-3">{t("quiz.certificate")}</th>
                </tr>
              </thead>
              <tbody>
                {attempts.data?.map((row) => (
                  <tr key={row.attempt_id} className="border-t border-[rgb(var(--border))]">
                    <td className="px-4 py-3 font-medium">{row.title ?? "—"}</td>
                    <td className="px-4 py-3">
                      <span
                        className={
                          row.passed
                            ? "inline-flex items-center gap-1 font-semibold text-emerald-700"
                            : "text-[rgb(var(--text-muted))]"
                        }
                      >
                        {row.passed && <CheckCircle2 className="h-4 w-4" aria-hidden />}
                        {row.percent}% ({row.score}/{row.total})
                      </span>
                    </td>
                    <td className="px-4 py-3 text-[rgb(var(--text-muted))]">
                      {formatDate(row.finished_at)}
                    </td>
                    <td className="px-4 py-3">
                      {row.cert_code ? (
                        <Link
                          to={`/verify/${row.cert_code}`}
                          className="inline-flex items-center gap-1 font-semibold text-brand-600 hover:underline"
                        >
                          <Award className="h-4 w-4" aria-hidden />
                          {row.cert_code}
                        </Link>
                      ) : (
                        <span className="text-[rgb(var(--text-muted))]">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {passed.length > 0 && (
        <p className="inline-flex items-center gap-2 rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <ShieldCheck className="h-4 w-4" aria-hidden />
          {t("quiz.passedCount", { count: passed.length })}
        </p>
      )}
    </div>
  );
}
