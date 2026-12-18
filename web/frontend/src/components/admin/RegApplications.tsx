/**
 * Tadbirga topshirilgan arizalar: filtr, ommaviy tasdiqlash/rad etish,
 * javoblarni ko'rish, ismni to'g'rilash va bedjiklarni yuklab olish.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  ChevronLeft,
  ChevronRight,
  Download,
  FileSpreadsheet,
  IdCard,
  Pencil,
  Printer,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { BadgePrintModal, type BadgePrintSource } from "@/components/admin/BadgePrintModal";
import { Button } from "@/components/ui/Button";
import { inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useRegions } from "@/hooks/useSite";
import { blobErrorMessage, errorMessage, eventRegApi } from "@/lib/api";
import { parseUtc, STATUS_TONE } from "@/lib/eventReg";
import { cn } from "@/lib/utils";
import type { AppStatus, RegApplicationAdmin, RegFormAdmin } from "@/types/eventReg";

type StatusTab = "all" | AppStatus;

function stamp(value: string) {
  const date = parseUtc(value);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(date.getDate())}.${pad(date.getMonth() + 1)}.${date.getFullYear()} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function RegApplications({ form }: { form: RegFormAdmin }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const regions = useRegions();
  const eventId = form.event.id;

  const [tab, setTab] = useState<StatusTab>("pending");
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [region, setRegion] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<number[]>([]);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [rejecting, setRejecting] = useState<number[] | null>(null);
  const [reason, setReason] = useState("");
  const [detail, setDetail] = useState<RegApplicationAdmin | null>(null);
  const [editing, setEditing] = useState<{ last: string; first: string; middle: string; phone: string } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [printing, setPrinting] = useState<BadgePrintSource | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [query]);
  useEffect(() => {
    setPage(1);
    setSelected([]);
  }, [tab, debounced, region]);

  const list = useQuery({
    queryKey: ["event-reg-apps", eventId, tab, debounced, region, page],
    queryFn: () =>
      eventRegApi.applications(eventId, {
        status: tab === "all" ? undefined : tab,
        q: debounced || undefined,
        region: region || undefined,
        page,
        per_page: 50,
      }),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["event-reg-apps", eventId] });
    void queryClient.invalidateQueries({ queryKey: ["event-reg-admin", eventId] });
    void queryClient.invalidateQueries({ queryKey: ["event-reg-overview"] });
  };

  const decide = useMutation({
    mutationFn: (payload: { ids: number[]; approve: boolean; reason?: string }) =>
      eventRegApi.decide(eventId, payload.ids, payload.approve, payload.reason),
    onSuccess: (result, payload) => {
      setMessage({
        tone: "ok",
        text: payload.approve ? t("eventRegAdmin.approvedN", { count: result.affected }) : t("eventRegAdmin.rejectedN", { count: result.affected }),
      });
      setSelected([]);
      setRejecting(null);
      setReason("");
      setDetail(null);
      refresh();
    },
    onError: (error) => setMessage({ tone: "error", text: errorMessage(error) }),
  });

  const edit = useMutation({
    mutationFn: () =>
      eventRegApi.edit(detail!.id, {
        last_name: editing!.last.trim() || null,
        first_name: editing!.first.trim(),
        middle_name: editing!.middle.trim() || null,
        phone: editing!.phone.trim(),
      }),
    onSuccess: (row) => {
      setDetail(row);
      setEditing(null);
      refresh();
    },
    onError: (error) => setMessage({ tone: "error", text: errorMessage(error) }),
  });

  const remove = useMutation({
    mutationFn: (id: number) => eventRegApi.remove(id),
    onSuccess: () => {
      setDetail(null);
      refresh();
    },
    onError: (error) => setMessage({ tone: "error", text: errorMessage(error) }),
  });

  const run = async (key: string, action: () => Promise<void>) => {
    setBusy(key);
    setMessage(null);
    try {
      await action();
    } catch (error) {
      setMessage({ tone: "error", text: await blobErrorMessage(error) });
    } finally {
      setBusy(null);
    }
  };

  const items = list.data?.items ?? [];
  const counts = list.data?.counts ?? form.counts;
  const allChecked = items.length > 0 && items.every((item) => selected.includes(item.id));
  const selectedApproved = useMemo(
    () => items.filter((item) => selected.includes(item.id) && item.status === "approved").map((item) => item.id),
    [items, selected],
  );
  const printOne = (item: RegApplicationAdmin) =>
    setPrinting({
      title: `${item.badge_id ?? ""} · ${item.badge_name}`,
      filename: `bedjik-${item.badge_id}.pdf`,
      layout: form.badge_layout ?? "fold",
      load: (layout) => eventRegApi.adminBadgeBlob(item.id, layout),
    });
  const printMany = (ids?: number[]) =>
    setPrinting({
      title: ids?.length
        ? t("eventRegAdmin.badgesN", { count: ids.length })
        : t("eventRegAdmin.allBadges", { count: counts.approved }),
      filename: `bedjiklar-${eventId}.pdf`,
      layout: form.badge_layout ?? "fold",
      load: (layout) => eventRegApi.badgesBlob(eventId, ids, layout),
    });
  const canBadge = (item: RegApplicationAdmin) => form.badge_enabled && item.status === "approved" && !!item.badge_id;
  const toggle = (id: number) => setSelected((current) => (current.includes(id) ? current.filter((x) => x !== id) : [...current, id]));

  const tabs: { key: StatusTab; count: number }[] = [
    { key: "pending", count: counts.pending },
    { key: "approved", count: counts.approved },
    { key: "rejected", count: counts.rejected },
    { key: "all", count: counts.total },
  ];

  return (
    <div className="space-y-4">
      {/* Yuqori amallar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex flex-wrap gap-1 rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1">
          {tabs.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setTab(item.key)}
              aria-pressed={tab === item.key}
              className={cn(
                "inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-sm font-medium transition-colors",
                tab === item.key ? "bg-brand-600 text-white" : "hover:text-brand-600",
              )}
            >
              {t(`eventRegAdmin.tabs.${item.key}`)}
              <span className={cn("rounded-full px-1.5 text-[11px] font-bold", tab === item.key ? "bg-white/20" : "bg-[rgb(var(--surface-muted))]")}>
                {item.count}
              </span>
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          {form.badge_enabled && counts.approved > 0 && (
            <Button size="sm" variant="ghost" onClick={() => printMany()} title={t("eventRegAdmin.printAll")}>
              <Printer className="h-4 w-4" aria-hidden />
              {t("eventRegAdmin.printAll")}
            </Button>
          )}
          {form.badge_enabled && counts.approved > 0 && (
            <Button
              size="sm"
              loading={busy === "all-badges"}
              onClick={() => void run("all-badges", () => eventRegApi.badges(eventId, `bedjiklar-${eventId}.pdf`))}
            >
              <IdCard className="h-4 w-4" aria-hidden />
              {t("eventRegAdmin.allBadges", { count: counts.approved })}
            </Button>
          )}
          <Button
            size="sm"
            variant="ghost"
            loading={busy === "xlsx"}
            onClick={() => void run("xlsx", () => eventRegApi.exportXlsx(eventId, `arizalar-${eventId}.xlsx`))}
          >
            <FileSpreadsheet className="h-4 w-4" aria-hidden />
            Excel
          </Button>
        </div>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <label className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
          <input
            className={cn(inputClass, "pl-9")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("eventRegAdmin.searchPh")}
          />
        </label>
        <select className={cn(inputClass, "sm:w-60")} value={region} onChange={(event) => setRegion(event.target.value)}>
          <option value="">{t("eventRegAdmin.allRegions")}</option>
          {(regions.data ?? []).map((item) => (
            <option key={item.code} value={item.code}>
              {item.name}
            </option>
          ))}
        </select>
      </div>

      {message && (
        <p
          className={cn(
            "flex items-center justify-between gap-3 rounded-lg px-4 py-3 text-sm",
            message.tone === "ok" ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700",
          )}
        >
          {message.text}
          <button type="button" onClick={() => setMessage(null)} aria-label={t("common.close")}>
            <X className="h-4 w-4" aria-hidden />
          </button>
        </p>
      )}

      {/* Ommaviy amallar */}
      {selected.length > 0 && (
        <div className="sticky top-2 z-20 flex flex-wrap items-center gap-2 rounded-xl bg-ink-900 px-4 py-3 text-white shadow-pop">
          <span className="mr-auto text-sm font-semibold">{t("eventRegAdmin.selected", { count: selected.length })}</span>
          <Button size="sm" className="bg-emerald-500 hover:bg-emerald-600" loading={decide.isPending} onClick={() => decide.mutate({ ids: selected, approve: true })}>
            <Check className="h-4 w-4" aria-hidden />
            {t("eventRegAdmin.approve")}
          </Button>
          <Button size="sm" className="bg-red-500 hover:bg-red-600" onClick={() => setRejecting(selected)}>
            <X className="h-4 w-4" aria-hidden />
            {t("eventRegAdmin.reject")}
          </Button>
          {form.badge_enabled && selectedApproved.length > 0 && (
            <Button
              size="sm"
              variant="ghost"
              className="text-white hover:bg-white/10"
              loading={busy === "selected-badges"}
              onClick={() => void run("selected-badges", () => eventRegApi.badges(eventId, `bedjiklar-${eventId}.pdf`, selectedApproved))}
            >
              <Download className="h-4 w-4" aria-hidden />
              {t("eventRegAdmin.badgesN", { count: selectedApproved.length })}
            </Button>
          )}
          {form.badge_enabled && selectedApproved.length > 0 && (
            <Button size="sm" variant="ghost" className="text-white hover:bg-white/10" onClick={() => printMany(selectedApproved)}>
              <Printer className="h-4 w-4" aria-hidden />
              {t("eventRegAdmin.print")}
            </Button>
          )}
          <button type="button" onClick={() => setSelected([])} className="rounded p-1.5 hover:bg-white/10" aria-label={t("common.cancel")}>
            <X className="h-4 w-4" aria-hidden />
          </button>
        </div>
      )}

      {/* Ro'yxat */}
      {list.isLoading ? (
        <Skeleton className="h-80" />
      ) : items.length === 0 ? (
        <p className="surface rounded-lg px-4 py-12 text-center text-sm text-[rgb(var(--text-muted))]">{t("eventRegAdmin.noApplications")}</p>
      ) : (
        <div className="surface overflow-hidden rounded-lg">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-sm">
              <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs text-[rgb(var(--text-muted))]">
                <tr>
                  <th className="w-10 px-4 py-2">
                    <input
                      type="checkbox"
                      className="h-4 w-4 accent-brand-600"
                      checked={allChecked}
                      onChange={() => setSelected(allChecked ? [] : items.map((item) => item.id))}
                      aria-label={t("eventRegAdmin.selectAll")}
                    />
                  </th>
                  <th className="px-3 py-2 font-medium">{t("eventRegAdmin.colName")}</th>
                  <th className="px-3 py-2 font-medium">{t("eventReg.phone")}</th>
                  <th className="px-3 py-2 font-medium">{t("eventReg.region")}</th>
                  <th className="px-3 py-2 font-medium">{t("eventRegAdmin.colDate")}</th>
                  <th className="px-3 py-2 font-medium">{t("eventRegAdmin.colStatus")}</th>
                  {form.badge_enabled && <th className="w-12 px-2 py-2" aria-label={t("eventRegAdmin.badgePreview")} />}
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr
                    key={item.id}
                    className={cn(
                      "cursor-pointer border-t border-[rgb(var(--border))] transition-colors hover:bg-[rgb(var(--surface-muted))]",
                      selected.includes(item.id) && "bg-brand-50/60",
                    )}
                    onClick={() => setDetail(item)}
                  >
                    <td className="px-4 py-2.5" onClick={(event) => event.stopPropagation()}>
                      <input
                        type="checkbox"
                        className="h-4 w-4 accent-brand-600"
                        checked={selected.includes(item.id)}
                        onChange={() => toggle(item.id)}
                        aria-label={item.badge_name}
                      />
                    </td>
                    <td className="px-3 py-2.5">
                      <p className="font-medium">{[item.last_name, item.first_name, item.middle_name].filter(Boolean).join(" ")}</p>
                      <p className="font-mono text-[11px] text-[rgb(var(--text-muted))]">{item.code}</p>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">{item.phone}</td>
                    <td className="px-3 py-2.5 text-[rgb(var(--text-muted))]">{item.region_name ?? "—"}</td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-[rgb(var(--text-muted))]">{stamp(item.created_at)}</td>
                    <td className="px-3 py-2.5">
                      <span className={cn("inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ring-1", STATUS_TONE[item.status])}>
                        {t(`eventReg.status.${item.status}`)}
                      </span>
                      {item.badge_id && <span className="ml-2 font-display text-xs font-bold text-brand-700">{item.badge_id}</span>}
                    </td>
                    {form.badge_enabled && (
                      <td className="px-2 py-2.5 text-right" onClick={(event) => event.stopPropagation()}>
                        {canBadge(item) && (
                          <button
                            type="button"
                            onClick={() => printOne(item)}
                            title={t("eventRegAdmin.badgePreview")}
                            aria-label={`${t("eventRegAdmin.badgePreview")}: ${item.badge_name}`}
                            className="inline-flex h-8 w-8 items-center justify-center rounded-md text-brand-600 ring-1 ring-brand-100 transition-colors hover:bg-brand-600 hover:text-white hover:ring-brand-600"
                          >
                            <Printer className="h-4 w-4" aria-hidden />
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {(list.data?.pages ?? 1) > 1 && (
            <div className="flex items-center justify-between border-t border-[rgb(var(--border))] px-4 py-2.5 text-sm">
              <span className="text-[rgb(var(--text-muted))]">
                {t("eventRegAdmin.pageOf", { page, pages: list.data?.pages, total: list.data?.total })}
              </span>
              <div className="flex gap-1">
                <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))] disabled:opacity-30" aria-label="←">
                  <ChevronLeft className="h-4 w-4" aria-hidden />
                </button>
                <button type="button" disabled={page >= (list.data?.pages ?? 1)} onClick={() => setPage(page + 1)} className="rounded p-1.5 hover:bg-[rgb(var(--surface-muted))] disabled:opacity-30" aria-label="→">
                  <ChevronRight className="h-4 w-4" aria-hidden />
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Rad etish sababi */}
      <Modal
        open={rejecting !== null}
        title={t("eventRegAdmin.rejectTitle", { count: rejecting?.length ?? 0 })}
        onClose={() => setRejecting(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setRejecting(null)}>
              {t("common.cancel")}
            </Button>
            <Button
              className="bg-red-600 hover:bg-red-700"
              loading={decide.isPending}
              disabled={!reason.trim()}
              onClick={() => rejecting && decide.mutate({ ids: rejecting, approve: false, reason: reason.trim() })}
            >
              {t("eventRegAdmin.reject")}
            </Button>
          </>
        }
      >
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">{t("eventRegAdmin.reason")}</span>
          <textarea className={textareaClass} value={reason} maxLength={500} onChange={(event) => setReason(event.target.value)} autoFocus />
          <span className="mt-1 block text-xs text-[rgb(var(--text-muted))]">{t("eventRegAdmin.reasonHint")}</span>
        </label>
      </Modal>

      {/* Ariza tafsiloti */}
      <Modal open={detail !== null} title={detail ? detail.code : ""} onClose={() => { setDetail(null); setEditing(null); }} size="lg">
        {detail && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className={cn("inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ring-1", STATUS_TONE[detail.status])}>
                {t(`eventReg.status.${detail.status}`)}
                {detail.badge_id && ` · ${detail.badge_id}`}
              </span>
              <span className="text-xs text-[rgb(var(--text-muted))]">{stamp(detail.created_at)}</span>
            </div>

            {editing ? (
              <div className="grid gap-3 rounded-xl bg-[rgb(var(--surface-muted))] p-4 sm:grid-cols-2">
                {(["last", "first", "middle", "phone"] as const).map((key) => (
                  <label key={key} className="block">
                    <span className="mb-1 block text-xs font-medium">
                      {t(key === "last" ? "eventReg.lastName" : key === "first" ? "eventReg.firstName" : key === "middle" ? "eventReg.middleName" : "eventReg.phone")}
                    </span>
                    <input className={inputClass} value={editing[key]} onChange={(event) => setEditing({ ...editing, [key]: event.target.value })} />
                  </label>
                ))}
                <div className="flex justify-end gap-2 sm:col-span-2">
                  <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>
                    {t("common.cancel")}
                  </Button>
                  <Button size="sm" loading={edit.isPending} onClick={() => edit.mutate()}>
                    {t("common.save")}
                  </Button>
                </div>
              </div>
            ) : (
              <dl className="grid gap-3 rounded-xl bg-[rgb(var(--surface-muted))] p-4 text-sm sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <dt className="text-xs text-[rgb(var(--text-muted))]">{t("eventRegAdmin.colName")}</dt>
                  <dd className="flex items-center gap-2 font-semibold">
                    {[detail.last_name, detail.first_name, detail.middle_name].filter(Boolean).join(" ")}
                    <button
                      type="button"
                      onClick={() =>
                        setEditing({
                          last: detail.last_name ?? "",
                          first: detail.first_name,
                          middle: detail.middle_name ?? "",
                          phone: detail.phone,
                        })
                      }
                      className="rounded p-1 text-brand-600 hover:bg-brand-50"
                      title={t("common.edit")}
                      aria-label={t("common.edit")}
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden />
                    </button>
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-[rgb(var(--text-muted))]">{t("eventReg.badgePreview")}</dt>
                  <dd className="font-display font-bold uppercase text-brand-800">{detail.badge_name}</dd>
                </div>
                <div>
                  <dt className="text-xs text-[rgb(var(--text-muted))]">{t("eventReg.phone")}</dt>
                  <dd>{detail.phone}</dd>
                </div>
                <div>
                  <dt className="text-xs text-[rgb(var(--text-muted))]">{t("eventReg.region")}</dt>
                  <dd>{detail.region_name ?? "—"}</dd>
                </div>
                {detail.user_id && (
                  <div>
                    <dt className="text-xs text-[rgb(var(--text-muted))]">{t("eventRegAdmin.account")}</dt>
                    <dd className="font-mono">{detail.user_id}</dd>
                  </div>
                )}
              </dl>
            )}

            {detail.answers.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-sm font-bold">{t("eventRegAdmin.answers")}</h3>
                {detail.answers.map((answer) => (
                  <div key={answer.id} className="rounded-lg border border-[rgb(var(--border))] px-4 py-3">
                    <p className="text-xs text-[rgb(var(--text-muted))]">{answer.label}</p>
                    <p className="mt-0.5 whitespace-pre-line text-sm font-medium">{answer.value}</p>
                  </div>
                ))}
              </div>
            )}

            {detail.reject_reason && (
              <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">
                <b>{t("eventReg.reason")}:</b> {detail.reject_reason}
              </p>
            )}

            <div className="flex flex-wrap justify-end gap-2 border-t border-[rgb(var(--border))] pt-4">
              <Button
                size="sm"
                variant="ghost"
                className="mr-auto text-red-600 hover:bg-red-50"
                loading={remove.isPending}
                onClick={() => {
                  if (window.confirm(t("eventRegAdmin.confirmDelete"))) remove.mutate(detail.id);
                }}
              >
                <Trash2 className="h-4 w-4" aria-hidden />
                {t("common.delete")}
              </Button>
              {detail.status !== "rejected" && (
                <Button size="sm" className="bg-red-500 hover:bg-red-600" onClick={() => setRejecting([detail.id])}>
                  <X className="h-4 w-4" aria-hidden />
                  {t("eventRegAdmin.reject")}
                </Button>
              )}
              {detail.status !== "approved" ? (
                <Button size="sm" className="bg-emerald-600 hover:bg-emerald-700" loading={decide.isPending} onClick={() => decide.mutate({ ids: [detail.id], approve: true })}>
                  <Check className="h-4 w-4" aria-hidden />
                  {t("eventRegAdmin.approve")}
                </Button>
              ) : (
                form.badge_enabled && (
                  <>
                  <Button size="sm" variant="ghost" onClick={() => printOne(detail)}>
                    <Printer className="h-4 w-4" aria-hidden />
                    {t("eventRegAdmin.badgePreview")}
                  </Button>
                  <Button
                    size="sm"
                    loading={busy === `badge-${detail.id}`}
                    onClick={() => void run(`badge-${detail.id}`, () => eventRegApi.adminBadge(detail.id, `bedjik-${detail.badge_id}.pdf`))}
                  >
                    <Download className="h-4 w-4" aria-hidden />
                    {t("eventReg.downloadBadge")}
                  </Button>
                  </>
                )
              )}
            </div>
          </div>
        )}
      </Modal>

      <BadgePrintModal source={printing} onClose={() => setPrinting(null)} />
    </div>
  );
}
