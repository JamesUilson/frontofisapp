/** Kadr so'rovlari: taklif → viloyat HR → respublika HR → bajarildi. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Check, CornerUpRight, Undo2, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, hrApi } from "@/lib/api";
import { cn, formatDateTime } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { HrAccess, HrRequest } from "@/types/hr";

import { StagePill } from "./hrUi";

type Action = "approve" | "forward" | "reject" | "cancel";

export function HrRequests({ access, onOpen }: { access: HrAccess; onOpen: (userId: string) => void }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as "uz" | "ru" | "en";
  const me = useAuthStore((s) => s.user);
  const queryClient = useQueryClient();
  const [scope, setScope] = useState<"open" | "closed">("open");
  const [pending, setPending] = useState<{ request: HrRequest; action: Action } | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);

  const list = useQuery({ queryKey: ["hr", "requests", scope], queryFn: () => hrApi.requests(scope) });

  const decide = useMutation({
    mutationFn: () => hrApi.decide(pending!.request.id, { action: pending!.action, comment: comment.trim() || undefined }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["hr"] });
      setPending(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const ask = (request: HrRequest, action: Action) => {
    setPending({ request, action });
    setComment("");
    setError(null);
  };

  const actionsFor = (row: HrRequest): Action[] => {
    if (!["hr_review", "head_review"].includes(row.stage)) return [];
    const result: Action[] = [];
    if (access.can_act) result.push("approve", "reject");
    else if (access.level === "hr" && row.stage === "hr_review") result.push("forward", "reject");
    if (row.proposed_by === me?.user_id) result.push("cancel");
    return result;
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="inline-flex overflow-hidden rounded-md border border-[rgb(var(--border))]">
          {(["open", "closed"] as const).map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setScope(value)}
              className={cn("h-9 px-4 text-sm font-medium", scope === value ? "bg-brand-600 text-white" : "hover:bg-[rgb(var(--surface-muted))]")}
            >
              {t(`hr.reqScope.${value}`)}
            </button>
          ))}
        </div>
        <p className="text-sm text-[rgb(var(--text-muted))]">{t("hr.flowExplain")}</p>
      </div>

      {list.isLoading && <Skeleton className="h-32 w-full" />}
      {list.data?.length === 0 && (
        <div className="rounded-xl border border-dashed border-[rgb(var(--border))] px-4 py-12 text-center text-sm text-[rgb(var(--text-muted))]">
          {t("hr.noRequestsHere")}
        </div>
      )}

      <div className="grid gap-3 lg:grid-cols-2">
        {list.data?.map((row) => (
          <article key={row.id} className="space-y-3 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-md bg-ink-900 px-2 py-0.5 text-xs font-bold text-white">#{row.id}</span>
              <span className="text-sm font-bold">{t(`hr.kind.${row.kind}`)}</span>
              <StagePill stage={row.stage} />
              <span className="ml-auto text-xs text-[rgb(var(--text-muted))]">{row.region_name}</span>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <button type="button" onClick={() => onOpen(row.target_id)} className="font-semibold text-brand-700 hover:underline">
                {row.target_name}
              </button>
              {row.target_position && <span className="text-xs text-[rgb(var(--text-muted))]">({row.target_position})</span>}
              {row.candidate_name && (
                <>
                  <ArrowRight className="h-4 w-4 text-[rgb(var(--text-muted))]" aria-hidden />
                  <button type="button" onClick={() => onOpen(row.candidate_id!)} className="font-semibold text-emerald-700 hover:underline">
                    {row.candidate_name}
                  </button>
                </>
              )}
            </div>
            <p className="rounded-md bg-[rgb(var(--surface-muted))] px-3 py-2 text-sm">{row.reason}</p>
            <ol className="space-y-1 border-l-2 border-[rgb(var(--border))] pl-3 text-xs">
              {row.history.map((step, index) => (
                <li key={index}>
                  <span className="font-semibold">{t(`hr.history.${step.action}`, { defaultValue: step.action })}</span>
                  {" — "}
                  {step.name ?? step.by} <span className="text-[rgb(var(--text-muted))]">({t(`roles.${step.role}`, { defaultValue: step.role })})</span>
                  <span className="text-[rgb(var(--text-muted))]"> · {formatDateTime(step.at, lang)}</span>
                  {step.comment && step.action !== "created" && <span className="block text-[rgb(var(--text-muted))]">«{step.comment}»</span>}
                </li>
              ))}
            </ol>
            {actionsFor(row).length > 0 && (
              <div className="flex flex-wrap gap-2 pt-1">
                {actionsFor(row).map((action) => (
                  <Button
                    key={action}
                    size="sm"
                    variant={action === "approve" || action === "forward" ? "primary" : "outline"}
                    className={cn(action === "reject" && "border-red-400 text-red-700 hover:bg-red-600 hover:text-white")}
                    onClick={() => ask(row, action)}
                  >
                    {action === "approve" && <Check className="h-4 w-4" aria-hidden />}
                    {action === "forward" && <CornerUpRight className="h-4 w-4" aria-hidden />}
                    {action === "reject" && <X className="h-4 w-4" aria-hidden />}
                    {action === "cancel" && <Undo2 className="h-4 w-4" aria-hidden />}
                    {t(`hr.decide.${action}`)}
                  </Button>
                ))}
              </div>
            )}
          </article>
        ))}
      </div>

      <Modal
        open={Boolean(pending)}
        onClose={() => setPending(null)}
        title={pending ? `#${pending.request.id} — ${t(`hr.decide.${pending.action}`)}` : ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setPending(null)}>{t("common.cancel")}</Button>
            <Button
              loading={decide.isPending}
              disabled={pending?.action === "reject" && comment.trim().length < 3}
              onClick={() => decide.mutate()}
            >
              {pending ? t(`hr.decide.${pending.action}`) : ""}
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          {error && <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          {pending?.action === "approve" && (
            <p className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">{t("hr.approveWarning")}</p>
          )}
          <Field label={pending?.action === "reject" ? t("hr.rejectReason") : t("hr.comment")} required={pending?.action === "reject"}>
            <textarea className={textareaClass} rows={3} value={comment} onChange={(e) => setComment(e.target.value)} />
          </Field>
        </div>
      </Modal>
    </div>
  );
}
