/**
 * Tadbirga ro'yxatdan o'tish sozlamalari va savollar muharriri (Google Forms uslubida).
 */
import {
  AlignLeft,
  ArrowDown,
  ArrowUp,
  Calendar,
  CheckSquare,
  CircleDot,
  Copy,
  ExternalLink,
  Hash,
  ListChecks,
  Mail,
  Phone,
  Plus,
  Save,
  Send,
  Trash2,
  Type,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState, type ComponentType } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { inputClass, textareaClass } from "@/components/ui/Field";
import { Switch } from "@/components/ui/Switch";
import { newQuestionId, parseUtc } from "@/lib/eventReg";
import { cn } from "@/lib/utils";
import type { QuestionType, RegFormAdmin, RegFormSettings, RegQuestion } from "@/types/eventReg";
import { BadgeLayoutPicker } from "@/components/admin/BadgeLayoutPicker";

const TYPES: { type: QuestionType; icon: ComponentType<{ className?: string }> }[] = [
  { type: "short", icon: Type },
  { type: "long", icon: AlignLeft },
  { type: "single", icon: CircleDot },
  { type: "multiple", icon: CheckSquare },
  { type: "dropdown", icon: ListChecks },
  { type: "number", icon: Hash },
  { type: "date", icon: Calendar },
  { type: "email", icon: Mail },
  { type: "phone", icon: Phone },
];
const CHOICE: QuestionType[] = ["single", "multiple", "dropdown"];

