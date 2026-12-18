/**
 * HR'ning oylik kadrlar hisoboti: kadr o'zgarishlari avtomatik to'ldiriladi
 * (kim kimni almashtirgani), HR izoh yozib yuboradi. Respublika HR va bosh
 * administrator — «Kelgan hisobotlar» bo'limida ko'rib chiqadi.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, FileText, Inbox, RotateCcw, Send, UserRoundCog } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, hrApi } from "@/lib/api";
import { cn, formatDateTime, mediaUrl } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { HrChange, HrReportItem, HrReportStats } from "@/types/hr";

import { ProposalsTab } from "./HrProposals";

const STATUS_TONE: Record<string, string> = {
  submitted: "bg-sky-50 text-sky-700 ring-sky-200",
  accepted: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  returned: "bg-amber-50 text-amber-800 ring-amber-200",
};

export default function HrReportsPage() {
  const { t } = useTranslation();
  const role = useAuthStore((s) => s.user?.role);
  const [params, setParams] = useSearchParams();
  const canReview = role === "hr_head" || role === "debugger";
  const isAuthor = role === "hr_head" || role === "hr";
  const raw = params.get("tab");
  const tab = raw === "proposals" ? "proposals" : raw === "inbox" && canReview ? "inbox" : isAuthor ? "mine" : "inbox";
  const tabs = [...(isAuthor ? (["mine"] as const) : []), "proposals" as const, ...(canReview ? (["inbox"] as const) : [])];

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="flex items-center gap-2 font-display text-2xl font-bold">
          <UserRoundCog className="h-6 w-6 text-brand-600" aria-hidden />
          {t("hrReport.title")}
        </h1>
        {tabs.length > 1 && (
          <div className="inline-flex overflow-hidden rounded-md border border-[rgb(var(--border))]">
            {tabs.map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => setParams({ tab: value })}
                className={cn("h-9 px-4 text-sm font-medium", tab === value ? "bg-brand-600 text-white" : "hover:bg-[rgb(var(--surface-muted))]")}
              >
                {t(`hrReport.tabs.${value}`)}
              </button>
            ))}
          </div>
        )}
      </header>
      {tab === "proposals" ? <ProposalsTab /> : tab === "mine" ? <Compose /> : <InboxList />}
    </div>
  );
}

// ------------------------------------------------------------------ yozish
function Compose() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const now = new Date();
  const [month, setMonth] = useState(`${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`);
  const [summary, setSummary] = useState("");
  const [challenges, setChallenges] = useState("");
  const [suggestions, setSuggestions] = useState("");
  const [attachment, setAttachment] = useState<string | null>(null);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const draft = useQuery({ queryKey: ["hr-report-draft", month], queryFn: () => hrApi.reportDraft(month) });
  const mine = useQuery({ queryKey: ["hr-reports-mine"], queryFn: hrApi.myReports });
  const existing = draft.data?.existing;
  const locked = existing?.status === "accepted";

  useEffect(() => {
    setSummary(existing?.summary ?? "");
    setChallenges(existing?.challenges ?? "");
    setSuggestions(existing?.suggestions ?? "");
    setAttachment(existing?.attachment ?? null);
    setMessage(null);
  }, [existing?.id, existing?.updated_at, month]); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = useMutation({
    mutationFn: () => hrApi.submitReport({ month, summary: summary.trim(), challenges: challenges.trim() || undefined, suggestions: suggestions.trim() || undefined, attachment }),
    onSuccess: () => {
      setMessage({ ok: true, text: t("hrReport.sent") });
      void queryClient.invalidateQueries({ queryKey: ["hr-report-draft"] });
      void queryClient.invalidateQueries({ queryKey: ["hr-reports-mine"] });
    },
    onError: (err) => setMessage({ ok: false, text: errorMessage(err) }),
  });

  return (
    <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
      <div className="space-y-5">
        <section className="space-y-4 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-5">
          <div className="flex flex-wrap items-center gap-3">
            <select className={cn(inputClass, "h-9 w-auto py-0 text-sm")} value={month} onChange={(e) => setMonth(e.target.value)}>
              {(draft.data?.months ?? [month]).map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
            <span className="text-sm text-[rgb(var(--text-muted))]">{draft.data?.scope_name}</span>
            {existing && (
              <span className={cn("ml-auto rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1", STATUS_TONE[existing.status])}>
                {t(`hrReport.status.${existing.status}`)}
              </span>
            )}
          </div>
          {existing?.status === "returned" && existing.review_comment && (
            <p className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">
              <b>{t("hrReport.returnedNote")}:</b> {existing.review_comment}
            </p>
          )}
          {draft.isLoading ? <Skeleton className="h-40 w-full" /> : draft.data && <AutoPart changes={draft.data.changes} stats={draft.data.stats} />}
        </section>

        <section className="space-y-4 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-5">
          <h2 className="font-display text-base font-bold">{t("hrReport.yourPart")}</h2>
          <Field label={t("hrReport.summary")} required hint={t("hrReport.summaryHint")}>
            <textarea className={textareaClass} rows={5} disabled={locked} value={summary} onChange={(e) => setSummary(e.target.value)} maxLength={8000} />
          </Field>
          <Field label={t("hrReport.challenges")}>
            <textarea className={textareaClass} rows={3} disabled={locked} value={challenges} onChange={(e) => setChallenges(e.target.value)} maxLength={4000} />
          </Field>
          <Field label={t("hrReport.suggestions")}>
            <textarea className={textareaClass} rows={3} disabled={locked} value={suggestions} onChange={(e) => setSuggestions(e.target.value)} maxLength={4000} />
          </Field>
          {!locked && (
            <Field label={t("hrReport.attachment")}>
              <FileUpload value={attachment} onChange={setAttachment} accept=".pdf,.doc,.docx,.xls,.xlsx,.jpg,.png" />
            </Field>
          )}
          {message && (
            <p className={cn("rounded-md px-3 py-2 text-sm", message.ok ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700")}>{message.text}</p>
          )}
          {locked ? (
            <p className="flex items-center gap-2 text-sm font-medium text-emerald-700">
              <CheckCircle2 className="h-4 w-4" aria-hidden />
              {t("hrReport.locked")}
            </p>
          ) : (
            <Button loading={submit.isPending} disabled={summary.trim().length < 10} onClick={() => submit.mutate()}>
              <Send className="h-4 w-4" aria-hidden />
              {existing ? t("hrReport.resend") : t("hrReport.send")}
            </Button>
          )}
        </section>
      </div>

      <aside className="space-y-3">
        <h2 className="font-display text-base font-bold">{t("hrReport.history")}</h2>
        {mine.data?.length === 0 && <p className="text-sm text-[rgb(var(--text-muted))]">{t("hrReport.none")}</p>}
        {mine.data?.map((row) => (
          <button
            key={row.id}
            type="button"
            onClick={() => setMonth(row.month)}
            className={cn("block w-full rounded-lg border px-4 py-3 text-left transition hover:border-brand-500", row.month === month ? "border-brand-500 bg-brand-50/40" : "border-[rgb(var(--border))] bg-[rgb(var(--surface))]")}
          >
            <span className="flex items-center justify-between gap-2">
              <span className="font-semibold">{row.month}</span>
              <span className={cn("rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1", STATUS_TONE[row.status])}>{t(`hrReport.status.${row.status}`)}</span>
            </span>
            <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">
              {t("hrReport.changesN", { count: row.changes.length })} · {t("hrReport.warningsN", { count: row.stats.warnings ?? 0 })}
            </span>
          </button>
        ))}
      </aside>
    </div>
  );
}

function StatBox({ label, value, tone }: { label: string; value: number; tone: string }) {
  return (
    <div className={cn("rounded-lg px-3 py-2", tone)}>
      <p className="font-display text-xl font-bold">{value}</p>
      <p className="text-[11px] leading-tight">{label}</p>
    </div>
  );
}

export function AutoPart({ changes, stats }: { changes: HrChange[]; stats: HrReportStats }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-[rgb(var(--text-muted))]">{t("hrReport.auto")}</p>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <StatBox label={t("hrReport.stats.replaced")} value={stats.replaced} tone="bg-brand-50 text-brand-800" />
        <StatBox label={t("hrReport.stats.demoted")} value={stats.demoted} tone="bg-red-50 text-red-700" />
        <StatBox label={t("hrReport.stats.restored")} value={stats.restored + stats.appointed} tone="bg-emerald-50 text-emerald-700" />
        <StatBox label={t("hrReport.stats.warnings")} value={stats.warnings} tone="bg-amber-50 text-amber-800" />
        <StatBox label={t("hrReport.stats.requests")} value={stats.requests_created} tone="bg-slate-100 text-slate-700" />
        <StatBox label={t("hrReport.stats.rejected")} value={stats.requests_rejected} tone="bg-slate-100 text-slate-700" />
        <StatBox label={t("hrReport.stats.staff")} value={stats.staff_total} tone="bg-slate-100 text-slate-700" />
        <StatBox label={t("hrReport.stats.atRisk")} value={stats.staff_demote} tone="bg-red-50 text-red-700" />
      </div>
      <div>
        <p className="mb-2 text-sm font-bold">{t("hrReport.changes")}</p>
        {changes.length === 0 ? (
          <p className="rounded-md bg-[rgb(var(--surface-muted))] px-3 py-4 text-center text-sm text-[rgb(var(--text-muted))]">{t("hrReport.noChanges")}</p>
        ) : (
          <div className="overflow-x-auto rounded-md border border-[rgb(var(--border))]">
            <table className="w-full min-w-[620px] text-sm">
              <thead className="bg-[rgb(var(--surface-muted))] text-xs uppercase text-[rgb(var(--text-muted))]">
                <tr>
                  <th className="px-3 py-2 text-left">{t("hr.date")}</th>
                  <th className="px-2 py-2 text-left">{t("hrReport.kind")}</th>
                  <th className="px-2 py-2 text-left">{t("hrReport.who")}</th>
                  <th className="px-2 py-2 text-left">{t("hr.reason")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgb(var(--border))]">
                {changes.map((c) => (
                  <tr key={c.id}>
                    <td className="whitespace-nowrap px-3 py-2 text-xs">{c.date}</td>
                    <td className="px-2 py-2 text-xs font-semibold">{t(`hr.kind.${c.kind}`)}</td>
                    <td className="px-2 py-2">
                      <span className="font-semibold">{c.target_name}</span>
                      {c.candidate_name && (
                        <span className="inline-flex items-center gap-1 text-emerald-700">
                          <ArrowRight className="mx-1 h-3.5 w-3.5" aria-hidden />
                          {c.candidate_name}
                        </span>
                      )}
                      <span className="block text-xs text-[rgb(var(--text-muted))]">
                        {c.position}
                        {c.region_name ? ` · ${c.region_name}` : ""}
                      </span>
                    </td>
                    <td className="max-w-xs px-2 py-2 text-xs">{c.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ ko'rib chiqish
function InboxList() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as "uz" | "ru" | "en";
  const queryClient = useQueryClient();
  const list = useQuery({ queryKey: ["hr-reports-inbox"], queryFn: hrApi.reportInbox });
  const [open, setOpen] = useState<HrReportItem | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const review = useMutation({
    mutationFn: (action: "accept" | "return") => hrApi.reviewReport(open!.id, { action, comment: comment.trim() || undefined }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["hr-reports-inbox"] });
      setOpen(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  if (list.isLoading) return <Skeleton className="h-64 w-full" />;
  if (!list.data?.length)
    return (
      <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-[rgb(var(--border))] px-4 py-12 text-sm text-[rgb(var(--text-muted))]">
        <Inbox className="h-8 w-8" aria-hidden />
        {t("hrReport.inboxEmpty")}
      </div>
    );
  return (
    <>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {list.data.map((row) => (
          <button
            key={row.id}
            type="button"
            onClick={() => {
              setOpen(row);
              setComment("");
              setError(null);
            }}
            className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4 text-left transition hover:border-brand-500"
          >
            <span className="flex items-center justify-between gap-2">
              <span className="font-semibold">{row.scope_name} · {row.month}</span>
              <span className={cn("rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1", STATUS_TONE[row.status])}>{t(`hrReport.status.${row.status}`)}</span>
            </span>
            <span className="mt-1 block text-sm">{row.author_name}</span>
            <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">
              {t("hrReport.changesN", { count: row.changes.length })} · {formatDateTime(row.updated_at, lang)}
            </span>
          </button>
        ))}
      </div>
      <Modal
        open={Boolean(open)}
        onClose={() => setOpen(null)}
        size="lg"
        title={open ? `${open.scope_name} · ${open.month} — ${open.author_name}` : ""}
        footer={
          open?.status === "submitted" ? (
            <>
              <Button variant="outline" loading={review.isPending} onClick={() => review.mutate("return")}>
                <RotateCcw className="h-4 w-4" aria-hidden />
                {t("hrReport.return")}
              </Button>
              <Button loading={review.isPending} onClick={() => review.mutate("accept")}>
                <CheckCircle2 className="h-4 w-4" aria-hidden />
                {t("hrReport.accept")}
              </Button>
            </>
          ) : undefined
        }
      >
        {open && (
          <div className="space-y-4">
            {error && <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
            <AutoPart changes={open.changes} stats={open.stats} />
            {[
              ["summary", open.summary],
              ["challenges", open.challenges],
              ["suggestions", open.suggestions],
            ].map(([key, value]) =>
              value ? (
                <div key={key}>
                  <p className="text-sm font-bold">{t(`hrReport.${key}`)}</p>
                  <p className="whitespace-pre-wrap text-sm">{value}</p>
                </div>
              ) : null,
            )}
            {open.attachment && (
              <a href={mediaUrl(open.attachment) ?? open.attachment} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 text-sm font-semibold text-brand-700 hover:underline">
                <FileText className="h-4 w-4" aria-hidden />
                {t("hrReport.attachment")}
              </a>
            )}
            {open.status === "submitted" ? (
              <Field label={t("hrReport.reviewComment")} hint={t("hrReport.reviewHint")}>
                <textarea className={textareaClass} rows={2} value={comment} onChange={(e) => setComment(e.target.value)} />
              </Field>
            ) : (
              open.review_comment && <p className="rounded-md bg-[rgb(var(--surface-muted))] px-3 py-2 text-sm">{open.review_comment}</p>
            )}
          </div>
        )}
      </Modal>
    </>
  );
}
