import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Download,
  FileQuestion,
  ListChecks,
  Pencil,
  Plus,
  Trash2,
  Upload,
} from "lucide-react";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { Column, DataTable } from "@/components/admin/DataTable";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { adminApi, attendanceApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { AdminDirection, AdminQuiz, AdminQuizQuestion } from "@/types/quiz";

const TABS = ["quizzes", "directions", "bot", "attempts"] as const;

const EMPTY_QUIZ: Partial<AdminQuiz> = {
  title: "",
  description: "",
  direction_id: null,
  time_limit: 30,
  question_count: 10,
  pass_percent: 86,
  max_attempts: 0,
  has_certificate: true,
  points: 5,
  is_active: true,
};

const EMPTY_QUESTION: Partial<AdminQuizQuestion> = {
  question_text: "",
  option_a: "",
  option_b: "",
  option_c: "",
  option_d: "",
  correct_answer: "A",
};

/**
 * Testlar boshqaruvi: yo'nalishlar, testlar va ularning sozlamalari,
 * savollar, botdagi testlarni ko'chirish va natijalar.
 */
export default function QuizzesAdminPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const excelRef = useRef<HTMLInputElement>(null);

  const [tab, setTab] = useState<(typeof TABS)[number]>("quizzes");
  const [quizForm, setQuizForm] = useState<Partial<AdminQuiz> | null>(null);
  const [directionForm, setDirectionForm] = useState<Partial<AdminDirection> | null>(null);
  const [questionsFor, setQuestionsFor] = useState<AdminQuiz | null>(null);
  const [questionForm, setQuestionForm] = useState<Partial<AdminQuizQuestion> | null>(null);
  const [error, setError] = useState<string | null>(null);

  const directions = useQuery({ queryKey: ["admin-directions"], queryFn: adminApi.quizDirections });
  // Sertifikat shablonlari — «sertifikat beriladi» tanlanganda kerak bo'ladi
  const templates = useQuery({
    queryKey: ["certificate-templates"],
    queryFn: attendanceApi.templates,
    enabled: quizForm !== null,
  });
  const selectedTemplate = templates.data?.find((item) => item.id === quizForm?.template_id);
  const quizzes = useQuery({ queryKey: ["admin-quizzes"], queryFn: () => adminApi.quizzes() });
  const botTests = useQuery({
    queryKey: ["admin-bot-tests"],
    queryFn: adminApi.botTests,
    enabled: tab === "bot",
  });
  const attempts = useQuery({
    queryKey: ["admin-quiz-attempts"],
    queryFn: () => adminApi.quizAttempts(),
    enabled: tab === "attempts",
  });
  const questions = useQuery({
    queryKey: ["admin-quiz-questions", questionsFor?.id],
    queryFn: () => adminApi.quizQuestions(questionsFor!.id),
    enabled: Boolean(questionsFor),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-quizzes"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-directions"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-quiz-questions"] });
  };

  const saveQuiz = useMutation({
    mutationFn: (payload: Partial<AdminQuiz>) =>
      payload.id ? adminApi.updateQuiz(payload.id, payload) : adminApi.createQuiz(payload),
    onSuccess: () => {
      refresh();
      setQuizForm(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const removeQuiz = useMutation({
    mutationFn: adminApi.deleteQuiz,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const saveDirection = useMutation({
    mutationFn: (payload: Partial<AdminDirection>) =>
      payload.id
        ? adminApi.updateDirection(payload.id, payload)
        : adminApi.createDirection(payload),
    onSuccess: () => {
      refresh();
      setDirectionForm(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const removeDirection = useMutation({
    mutationFn: adminApi.deleteDirection,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const saveQuestion = useMutation({
    mutationFn: (payload: Partial<AdminQuizQuestion>) =>
      payload.id
        ? adminApi.updateQuizQuestion(payload.id, payload)
        : adminApi.createQuizQuestion(questionsFor!.id, payload),
    onSuccess: () => {
      refresh();
      setQuestionForm(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const removeQuestion = useMutation({
    mutationFn: adminApi.deleteQuizQuestion,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const importBot = useMutation({
    mutationFn: (botTestId: number) => adminApi.importBotTest(botTestId),
    onSuccess: () => {
      refresh();
      void queryClient.invalidateQueries({ queryKey: ["admin-bot-tests"] });
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const uploadExcel = useMutation({
    mutationFn: (file: File) => adminApi.uploadQuizExcel(questionsFor!.id, file),
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const quizColumns: Column<AdminQuiz>[] = [
    {
      key: "title",
      header: t("admin.quizzes.quiz"),
      render: (row) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{row.title}</p>
          <p className="truncate text-xs text-[rgb(var(--text-muted))]">
            {row.direction_title ?? "—"}
            {row.bot_test_id ? ` · ${t("admin.quizzes.fromBot")}` : ""}
          </p>
        </div>
      ),
    },
    {
      key: "settings",
      header: t("admin.quizzes.settings"),
      hideOnMobile: true,
      render: (row) => (
        <span className="text-xs text-[rgb(var(--text-muted))]">
          {row.time_limit} {t("quiz.min")} · {row.question_count} {t("quiz.questions")} ·{" "}
          {row.pass_percent}%
        </span>
      ),
    },
    {
      key: "questions",
      header: t("admin.quizzes.questionsTotal"),
      render: (row) => (
        <span className={cn("text-sm font-semibold", row.questions_total ? "" : "text-red-600")}>
          {row.questions_total}
        </span>
      ),
    },
    {
      key: "stats",
      header: t("admin.quizzes.results"),
      hideOnMobile: true,
      render: (row) => (
        <span className="text-xs text-[rgb(var(--text-muted))]">
          {row.attempts_total} · <b className="text-emerald-600">{row.passed_total}</b>
        </span>
      ),
    },
    {
      key: "actions",
      header: "",
      className: "text-right",
      render: (row) => (
        <div className="flex justify-end gap-1">
          <button
            type="button"
            title={t("admin.quizzes.questions")}
            onClick={() => setQuestionsFor(row)}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
          >
            <ListChecks className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            title={t("common.edit")}
            onClick={() => setQuizForm(row)}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
          >
            <Pencil className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            title={t("common.delete")}
            onClick={() => {
              if (confirm(t("admin.quizzes.confirmDelete"))) removeQuiz.mutate(row.id);
            }}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
          >
            <Trash2 className="h-4 w-4" aria-hidden />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">
            {t("admin.quizzes.title")}
          </h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
            {t("admin.quizzes.subtitle")}
          </p>
        </div>
        {tab === "quizzes" && (
          <Button onClick={() => setQuizForm({ ...EMPTY_QUIZ })}>
            <Plus className="h-4 w-4" aria-hidden />
            {t("admin.quizzes.newQuiz")}
          </Button>
        )}
        {tab === "directions" && (
          <Button onClick={() => setDirectionForm({ is_active: true, sort_order: 0 })}>
            <Plus className="h-4 w-4" aria-hidden />
            {t("admin.quizzes.newDirection")}
          </Button>
        )}
      </div>

      {error && (
        <p className="flex items-center justify-between rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
          <button type="button" onClick={() => setError(null)} className="font-bold">
            ×
          </button>
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        {TABS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setTab(item)}
            className={cn(
              "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
              tab === item
                ? "border-brand-600 bg-brand-600 text-white"
                : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
            )}
          >
            {t(`admin.quizzes.tab.${item}`)}
          </button>
        ))}
      </div>

      {/* ------------------------------------------------------- testlar */}
      {tab === "quizzes" &&
        (quizzes.isLoading ? (
          <Skeleton className="h-64" />
        ) : (
          <DataTable
            columns={quizColumns}
            rows={quizzes.data ?? []}
            rowKey={(row) => row.id}
            empty={t("admin.quizzes.emptyQuizzes")}
          />
        ))}

      {/* --------------------------------------------------- yo'nalishlar */}
      {tab === "directions" &&
        (directions.isLoading ? (
          <Skeleton className="h-64" />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {directions.data?.map((row) => (
              <article key={row.id} className="surface rounded-lg p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="flex items-center gap-2 font-display font-bold">
                      <span
                        className="h-3 w-3 shrink-0 rounded-full"
                        style={{ background: row.color ?? "#4f46e5" }}
                      />
                      <span className="truncate">{row.title}</span>
                    </p>
                    <p className="mt-0.5 font-mono text-xs text-[rgb(var(--text-muted))]">
                      {row.slug} · {row.quiz_count} {t("admin.quizzes.quizzesShort")}
                    </p>
                  </div>
                  <div className="flex shrink-0 gap-1">
                    <button
                      type="button"
                      onClick={() => setDirectionForm(row)}
                      className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                    >
                      <Pencil className="h-4 w-4" aria-hidden />
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        if (confirm(t("admin.quizzes.confirmDelete"))) removeDirection.mutate(row.id);
                      }}
                      className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden />
                    </button>
                  </div>
                </div>
                {row.description && (
                  <p className="mt-2 line-clamp-3 text-sm text-[rgb(var(--text-muted))]">
                    {row.description}
                  </p>
                )}
              </article>
            ))}
          </div>
        ))}

      {/* ------------------------------------------------- botdagi testlar */}
      {tab === "bot" &&
        (botTests.isLoading ? (
          <Skeleton className="h-64" />
        ) : (botTests.data?.length ?? 0) === 0 ? (
          <p className="surface rounded-lg p-6 text-center text-sm text-[rgb(var(--text-muted))]">
            {t("admin.quizzes.noBotTests")}
          </p>
        ) : (
          <div className="space-y-3">
            {botTests.data?.map((row) => (
              <article
                key={row.id}
                className="surface flex flex-wrap items-center justify-between gap-3 rounded-lg p-4"
              >
                <div className="min-w-0">
                  <p className="truncate font-medium">{row.title}</p>
                  <p className="text-xs text-[rgb(var(--text-muted))]">
                    {row.questions_total} {t("quiz.questions")}
                    {row.time_limit ? ` · ${row.time_limit} ${t("quiz.min")}` : ""}
                  </p>
                </div>
                <Button
                  variant={row.imported_quiz_id ? "outline" : "primary"}
                  loading={importBot.isPending}
                  onClick={() => importBot.mutate(row.id)}
                >
                  <Download className="h-4 w-4" aria-hidden />
                  {row.imported_quiz_id
                    ? t("admin.quizzes.reimport")
                    : t("admin.quizzes.import")}
                </Button>
              </article>
            ))}
          </div>
        ))}

      {/* ---------------------------------------------------- natijalar */}
      {tab === "attempts" &&
        (attempts.isLoading ? (
          <Skeleton className="h-64" />
        ) : (
          <DataTable
            columns={[
              {
                key: "user",
                header: t("admin.users.user"),
                render: (row) => (
                  <div className="min-w-0">
                    <p className="truncate font-medium">{row.full_name ?? row.user_id}</p>
                    <p className="truncate text-xs text-[rgb(var(--text-muted))]">
                      {row.quiz_title}
                    </p>
                  </div>
                ),
              },
              {
                key: "score",
                header: t("admin.quizzes.score"),
                render: (row) => (
                  <span
                    className={cn(
                      "font-display font-bold",
                      row.passed ? "text-emerald-600" : "text-amber-600",
                    )}
                  >
                    {row.percent}%{" "}
                    <span className="text-xs font-normal text-[rgb(var(--text-muted))]">
                      ({row.score}/{row.total})
                    </span>
                  </span>
                ),
              },
              {
                key: "cert",
                header: t("admin.quizzes.certificate"),
                hideOnMobile: true,
                render: (row) =>
                  row.cert_code ? (
                    <a
                      href={`/certificates/${row.cert_code}`}
                      target="_blank"
                      rel="noreferrer"
                      className="font-mono text-xs text-brand-600 hover:underline"
                    >
                      {row.cert_code}
                    </a>
                  ) : (
                    <span className="text-xs text-[rgb(var(--text-muted))]">—</span>
                  ),
              },
            ]}
            rows={attempts.data?.items ?? []}
            rowKey={(row) => row.id}
            empty={t("admin.quizzes.noAttempts")}
          />
        ))}

      {/* ------------------------------------------------- test formasi */}
      <Modal
        open={quizForm !== null}
        title={quizForm?.id ? t("admin.quizzes.editQuiz") : t("admin.quizzes.newQuiz")}
        onClose={() => setQuizForm(null)}
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={() => setQuizForm(null)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={saveQuiz.isPending}
              onClick={() => {
                if (!quizForm) return;
                if (quizForm.has_certificate && !quizForm.template_id) {
                  setError(t("admin.quizzes.templateRequired"));
                  return;
                }
                setError(null);
                saveQuiz.mutate(quizForm);
              }}
            >
              {t("common.save")}
            </Button>
          </>
        }
      >
        {quizForm && (
          <div className="space-y-4">
            <Field label={t("admin.quizzes.quizTitle")} required>
              <input
                className={inputClass}
                value={quizForm.title ?? ""}
                onChange={(event) => setQuizForm({ ...quizForm, title: event.target.value })}
              />
            </Field>

            <Field label={t("admin.quizzes.direction")}>
              <select
                className={inputClass}
                value={quizForm.direction_id ?? ""}
                onChange={(event) =>
                  setQuizForm({
                    ...quizForm,
                    direction_id: event.target.value ? Number(event.target.value) : null,
                  })
                }
              >
                <option value="">—</option>
                {directions.data?.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title}
                  </option>
                ))}
              </select>
            </Field>

            <Field label={t("admin.quizzes.description")}>
              <textarea
                className={textareaClass}
                value={quizForm.description ?? ""}
                onChange={(event) => setQuizForm({ ...quizForm, description: event.target.value })}
              />
            </Field>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("admin.quizzes.timeLimit")}>
                <input
                  type="number"
                  min={1}
                  max={600}
                  className={inputClass}
                  value={quizForm.time_limit ?? 30}
                  onChange={(event) =>
                    setQuizForm({ ...quizForm, time_limit: Number(event.target.value) })
                  }
                />
              </Field>
              <Field label={t("admin.quizzes.questionCount")}>
                <input
                  type="number"
                  min={1}
                  max={200}
                  className={inputClass}
                  value={quizForm.question_count ?? 10}
                  onChange={(event) =>
                    setQuizForm({ ...quizForm, question_count: Number(event.target.value) })
                  }
                />
              </Field>
              <Field label={t("admin.quizzes.passPercent")} hint={t("admin.quizzes.passHint")}>
                <input
                  type="number"
                  min={1}
                  max={100}
                  className={inputClass}
                  value={quizForm.pass_percent ?? 86}
                  onChange={(event) =>
                    setQuizForm({ ...quizForm, pass_percent: Number(event.target.value) })
                  }
                />
              </Field>
              <Field label={t("admin.quizzes.maxAttempts")} hint={t("admin.quizzes.attemptsHint")}>
                <input
                  type="number"
                  min={0}
                  max={50}
                  className={inputClass}
                  value={quizForm.max_attempts ?? 0}
                  onChange={(event) =>
                    setQuizForm({ ...quizForm, max_attempts: Number(event.target.value) })
                  }
                />
              </Field>
              <Field label={t("admin.quizzes.points")}>
                <input
                  type="number"
                  min={0}
                  max={20}
                  className={inputClass}
                  value={quizForm.points ?? 5}
                  onChange={(event) =>
                    setQuizForm({ ...quizForm, points: Number(event.target.value) })
                  }
                />
              </Field>
              <Field label={t("admin.quizzes.certificate")}>
                <select
                  className={inputClass}
                  value={quizForm.has_certificate ? "1" : "0"}
                  onChange={(event) => {
                    const on = event.target.value === "1";
                    setQuizForm({
                      ...quizForm,
                      has_certificate: on,
                      // Sertifikat o'chirilsa — shablon ham bo'shatiladi
                      template_id: on ? (quizForm.template_id ?? null) : null,
                    });
                  }}
                >
                  <option value="1">{t("admin.quizzes.certOn")}</option>
                  <option value="0">{t("admin.quizzes.certOff")}</option>
                </select>
              </Field>
            </div>

            {/* «Sertifikat beriladi» tanlansa — qaysi shablon berilishini
                darhol so'raymiz, aks holda umumiy shablon ketib qoladi */}
            {quizForm.has_certificate && (
              <Field
                label={t("admin.quizzes.template")}
                hint={t("admin.quizzes.templateHint")}
                required
              >
                {templates.isLoading ? (
                  <Skeleton className="h-11 w-full" />
                ) : (templates.data?.length ?? 0) === 0 ? (
                  <p className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">
                    {t("admin.quizzes.noTemplates")}
                  </p>
                ) : (
                  <>
                    <select
                      className={inputClass}
                      value={quizForm.template_id ?? ""}
                      onChange={(event) =>
                        setQuizForm({
                          ...quizForm,
                          template_id: event.target.value ? Number(event.target.value) : null,
                        })
                      }
                    >
                      <option value="">{t("admin.quizzes.templatePick")}</option>
                      {templates.data?.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.name}
                          {item.source === "bot" ? " · bot" : ""}
                        </option>
                      ))}
                    </select>
                    {selectedTemplate && (
                      <img
                        src={selectedTemplate.preview_url}
                        alt=""
                        className="mt-3 max-h-44 w-full rounded-md border border-[rgb(var(--border))] object-contain"
                      />
                    )}
                  </>
                )}
              </Field>
            )}
          </div>
        )}
      </Modal>

      {/* --------------------------------------------- yo'nalish formasi */}
      <Modal
        open={directionForm !== null}
        title={
          directionForm?.id ? t("admin.quizzes.editDirection") : t("admin.quizzes.newDirection")
        }
        onClose={() => setDirectionForm(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDirectionForm(null)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={saveDirection.isPending}
              onClick={() => directionForm && saveDirection.mutate(directionForm)}
            >
              {t("common.save")}
            </Button>
          </>
        }
      >
        {directionForm && (
          <div className="space-y-4">
            <Field label={t("admin.quizzes.directionTitle")} required>
              <input
                className={inputClass}
                value={directionForm.title ?? ""}
                onChange={(event) =>
                  setDirectionForm({ ...directionForm, title: event.target.value })
                }
              />
            </Field>
            <Field label={t("admin.quizzes.slug")} hint={t("admin.quizzes.slugHint")} required>
              <input
                className={inputClass}
                value={directionForm.slug ?? ""}
                onChange={(event) =>
                  setDirectionForm({ ...directionForm, slug: event.target.value })
                }
              />
            </Field>
            <Field label={t("admin.quizzes.description")}>
              <textarea
                className={textareaClass}
                value={directionForm.description ?? ""}
                onChange={(event) =>
                  setDirectionForm({ ...directionForm, description: event.target.value })
                }
              />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("admin.quizzes.color")}>
                <input
                  type="color"
                  className={cn(inputClass, "h-11 p-1")}
                  value={directionForm.color ?? "#4f46e5"}
                  onChange={(event) =>
                    setDirectionForm({ ...directionForm, color: event.target.value })
                  }
                />
              </Field>
              <Field label={t("admin.users.sortOrder")}>
                <input
                  type="number"
                  className={inputClass}
                  value={directionForm.sort_order ?? 0}
                  onChange={(event) =>
                    setDirectionForm({ ...directionForm, sort_order: Number(event.target.value) })
                  }
                />
              </Field>
            </div>
          </div>
        )}
      </Modal>

      {/* ------------------------------------------------------- savollar */}
      <Modal
        open={questionsFor !== null}
        title={`${questionsFor?.title ?? ""} — ${t("admin.quizzes.questions")}`}
        onClose={() => setQuestionsFor(null)}
        size="lg"
        footer={
          <>
            <input
              ref={excelRef}
              type="file"
              accept=".xlsx"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) uploadExcel.mutate(file);
                event.target.value = "";
              }}
            />
            <Button variant="outline" onClick={() => excelRef.current?.click()}>
              <Upload className="h-4 w-4" aria-hidden />
              {t("admin.quizzes.excel")}
            </Button>
            <Button onClick={() => setQuestionForm({ ...EMPTY_QUESTION })}>
              <Plus className="h-4 w-4" aria-hidden />
              {t("admin.quizzes.addQuestion")}
            </Button>
          </>
        }
      >
        {questions.isLoading ? (
          <Skeleton className="h-40" />
        ) : (questions.data?.length ?? 0) === 0 ? (
          <p className="rounded-md bg-[rgb(var(--surface-muted))] p-4 text-center text-sm text-[rgb(var(--text-muted))]">
            <FileQuestion className="mx-auto mb-2 h-6 w-6" aria-hidden />
            {t("admin.quizzes.noQuestions")}
          </p>
        ) : (
          <ol className="space-y-2">
            {questions.data?.map((row, index) => (
              <li key={row.id} className="rounded-md border border-[rgb(var(--border))] p-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-medium">
                    {index + 1}. {row.question_text}
                  </p>
                  <div className="flex shrink-0 gap-1">
                    <button
                      type="button"
                      onClick={() => setQuestionForm(row)}
                      className="rounded p-1 text-[rgb(var(--text-muted))] hover:text-brand-600"
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden />
                    </button>
                    <button
                      type="button"
                      onClick={() => removeQuestion.mutate(row.id)}
                      className="rounded p-1 text-[rgb(var(--text-muted))] hover:text-red-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden />
                    </button>
                  </div>
                </div>
                <p className="mt-1 text-xs text-emerald-700">
                  {t("admin.quizzes.correct")}: {row.correct_answer}
                </p>
              </li>
            ))}
          </ol>
        )}
      </Modal>

      {/* --------------------------------------------------- savol formasi */}
      <Modal
        open={questionForm !== null}
        title={questionForm?.id ? t("admin.quizzes.editQuestion") : t("admin.quizzes.addQuestion")}
        onClose={() => setQuestionForm(null)}
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={() => setQuestionForm(null)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={saveQuestion.isPending}
              onClick={() => questionForm && saveQuestion.mutate(questionForm)}
            >
              {t("common.save")}
            </Button>
          </>
        }
      >
        {questionForm && (
          <div className="space-y-4">
            <Field label={t("admin.quizzes.questionText")} required>
              <textarea
                className={textareaClass}
                value={questionForm.question_text ?? ""}
                onChange={(event) =>
                  setQuestionForm({ ...questionForm, question_text: event.target.value })
                }
              />
            </Field>
            {(["a", "b", "c", "d"] as const).map((letter) => (
              <Field key={letter} label={`${letter.toUpperCase()}`} required>
                <input
                  className={inputClass}
                  value={(questionForm as never)[`option_${letter}`] ?? ""}
                  onChange={(event) =>
                    setQuestionForm({ ...questionForm, [`option_${letter}`]: event.target.value })
                  }
                />
              </Field>
            ))}
            <Field label={t("admin.quizzes.correct")} required>
              <select
                className={inputClass}
                value={questionForm.correct_answer ?? "A"}
                onChange={(event) =>
                  setQuestionForm({ ...questionForm, correct_answer: event.target.value })
                }
              >
                {["A", "B", "C", "D"].map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </Field>
          </div>
        )}
      </Modal>
    </div>
  );
}
