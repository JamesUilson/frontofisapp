import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, FileSignature, Paperclip } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Field, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { errorMessage, officialApi } from "@/lib/api";
import { cn, formatDate, mediaUrl } from "@/lib/utils";
import type { OfficialDocument } from "@/types/cabinet";

const FILTERS = ["pending", "approved", "rejected", "all"] as const;

/**
 * Arizalarni ko'rib chiqish — bosh koordinator.
 *
 * Tasdiqlangan arizaga hujjat raqami, tasdiq kodi va imzo beriladi;
 * so'ngra u rasmiy blanka sifatida ochiladi.
 */
export default function ApplicationsAdminPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("pending");
  const [active, setActive] = useState<OfficialDocument | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["admin-applications", filter],
    queryFn: () => officialApi.list(filter),
  });

  const decide = useMutation({
    mutationFn: ({ id, approve }: { id: number; approve: boolean }) =>
      officialApi.decide(id, approve, note || null),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-applications"] });
      setActive(null);
      setNote("");
    },
    onError: (err) => setError(errorMessage(err)),
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display text-xl font-extrabold sm:text-2xl">
          {t("applications.adminTitle")}
        </h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
          {t("applications.adminSubtitle")}
        </p>
      </div>

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setFilter(item)}
            className={cn(
              "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
              filter === item
                ? "border-brand-600 bg-brand-600 text-white"
                : "border-[rgb(var(--border))] bg-[rgb(var(--surface))] hover:border-brand-600 hover:text-brand-600",
            )}
          >
            {item === "all" ? t("common.all") : t(`status.${item}`)}
          </button>
        ))}
      </div>

      {isLoading ? (
        <Skeleton className="h-80" />
      ) : (data?.length ?? 0) === 0 ? (
        <p className="rounded-lg border border-dashed border-[rgb(var(--border))] px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">
          {t("applications.empty")}
        </p>
      ) : (
        <ul className="space-y-3">
          {data?.map((item) => (
            <li
              key={item.id}
              className="surface cursor-pointer rounded-lg p-4 transition-colors hover:border-brand-400"
              onClick={() => {
                setActive(item);
                setNote(item.decision_note ?? "");
                setError(null);
              }}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex min-w-0 items-start gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                    <FileSignature className="h-5 w-5" aria-hidden />
                  </span>
                  <div className="min-w-0">
                    <p className="font-semibold leading-snug">{item.subject}</p>
                    <p className="mt-0.5 text-xs text-[rgb(var(--text-muted))]">
                      {item.author_name ?? item.author_id}
                      {item.author_region && ` · ${item.author_region}`} ·{" "}
                      {formatDate(item.created_at)}
                    </p>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  {item.file_path && (
                    <Paperclip className="h-4 w-4 text-[rgb(var(--text-muted))]" aria-hidden />
                  )}
                  <StatusBadge status={item.status} />
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}

      {/* ---------------------------------------------------- ko'rib chiqish */}
      <Modal
        open={active !== null}
        title={active?.subject ?? ""}
        onClose={() => setActive(null)}
        size="lg"
        footer={
          active && (
            <>
              <Button variant="ghost" onClick={() => setActive(null)}>
                {t("common.close")}
              </Button>
              {active.status === "pending" && (
                <>
                  <Button
                    variant="outline"
                    className="text-red-600"
                    loading={decide.isPending}
                    onClick={() => decide.mutate({ id: active.id, approve: false })}
                  >
                    {t("applications.reject")}
                  </Button>
                  <Button
                    loading={decide.isPending}
                    onClick={() => decide.mutate({ id: active.id, approve: true })}
                  >
                    {t("applications.approve")}
                  </Button>
                </>
              )}
            </>
          )
        }
      >
        {active && (
          <div className="space-y-4">
            <dl className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-md bg-[rgb(var(--surface-muted))] p-3">
                <dt className="text-xs text-[rgb(var(--text-muted))]">
                  {t("applications.kind")}
                </dt>
                <dd className="mt-0.5 font-semibold">
                  {t(`applications.kinds.${active.kind}`, active.kind)}
                </dd>
              </div>
              <div className="rounded-md bg-[rgb(var(--surface-muted))] p-3">
                <dt className="text-xs text-[rgb(var(--text-muted))]">
                  {t("applications.recipient")}
                </dt>
                <dd className="mt-0.5 font-semibold">{active.recipient ?? "—"}</dd>
              </div>
            </dl>

            {active.body && (
              <p className="whitespace-pre-wrap rounded-md bg-[rgb(var(--surface-muted))] p-3 text-sm leading-relaxed">
                {active.body}
              </p>
            )}

            {active.file_path && (
              <a
                href={mediaUrl(active.file_path) ?? "#"}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center gap-2 text-sm font-semibold text-brand-600 hover:underline"
              >
                <Paperclip className="h-4 w-4" aria-hidden />
                {active.file_path.split("/").pop()}
              </a>
            )}

            {active.status === "approved" && active.verify_code ? (
              <div className="rounded-md border border-emerald-200 bg-emerald-50 p-4">
                <p className="text-sm font-semibold text-emerald-900">
                  {active.doc_number}-son · {active.verify_code}
                </p>
                <Link
                  to={`/hujjat/${active.verify_code}`}
                  target="_blank"
                  className="mt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-emerald-700 hover:underline"
                >
                  <ExternalLink className="h-4 w-4" aria-hidden />
                  {t("applications.openDocument")}
                </Link>
              </div>
            ) : (
              <Field label={t("applications.note")} hint={t("applications.noteHint")}>
                <textarea
                  className={textareaClass}
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                />
              </Field>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
