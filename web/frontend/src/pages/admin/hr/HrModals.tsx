/** HR paneli oynalari: ogohlantirish, kadr amali (tushirish/almashtirish/tiklash), xodim kartasi. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowRight, Info, MessageCircle, Phone, Search, Send } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { chatApi, errorMessage, hrApi } from "@/lib/api";
import { cn, formatDate, formatDateTime } from "@/lib/utils";
import type { HrAccess, HrKind } from "@/types/hr";

import { LEVEL_STYLE, PersonAvatar, StagePill, scoreColor } from "./hrUi";

// ------------------------------------------------------------------ ogohlantirish
export function WarnModal({
  open,
  people,
  onClose,
}: {
  open: boolean;
  people: { user_id: string; full_name: string | null }[];
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [level, setLevel] = useState(1);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setLevel(1);
      setReason("");
      setError(null);
    }
  }, [open]);

  const send = useMutation({
    mutationFn: () => hrApi.warn({ user_ids: people.map((p) => p.user_id), level, reason: reason.trim() }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["hr"] });
      onClose();
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const templates = [t("hr.warnTpl.report"), t("hr.warnTpl.login"), t("hr.warnTpl.tasks"), t("hr.warnTpl.discipline")];

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={people.length === 1 ? t("hr.warnTitleOne", { name: people[0]?.full_name ?? "" }) : t("hr.warnTitleMany", { count: people.length })}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>{t("common.cancel")}</Button>
          <Button loading={send.isPending} disabled={reason.trim().length < 5} onClick={() => send.mutate()}>
            <Send className="h-4 w-4" aria-hidden />
            {t("hr.sendWarning")}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {error && <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <div>
          <p className="mb-2 text-sm font-semibold">{t("hr.warnLevel")}</p>
          <div className="grid gap-2 sm:grid-cols-3">
            {[1, 2, 3].map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => setLevel(value)}
                className={cn(
                  "rounded-lg px-3 py-2.5 text-left text-sm ring-1 transition",
                  level === value ? cn(LEVEL_STYLE[value], "ring-2") : "ring-[rgb(var(--border))] hover:bg-[rgb(var(--surface-muted))]",
                )}
              >
                <span className="block font-semibold">{t(`hr.level.${value}`)}</span>
                <span className="block text-xs opacity-75">{t(`hr.levelHint.${value}`)}</span>
              </button>
            ))}
          </div>
        </div>
        <Field label={t("hr.reason")} required>
          <textarea
            className={textareaClass}
            rows={4}
            maxLength={2000}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder={t("hr.warnPlaceholder")}
          />
        </Field>
        <div className="flex flex-wrap gap-1.5">
          {templates.map((text) => (
            <button
              key={text}
              type="button"
              onClick={() => setReason(text)}
              className="rounded-full border border-[rgb(var(--border))] px-2.5 py-1 text-xs hover:border-brand-500 hover:text-brand-700"
            >
              {text}
            </button>
          ))}
        </div>
        {people.length > 1 && (
          <p className="text-xs text-[rgb(var(--text-muted))]">
            {people.slice(0, 8).map((p) => p.full_name).join(", ")}
            {people.length > 8 ? ` +${people.length - 8}` : ""}
          </p>
        )}
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------ kadr amali
export interface ActionTarget {
  user_id: string;
  full_name: string | null;
  position?: string | null;
  district: string | null;
  region_name?: string | null;
  frozen?: boolean;
}

export function ActionModal({
  open,
  access,
  target,
  initialKind,
  onClose,
}: {
  open: boolean;
  access: HrAccess;
  target: ActionTarget | null;
  initialKind: HrKind;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [kind, setKind] = useState<HrKind>(initialKind);
  const [reason, setReason] = useState("");
  const [query, setQuery] = useState("");
  const [candidate, setCandidate] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setKind(initialKind);
      setReason("");
      setQuery("");
      setCandidate(null);
      setError(null);
    }
  }, [open, initialKind]);

  const candidates = useQuery({
    queryKey: ["hr", "candidates", target?.district, query],
    queryFn: () => hrApi.candidates(target?.district, query),
    enabled: open && kind === "replace" && Boolean(target?.district),
  });

  const submit = useMutation({
    mutationFn: () =>
      hrApi.createRequest({
        kind,
        target_id: target!.user_id,
        candidate_id: kind === "replace" ? candidate : null,
        reason: reason.trim(),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["hr"] });
      onClose();
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const flowNote = access.can_act ? t("hr.flow.direct") : access.can_request ? t("hr.flow.request") : t("hr.flow.proposal");
  const submitLabel = access.can_act ? t(`hr.submit.${kind}`) : access.can_request ? t("hr.sendRequest") : t("hr.sendProposal");
  const kinds: HrKind[] = target?.frozen ? ["restore"] : ["demote", "replace"];

  return (
    <Modal
      open={open && Boolean(target)}
      onClose={onClose}
      size="lg"
      title={t("hr.actionTitle", { name: target?.full_name ?? "" })}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>{t("common.cancel")}</Button>
          <Button
            loading={submit.isPending}
            disabled={reason.trim().length < 5 || (kind === "replace" && !candidate)}
            onClick={() => submit.mutate()}
          >
            {submitLabel}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {error && <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <div className="flex items-start gap-2 rounded-md bg-sky-50 px-3 py-2.5 text-sm text-sky-900">
          <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
          <span>{flowNote}</span>
        </div>

        {kinds.length > 1 && (
          <div className="grid gap-2 sm:grid-cols-2">
            {kinds.map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => setKind(value)}
                className={cn(
                  "rounded-lg px-3 py-3 text-left ring-1 transition",
                  kind === value ? "bg-brand-50 ring-2 ring-brand-500" : "ring-[rgb(var(--border))] hover:bg-[rgb(var(--surface-muted))]",
                )}
              >
                <span className="block text-sm font-semibold">{t(`hr.kind.${value}`)}</span>
                <span className="block text-xs text-[rgb(var(--text-muted))]">{t(`hr.kindHint.${value}`)}</span>
              </button>
            ))}
          </div>
        )}

        {target?.position && (
          <p className="text-sm text-[rgb(var(--text-muted))]">
            {target.position}
            {target.region_name ? ` · ${target.region_name}` : ""}
          </p>
        )}

        {kind === "replace" && (
          <div className="space-y-2">
            <p className="text-sm font-semibold">{t("hr.chooseCandidate")}</p>
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
              <input
                className={cn(inputClass, "pl-9")}
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={t("hr.searchMember")}
              />
            </div>
            <div className="max-h-64 space-y-1 overflow-y-auto rounded-md border border-[rgb(var(--border))] p-1">
              {candidates.isLoading && <Skeleton className="h-12 w-full" />}
              {candidates.data?.length === 0 && (
                <p className="px-3 py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("hr.noCandidates")}</p>
              )}
              {candidates.data?.map((item) => (
                <button
                  key={item.user_id}
                  type="button"
                  onClick={() => setCandidate(item.user_id)}
                  className={cn(
                    "flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left transition",
                    candidate === item.user_id ? "bg-brand-50 ring-1 ring-brand-500" : "hover:bg-[rgb(var(--surface-muted))]",
                  )}
                >
                  <PersonAvatar name={item.full_name} avatar={item.avatar} size="sm" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold">{item.full_name}</span>
                    <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                      {item.user_id} · {t("hr.rating")}: {item.rating}
                      {item.was_coordinator ? ` · ${t("hr.wasCoordinator")}` : ""}
                    </span>
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}

        <Field label={t("hr.reason")} required hint={t("hr.reasonHint")}>
          <textarea
            className={textareaClass}
            rows={3}
            maxLength={2000}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </Field>
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------ xodim kartasi
export function PersonModal({ userId, onClose }: { userId: string | null; onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const lang = i18n.language as "uz" | "ru" | "en";
  const detail = useQuery({
    queryKey: ["hr", "person", userId],
    queryFn: () => hrApi.person(userId!),
    enabled: Boolean(userId),
  });
  const openChat = useMutation({
    mutationFn: () => chatApi.openDirect(userId!),
    onSuccess: (room) => navigate(`/cabinet/chat?room=${room.id}`),
  });
  const data = detail.data;
  const average = useMemo(() => {
    const counted = data?.months.filter((m) => m.counted !== false) ?? [];
    return counted.length ? (counted.reduce((sum, m) => sum + m.score, 0) / counted.length).toFixed(1) : "—";
  }, [data]);

  return (
    <Modal open={Boolean(userId)} onClose={onClose} size="lg" title={data?.full_name ?? t("hr.person")}>
      {!data ? (
        <Skeleton className="h-48 w-full" />
      ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-4">
            <PersonAvatar name={data.full_name} size="lg" />
            <div className="min-w-0 flex-1">
              <p className="font-display text-lg font-bold">{data.full_name}</p>
              <p className="text-sm text-[rgb(var(--text-muted))]">
                {data.position}
                {data.region_name ? ` · ${data.region_name}` : ""}
              </p>
              <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">
                {t("hr.joined")}: {formatDate(data.joined_at, lang)} · {t("hr.lastLogin")}: {formatDateTime(data.last_login, lang)}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              {data.phone && (
                <a href={`tel:${data.phone}`} className="inline-flex h-9 items-center gap-1.5 rounded-md border border-[rgb(var(--border))] px-3 text-sm hover:border-brand-600">
                  <Phone className="h-4 w-4" aria-hidden />
                  {data.phone}
                </a>
              )}
              <Button size="sm" variant="outline" loading={openChat.isPending} onClick={() => openChat.mutate()}>
                <MessageCircle className="h-4 w-4" aria-hidden />
                {t("hr.writeChat")}
              </Button>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-4">
            {data.months.map((m) => (
              <div key={m.month} className={cn("rounded-lg border border-[rgb(var(--border))] p-3", m.counted === false && "opacity-50")}>
                <p className="text-xs font-semibold uppercase text-[rgb(var(--text-muted))]">{m.month}</p>
                <p className="mt-1 flex items-center gap-2 font-display text-xl font-bold">
                  <span className={cn("h-2.5 w-2.5 rounded-full", scoreColor(m.score))} />
                  {m.score}
                </p>
                <p className="text-xs text-[rgb(var(--text-muted))]">
                  {m.has_report ? t("hr.reportYes") : t("hr.reportNo")} · {t("hr.tasksN", { count: m.tasks })}
                </p>
              </div>
            ))}
            <div className="rounded-lg bg-brand-50 p-3">
              <p className="text-xs font-semibold uppercase text-brand-700">{t("hr.average")}</p>
              <p className="mt-1 font-display text-xl font-bold text-brand-800">{average}</p>
              <p className="text-xs text-brand-700">
                {t("hr.thisMonth")}: {data.current.score} · {t("hr.tasksN", { count: data.current.tasks })}
              </p>
            </div>
          </div>

          <section>
            <h3 className="mb-2 text-sm font-bold">{t("hr.warningsTitle")} ({data.warnings.length})</h3>
            {data.warnings.length === 0 ? (
              <p className="text-sm text-[rgb(var(--text-muted))]">{t("hr.noWarnings")}</p>
            ) : (
              <ul className="space-y-2">
                {data.warnings.map((w) => (
                  <li key={w.id} className="rounded-md border border-[rgb(var(--border))] px-3 py-2">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className={cn("rounded-full px-2 py-0.5 font-semibold ring-1", LEVEL_STYLE[w.level])}>{t(`hr.level.${w.level}`)}</span>
                      <span className="text-[rgb(var(--text-muted))]">{formatDateTime(w.created_at, lang)} · {w.issued_by_name ?? w.issued_by}</span>
                      {w.acknowledged_at && <span className="text-emerald-700">✓ {t("hr.acknowledged")}</span>}
                    </div>
                    <p className="mt-1 text-sm">{w.reason}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section>
            <h3 className="mb-2 text-sm font-bold">{t("hr.requestsTitle")} ({data.requests.length})</h3>
            {data.requests.length === 0 ? (
              <p className="text-sm text-[rgb(var(--text-muted))]">{t("hr.noRequests")}</p>
            ) : (
              <ul className="space-y-2">
                {data.requests.map((r) => (
                  <li key={r.id} className="flex flex-wrap items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 py-2 text-sm">
                    <span className="font-semibold">#{r.id} {t(`hr.kind.${r.kind}`)}</span>
                    {r.candidate_name && (
                      <span className="inline-flex items-center gap-1 text-[rgb(var(--text-muted))]">
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden /> {r.candidate_name}
                      </span>
                    )}
                    <StagePill stage={r.stage} />
                    <span className="text-xs text-[rgb(var(--text-muted))]">{formatDate(r.created_at, lang)}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
          {data.is_frozen && (
            <p className="flex items-center gap-2 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">
              <AlertTriangle className="h-4 w-4" aria-hidden />
              {t("hr.isFrozen")}
            </p>
          )}
        </div>
      )}
    </Modal>
  );
}