/** UTC qatorni `datetime-local` maydon qiymatiga aylantirish */
function toLocalInput(value: string | null): string {
  if (!value) return "";
  const date = parseUtc(value);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function fromAdmin(data: RegFormAdmin): RegFormSettings {
  return {
    is_open: data.is_open,
    mode: data.mode,
    intro: data.intro,
    deadline: data.deadline,
    capacity: data.capacity,
    auto_approve: data.auto_approve,
    badge_enabled: data.badge_enabled,
    badge_date: data.badge_date,
    badge_layout: data.badge_layout ?? "fold",
    questions: data.questions,
  };
}

export function RegFormBuilder({
  data,
  saving,
  error,
  savedAt,
  onSave,
}: {
  data: RegFormAdmin;
  saving: boolean;
  error: string | null;
  savedAt: number | null;
  onSave: (settings: RegFormSettings) => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState<RegFormSettings>(() => fromAdmin(data));
  const [deadlineInput, setDeadlineInput] = useState(() => toLocalInput(data.deadline));
  const [localError, setLocalError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setForm(fromAdmin(data));
    setDeadlineInput(toLocalInput(data.deadline));
  }, [data]);

  const dirty = useMemo(
    () =>
      JSON.stringify({ ...form, deadline: deadlineInput }) !==
      JSON.stringify({ ...fromAdmin(data), deadline: toLocalInput(data.deadline) }),
    [form, deadlineInput, data],
  );

  const editable = data.can_edit;
  const publicUrl = `${window.location.origin}/events/${data.event.id}/register`;

  const update = (patch: Partial<RegFormSettings>) => setForm((current) => ({ ...current, ...patch }));
  const updateQuestion = (index: number, patch: Partial<RegQuestion>) =>
    setForm((current) => ({
      ...current,
      questions: current.questions.map((question, i) => (i === index ? { ...question, ...patch } : question)),
    }));
  const move = (index: number, delta: number) =>
    setForm((current) => {
      const list = [...current.questions];
      const target = index + delta;
      if (target < 0 || target >= list.length) return current;
      [list[index], list[target]] = [list[target], list[index]];
      return { ...current, questions: list };
    });
  const addQuestion = () =>
    setForm((current) => ({
      ...current,
      mode: "form",
      questions: [
        ...current.questions,
        { id: newQuestionId(), type: "short", label: "", help: null, required: false, options: [] },
      ],
    }));

  const save = () => {
    setLocalError(null);
    const questions = form.mode === "form" ? form.questions : [];
    if (form.mode === "form" && questions.length === 0) {
      setLocalError(t("eventRegAdmin.needQuestion"));
      return;
    }
    for (const [index, question] of questions.entries()) {
      if (!question.label.trim()) {
        setLocalError(t("eventRegAdmin.needLabel", { n: index + 1 }));
        return;
      }
      if (CHOICE.includes(question.type) && question.options.filter((option) => option.trim()).length < 2) {
        setLocalError(t("eventRegAdmin.needOptions", { label: question.label }));
        return;
      }
    }
    onSave({
      ...form,
      questions: questions.map((question) => ({
        ...question,
        label: question.label.trim(),
        help: question.help?.trim() || null,
        options: CHOICE.includes(question.type) ? question.options.map((option) => option.trim()).filter(Boolean) : [],
      })),
      deadline: deadlineInput ? new Date(deadlineInput).toISOString() : null,
      capacity: form.capacity && form.capacity > 0 ? form.capacity : null,
      intro: form.intro?.trim() || null,
      badge_date: form.badge_date?.trim() || null,
    });
  };

  return (
    <fieldset disabled={!editable} className="space-y-4">
      {!editable && (
        <p className="rounded-lg bg-[rgb(var(--surface-muted))] px-4 py-3 text-sm text-[rgb(var(--text-muted))]">
          {t("eventRegAdmin.readOnly")}
        </p>
      )}

      {/* Holat va havola */}
      <section className="surface space-y-4 rounded-xl p-5">
        <Switch
          checked={form.is_open}
          onChange={(value) => update({ is_open: value })}
          label={t("eventRegAdmin.isOpen")}
          description={t("eventRegAdmin.isOpenHint")}
        />
        <div className="flex flex-wrap items-center gap-2 rounded-lg bg-[rgb(var(--surface-muted))] px-3 py-2 text-sm">
          <span className="min-w-0 flex-1 truncate font-mono text-xs">{publicUrl}</span>
          <button
            type="button"
            onClick={() => {
              void navigator.clipboard?.writeText(publicUrl);
              setCopied(true);
              window.setTimeout(() => setCopied(false), 1800);
            }}
            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-semibold text-brand-600 hover:bg-brand-50"
          >
            <Copy className="h-3.5 w-3.5" aria-hidden />
            {copied ? t("eventReg.copied") : t("eventReg.copy")}
          </button>
          <a
            href={publicUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-semibold text-brand-600 hover:bg-brand-50"
          >
            <ExternalLink className="h-3.5 w-3.5" aria-hidden />
            {t("eventRegAdmin.preview")}
          </a>
        </div>
      </section>

      {/* Turi */}
      <section className="surface rounded-xl p-5">
        <h3 className="text-sm font-bold">{t("eventRegAdmin.modeTitle")}</h3>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          {(["direct", "form"] as const).map((mode) => (
            <button
              key={mode}
              type="button"
              onClick={() => update({ mode })}
              aria-pressed={form.mode === mode}
              className={cn(
                "rounded-xl border-2 p-4 text-left transition-colors",
                form.mode === mode ? "border-brand-600 bg-brand-50" : "border-[rgb(var(--border))] hover:border-brand-300",
              )}
            >
              <span className="flex items-center gap-2 font-semibold">
                {mode === "direct" ? <Send className="h-4 w-4 text-brand-600" aria-hidden /> : <ListChecks className="h-4 w-4 text-brand-600" aria-hidden />}
                {t(`eventRegAdmin.mode.${mode}`)}
              </span>
              <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">{t(`eventRegAdmin.modeHint.${mode}`)}</span>
            </button>
          ))}
        </div>
        <p className="mt-3 text-xs text-[rgb(var(--text-muted))]">{t("eventRegAdmin.fixedFields")}</p>
      </section>

      {/* Asosiy sozlamalar */}
      <section className="surface grid gap-4 rounded-xl p-5 sm:grid-cols-2">
        <label className="block sm:col-span-2">
          <span className="mb-1.5 block text-sm font-medium">{t("eventRegAdmin.intro")}</span>
          <textarea
            className={textareaClass}
            value={form.intro ?? ""}
            maxLength={3000}
            placeholder={t("eventRegAdmin.introPh")}
            onChange={(event) => update({ intro: event.target.value })}
          />
        </label>
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">{t("eventRegAdmin.deadline")}</span>
          <input type="datetime-local" className={inputClass} value={deadlineInput} onChange={(event) => setDeadlineInput(event.target.value)} />
          <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">{t("eventRegAdmin.deadlineHint")}</span>
        </label>
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">{t("eventRegAdmin.capacity")}</span>
          <input
            type="number"
            min={1}
            className={inputClass}
            value={form.capacity ?? ""}
            placeholder={t("eventRegAdmin.unlimited")}
            onChange={(event) => update({ capacity: event.target.value ? Number(event.target.value) : null })}
          />
          <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">{t("eventRegAdmin.capacityHint")}</span>
        </label>
        <div className="space-y-4 sm:col-span-2">
          <Switch
            checked={form.auto_approve}
            onChange={(value) => update({ auto_approve: value })}
            label={t("eventRegAdmin.autoApprove")}
            description={t("eventRegAdmin.autoApproveHint")}
          />
          <Switch
            checked={form.badge_enabled}
            onChange={(value) => update({ badge_enabled: value })}
            label={t("eventRegAdmin.badgeEnabled")}
            description={t("eventRegAdmin.badgeEnabledHint")}
          />
        </div>
        {form.badge_enabled && (
          <label className="block sm:col-span-2">
            <span className="mb-1.5 block text-sm font-medium">{t("eventRegAdmin.badgeDate")}</span>
            <input
              className={inputClass}
              value={form.badge_date ?? ""}
              maxLength={64}
              placeholder={data.event.date_text}
              onChange={(event) => update({ badge_date: event.target.value })}
            />
            <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">
              {t("eventRegAdmin.badgeDateHint", { date: data.event.date_text })}
            </span>
          </label>
        )}
        {form.badge_enabled && (
          <div className="sm:col-span-2">
            <span className="mb-1.5 block text-sm font-medium">{t("badgeLayout.label")}</span>
            <BadgeLayoutPicker value={form.badge_layout} onChange={(value) => update({ badge_layout: value })} />
            <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">{t("badgeLayout.settingHint")}</span>
          </div>
        )}
      </section>

      {/* Savollar */}
      {form.mode === "form" && (
        <section className="space-y-3">
          <h3 className="px-1 text-sm font-bold">{t("eventRegAdmin.questions")}</h3>
          {form.questions.map((question, index) => {
            const choice = CHOICE.includes(question.type);
            return (
              <div key={question.id} className="surface rounded-xl border-l-4 border-brand-600 p-4 sm:p-5">
                <div className="flex flex-col gap-3 sm:flex-row">
                  <input
                    className={cn(inputClass, "flex-1 font-medium")}
                    value={question.label}
                    maxLength={300}
                    placeholder={t("eventRegAdmin.questionPh", { n: index + 1 })}
                    onChange={(event) => updateQuestion(index, { label: event.target.value })}
                  />
                  <select
                    className={cn(inputClass, "sm:w-56")}
                    value={question.type}
                    onChange={(event) => {
                      const type = event.target.value as QuestionType;
                      updateQuestion(index, {
                        type,
                        options: CHOICE.includes(type) && question.options.length < 2 ? ["", ""] : question.options,
                      });
                    }}
                  >
                    {TYPES.map((item) => (
                      <option key={item.type} value={item.type}>
                        {t(`eventRegAdmin.types.${item.type}`)}
                      </option>
                    ))}
                  </select>
                </div>
                <input
                  className={cn(inputClass, "mt-2 h-9 text-xs")}
                  value={question.help ?? ""}
                  maxLength={500}
                  placeholder={t("eventRegAdmin.helpPh")}
                  onChange={(event) => updateQuestion(index, { help: event.target.value })}
                />

                {choice && (
                  <div className="mt-3 space-y-2">
                    {question.options.map((option, optionIndex) => (
                      <div key={optionIndex} className="flex items-center gap-2">
                        {question.type === "multiple" ? (
                          <CheckSquare className="h-4 w-4 shrink-0 text-[rgb(var(--text-muted))]" aria-hidden />
                        ) : (
                          <CircleDot className="h-4 w-4 shrink-0 text-[rgb(var(--text-muted))]" aria-hidden />
                        )}
                        <input
                          className={cn(inputClass, "h-9")}
                          value={option}
                          maxLength={200}
                          placeholder={t("eventRegAdmin.optionPh", { n: optionIndex + 1 })}
                          onChange={(event) =>
                            updateQuestion(index, {
                              options: question.options.map((item, i) => (i === optionIndex ? event.target.value : item)),
                            })
                          }
                        />
                        <button
                          type="button"
                          onClick={() => updateQuestion(index, { options: question.options.filter((_, i) => i !== optionIndex) })}
                          className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                          aria-label={t("common.delete")}
                        >
                          <X className="h-4 w-4" aria-hidden />
                        </button>
                      </div>
                    ))}
                    {question.options.length < 30 && (
                      <button
                        type="button"
                        onClick={() => updateQuestion(index, { options: [...question.options, ""] })}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 hover:underline"
                      >
                        <Plus className="h-3.5 w-3.5" aria-hidden />
                        {t("eventRegAdmin.addOption")}
                      </button>
                    )}
                  </div>
                )}

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[rgb(var(--border))] pt-3">
                  <Switch
                    checked={question.required}
                    onChange={(value) => updateQuestion(index, { required: value })}
                    label={t("eventRegAdmin.required")}
                    className="w-auto gap-3"
                  />
                  <div className="flex items-center gap-1">
                    <button type="button" onClick={() => move(index, -1)} disabled={index === 0} className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))] disabled:opacity-30" aria-label={t("eventRegAdmin.up")}>
                      <ArrowUp className="h-4 w-4" aria-hidden />
                    </button>
                    <button type="button" onClick={() => move(index, 1)} disabled={index === form.questions.length - 1} className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))] disabled:opacity-30" aria-label={t("eventRegAdmin.down")}>
                      <ArrowDown className="h-4 w-4" aria-hidden />
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setForm((current) => {
                          const list = [...current.questions];
                          list.splice(index + 1, 0, { ...question, id: newQuestionId(), options: [...question.options] });
                          return { ...current, questions: list };
                        })
                      }
                      className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))]"
                      aria-label={t("eventRegAdmin.duplicate")}
                      title={t("eventRegAdmin.duplicate")}
                    >
                      <Copy className="h-4 w-4" aria-hidden />
                    </button>
                    <button
                      type="button"
                      onClick={() => setForm((current) => ({ ...current, questions: current.questions.filter((_, i) => i !== index) }))}
                      className="rounded p-1.5 text-red-600 hover:bg-red-50"
                      aria-label={t("common.delete")}
                      title={t("common.delete")}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
          <button
            type="button"
            onClick={addQuestion}
            className="flex w-full items-center justify-center gap-2 rounded-xl border-2 border-dashed border-brand-200 py-4 text-sm font-semibold text-brand-600 transition-colors hover:border-brand-400 hover:bg-brand-50"
          >
            <Plus className="h-4 w-4" aria-hidden />
            {t("eventRegAdmin.addQuestion")}
          </button>
        </section>
      )}

      {(localError || error) && <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{localError ?? error}</p>}

      {editable && (
        <div className="sticky bottom-3 z-10 flex items-center justify-between gap-3 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] px-4 py-3 shadow-pop">
          <span className="text-xs text-[rgb(var(--text-muted))]">
            {dirty ? t("eventRegAdmin.unsaved") : savedAt ? t("eventRegAdmin.saved") : ""}
          </span>
          <Button onClick={save} loading={saving} disabled={!dirty && data.exists}>
            <Save className="h-4 w-4" aria-hidden />
            {data.exists ? t("common.save") : t("eventRegAdmin.create")}
          </Button>
        </div>
      )}
    </fieldset>
  );
}
