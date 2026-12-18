import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Mail,
  MessageSquareText,
  Phone,
  Send,
  User,
} from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { EmptyState } from "@/components/ui/ErrorState";
import { Field, inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { cabinetApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { MyMessage } from "@/types/cabinet";

const STATUS_STYLE: Record<string, string> = {
  new: "bg-amber-50 text-amber-700",
  in_review: "bg-sky-50 text-sky-700",
  answered: "bg-emerald-50 text-emerald-700",
  closed: "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
};

/**
 * Menga kelgan murojaatlar — koordinator o'ziga yuborilgan murojaatni
 * shu yerda o'qiydi va javob yozadi. Javob murojaat egasiga ticket bo'yicha
 * ko'rinadi va admin panelda ham qayd etiladi.
 */
export default function CabinetReceptionPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<"open" | "answered" | "">("open");
  const [active, setActive] = useState<MyMessage | null>(null);
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["my-reception", filter],
    queryFn: () => cabinetApi.reception.list(filter || undefined),
  });

  const send = useMutation({
    mutationFn: () => cabinetApi.reception.answer(active?.id as number, answer.trim()),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["my-reception"] });
      queryClient.invalidateQueries({ queryKey: ["my-reception-count"] });
      setActive(null);
      setAnswer("");
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const tabs: { key: "open" | "answered" | ""; label: string }[] = [
    { key: "open", label: t("cabinetReception.open") },
    { key: "answered", label: t("cabinetReception.answered") },
    { key: "", label: t("common.all") },
  ];

  return (
    <div className="space-y-6">
      <header>
        <h1 className="font-display text-2xl font-extrabold">{t("cabinetReception.title")}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
          {t("cabinetReception.subtitle")}
        </p>
      </header>

      <div className="flex flex-wrap gap-2">
        {tabs.map((tab) => (
          <button
            key={tab.key || "all"}
            type="button"
            onClick={() => setFilter(tab.key)}
            className={cn(
              "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
              filter === tab.key
                ? "border-brand-600 bg-brand-600 text-white"
                : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {isLoading && <Skeleton className="h-40" />}

      {!isLoading && (data?.items.length ?? 0) === 0 && (
        <EmptyState message={t("cabinetReception.empty")} />
      )}

      <ul className="space-y-3">
        {data?.items.map((item) => (
          <li key={item.id} className="surface rounded-lg p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="font-semibold">{item.subject}</p>
                <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[rgb(var(--text-muted))]">
                  <span className="inline-flex items-center gap-1">
                    <User className="h-3.5 w-3.5" aria-hidden />
                    {item.full_name}
                  </span>
                  {item.phone && (
                    <a href={`tel:${item.phone}`} className="inline-flex items-center gap-1 hover:text-brand-600">
                      <Phone className="h-3.5 w-3.5" aria-hidden />
                      {item.phone}
                    </a>
                  )}
                  {item.email && (
                    <a href={`mailto:${item.email}`} className="inline-flex items-center gap-1 hover:text-brand-600">
                      <Mail className="h-3.5 w-3.5" aria-hidden />
                      {item.email}
                    </a>
                  )}
                  <span className="font-mono">{item.ticket}</span>
                  <span>{new Date(item.created_at).toLocaleDateString()}</span>
                </p>
              </div>

              <div className="flex shrink-0 items-center gap-2">
                {item.is_overdue && (
                  <span className="inline-flex items-center gap-1 rounded bg-rose-50 px-2 py-0.5 text-xs font-semibold text-rose-700">
                    <AlertTriangle className="h-3.5 w-3.5" aria-hidden />
                    {t("cabinetReception.overdue")}
                  </span>
                )}
                {!item.is_overdue && item.days_left !== null && item.status !== "answered" && (
                  <span className="inline-flex items-center gap-1 text-xs text-[rgb(var(--text-muted))]">
                    <Clock className="h-3.5 w-3.5" aria-hidden />
                    {t("cabinetReception.daysLeft", { count: item.days_left ?? 0 })}
                  </span>
                )}
                <span
                  className={cn(
                    "rounded px-2 py-0.5 text-xs font-semibold",
                    STATUS_STYLE[item.status] ?? STATUS_STYLE.closed,
                  )}
                >
                  {t(`cabinetReception.status.${item.status}`, item.status)}
                </span>
              </div>
            </div>

            <p className="mt-3 whitespace-pre-line rounded-md bg-[rgb(var(--bg))] p-3 text-sm">
              {item.message}
            </p>

            {item.answer ? (
              <div className="mt-3 rounded-md border border-emerald-200 bg-emerald-50 p-3">
                <p className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-emerald-800">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden />
                  {t("cabinetReception.yourAnswer")}
                  {item.answered_at && ` · ${new Date(item.answered_at).toLocaleDateString()}`}
                </p>
                <p className="whitespace-pre-line text-sm text-emerald-900">{item.answer}</p>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => {
                  setActive(item);
                  setAnswer("");
                  setError(null);
                }}
                className="mt-3 inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
              >
                <MessageSquareText className="h-4 w-4" aria-hidden />
                {t("cabinetReception.reply")}
              </button>
            )}
          </li>
        ))}
      </ul>

      {/* Javob yozish */}
      <Modal open={Boolean(active)} onClose={() => setActive(null)} title={t("cabinetReception.reply")}>
        {active && (
          <div className="space-y-4">
            <div className="rounded-md bg-[rgb(var(--bg))] p-3 text-sm">
              <p className="font-semibold">{active.subject}</p>
              <p className="mt-1 whitespace-pre-line text-[rgb(var(--text-muted))]">
                {active.message}
              </p>
            </div>

            {error && <p className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}

            <Field label={t("cabinetReception.answerLabel")} required>
              <textarea
                className={cn(inputClass, "h-32 py-2")}
                value={answer}
                onChange={(event) => setAnswer(event.target.value)}
                placeholder={t("cabinetReception.answerPlaceholder")}
              />
            </Field>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setActive(null)}
                className="h-10 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium"
              >
                {t("common.cancel")}
              </button>
              <button
                type="button"
                disabled={send.isPending || answer.trim().length < 3}
                onClick={() => send.mutate()}
                className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white disabled:opacity-60"
              >
                <Send className="h-4 w-4" aria-hidden />
                {t("cabinetReception.send")}
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
