/**
 * Tadbirga volontyor sifatida ro'yxatdan o'tish — saytga kirmasdan ham.
 *
 * Shaxsiy ma'lumotlar + (agar sozlangan bo'lsa) Google Forms uslubidagi savollar.
 * Yuborilgach ariza raqami beriladi: u va telefon orqali holat tekshiriladi,
 * tasdiqlangach bedjik yuklab olinadi.
 */
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  BadgeCheck,
  CalendarDays,
  CheckCircle2,
  Clock,
  Copy,
  Download,
  IdCard,
  Info,
  Loader2,
  Lock,
  MapPin,
  Send,
  Users,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { inputClass, textareaClass } from "@/components/ui/Field";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Skeleton } from "@/components/ui/Skeleton";
import { useRegions } from "@/hooks/useSite";
import { blobErrorMessage, errorMessage, eventRegApi } from "@/lib/api";
import { badgeNamePreview, parseUtc, rememberApplication } from "@/lib/eventReg";
import { cn, formatDateTime, mediaUrl } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { RegApplyResult, RegQuestion } from "@/types/eventReg";

type Answers = Record<string, string | string[]>;

function splitName(fullName: string | null | undefined) {
  const parts = (fullName ?? "").trim().split(/\s+/).filter(Boolean);
  return { last: parts[0] ?? "", first: parts[1] ?? "", middle: parts.slice(2).join(" ") };
}

