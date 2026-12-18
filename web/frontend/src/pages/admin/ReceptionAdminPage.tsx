import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  BellRing,
  CheckCircle2,
  Clock,
  Mail,
  MessageSquareReply,
  Phone,
  Trash2,
  UserRound,
} from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { BulkBar } from "@/components/admin/BulkBar";
import { Column, DataTable, Pagination } from "@/components/admin/DataTable";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useBulk } from "@/hooks/useBulk";
import { useRegions } from "@/hooks/useSite";
import { adminApi, errorMessage } from "@/lib/api";
import { cn, formatDate, formatDateTime } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { ContactMessageRow } from "@/types/admin";

const FILTERS = ["new", "in_review", "overdue", "answered", "closed", "all"] as const;

const STATUS_TONE: Record<string, string> = {
  new: "bg-amber-50 text-amber-700 ring-amber-200",
  in_review: "bg-blue-50 text-blue-700 ring-blue-200",
  answered: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  closed: "bg-slate-100 text-slate-600 ring-slate-200",
};

export default function ReceptionAdminPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const isSuper = user?.role === "debugger";
  const { data: regions } = useRegions();

  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("new");
  const [region, setRegion] = useState("");
  const [page, setPage] = useState(1);
  const [active, setActive] = useState<ContactMessageRow | null>(null);
  const [answer, setAnswer] = useState("");
  const [assignRegion, setAssignRegion] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["admin-reception", { filter, region, page }],
    queryFn: () => adminApi.reception({ status: filter, region_code: region || undefined, page }),
  });
  const stats = useQuery({ queryKey: ["reception-stats"], queryFn: adminApi.receptionStats });
  const overview = useQuery({
    queryKey: ["reception-overview"],
    queryFn: adminApi.receptionOverview,
    enabled: isSuper,
  });

  const bulk = useBulk("reception", ["admin-reception", "reception-stats"]);

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-reception"] });
    void queryClient.invalidateQueries({ queryKey: ["reception-stats"] });
    void queryClient.invalidateQueries({ queryKey: ["reception-overview"] });
  };

  const reply = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) => adminApi.answerMessage(id, answer, status),
    onSuccess: () => {
      refresh();
      setActive(null);
      setAnswer("");
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const assign = useMutation({
    mutationFn: ({ id, region_code }: { id: number; region_code: string }) =>
      adminApi.assignMessage(id, { region_code }),
    onSuccess: () => {
      refresh();
      setActive(null);
      setNotice(t("admin.reception.assigned"));
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const remind = useMutation({
    mutationFn: adminApi.remindReception,
    onSuccess: (result) => setNotice(result.detail),
    onError: (err) => setError(errorMessage(err)),
  });

  const columns: Column<ContactMessageRow>[] = [
    {
      key: "ticket",
      header: "№",
      render: (row) => (
        <div className="min-w-0">
          <p className="font-mono text-xs font-semibold">{row.ticket}</p>
          <p className="text-[11px] text-[rgb(var(--text-muted))]">{formatDate(row.created_at, lang)}</p>
        </div>
      ),
    },
    {
      key: "author",
      header: t("admin.reception.author"),
      render: (row) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{row.full_name}</p>
          <p className="truncate text-xs text-[rgb(var(--text-muted))]">{row.phone ?? row.email ?? "—"}</p>
        </div>
      ),
    },
    {
      key: "subject",
      header: t("reception.subject"),
      render: (row) => (
        <div className="min-w-0">
          <p className="line-clamp-2 text-sm">{row.subject}</p>
          {(row.assigned_name ?? row.member_name) && (
            <p className="mt-0.5 inline-flex items-center gap-1 text-xs text-brand-600">
              <UserRound className="h-3 w-3" aria-hidden />
              {t("admin.reception.assignedTo", {
                name: row.assigned_name ?? row.member_name,
              })}
            </p>
          )}
          {row.answered_name && (
            <p className="mt-0.5 inline-flex items-center gap-1 text-xs text-emerald-600">
              <CheckCircle2 className="h-3 w-3" aria-hidden />
              {t("admin.reception.answeredBy", { name: row.answered_name })}
            </p>
          )}
        </div>
      ),
    },
    {
      key: "deadline",
      header: t("admin.reception.deadline"),
      hideOnMobile: true,
      render: (row) => {
        if (row.status === "answered" || row.status === "closed") {
          return (
            <span className="text-xs text-emerald-600">
              {row.answered_at ? formatDate(row.answered_at, lang) : "—"}
            </span>
          );
        }
        if (row.days_left === null) return <span className="text-xs text-[rgb(var(--text-muted))]">—</span>;
        return (
          <span
            className={cn(
              "inline-flex items-center gap-1 text-xs font-semibold",
              row.is_overdue ? "text-red-600" : row.days_left <= 3 ? "text-amber-600" : "text-[rgb(var(--text-muted))]",
            )}
          >
            {row.is_overdue ? <AlertTriangle className="h-3.5 w-3.5" aria-hidden /> : <Clock className="h-3.5 w-3.5" aria-hidden />}
            {row.is_overdue
              ? t("admin.reception.overdueDays", { count: Math.abs(row.days_left) })
              : t("cabinet.daysLeft", { count: row.days_left })}
          </span>
        );
      },
    },
    {
      key: "status",
      header: t("admin.users.status"),
      render: (row) => (
        <span
          className={cn(
            "inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1",
            STATUS_TONE[row.status] ?? STATUS_TONE.closed,
          )}
        >
          {t(`admin.reception.status.${row.status}`, row.status)}
        </span>
      ),
    },
    {
      key: "actions",
      header: "",
      className: "text-right",
      render: (row) => (
        <button
          type="button"
          onClick={(event) => {
            event.stopPropagation();
            if (window.confirm(t("admin.cms.confirmDelete"))) {
              void adminApi.deleteMessage(row.id).then(refresh);
            }
          }}
          className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
        >
          <Trash2 className="h-4 w-4" aria-hidden />
        </button>
      ),
    },
  ];

  const cards = [
    { key: "new", value: stats.data?.new ?? 0, tone: "text-amber-600" },
    { key: "in_review", value: stats.data?.in_review ?? 0, tone: "text-blue-600" },
    { key: "answered", value: stats.data?.answered ?? 0, tone: "text-emerald-600" },
    { key: "overdue", value: stats.data?.overdue ?? 0, tone: "text-red-600" },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.reception.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("admin.reception.subtitle")}</p>
        </div>
        <Button variant="outline" size="sm" loading={remind.isPending} onClick={() => remind.mutate()}>
          <BellRing className="h-4 w-4" aria-hidden />
          {t("admin.reception.remind")}
        </Button>
      </div>

      {notice && (
        <p className="flex items-center justify-between rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {notice}
          <button type="button" onClick={() => setNotice(null)} className="font-bold">×</button>
        </p>
      )}
      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => (
          <button
            key={card.key}
            type="button"
            onClick={() => {
              setFilter(card.key as (typeof FILTERS)[number]);
              setPage(1);
            }}
            className={cn(
              "surface rounded-lg p-4 text-left transition-all hover:-translate-y-0.5 hover:shadow-card",
              filter === card.key && "border-brand-600",
            )}
          >
            <p className="text-sm text-[rgb(var(--text-muted))]">
              {t(`admin.reception.status.${card.key}`, card.key)}
            </p>
            <p className={cn("mt-1 font-display text-2xl font-extrabold", card.tone)}>{card.value}</p>
          </button>
        ))}
      </div>

      {(stats.data?.avg_response_days ?? 0) > 0 && (
        <p className="text-sm text-[rgb(var(--text-muted))]">
          {t("admin.reception.avgResponse", { days: stats.data?.avg_response_days })}
        </p>
      )}

      {isSuper && (overview.data?.length ?? 0) > 0 && (
        <section className="surface overflow-hidden rounded-lg">
          <div className="border-b border-[rgb(var(--border))] p-5">
            <h2 className="font-display text-base font-bold">{t("admin.reception.controlTitle")}</h2>
            <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{t("admin.reception.controlHint")}</p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))] text-xs uppercase tracking-wide text-[rgb(var(--text-muted))]">
                  <th className="px-4 py-3 text-left">{t("admin.users.district")}</th>
                  <th className="px-4 py-3 text-right">{t("common.all")}</th>
                  <th className="px-4 py-3 text-right">{t("admin.reception.status.new")}</th>
                  <th className="px-4 py-3 text-right">{t("admin.reception.status.answered")}</th>
                  <th className="px-4 py-3 text-right">{t("status.overdue")}</th>
                  <th className="hidden px-4 py-3 text-right md:table-cell">{t("admin.reception.avgDays")}</th>
                  <th className="hidden px-4 py-3 text-left lg:table-cell">{t("admin.reception.responsible")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgb(var(--border))]">
                {(overview.data ?? []).map((row) => {
                  const item = row as Record<string, unknown>;
                  const overdue = Number(item.overdue ?? 0);
                  return (
                    <tr
                      key={String(item.code ?? "none")}
                      className={cn("hover:bg-[rgb(var(--surface-muted))]", overdue > 0 && "bg-red-50/40")}
                    >
                      <td className="px-4 py-3 font-medium">{String(item.name)}</td>
                      <td className="px-4 py-3 text-right">{String(item.total)}</td>
                      <td className="px-4 py-3 text-right text-amber-600">{String(item.new)}</td>
                      <td className="px-4 py-3 text-right text-emerald-600">{String(item.answered)}</td>
                      <td className={cn("px-4 py-3 text-right font-bold", overdue > 0 ? "text-red-600" : "text-[rgb(var(--text-muted))]")}>
                        {overdue}
                      </td>
                      <td className="hidden px-4 py-3 text-right md:table-cell">{String(item.avg_response_days)}</td>
                      <td className="hidden max-w-[240px] truncate px-4 py-3 text-xs text-[rgb(var(--text-muted))] lg:table-cell">
                        {String(item.responsible)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {FILTERS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => {
              setFilter(item);
              setPage(1);
            }}
            className={cn(
              "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
              filter === item
                ? "border-brand-600 bg-brand-600 text-white"
                : "border-[rgb(var(--border))] bg-[rgb(var(--surface))] hover:border-brand-600 hover:text-brand-600",
            )}
          >
            {item === "all" ? t("common.all") : item === "overdue" ? t("status.overdue") : t(`admin.reception.status.${item}`)}
          </button>
        ))}

        {isSuper && (
          <select
            className={cn(inputClass, "ml-auto w-56")}
            value={region}
            onChange={(event) => {
              setRegion(event.target.value);
              setPage(1);
            }}
          >
            <option value="">{t("admin.users.allDistricts")}</option>
            {regions?.map((item) => (
              <option key={item.code} value={item.code}>
                {item.name}
              </option>
            ))}
          </select>
        )}
      </div>

      {isLoading ? (
        <Skeleton className="h-96" />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={data?.items ?? []}
            rowKey={(row) => row.id}
            onRowClick={(row) => {
              setActive(row);
              setAnswer(row.answer ?? "");
              setAssignRegion(row.region_code ?? "");
              setError(null);
            }}
            empty={t("admin.reception.empty")}
            selectable
            selected={bulk.selected}
            onSelectedChange={bulk.setSelected}
          />
          <Pagination page={page} pages={data?.pages ?? 1} onChange={setPage} />

          <BulkBar
            count={bulk.selected.length}
            total={data?.items.length}
            loading={bulk.isPending}
            onClear={bulk.clear}
            onSelectAll={() => bulk.setSelected((data?.items ?? []).map((row) => row.id))}
            onAction={bulk.run}
            actions={[
              { key: "close", label: t("admin.bulk.close") },
              {
                key: "delete",
                label: t("common.delete"),
                tone: "danger",
                confirm: t("admin.bulk.confirmDelete", { count: bulk.selected.length }),
              },
            ]}
          />
        </>
      )}

      <Modal
        open={active !== null}
        title={active ? `${active.ticket} — ${active.subject}` : ""}
        onClose={() => setActive(null)}
        size="lg"
        footer={
          active && (
            <>
              <Button variant="ghost" onClick={() => setActive(null)}>
                {t("common.close")}
              </Button>
              <Button
                variant="outline"
                loading={reply.isPending}
                onClick={() => reply.mutate({ id: active.id, status: "in_review" })}
              >
                {t("admin.reception.markInReview")}
              </Button>
              <Button loading={reply.isPending} onClick={() => reply.mutate({ id: active.id, status: "answered" })}>
                <MessageSquareReply className="h-4 w-4" aria-hidden />
                {t("admin.reception.sendAnswer")}
              </Button>
            </>
          )
        }
      >
        {active && (
          <div className="space-y-4">
            {active.is_overdue && (
              <p className="flex items-center gap-2 rounded-md bg-red-50 px-4 py-3 text-sm font-medium text-red-700">
                <AlertTriangle className="h-4 w-4" aria-hidden />
                {t("admin.reception.overdueWarning", { count: Math.abs(active.days_left ?? 0) })}
              </p>
            )}

            <div className="flex flex-wrap gap-4 text-sm text-[rgb(var(--text-muted))]">
              <span className="font-medium text-[rgb(var(--text))]">{active.full_name}</span>
              {active.phone && (
                <a href={`tel:${active.phone}`} className="inline-flex items-center gap-1.5 hover:text-brand-600">
                  <Phone className="h-3.5 w-3.5" aria-hidden />
                  {active.phone}
                </a>
              )}
              {active.email && (
                <a href={`mailto:${active.email}`} className="inline-flex items-center gap-1.5 hover:text-brand-600">
                  <Mail className="h-3.5 w-3.5" aria-hidden />
                  {active.email}
                </a>
              )}
              <span>{formatDateTime(active.created_at, lang)}</span>
              {(active.assigned_name ?? active.member_name) && (
                <span className="inline-flex items-center gap-1.5 text-brand-600">
                  <UserRound className="h-3.5 w-3.5" aria-hidden />
                  {t("admin.reception.assignedTo", {
                    name: active.assigned_name ?? active.member_name,
                  })}
                </span>
              )}
            </div>

            <div className="whitespace-pre-wrap rounded-md bg-[rgb(var(--surface-muted))] p-4 text-sm leading-relaxed">
              {active.message}
            </div>

            {/* Koordinator bergan javob — admin uni shu yerda ko'radi */}
            {active.answer && (
              <div className="rounded-md border border-emerald-200 bg-emerald-50 p-4">
                <p className="mb-1 flex flex-wrap items-center gap-1.5 text-xs font-semibold text-emerald-800">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden />
                  {active.answered_name
                    ? t("admin.reception.answeredBy", { name: active.answered_name })
                    : t("admin.reception.answer")}
                  {active.answered_at && ` · ${formatDateTime(active.answered_at, lang)}`}
                </p>
                <p className="whitespace-pre-wrap text-sm leading-relaxed text-emerald-900">
                  {active.answer}
                </p>
              </div>
            )}

            <Field label={t("admin.reception.answer")} hint={t("admin.reception.answerHint")}>
              <textarea className={textareaClass} value={answer} onChange={(event) => setAnswer(event.target.value)} />
            </Field>

            {isSuper && (
              <Field label={t("admin.reception.assign")} hint={t("admin.reception.assignHint")}>
                <div className="flex gap-2">
                  <select
                    className={inputClass}
                    value={assignRegion}
                    onChange={(event) => setAssignRegion(event.target.value)}
                  >
                    <option value="">—</option>
                    {regions?.map((item) => (
                      <option key={item.code} value={item.code}>
                        {item.name}
                      </option>
                    ))}
                  </select>
                  <Button
                    variant="outline"
                    disabled={!assignRegion}
                    loading={assign.isPending}
                    onClick={() => assign.mutate({ id: active.id, region_code: assignRegion })}
                  >
                    {t("admin.reception.assignAction")}
                  </Button>
                </div>
              </Field>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
