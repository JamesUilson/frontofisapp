/**
 * HR arizasi (kadr taklifi): koordinatorlarni a'zolikka tushirish va a'zolarni
 * koordinatorlikka ko'tarish. Matnlar avtomatik to'ldiriladi, HR faqat
 * ro'yxatdan belgilaydi; o'ng tomonda blanka jonli ko'rinadi.
 *
 *  • Viloyat HR → respublika HR; respublika HR → loyiha rahbari
 *  • Tasdiqlansa — raqam va QR avtomatik qo'yiladi
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ChevronDown, Eye, FileSignature, Plus, RotateCcw, Send, Sparkles, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { KadrSheet } from "@/components/official/KadrSheet";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, hrApi } from "@/lib/api";
import { cn, formatDateTime } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { DocumentLetterhead, HrProposal, KadrContent, KadrPerson, KadrRegion } from "@/types/cabinet";

const TONE: Record<string, string> = {
  pending: "bg-sky-50 text-sky-700 ring-sky-200",
  approved: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  returned: "bg-amber-50 text-amber-800 ring-amber-200",
};

const STATUS_DOT: Record<string, string> = {
  demote: "bg-red-500",
  warn: "bg-amber-400",
  ok: "bg-emerald-500",
  new: "bg-sky-400",
};

export function ProposalsTab() {
  const role = useAuthStore((s) => s.user?.role);
  const isAuthor = role === "hr_head" || role === "hr";
  const canReview = role === "hr_head" || role === "debugger";
  const [editing, setEditing] = useState<HrProposal | null>(null);
  return (
    <div className="space-y-8">
      {isAuthor && <Composer key={editing?.id ?? "new"} editing={editing} onDone={() => setEditing(null)} />}
      {isAuthor && <MyList onEdit={setEditing} />}
      {canReview && <Inbox />}
    </div>
  );
}

// ------------------------------------------------------------------ to'ldirish
function Composer({ editing, onDone }: { editing: HrProposal | null; onDone: () => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const draft = useQuery({ queryKey: ["hr", "proposal-draft"], queryFn: hrApi.proposalDraft });
  const [content, setContent] = useState<KadrContent | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [extra, setExtra] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    if (!draft.data) return;
    if (editing) {
      // Qaytarilgan ariza: saqlangan matn + qoralamadagi barcha hududlar
      const saved = new Map(editing.content.regions.map((r) => [r.code, r]));
      setContent({
        ...editing.content,
        regions: draft.data.content.regions.map((r) => saved.get(r.code) ?? r),
      });
    } else {
      setContent(draft.data.content);
    }
    if (draft.data.content.regions.length === 1) setOpen(draft.data.content.regions[0].code);
  }, [draft.data, editing]);

  const submit = useMutation({
    mutationFn: () => hrApi.submitProposal({ month: draft.data!.month, content: content! }, editing?.id),
    onSuccess: () => {
      setMessage({ ok: true, text: t("hrProposal.sent", { name: draft.data?.reviewer_name ?? "" }) });
      void queryClient.invalidateQueries({ queryKey: ["hr", "proposals"] });
      onDone();
    },
    onError: (err) => setMessage({ ok: false, text: errorMessage(err) }),
  });

  if (draft.isLoading || !content || !draft.data) return <Skeleton className="h-96 w-full" />;
  const data = draft.data;
  const set = (patch: Partial<KadrContent>) => setContent({ ...content, ...patch });
  const setRegion = (code: string, patch: Partial<KadrRegion>) =>
    setContent({ ...content, regions: content.regions.map((r) => (r.code === code ? { ...r, ...patch } : r)) });
  const total = content.regions.reduce((n, r) => n + r.demote.length + r.promote.length, 0);

  return (
    <section className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4 sm:p-5">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <FileSignature className="h-5 w-5 text-brand-600" aria-hidden />
        <h2 className="font-display text-lg font-bold">{editing ? t("hrProposal.editTitle", { id: editing.id }) : t("hrProposal.title")}</h2>
        <span className="text-sm text-[rgb(var(--text-muted))]">
          → {data.reviewer_name ?? t(`roles.${data.reviewer_role}`)}
        </span>
        {editing && (
          <button type="button" className="ml-auto inline-flex items-center gap-1 text-sm text-[rgb(var(--text-muted))] hover:text-red-600" onClick={onDone}>
            <X className="h-4 w-4" /> {t("common.cancel")}
          </button>
        )}
      </div>
      {editing?.review_comment && (
        <p className="mb-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
          <b>{t("hrProposal.returnedWith")}:</b> {editing.review_comment}
        </p>
      )}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        {/* ---------------------------------------------- forma */}
        <div className="space-y-4">
          <p className="flex items-start gap-2 rounded-lg bg-brand-50 px-3 py-2 text-sm text-brand-900">
            <Sparkles className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            {t("hrProposal.howto")}
          </p>
          <Field label={t("hrProposal.recipient")}>
            <textarea className={cn(textareaClass, "min-h-[64px]")} value={content.recipient} onChange={(e) => set({ recipient: e.target.value })} />
          </Field>
          <Field label={t("hrProposal.intro")} hint={t("hrProposal.boldHint")}>
            <textarea className={cn(textareaClass, "min-h-[130px]")} value={content.intro} onChange={(e) => set({ intro: e.target.value })} />
          </Field>

          {/* Hududlar */}
          <div className="space-y-2">
            {content.regions.map((region) => {
              const people = data.people[region.code] ?? { coordinators: [], members: [] };
              const isOpen = open === region.code;
              const count = region.demote.length + region.promote.length;
              return (
                <div key={region.code} className={cn("overflow-hidden rounded-xl border", count ? "border-brand-300" : "border-[rgb(var(--border))]")}>
                  <button
                    type="button"
                    onClick={() => setOpen(isOpen ? null : region.code)}
                    className="flex w-full items-center gap-3 px-3 py-2.5 text-left hover:bg-[rgb(var(--surface-muted))]"
                  >
                    <span className="min-w-0 flex-1 font-semibold">{region.name}</span>
                    {region.demote.length > 0 && (
                      <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-bold text-red-700">↓ {region.demote.length}</span>
                    )}
                    {region.promote.length > 0 && (
                      <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-bold text-emerald-700">↑ {region.promote.length}</span>
                    )}
                    <ChevronDown className={cn("h-4 w-4 transition-transform", isOpen && "rotate-180")} />
                  </button>
                  {isOpen && (
                    <div className="space-y-4 border-t border-[rgb(var(--border))] p-3">
                      <PickList
                        title={t("hrProposal.demoteTitle")}
                        tone="red"
                        options={people.coordinators.map((p) => ({
                          id: p.user_id,
                          name: p.name,
                          meta: `${p.position} · ${t("hrProposal.avg")}: ${p.average ?? "—"} · ${t("hrProposal.now")}: ${p.current ?? "—"}`,
                          dot: STATUS_DOT[p.status],
                          suggested: p.status === "demote",
                        }))}
                        value={region.demote}
                        onChange={(demote) => setRegion(region.code, { demote })}
                      />
                      <PickList
                        title={t("hrProposal.promoteTitle")}
                        tone="green"
                        options={people.members.map((p) => ({
                          id: p.user_id,
                          name: p.name,
                          meta: `${t("hrProposal.rating")}: ${p.rating}${p.was_coordinator ? ` · ${t("hrProposal.wasCoordinator")}` : ""}`,
                        }))}
                        value={region.promote}
                        onChange={(promote) => setRegion(region.code, { promote })}
                      />
                      {count === 0 && (
                        <Field label={t("hrProposal.note")} hint={t("hrProposal.noteHint")}>
                          <textarea className={cn(textareaClass, "min-h-[60px]")} value={region.note ?? ""} onChange={(e) => setRegion(region.code, { note: e.target.value })} />
                        </Field>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <button type="button" className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600" onClick={() => setExtra(!extra)}>
            <ChevronDown className={cn("h-4 w-4 transition-transform", extra && "rotate-180")} /> {t("hrProposal.moreTexts")}
          </button>
          {extra && (
            <div className="space-y-3">
              <Field label={t("hrProposal.promoteIntro")}>
                <textarea className={cn(textareaClass, "min-h-[70px]")} value={content.promote_intro ?? ""} onChange={(e) => set({ promote_intro: e.target.value })} />
              </Field>
              <Field label={t("hrProposal.closing")}>
                <textarea className={cn(textareaClass, "min-h-[100px]")} value={content.closing ?? ""} onChange={(e) => set({ closing: e.target.value })} />
              </Field>
              <Field label={t("hrProposal.attachment")}>
                <input className={inputClass} value={content.attachment ?? ""} onChange={(e) => set({ attachment: e.target.value })} />
              </Field>
              <div className="grid gap-3 sm:grid-cols-[1fr_180px]">
                <Field label={t("hrProposal.signerPosition")}>
                  <textarea className={cn(textareaClass, "min-h-[56px]")} value={content.signer_position} onChange={(e) => set({ signer_position: e.target.value })} />
                </Field>
                <Field label={t("hrProposal.signerName")}>
                  <input className={inputClass} value={content.signer_name} onChange={(e) => set({ signer_name: e.target.value })} />
                </Field>
              </div>
            </div>
          )}

          {message && (
            <p className={cn("rounded-md px-3 py-2 text-sm", message.ok ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700")}>{message.text}</p>
          )}
          <Button onClick={() => submit.mutate()} loading={submit.isPending} disabled={total === 0}>
            <Send className="h-4 w-4" /> {editing ? t("hrProposal.resend") : t("hrProposal.send")}
          </Button>
        </div>

        {/* ---------------------------------------------- jonli blanka */}
        <div className="min-w-0">
          <p className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[rgb(var(--text-muted))]">
            <Eye className="h-3.5 w-3.5" /> {t("hrProposal.preview")}
          </p>
          <div className="max-h-[80vh] overflow-auto rounded-xl bg-slate-200 p-3 xl:sticky xl:top-20">
            <div className="origin-top-left [zoom:0.62] sm:[zoom:0.75] xl:[zoom:0.7]">
              <KadrSheet content={content} letterhead={data.letterhead} />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

interface Option {
  id: string;
  name: string;
  meta: string;
  dot?: string;
  suggested?: boolean;
}

/** Ro'yxatdan belgilash + qo'lda ism qo'shish */
function PickList({ title, tone, options, value, onChange }: {
  title: string;
  tone: "red" | "green";
  options: Option[];
  value: KadrPerson[];
  onChange: (next: KadrPerson[]) => void;
}) {
  const { t } = useTranslation();
  const [q, setQ] = useState("");
  const [manual, setManual] = useState("");
  const picked = new Set(value.map((p) => p.user_id).filter(Boolean));
  const shown = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return options.filter((o) => !needle || o.name.toLowerCase().includes(needle)).slice(0, 40);
  }, [options, q]);
  const suggested = options.filter((o) => o.suggested && !picked.has(o.id));
  const toggle = (o: Option) =>
    onChange(picked.has(o.id) ? value.filter((p) => p.user_id !== o.id) : [...value, { user_id: o.id, name: o.name }]);

  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <p className={cn("text-sm font-bold", tone === "red" ? "text-red-700" : "text-emerald-700")}>{title}</p>
        {suggested.length > 0 && (
          <button
            type="button"
            className="rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-700 hover:bg-red-100"
            onClick={() => onChange([...value, ...suggested.map((o) => ({ user_id: o.id, name: o.name }))])}
          >
            + {t("hrProposal.addSuggested", { count: suggested.length })}
          </button>
        )}
        <input className={cn(inputClass, "ml-auto h-8 w-40 text-xs")} placeholder={t("common.search")} value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {value.length > 0 && (
        <ol className="mb-2 flex flex-wrap gap-1.5">
          {value.map((p, i) => (
            <li
              key={`${p.user_id ?? p.name}-${i}`}
              className={cn("inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold", tone === "red" ? "bg-red-100 text-red-800" : "bg-emerald-100 text-emerald-800")}
            >
              {i + 1}. {p.name}
              <button type="button" aria-label="x" onClick={() => onChange(value.filter((_, j) => j !== i))}>
                <X className="h-3 w-3" />
              </button>
            </li>
          ))}
        </ol>
      )}
      <ul className="max-h-48 space-y-0.5 overflow-y-auto rounded-lg border border-[rgb(var(--border))] p-1">
        {shown.length === 0 && <li className="px-2 py-3 text-center text-xs text-[rgb(var(--text-muted))]">{t("hrProposal.nobody")}</li>}
        {shown.map((o) => (
          <li key={o.id}>
            <label className={cn("flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-[rgb(var(--surface-muted))]", picked.has(o.id) && "bg-brand-50")}>
              <input type="checkbox" className="h-4 w-4 rounded" checked={picked.has(o.id)} onChange={() => toggle(o)} />
              {o.dot && <span className={cn("h-2 w-2 shrink-0 rounded-full", o.dot)} />}
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{o.name}</span>
                <span className="block truncate text-[11px] text-[rgb(var(--text-muted))]">{o.meta}</span>
              </span>
            </label>
          </li>
        ))}
      </ul>
      <div className="mt-2 flex gap-2">
        <input
          className={cn(inputClass, "h-9 text-sm")}
          placeholder={t("hrProposal.manualName")}
          value={manual}
          onChange={(e) => setManual(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && manual.trim().length > 2) {
              e.preventDefault();
              onChange([...value, { name: manual.trim() }]);
              setManual("");
            }
          }}
        />
        <Button
          size="sm"
          variant="outline"
          disabled={manual.trim().length < 3}
          onClick={() => {
            onChange([...value, { name: manual.trim() }]);
            setManual("");
          }}
        >
          <Plus className="h-4 w-4" />
        </Button>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ ro'yxatlar
function useLetterhead(): DocumentLetterhead | undefined {
  const draft = useQuery({ queryKey: ["hr", "proposal-draft"], queryFn: hrApi.proposalDraft, retry: false });
  return draft.data?.letterhead;
}

const FALLBACK_HEAD: DocumentLetterhead = {
  org_top: "",
  org_main: "YOSHLAR FRONT OFISI",
  address: "Toshkent sh., Alisher Navoiy ko'chasi, 11-uy",
  phone: "+998 91 689 13 17",
  email: "yoshlarfrontofisi@gmail.com",
  website: "frontofis.uz",
};

function ProposalRow({ item, actions }: { item: HrProposal; actions?: React.ReactNode }) {
  const { t } = useTranslation();
  const demote = item.content.regions.reduce((n, r) => n + r.demote.length, 0);
  const promote = item.content.regions.reduce((n, r) => n + r.promote.length, 0);
  return (
    <li className="flex flex-wrap items-center gap-3 rounded-lg border border-[rgb(var(--border))] px-3 py-2.5">
      <span className="min-w-0 flex-1">
        <span className="block font-semibold">
          #{item.id} · {item.author_name} · {item.month}
        </span>
        <span className="block text-xs text-[rgb(var(--text-muted))]">
          ↓ {demote} · ↑ {promote} · {formatDateTime(item.updated_at)}
          {item.doc_number && ` · № ${item.doc_number}`}
        </span>
      </span>
      <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1", TONE[item.status])}>{item.status_label}</span>
      {item.verify_code && (
        <Link to={`/hujjat/${item.verify_code}`} className="text-xs font-semibold text-brand-600 hover:underline">
          {t("hrProposal.openDoc")}
        </Link>
      )}
      {actions}
    </li>
  );
}

function MyList({ onEdit }: { onEdit: (item: HrProposal) => void }) {
  const { t } = useTranslation();
  const list = useQuery({ queryKey: ["hr", "proposals", "mine"], queryFn: hrApi.myProposals });
  const [view, setView] = useState<HrProposal | null>(null);
  const head = useLetterhead() ?? FALLBACK_HEAD;
  if (!list.data?.length) return null;
  return (
    <section className="space-y-3">
      <h3 className="font-display text-base font-bold">{t("hrProposal.mine")}</h3>
      <ul className="space-y-2">
        {list.data.map((item) => (
          <ProposalRow
            key={item.id}
            item={item}
            actions={
              <>
                <Button size="sm" variant="ghost" onClick={() => setView(item)}>
                  <Eye className="h-4 w-4" />
                </Button>
                {item.status === "returned" && (
                  <Button size="sm" variant="outline" onClick={() => { onEdit(item); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
                    <RotateCcw className="h-4 w-4" /> {t("hrProposal.fix")}
                  </Button>
                )}
              </>
            }
          />
        ))}
      </ul>
      {view && (
        <Modal open size="lg" title={`#${view.id} · ${view.status_label}`} onClose={() => setView(null)}>
          <div className="[zoom:0.8]">
            <KadrSheet content={view.content} letterhead={head} />
          </div>
        </Modal>
      )}
    </section>
  );
}

function Inbox() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const list = useQuery({ queryKey: ["hr", "proposals", "inbox"], queryFn: hrApi.proposalInbox });
  const [view, setView] = useState<HrProposal | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const head = useLetterhead() ?? FALLBACK_HEAD;
  const review = useMutation({
    mutationFn: (action: "approve" | "return") => hrApi.reviewProposal(view!.id, action, comment),
    onSuccess: (row) => {
      void queryClient.invalidateQueries({ queryKey: ["hr", "proposals"] });
      setView(null);
      setComment("");
      if (row.verify_code) window.open(`/hujjat/${row.verify_code}`, "_blank");
    },
    onError: (err) => setError(errorMessage(err)),
  });

  return (
    <section className="space-y-3">
      <h3 className="font-display text-base font-bold">{t("hrProposal.inbox")}</h3>
      {list.isLoading && <Skeleton className="h-24 w-full" />}
      {list.data?.length === 0 && <p className="text-sm text-[rgb(var(--text-muted))]">{t("hrProposal.inboxEmpty")}</p>}
      <ul className="space-y-2">
        {list.data?.map((item) => (
          <ProposalRow
            key={item.id}
            item={item}
            actions={
              <Button size="sm" variant={item.status === "pending" ? "primary" : "ghost"} onClick={() => { setView(item); setError(null); }}>
                <Eye className="h-4 w-4" /> {item.status === "pending" ? t("hrProposal.review") : ""}
              </Button>
            }
          />
        ))}
      </ul>
      {view && (
        <Modal
          open
          size="lg"
          title={`#${view.id} · ${view.author_name}`}
          onClose={() => setView(null)}
          footer={
            view.status !== "approved" ? (
              <>
                <Button variant="ghost" onClick={() => review.mutate("return")} loading={review.isPending && review.variables === "return"}>
                  <RotateCcw className="h-4 w-4" /> {t("hrProposal.return")}
                </Button>
                <Button onClick={() => review.mutate("approve")} loading={review.isPending && review.variables === "approve"}>
                  <CheckCircle2 className="h-4 w-4" /> {t("hrProposal.approve")}
                </Button>
              </>
            ) : undefined
          }
        >
          {view.status !== "approved" && (
            <div className="mb-4 space-y-2">
              <p className="text-sm text-[rgb(var(--text-muted))]">{t("hrProposal.approveHint")}</p>
              <textarea className={cn(textareaClass, "min-h-[60px]")} placeholder={t("hrProposal.commentPh")} value={comment} onChange={(e) => setComment(e.target.value)} />
              {error && <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
            </div>
          )}
          <div className="[zoom:0.8]">
            <KadrSheet content={view.content} letterhead={head} />
          </div>
        </Modal>
      )}
    </section>
  );
}
