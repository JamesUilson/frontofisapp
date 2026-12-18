import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpDown,
  Check,
  Clock,
  RotateCcw,
  Search,
  UserPlus,
  X,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { BulkBar } from "@/components/admin/BulkBar";
import { EmptyState } from "@/components/ui/ErrorState";
import { inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useRegions } from "@/hooks/useSite";
import { errorMessage, membershipApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { RotationRow } from "@/types/admin";

type Tab = "pending" | "rotation" | "frozen";

/** Qidiruv uchun matnni soddalashtirish: kichik harf, tutuq belgisi variantlari, bo'shliqlar */
function normalize(value: string | null | undefined): string {
  return (value ?? "")
    .toLowerCase()
    .replace(/[ʻʼ‘’`']/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

/** Har bir so'z topilishi kerak (tartibi muhim emas): «toshkent ali» ham ishlaydi */
function matches(haystack: string, query: string): boolean {
  const words = normalize(query).split(" ").filter(Boolean);
  return words.every((word) => haystack.includes(word));
}

const STATUS_STYLE: Record<string, string> = {
  ok: "bg-emerald-50 text-emerald-700",
  warn: "bg-amber-50 text-amber-700",
  demote: "bg-rose-50 text-rose-700",
};

/**
 * Bosh koordinator paneli:
 *   • Telegram orqali kelgan a'zolarni tasdiqlash
 *   • Koordinatorlarning 2 oylik o'rtacha bali va rotatsiya
 *   • Muzlatilgan hisoblarni qaytarish
 */
export default function MembershipPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<Tab>("pending");
  const [message, setMessage] = useState<string | null>(null);
  const [target, setTarget] = useState<RotationRow | null>(null);
  const [candidate, setCandidate] = useState("");
  const [reason, setReason] = useState("");
  /** Belgilangan arizalar (ommaviy tasdiqlash uchun) */
  const [selected, setSelected] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  /** Filtrlar: hudud, yo'nalish (sektor), OTM/tuman, rotatsiya holati */
  const [regionFilter, setRegionFilter] = useState("");
  const [sectorFilter, setSectorFilter] = useState("");
  const [unitFilter, setUnitFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const pending = useQuery({ queryKey: ["membership-pending"], queryFn: membershipApi.pending });
  const rotation = useQuery({
    queryKey: ["rotation"],
    queryFn: () => membershipApi.rotation(),
    enabled: tab === "rotation",
  });
  const frozen = useQuery({
    queryKey: ["rotation-frozen"],
    queryFn: membershipApi.frozen,
    enabled: tab === "frozen",
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["membership-pending"] });
    queryClient.invalidateQueries({ queryKey: ["rotation"] });
    queryClient.invalidateQueries({ queryKey: ["rotation-frozen"] });
  };

  const decide = useMutation({
    mutationFn: ({ userId, approve }: { userId: string; approve: boolean }) =>
      membershipApi.decide(userId, { approve }),
    onSuccess: (data) => {
      setMessage(data.detail);
      refresh();
    },
    onError: (err) => setMessage(errorMessage(err)),
  });

  const bulk = useMutation({
    mutationFn: (approve: boolean) => membershipApi.bulkDecide(selected, approve),
    onSuccess: (data) => {
      setMessage(data.detail);
      setSelected([]);
      refresh();
    },
    onError: (err) => setMessage(errorMessage(err)),
  });

  const regions = useRegions();
  const regionName = (code: string | null) =>
    regions.data?.find((region) => region.code === code)?.name ?? code ?? "—";

  // Qidiruv: ism, ID, telefon, hudud, sektor va OTM/tuman bo'yicha
  const unitOf = (row: { unit_name?: string | null; unit_note?: string | null }) =>
    row.unit_name ? `u:${row.unit_name}` : row.unit_note ? `n:${normalize(row.unit_note)}` : "";
  const pendingRows = useMemo(() => {
    let rows = pending.data ?? [];
    if (regionFilter) rows = rows.filter((row) => row.district === regionFilter);
    if (sectorFilter) rows = rows.filter((row) => (sectorFilter === "none" ? !row.sector : row.sector === sectorFilter));
    if (unitFilter) rows = rows.filter((row) => unitOf(row) === unitFilter);
    if (!query.trim()) return rows;
    return rows.filter((row) =>
      matches(
        normalize(
          [
            row.full_name,
            row.user_id,
            row.phone,
            (row.phone ?? "").replace(/\D/g, ""),
            regionName(row.district),
            row.unit_name,
            row.unit_note,
            row.sector ? `sektor ${row.sector}` : "",
          ].join(" "),
        ),
        query,
      ),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending.data, query, regions.data, regionFilter, sectorFilter, unitFilter]);
  const rotationRows = useMemo(() => {
    let rows = rotation.data ?? [];
    if (regionFilter) rows = rows.filter((row) => row.district === regionFilter);
    if (statusFilter) rows = rows.filter((row) => row.status === statusFilter);
    if (!query.trim()) return rows;
    return rows.filter((row) =>
      matches(normalize([row.full_name, row.user_id, regionName(row.district), row.candidate?.full_name].join(" ")), query),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rotation.data, query, regions.data, regionFilter, statusFilter]);
  const frozenRows = useMemo(() => {
    let rows = frozen.data ?? [];
    if (regionFilter) rows = rows.filter((row) => row.district === regionFilter);
    if (!query.trim()) return rows;
    return rows.filter((row) =>
      matches(normalize([row.full_name, row.user_id, regionName(row.district), row.frozen_reason].join(" ")), query),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [frozen.data, query, regions.data, regionFilter]);

  // Filtr variantlari — joriy bo'limdagi ma'lumotdan (soni bilan)
  const currentRows: { district: string | null }[] =
    tab === "pending" ? pending.data ?? [] : tab === "rotation" ? rotation.data ?? [] : frozen.data ?? [];
  const regionOptions = useMemo(() => {
    const counts = new Map<string, number>();
    for (const row of currentRows) if (row.district) counts.set(row.district, (counts.get(row.district) ?? 0) + 1);
    return (regions.data ?? [])
      .filter((region) => counts.has(region.code))
      .map((region) => ({ code: region.code, name: region.name, count: counts.get(region.code) ?? 0 }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentRows, regions.data]);
  const unitOptions = useMemo(() => {
    const options = new Map<string, { label: string; listed: boolean; count: number }>();
    for (const row of pending.data ?? []) {
      if (regionFilter && row.district !== regionFilter) continue;
      if (sectorFilter && (sectorFilter === "none" ? row.sector : row.sector !== sectorFilter)) continue;
      const key = unitOf(row);
      if (!key) continue;
      const item = options.get(key) ?? { label: row.unit_name ?? row.unit_note ?? "", listed: Boolean(row.unit_name), count: 0 };
      item.count += 1;
      options.set(key, item);
    }
    return [...options.entries()].sort((a, b) => a[1].label.localeCompare(b[1].label));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending.data, regionFilter, sectorFilter]);
  const filtersActive = Boolean(regionFilter || sectorFilter || unitFilter || statusFilter || query.trim());
  const resetFilters = () => {
    setRegionFilter("");
    setSectorFilter("");
    setUnitFilter("");
    setStatusFilter("");
    setQuery("");
    setSelected([]);
  };

  const pendingIds = pendingRows.map((row) => row.user_id);
  const allChecked = pendingIds.length > 0 && pendingIds.every((id) => selected.includes(id));
  const toggle = (id: string) =>
    setSelected((list) => (list.includes(id) ? list.filter((item) => item !== id) : [...list, id]));

  const rotate = useMutation({
    mutationFn: () =>
      membershipApi.rotate(target?.user_id as string, {
        candidate_id: candidate || undefined,
        reason: reason || undefined,
      }),
    onSuccess: () => {
      setMessage(t("membership.rotated"));
      setTarget(null);
      setCandidate("");
      setReason("");
      refresh();
    },
    onError: (err) => setMessage(errorMessage(err)),
  });

  const restore = useMutation({
    mutationFn: membershipApi.restore,
    onSuccess: () => {
      setMessage(t("membership.restored"));
      refresh();
    },
    onError: (err) => setMessage(errorMessage(err)),
  });

  const tabs: { key: Tab; label: string; count?: number }[] = [
    { key: "pending", label: t("membership.tabs.pending"), count: pending.data?.length },
    { key: "rotation", label: t("membership.tabs.rotation") },
    { key: "frozen", label: t("membership.tabs.frozen") },
  ];

  return (
    <div className="space-y-6">
      <header>
        <h1 className="font-display text-2xl font-bold text-ink-900">{t("membership.title")}</h1>
        <p className="mt-1 text-sm text-ink-500">{t("membership.subtitle")}</p>
      </header>

      {message && (
        <div className="rounded-lg border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-800">
          {message}
        </div>
      )}

      <div className="flex flex-wrap gap-2 border-b border-ink-100">
        {tabs.map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => {
              setTab(item.key);
              setSectorFilter("");
              setUnitFilter("");
              setStatusFilter("");
              setSelected([]);
            }}
            className={cn(
              "-mb-px border-b-2 px-4 py-2 text-sm font-medium transition-colors",
              tab === item.key
                ? "border-brand-600 text-brand-700"
                : "border-transparent text-ink-500 hover:text-ink-800",
            )}
          >
            {item.label}
            {item.count ? (
              <span className="ml-2 rounded-full bg-rose-100 px-2 py-0.5 text-xs font-semibold text-rose-700">
                {item.count}
              </span>
            ) : null}
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <label className="relative w-full min-w-[14rem] flex-1 sm:max-w-md">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" aria-hidden />
          <input
            type="search"
            className={cn(inputClass, "pl-9")}
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setSelected([]);
            }}
            placeholder={t("membership.searchPlaceholder")}
            aria-label={t("common.search")}
          />
        </label>
        {regionOptions.length > 1 && (
          <select
            className={cn(inputClass, "w-auto")}
            value={regionFilter}
            onChange={(event) => {
              setRegionFilter(event.target.value);
              setUnitFilter("");
              setSelected([]);
            }}
            aria-label={t("membership.filters.region")}
          >
            <option value="">{t("membership.filters.allRegions")}</option>
            {regionOptions.map((item) => (
              <option key={item.code} value={item.code}>
                {item.name} ({item.count})
              </option>
            ))}
          </select>
        )}
        {tab === "pending" && (
          <select
            className={cn(inputClass, "w-auto")}
            value={sectorFilter}
            onChange={(event) => {
              setSectorFilter(event.target.value);
              setUnitFilter("");
              setSelected([]);
            }}
            aria-label={t("membership.filters.sector")}
          >
            <option value="">{t("membership.filters.allSectors")}</option>
            <option value="A">{t("sector.titleA")}</option>
            <option value="B">{t("sector.titleB")}</option>
            <option value="none">{t("membership.filters.noSector")}</option>
          </select>
        )}
        {tab === "pending" && unitOptions.length > 0 && (
          <select
            className={cn(inputClass, "w-auto max-w-[18rem]")}
            value={unitFilter}
            onChange={(event) => {
              setUnitFilter(event.target.value);
              setSelected([]);
            }}
            aria-label={t("membership.filters.unit")}
          >
            <option value="">{t("membership.filters.allUnits")}</option>
            {unitOptions.map(([key, item]) => (
              <option key={key} value={key}>
                {item.label}
                {item.listed ? "" : ` — ${t("sectorUnits.notListed")}`} ({item.count})
              </option>
            ))}
          </select>
        )}
        {tab === "rotation" && (
          <select
            className={cn(inputClass, "w-auto")}
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
            aria-label={t("membership.filters.status")}
          >
            <option value="">{t("membership.filters.allStatuses")}</option>
            <option value="demote">{t("membership.filters.statusDemote")}</option>
            <option value="warn">{t("membership.filters.statusWarn")}</option>
            <option value="ok">{t("membership.filters.statusOk")}</option>
          </select>
        )}
        {filtersActive && (
          <button
            type="button"
            onClick={resetFilters}
            className="inline-flex items-center gap-1 rounded-md px-2 py-1.5 text-sm font-medium text-brand-700 hover:bg-brand-50"
          >
            <X className="h-4 w-4" aria-hidden />
            {t("membership.filters.reset")}
          </button>
        )}
        {filtersActive && (
          <span className="text-sm text-ink-500">
            {t("membership.found", {
              count: tab === "pending" ? pendingRows.length : tab === "rotation" ? rotationRows.length : frozenRows.length,
            })}
          </span>
        )}
      </div>

      {/* ------------------------------------------------ tasdiqlash */}
      {tab === "pending" && (
        <section className="space-y-3">
          {pending.isLoading && <Skeleton className="h-32" />}
          {pending.data?.length === 0 && (
            <EmptyState message={t("membership.empty.pending")} />
          )}
          {Boolean(pending.data?.length) && pendingRows.length === 0 && (
            <EmptyState message={t("membership.notFound")} />
          )}
          {pendingIds.length > 0 && (
            <label className="flex w-fit cursor-pointer items-center gap-2 rounded-md border border-ink-100 bg-white px-3 py-2 text-sm font-medium">
              <input
                type="checkbox"
                className="h-4 w-4 accent-brand-600"
                checked={allChecked}
                onChange={() => setSelected(allChecked ? [] : pendingIds)}
              />
              {t("membership.selectAll", { count: pendingIds.length })}
            </label>
          )}
          {pendingRows.map((row) => (
            <article
              key={row.user_id}
              className={cn(
                "flex flex-wrap items-center justify-between gap-4 rounded-xl border bg-white p-4 transition-colors",
                selected.includes(row.user_id) ? "border-brand-400 bg-brand-50/40" : "border-ink-100",
              )}
            >
              <label className="flex min-w-0 flex-1 cursor-pointer items-start gap-3">
                <input
                  type="checkbox"
                  className="mt-1 h-4 w-4 shrink-0 accent-brand-600"
                  checked={selected.includes(row.user_id)}
                  onChange={() => toggle(row.user_id)}
                  aria-label={row.full_name ?? row.user_id}
                />
              <div className="min-w-0">
                <p className="font-semibold text-ink-900">{row.full_name ?? row.user_id}</p>
                <p className="mt-1 text-sm text-ink-500">
                  {regionName(row.district)} · {row.phone ?? t("membership.noPhone")} ·{" "}
                  <span className="text-ink-400">ID: {row.user_id}</span>
                </p>
                {(row.sector || row.unit_name || row.unit_note) && (
                  <p className="mt-1 text-xs font-medium text-brand-700">
                    {row.sector ? t(row.sector === "A" ? "sector.titleA" : "sector.titleB") : ""}
                    {row.unit_name ? ` · ${row.unit_name}` : ""}
                    {!row.unit_name && row.unit_note && (
                      <span className="text-amber-700">
                        {" "}· {row.unit_note} <span className="font-normal">({t("sectorUnits.notListed")})</span>
                      </span>
                    )}
                  </p>
                )}
                {row.joined_date && (
                  <p className="mt-1 flex items-center gap-1 text-xs text-ink-400">
                    <Clock className="h-3.5 w-3.5" aria-hidden />
                    {row.joined_date}
                  </p>
                )}
              </div>
              </label>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={decide.isPending}
                  onClick={() => decide.mutate({ userId: row.user_id, approve: true })}
                  className="inline-flex items-center gap-2 rounded-md bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
                >
                  <Check className="h-4 w-4" aria-hidden />
                  {t("membership.approve")}
                </button>
                <button
                  type="button"
                  disabled={decide.isPending}
                  onClick={() => decide.mutate({ userId: row.user_id, approve: false })}
                  className="inline-flex items-center gap-2 rounded-md border border-rose-200 px-4 py-2 text-sm font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-60"
                >
                  <X className="h-4 w-4" aria-hidden />
                  {t("membership.reject")}
                </button>
              </div>
            </article>
          ))}

          <BulkBar
            count={selected.length}
            total={pendingIds.length}
            loading={bulk.isPending}
            onClear={() => setSelected([])}
            onSelectAll={() => setSelected(pendingIds)}
            onAction={(key) => bulk.mutate(key === "approve")}
            actions={[
              {
                key: "approve",
                label: t("membership.approve"),
                icon: <Check className="h-4 w-4" aria-hidden />,
                confirm: t("membership.confirmBulkApprove", { count: selected.length }),
              },
              {
                key: "reject",
                label: t("membership.reject"),
                tone: "danger",
                icon: <X className="h-4 w-4" aria-hidden />,
                confirm: t("membership.confirmBulkReject", { count: selected.length }),
              },
            ]}
          />
        </section>
      )}

      {/* -------------------------------------------------- rotatsiya */}
      {tab === "rotation" && (
        <section className="space-y-3">
          <Link
            to="/admin/hr?tab=control"
            className="flex items-center justify-between gap-3 rounded-lg border border-brand-200 bg-brand-50 px-4 py-3 text-sm font-semibold text-brand-800 hover:bg-brand-100"
          >
            <span>{t("membership.hrPanelHint")}</span>
            <span aria-hidden>→</span>
          </Link>
          <p className="rounded-lg bg-ink-50 px-4 py-3 text-sm text-ink-600">
            {t("membership.rotationHint")}
          </p>
          {rotation.isLoading && <Skeleton className="h-32" />}
          {rotation.data?.length === 0 && (
            <EmptyState message={t("membership.empty.rotation")} />
          )}
          {Boolean(rotation.data?.length) && rotationRows.length === 0 && (
            <EmptyState message={t("membership.notFound")} />
          )}
          <div className="overflow-x-auto">
            {rotation.data && rotationRows.length > 0 && (
              <table className="min-w-full divide-y divide-ink-100 text-sm">
                <thead className="bg-ink-50 text-left text-xs uppercase tracking-wide text-ink-500">
                  <tr>
                    <th className="px-4 py-3">{t("membership.table.coordinator")}</th>
                    <th className="px-4 py-3">{t("membership.table.region")}</th>
                    {rotation.data[0].months.map((month) => (
                      <th key={month.month} className="px-4 py-3">
                        {month.month}
                      </th>
                    ))}
                    <th className="px-4 py-3">{t("membership.table.average")}</th>
                    <th className="px-4 py-3">{t("membership.table.candidate")}</th>
                    <th className="px-4 py-3" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-100 bg-white">
                  {rotationRows.map((row) => (
                    <tr key={row.user_id}>
                      <td className="px-4 py-3">
                        <span className="font-medium text-ink-900">
                          {row.full_name ?? row.user_id}
                        </span>
                        <span className="block text-xs text-ink-400">{row.user_id}</span>
                      </td>
                      <td className="px-4 py-3 text-ink-600">{regionName(row.district)}</td>
                      {row.months.map((month) => (
                        <td key={month.month} className="px-4 py-3 text-ink-600">
                          {month.score}
                          <span className="ml-1 text-xs text-ink-400">
                            ({month.has_report ? "✓" : "—"}/{month.tasks})
                          </span>
                        </td>
                      ))}
                      <td className="px-4 py-3">
                        <span
                          className={cn(
                            "rounded-full px-2.5 py-1 text-xs font-semibold",
                            STATUS_STYLE[row.status],
                          )}
                        >
                          {row.average}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-ink-600">
                        {row.candidate ? (
                          <>
                            {row.candidate.full_name}
                            <span className="ml-1 text-xs text-ink-400">
                              ({row.candidate.rating})
                            </span>
                          </>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="px-4 py-3 text-right">
                        {row.status === "demote" && (
                          <button
                            type="button"
                            onClick={() => {
                              setTarget(row);
                              setCandidate(row.candidate?.user_id ?? "");
                            }}
                            className="inline-flex items-center gap-2 rounded-md bg-brand-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-800"
                          >
                            <ArrowUpDown className="h-3.5 w-3.5" aria-hidden />
                            {t("membership.rotate")}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </section>
      )}

      {/* ------------------------------------------------- muzlatilgan */}
      {tab === "frozen" && (
        <section className="space-y-3">
          {frozen.isLoading && <Skeleton className="h-32" />}
          {frozen.data?.length === 0 && (
            <EmptyState message={t("membership.empty.frozen")} />
          )}
          {Boolean(frozen.data?.length) && frozenRows.length === 0 && (
            <EmptyState message={t("membership.notFound")} />
          )}
          {frozenRows.map((row) => (
            <article
              key={row.user_id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-ink-100 bg-white p-4"
            >
              <div>
                <p className="font-semibold text-ink-900">{row.full_name ?? row.user_id}</p>
                <p className="mt-1 text-sm text-ink-500">
                  {regionName(row.district)} · {row.frozen_reason}
                </p>
              </div>
              <button
                type="button"
                disabled={restore.isPending}
                onClick={() => restore.mutate(row.user_id)}
                className="inline-flex items-center gap-2 rounded-md border border-brand-200 px-4 py-2 text-sm font-semibold text-brand-700 hover:bg-brand-50 disabled:opacity-60"
              >
                <RotateCcw className="h-4 w-4" aria-hidden />
                {t("membership.restore")}
              </button>
            </article>
          ))}
        </section>
      )}

      {/* --------------------------------------------- rotatsiya oynasi */}
      <Modal
        open={Boolean(target)}
        onClose={() => setTarget(null)}
        title={t("membership.rotateTitle")}
      >
        <div className="space-y-4">
          <p className="text-sm text-ink-600">
            {t("membership.rotateWarning", { name: target?.full_name ?? target?.user_id })}
          </p>

          <label className="block text-sm font-medium text-ink-700">
            {t("membership.newCoordinator")}
            <input
              value={candidate}
              onChange={(event) => setCandidate(event.target.value)}
              placeholder={t("membership.candidatePlaceholder")}
              className="mt-1 w-full rounded-md border border-ink-200 px-3 py-2 text-sm"
            />
          </label>

          <label className="block text-sm font-medium text-ink-700">
            {t("membership.reason")}
            <textarea
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              rows={3}
              className="mt-1 w-full rounded-md border border-ink-200 px-3 py-2 text-sm"
            />
          </label>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setTarget(null)}
              className="rounded-md border border-ink-200 px-4 py-2 text-sm font-medium text-ink-600"
            >
              {t("common.cancel")}
            </button>
            <button
              type="button"
              disabled={rotate.isPending}
              onClick={() => rotate.mutate()}
              className="inline-flex items-center gap-2 rounded-md bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
            >
              <UserPlus className="h-4 w-4" aria-hidden />
              {t("membership.confirmRotate")}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