export default function EventRegisterPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const { id } = useParams();
  const eventId = Number(id);
  const user = useAuthStore((state) => state.user);
  const regions = useRegions();

  const form = useQuery({
    queryKey: ["event-reg-form", eventId, lang],
    queryFn: () => eventRegApi.form(eventId, lang),
    enabled: Number.isFinite(eventId),
  });

  const [person, setPerson] = useState({ last: "", first: "", middle: "", phone: "+998 ", region: "" });
  const [answers, setAnswers] = useState<Answers>({});
  const [consent, setConsent] = useState(false);
  const [remember, setRemember] = useState(true);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [result, setResult] = useState<RegApplyResult | null>(null);
  const [copied, setCopied] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);

  // Kabinetga kirgan bo'lsa — ma'lumotlar oldindan to'ldiriladi
  useEffect(() => {
    if (!user) return;
    const name = splitName(user.full_name);
    setPerson((current) => ({
      last: current.last || name.last,
      first: current.first || name.first,
      middle: current.middle || name.middle,
      phone: current.phone.replace(/\D/g, "").length > 3 ? current.phone : user.phone || current.phone,
      region: current.region || (user.district && user.district !== "00" ? user.district : ""),
    }));
  }, [user]);

  const data = form.data;
  const questions = useMemo(() => data?.questions ?? [], [data]);
  const preview = badgeNamePreview(person.last, person.first, person.middle);

  const setAnswer = (question: RegQuestion, value: string | string[]) => {
    setAnswers((current) => ({ ...current, [question.id]: value }));
    setErrors((current) => {
      const next = { ...current };
      delete next[question.id];
      return next;
    });
  };

  const validate = (): Record<string, string> => {
    const next: Record<string, string> = {};
    const nameRe = /^[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳʻʼ'`‘’\- ]+$/;
    if (person.first.trim().length < 2) next.first = t("eventReg.errFirst");
    else if (!nameRe.test(person.first.trim())) next.first = t("eventReg.errLetters");
    if (person.last.trim() && !nameRe.test(person.last.trim())) next.last = t("eventReg.errLetters");
    if (person.middle.trim() && !nameRe.test(person.middle.trim())) next.middle = t("eventReg.errLetters");
    if (!person.last.trim() && !person.middle.trim()) next.middle = t("eventReg.errSurnameOrPatronymic");
    const digits = person.phone.replace(/\D/g, "");
    if (digits.length < 9 || (digits.startsWith("998") && digits.length < 12)) next.phone = t("eventReg.errPhone");
    if (!person.region) next.region = t("eventReg.errRegion");
    for (const question of questions) {
      const value = answers[question.id];
      const empty = Array.isArray(value) ? value.length === 0 : !String(value ?? "").trim();
      if (question.required && empty) {
        next[question.id] = t("eventReg.errRequired");
        continue;
      }
      if (empty) continue;
      const text = String(value);
      if (question.type === "email" && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(text)) next[question.id] = t("eventReg.errEmail");
      if (question.type === "number" && Number.isNaN(Number(text.replace(",", ".")))) next[question.id] = t("eventReg.errNumber");
      if (question.type === "phone" && text.replace(/\D/g, "").length < 9) next[question.id] = t("eventReg.errPhone");
    }
    if (!consent) next.consent = t("eventReg.errConsent");
    return next;
  };

  const submit = useMutation({
    mutationFn: () =>
      eventRegApi.apply(eventId, {
        last_name: person.last.trim() || null,
        first_name: person.first.trim(),
        middle_name: person.middle.trim() || null,
        phone: person.phone.trim(),
        region_code: person.region,
        answers,
        consent,
      }),
    onSuccess: (response) => {
      setResult(response);
      if (remember) {
        rememberApplication({ code: response.code, phone: person.phone.trim(), eventTitle: data?.event.title ?? null });
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
    },
    onError: (error) => setServerError(errorMessage(error)),
  });

  const onSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    setServerError(null);
    const found = validate();
    setErrors(found);
    const first = Object.keys(found)[0];
    if (first) {
      const node = formRef.current?.querySelector<HTMLElement>(`[data-field="${first}"]`);
      node?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    submit.mutate();
  };

  const downloadBadge = async () => {
    if (!result) return;
    setDownloading(true);
    try {
      await eventRegApi.publicBadge(result.code, person.phone.trim(), `bedjik-${result.badge_id ?? result.code}.pdf`);
    } catch (error) {
      setServerError(await blobErrorMessage(error));
    } finally {
      setDownloading(false);
    }
  };

  // ------------------------------------------------------------------ holatlar
  if (form.isLoading) {
    return (
      <Container className="max-w-3xl py-10">
        <Skeleton className="h-56" />
        <Skeleton className="mt-4 h-96" />
      </Container>
    );
  }
  if (form.isError || !data) {
    return (
      <Container className="max-w-3xl py-16 text-center">
        <p className="text-sm text-[rgb(var(--text-muted))]">{errorMessage(form.error, t("eventReg.notFound"))}</p>
        <Link to="/events" className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-brand-600">
          <ArrowLeft className="h-4 w-4" aria-hidden />
          {t("eventReg.backToEvents")}
        </Link>
      </Container>
    );
  }

  const event = data.event;
  const cover = mediaUrl(event.cover);

  const header = (
    <section className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-brand-800 via-brand-700 to-brand-500 text-white shadow-pop">
      {cover && <img src={cover} alt="" className="absolute inset-0 h-full w-full object-cover opacity-25" />}
      <div className="absolute inset-0 bg-gradient-to-t from-brand-900/80 to-transparent" aria-hidden />
      <div className="relative p-6 sm:p-8">
        <Link to="/events" className="inline-flex items-center gap-1.5 text-xs font-semibold text-white/75 hover:text-white">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
          {t("eventReg.backToEvents")}
        </Link>
        <p className="mt-4 inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-bold uppercase tracking-wider">
          <IdCard className="h-3.5 w-3.5" aria-hidden />
          {t("eventReg.kicker")}
        </p>
        <h1 className="mt-3 font-display text-2xl font-extrabold leading-tight sm:text-3xl">{event.title}</h1>
        <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm text-white/85">
          <span className="inline-flex items-center gap-1.5">
            <CalendarDays className="h-4 w-4" aria-hidden />
            {event.date_text}
          </span>
          {event.location && (
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-4 w-4" aria-hidden />
              {event.location}
            </span>
          )}
        </div>
        {data.is_open && (
          <div className="mt-5 flex flex-wrap gap-2 text-xs font-semibold">
            <span className="rounded-full bg-emerald-400/90 px-3 py-1 text-emerald-950">{t("eventReg.open")}</span>
            {data.spots_left !== null && (
              <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-3 py-1">
                <Users className="h-3.5 w-3.5" aria-hidden />
                {t("eventReg.spotsLeft", { count: data.spots_left })}
              </span>
            )}
            {data.deadline && (
              <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-3 py-1">
                <Clock className="h-3.5 w-3.5" aria-hidden />
                {t("eventReg.until", { date: formatDateTime(parseUtc(data.deadline), lang) })}
              </span>
            )}
          </div>
        )}
      </div>
    </section>
  );

  // ------------------------------------------------------------- muvaffaqiyat
  if (result) {
    const approved = result.status === "approved";
    return (
      <Container className="max-w-3xl space-y-6 py-8 sm:py-10">
        {header}
        <section className="surface animate-fade-up rounded-2xl p-6 text-center sm:p-10">
          <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-50">
            <CheckCircle2 className="h-9 w-9 text-emerald-600" aria-hidden />
          </span>
          <h2 className="mt-4 font-display text-xl font-extrabold sm:text-2xl">
            {approved ? t("eventReg.doneApprovedTitle") : t("eventReg.doneTitle")}
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm text-[rgb(var(--text-muted))]">{result.detail}</p>

          <div className="mx-auto mt-6 max-w-sm rounded-xl border-2 border-dashed border-brand-200 bg-brand-50 p-5">
            <p className="text-xs font-semibold uppercase tracking-widest text-brand-700">{t("eventReg.yourCode")}</p>
            <p className="mt-1 font-mono text-3xl font-extrabold tracking-[0.3em] text-brand-800">{result.code}</p>
            <button
              type="button"
              onClick={() => {
                void navigator.clipboard?.writeText(result.code);
                setCopied(true);
                window.setTimeout(() => setCopied(false), 2000);
              }}
              className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline"
            >
              <Copy className="h-3.5 w-3.5" aria-hidden />
              {copied ? t("eventReg.copied") : t("eventReg.copy")}
            </button>
            <p className="mt-3 text-xs leading-relaxed text-brand-800/80">{t("eventReg.codeHint")}</p>
          </div>

          {serverError && <p className="mx-auto mt-4 max-w-md rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{serverError}</p>}

          <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
            {approved && data.badge_enabled && (
              <Button size="lg" onClick={() => void downloadBadge()} loading={downloading}>
                <Download className="h-4 w-4" aria-hidden />
                {t("eventReg.downloadBadge")}
              </Button>
            )}
            <Link
              to={`/events/status?code=${result.code}`}
              className="inline-flex h-12 items-center justify-center gap-2 rounded-md border border-[rgb(var(--border))] px-6 text-sm font-semibold hover:border-brand-600 hover:text-brand-600"
            >
              <BadgeCheck className="h-4 w-4" aria-hidden />
              {t("eventReg.checkStatus")}
            </Link>
          </div>
        </section>
      </Container>
    );
  }

  // ------------------------------------------------------------------ yopiq
  if (!data.is_open) {
    const reason = data.closed_reason ?? "closed";
    return (
      <Container className="max-w-3xl space-y-6 py-8 sm:py-10">
        {header}
        <section className="surface rounded-2xl p-8 text-center">
          <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-[rgb(var(--surface-muted))]">
            <Lock className="h-7 w-7 text-[rgb(var(--text-muted))]" aria-hidden />
          </span>
          <h2 className="mt-4 font-display text-lg font-bold">{t(`eventReg.closed.${reason}`)}</h2>
          <p className="mt-2 text-sm text-[rgb(var(--text-muted))]">{t("eventReg.closedHint")}</p>
          <Link
            to="/events/status"
            className="mt-5 inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white hover:bg-brand-700"
          >
            <BadgeCheck className="h-4 w-4" aria-hidden />
            {t("eventReg.checkStatus")}
          </Link>
        </section>
      </Container>
    );
  }

  // ------------------------------------------------------------------ forma
  const fieldError = (key: string) =>
    errors[key] ? <p className="mt-1.5 text-xs font-medium text-red-600">{errors[key]}</p> : null;
  const box = (key: string) =>
    cn(
      "surface rounded-2xl border p-5 transition-colors sm:p-6",
      errors[key] ? "border-red-300 ring-1 ring-red-200" : "border-transparent",
    );

  return (
    <Container className="max-w-3xl space-y-5 py-8 sm:py-10">
      {header}

      {data.intro && (
        <section className="surface whitespace-pre-line rounded-2xl border-l-4 border-brand-600 p-5 text-sm leading-relaxed sm:p-6">
          {data.intro}
        </section>
      )}

      <form ref={formRef} onSubmit={onSubmit} noValidate className="space-y-4">
        {/* Shaxsiy ma'lumotlar */}
        <section className="surface rounded-2xl p-5 sm:p-6">
          <h2 className="font-display text-base font-bold">{t("eventReg.personal")}</h2>
          <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">
            {user ? t("eventReg.prefilled") : t("eventReg.noAccountNeeded")}
          </p>

          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            <div data-field="last">
              <label className="mb-1.5 block text-sm font-medium" htmlFor="reg-last">
                {t("eventReg.lastName")}
              </label>
              <input
                id="reg-last"
                className={cn(inputClass, errors.last && "border-red-400")}
                value={person.last}
                autoComplete="family-name"
                maxLength={60}
                onChange={(event) => setPerson({ ...person, last: event.target.value })}
              />
              {fieldError("last") ?? <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{t("eventReg.lastNameHint")}</p>}
            </div>
            <div data-field="first">
              <label className="mb-1.5 block text-sm font-medium" htmlFor="reg-first">
                {t("eventReg.firstName")} <span className="text-red-500">*</span>
              </label>
              <input
                id="reg-first"
                className={cn(inputClass, errors.first && "border-red-400")}
                value={person.first}
                autoComplete="given-name"
                maxLength={60}
                onChange={(event) => setPerson({ ...person, first: event.target.value })}
              />
              {fieldError("first")}
            </div>
            <div data-field="middle">
              <label className="mb-1.5 block text-sm font-medium" htmlFor="reg-middle">
                {t("eventReg.middleName")} {!person.last.trim() && <span className="text-red-500">*</span>}
              </label>
              <input
                id="reg-middle"
                className={cn(inputClass, errors.middle && "border-red-400")}
                value={person.middle}
                maxLength={60}
                placeholder={t("eventReg.middlePh")}
                onChange={(event) => setPerson({ ...person, middle: event.target.value })}
              />
              {fieldError("middle")}
            </div>
            <div data-field="phone">
              <label className="mb-1.5 block text-sm font-medium" htmlFor="reg-phone">
                {t("eventReg.phone")} <span className="text-red-500">*</span>
              </label>
              <input
                id="reg-phone"
                className={cn(inputClass, errors.phone && "border-red-400")}
                value={person.phone}
                inputMode="tel"
                autoComplete="tel"
                onChange={(event) => setPerson({ ...person, phone: event.target.value })}
              />
              {fieldError("phone")}
            </div>
            <div data-field="region" className="sm:col-span-2">
              <label className="mb-1.5 block text-sm font-medium" htmlFor="reg-region">
                {t("eventReg.region")} <span className="text-red-500">*</span>
              </label>
              <select
                id="reg-region"
                className={cn(inputClass, errors.region && "border-red-400")}
                value={person.region}
                onChange={(event) => setPerson({ ...person, region: event.target.value })}
              >
                <option value="">{t("eventReg.regionPick")}</option>
                {(regions.data ?? []).map((region) => (
                  <option key={region.code} value={region.code}>
                    {region.name}
                  </option>
                ))}
              </select>
              {fieldError("region")}
            </div>
          </div>

          {/* Bedjikda qanday yozilishi */}
          {data.badge_enabled && (
            <div className="mt-5 flex items-center gap-3 rounded-xl bg-gradient-to-r from-brand-700 to-brand-500 px-4 py-3 text-white">
              <IdCard className="h-5 w-5 shrink-0 opacity-80" aria-hidden />
              <div className="min-w-0">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-white/70">{t("eventReg.badgePreview")}</p>
                <p className="truncate rounded-full bg-white px-3 py-1 font-display text-sm font-extrabold text-brand-900">
                  {preview || t("eventReg.badgePreviewEmpty")}
                </p>
              </div>
            </div>
          )}
        </section>

        {/* Savollar — Google Forms uslubida */}
        {questions.map((question) => (
          <section key={question.id} className={box(question.id)} data-field={question.id}>
            <p className="font-medium">
              {question.label} {question.required && <span className="text-red-500">*</span>}
            </p>
            {question.help && <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{question.help}</p>}
            <div className="mt-3">
              <QuestionInput question={question} value={answers[question.id]} onChange={(value) => setAnswer(question, value)} />
            </div>
            {fieldError(question.id)}
          </section>
        ))}

        <section className={box("consent")} data-field="consent">
          <label className="flex cursor-pointer items-start gap-3 text-sm">
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 accent-brand-600"
              checked={consent}
              onChange={(event) => {
                setConsent(event.target.checked);
                setErrors((current) => ({ ...current, consent: "" }));
              }}
            />
            <span>{t("eventReg.consent")}</span>
          </label>
          {errors.consent && fieldError("consent")}
          <label className="mt-3 flex cursor-pointer items-start gap-3 text-sm text-[rgb(var(--text-muted))]">
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 accent-brand-600"
              checked={remember}
              onChange={(event) => setRemember(event.target.checked)}
            />
            <span>{t("eventReg.remember")}</span>
          </label>
        </section>

        {serverError && (
          <p className="flex items-start gap-2 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">
            <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            {serverError}
          </p>
        )}

        <div className="flex flex-col-reverse items-stretch justify-between gap-3 sm:flex-row sm:items-center">
          <Link to="/events/status" className="text-center text-sm font-semibold text-brand-600 hover:underline">
            {t("eventReg.alreadyApplied")}
          </Link>
          <Button type="submit" size="lg" loading={submit.isPending}>
            {submit.isPending ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <Send className="h-4 w-4" aria-hidden />}
            {t("eventReg.submit")}
          </Button>
        </div>
      </form>
    </Container>
  );
}

function QuestionInput({
  question,
  value,
  onChange,
}: {
  question: RegQuestion;
  value: string | string[] | undefined;
  onChange: (value: string | string[]) => void;
}) {
  const { t } = useTranslation();
  const text = typeof value === "string" ? value : "";

  switch (question.type) {
    case "long":
      return (
        <textarea className={textareaClass} value={text} maxLength={3000} onChange={(event) => onChange(event.target.value)} />
      );
    case "single":
      return (
        <div className="space-y-2">
          {question.options.map((option) => (
            <label
              key={option}
              className={cn(
                "flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2.5 text-sm transition-colors",
                text === option ? "border-brand-600 bg-brand-50" : "border-[rgb(var(--border))] hover:border-brand-300",
              )}
            >
              <input
                type="radio"
                className="h-4 w-4 accent-brand-600"
                name={question.id}
                checked={text === option}
                onChange={() => onChange(option)}
              />
              {option}
            </label>
          ))}
        </div>
      );
    case "multiple": {
      const list = Array.isArray(value) ? value : [];
      return (
        <div className="space-y-2">
          {question.options.map((option) => {
            const checked = list.includes(option);
            return (
              <label
                key={option}
                className={cn(
                  "flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2.5 text-sm transition-colors",
                  checked ? "border-brand-600 bg-brand-50" : "border-[rgb(var(--border))] hover:border-brand-300",
                )}
              >
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-brand-600"
                  checked={checked}
                  onChange={() => onChange(checked ? list.filter((item) => item !== option) : [...list, option])}
                />
                {option}
              </label>
            );
          })}
        </div>
      );
    }
    case "dropdown":
      return (
        <select className={inputClass} value={text} onChange={(event) => onChange(event.target.value)}>
          <option value="">{t("eventReg.choose")}</option>
          {question.options.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
      );
    case "number":
      return <input className={inputClass} inputMode="decimal" value={text} onChange={(event) => onChange(event.target.value)} />;
    case "date":
      return <input className={inputClass} type="date" value={text} onChange={(event) => onChange(event.target.value)} />;
    case "email":
      return <input className={inputClass} type="email" value={text} onChange={(event) => onChange(event.target.value)} />;
    case "phone":
      return (
        <input className={inputClass} inputMode="tel" placeholder="+998" value={text} onChange={(event) => onChange(event.target.value)} />
      );
    default:
      return <input className={inputClass} value={text} maxLength={300} onChange={(event) => onChange(event.target.value)} />;
  }
}
