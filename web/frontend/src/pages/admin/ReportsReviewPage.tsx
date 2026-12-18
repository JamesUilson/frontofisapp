import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText, Paperclip, Pencil, Star } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { BulkBar } from "@/components/admin/BulkBar";
import { KpiTab } from "@/components/sector/panel/KpiTab";
import { SectorReportsBoard } from "@/components/sector/SectorReportsBoard";
import { Column, DataTable, Pagination } from "@/components/admin/DataTable";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Button } from "@/components/ui/Button";
import { Field, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { Skeleton } from "@/components/ui/Skeleton";
import { useBulk } from "@/hooks/useBulk";
import { adminApi, errorMessage } from "@/lib/api";
import { cn, formatDate, mediaUrl } from "@/lib/utils";
import { sectorDirection } from "@/lib/roles";
import { useAuthStore } from "@/store/auth";
import type { AdminReport } from "@/types/admin";

const CRITERIA = ["faollik", "tashabbus", "intizom", "tasir"] as const;
const FILTERS = ["pending", "approved", "rejected", "revision", "all"] as const;

function MainReports() {
  const { t } = useTranslation();
  const lang = useLang();
  const queryClient = useQueryClient();

  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("pending");
  const [page, setPage] = useState(1);
  const [active, setActive] = useState<AdminReport | null>(null);
  const [scores, setScores] = useState<Record<string, number>>({ faollik: 3, tashabbus: 3, intizom: 3, tasir: 3 });
  const [comment, setComment] = useState("");
  // Bosh administrator qo'yilgan bahoni qayta ko'rib chiqishi mumkin
  const [regrade, setRegrade] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isSuper = useAuthStore((state) => state.user?.role) === "debugger";

  const { data, isLoading } = useQuery({
    queryKey: ["admin-reports", { filter, page }],
    queryFn: () => adminApi.reports({ status: filter === "all" ? undefined : filter, page }),
  });

  const bulk = useBulk("reports", ["admin-reports"]);

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-reports"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
  };

  const review = useMutation({
    mutationFn: (report: AdminReport) =>
      adminApi.reviewReport(report.id, {
        faollik: scores.faollik,
        tashabbus: scores.tashabbus,
        intizom: scores.intizom,
        tasir: scores.tasir,
        comment: comment || null,
      }),
    onSuccess: () => {
      refresh();
      setActive(null);
      setComment("");
      setRegrade(false);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const decide = useMutation({
    mutationFn: ({ report, status }: { report: AdminReport; status: string }) =>
      adminApi.decideReport(report.id, status, comment || undefined),
    onSuccess: () => {
      refresh();
      setActive(null);
      setComment("");
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const total = CRITERIA.reduce((sum, key) => sum + (scores[key] ?? 0), 0);

  const columns: Column<AdminReport>[] = [
    {
      key: "user",
      header: t("admin.reports.employee"),
      render: (row) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{row.full_name ?? row.user_id}</p>
          <p className="truncate text-xs text-[rgb(var(--text-muted))]">{row.district}</p>
        </div>
      ),
    },
    {
      key: "month",
      header: t("reports.fields.month"),
      render: (row) => (
        <span className="flex items-center gap-1.5">
          <span className="font-mono text-sm">{row.month_year}</span>
          {row.file_path && (
            <span
              className="inline-flex items-center gap-0.5 rounded bg-brand-50 px-1.5 py-0.5 text-[11px] font-semibold text-brand-700"
              title={t("reports.file")}
            >
              <Paperclip className="h-3 w-3" aria-hidden />
              {t("admin.reports.hasFile")}
            </span>
          )}
        </span>
      ),
    },
    {
      key: "figures",
      header: t("admin.reports.figures"),
      hideOnMobile: true,
      render: (row) => (
        <span className="text-xs text-[rgb(var(--text-muted))]">
          {row.event_count} · {row.material_count} · {row.message_count}
        </span>
      ),
    },
    { key: "status", header: t("admin.users.status"), render: (row) => <StatusBadge status={row.status} /> },
    {
      key: "score",
      header: t("admin.reports.score"),
      render: (row) =>
        row.rating_total !== null ? (
          <span className="font-display font-bold text-brand-600">{row.rating_total}/20</span>
        ) : (
          <span className="text-xs text-[rgb(var(--text-muted))]">—</span>
        ),
    },
    {
      key: "date",
      header: t("admin.reports.date"),
      hideOnMobile: true,
      render: (row) => <span className="text-xs">{formatDate(row.submitted_date, lang)}</span>,
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.reports.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("admin.reports.subtitle")}</p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void adminApi.download("/admin/reports/export/excel", "hisobotlar.xlsx")}
        >
          <Download className="h-4 w-4" aria-hidden />
          Excel
        </Button>
      </div>

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      <div className="flex flex-wrap gap-2">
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
            {item === "all" ? t("common.all") : t(`status.${item}`)}
          </button>
        ))}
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
              setComment(row.admin_comment ?? "");
              setScores({ faollik: 3, tashabbus: 3, intizom: 3, tasir: 3 });
              setError(null);
            }}
            empty={t("admin.reports.empty")}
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
              { key: "approve", label: t("admin.bulk.approve") },
              { key: "reject", label: t("admin.reports.reject") },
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
        title={active ? `${active.full_name ?? active.user_id} — ${active.month_year}` : ""}
        onClose={() => {
          setActive(null);
          setRegrade(false);
        }}
        size="lg"
        footer={
          active && (
            <>
              <Button
                variant="ghost"
                onClick={() => {
                  setActive(null);
                  setRegrade(false);
                }}
              >
                {t("common.close")}
              </Button>
              {(active.rating_total === null || regrade) && (
                <>
                  <Button
                    variant="outline"
                    className="text-amber-700"
                    loading={decide.isPending}
                    onClick={() => decide.mutate({ report: active, status: "revision" })}
                  >
                    {t("admin.reports.sendBack")}
                  </Button>
                  <Button
                    variant="outline"
                    className="text-red-600"
                    loading={decide.isPending}
                    onClick={() => decide.mutate({ report: active, status: "rejected" })}
                  >
                    {t("admin.reports.reject")}
                  </Button>
                  <Button loading={review.isPending} onClick={() => review.mutate(active)}>
                    <Star className="h-4 w-4" aria-hidden />
                    {regrade ? t("admin.reports.saveRating") : t("admin.reports.rate")} ({total}/20)
                  </Button>
                </>
              )}
            </>
          )
        }
      >
        {active && (
          <div className="space-y-4">
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { label: t("reports.fields.events"), value: active.event_count },
                { label: t("reports.fields.materials"), value: active.material_count },
                { label: t("reports.fields.messages"), value: active.message_count },
                { label: t("reports.fields.safety"), value: `${active.safety_score}/10` },
              ].map((item) => (
                <div key={item.label} className="rounded-md bg-[rgb(var(--surface-muted))] p-3">
                  <dt className="text-xs text-[rgb(var(--text-muted))]">{item.label}</dt>
                  <dd className="mt-0.5 font-display text-lg font-bold">{item.value}</dd>
                </div>
              ))}
            </dl>

            {active.description && (
              <div>
                <p className="mb-1 text-xs font-bold uppercase text-[rgb(var(--text-muted))]">
                  {t("reports.fields.description")}
                </p>
                <p className="whitespace-pre-wrap rounded-md bg-[rgb(var(--surface-muted))] p-3 text-sm">
                  {active.description}
                </p>
              </div>
            )}

            {active.challenges && (
              <div>
                <p className="mb-1 text-xs font-bold uppercase text-[rgb(var(--text-muted))]">
                  {t("reports.fields.challenges")}
                </p>
                <p className="whitespace-pre-wrap text-sm">{active.challenges}</p>
              </div>
            )}

            {/* Biriktirilgan fayl — ko'rinadigan joyda, yuklab olish tugmasi bilan */}
            {active.file_path ? (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-brand-200 bg-brand-50 p-3">
                <span className="flex min-w-0 items-center gap-2 text-sm text-brand-900">
                  <FileText className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
                  <span className="truncate font-medium">
                    {active.file_path.split("/").pop()}
                  </span>
                </span>
                <span className="flex shrink-0 gap-2">
                  <a
                    href={mediaUrl(active.file_path) ?? "#"}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="inline-flex h-9 items-center gap-1.5 rounded-md border border-brand-300 px-3 text-sm font-medium text-brand-700 hover:bg-white"
                  >
                    {t("admin.reports.openFile")}
                  </a>
                  <button
                    type="button"
                    onClick={() =>
                      void adminApi.download(
                        `/reports/${active.id}/file`,
                        active.file_path?.split("/").pop() ?? "hisobot",
                      )
                    }
                    className="inline-flex h-9 items-center gap-1.5 rounded-md bg-brand-600 px-3 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    <Download className="h-4 w-4" aria-hidden />
                    {t("admin.reports.downloadFile")}
                  </button>
                </span>
              </div>
            ) : (
              <p className="rounded-md bg-[rgb(var(--surface-muted))] px-3 py-2 text-sm text-[rgb(var(--text-muted))]">
                {t("admin.reports.noFile")}
              </p>
            )}

            {active.rating_total !== null && !regrade ? (
              <div className="rounded-md border border-brand-200 bg-brand-50 p-4">
                <p className="font-display text-base font-bold text-brand-700">
                  {t("admin.reports.alreadyRated")}: {active.rating_total}/20
                </p>
                <div className="mt-2 grid grid-cols-2 gap-2 text-sm text-brand-800 sm:grid-cols-4">
                  {CRITERIA.map((key) => (
                    <span key={key}>
                      {t(`reports.criteria.${key}`)}: {active.rating_detail?.[key] ?? 0}
                    </span>
                  ))}
                </div>
                {active.admin_comment && <p className="mt-2 text-sm">{active.admin_comment}</p>}

                {/* Bahoni faqat bosh administrator tuzata oladi */}
                {isSuper && (
                  <button
                    type="button"
                    onClick={() => {
                      setScores({
                        faollik: active.rating_detail?.faollik ?? 3,
                        tashabbus: active.rating_detail?.tashabbus ?? 3,
                        intizom: active.rating_detail?.intizom ?? 3,
                        tasir: active.rating_detail?.tasir ?? 3,
                      });
                      setComment(active.admin_comment ?? "");
                      setRegrade(true);
                    }}
                    className="mt-3 inline-flex h-9 items-center gap-1.5 rounded-md border border-brand-300 bg-white px-3 text-sm font-semibold text-brand-700 transition-colors hover:bg-brand-100"
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                    {t("admin.reports.editRating")}
                  </button>
                )}
              </div>
            ) : (
              <div className="rounded-md border border-[rgb(var(--border))] p-4">
                <p className="mb-3 text-sm font-bold">{t("admin.reports.rateTitle")}</p>
                <div className="space-y-3">
                  {CRITERIA.map((key) => (
                    <div key={key}>
                      <div className="mb-1 flex justify-between text-sm">
                        <span>{t(`reports.criteria.${key}`)}</span>
                        <span className="font-bold text-brand-600">{scores[key]}/5</span>
                      </div>
                      <input
                        type="range"
                        min={0}
                        max={5}
                        value={scores[key]}
                        onChange={(event) => setScores({ ...scores, [key]: Number(event.target.value) })}
                        className="w-full accent-brand-600"
                      />
                    </div>
                  ))}
                </div>

                <p className="mt-3 rounded-md bg-brand-50 px-3 py-2 text-sm text-brand-800">
                  {t("admin.reports.totalScore")}: <b>{total}/20</b> → {t("admin.reports.ratingEffect")}{" "}
                  <b>+{(total / 4).toFixed(2)}</b>
                </p>

                <Field label={t("admin.reports.comment")} className="mt-3">
                  <textarea
                    className={textareaClass}
                    value={comment}
                    onChange={(event) => setComment(event.target.value)}
                    placeholder={t("admin.reports.commentPlaceholder")}
                  />
                </Field>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}


const CATEGORIES = ["main", "A", "B"] as const;
type Category = (typeof CATEGORIES)[number];

/**
 * «Hisobotlar»: asosiy tarkib (oylik hisobot) va sektorlar (shablonli sektor
 * hisobotlari) alohida toifalarda. Bosh administrator sektor hisobotlarini
 * baholaydi va KPI'ni ham tahrirlay oladi, hudud administratori o'z
 * hududidagi sektor hisobotlarini faqat ko'radi.
 */
export default function ReportsReviewPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const role = useAuthStore((state) => state.user?.role);
  const direction = useAuthStore((state) => sectorDirection(state.user?.role, state.user?.sector));
  const isSuper = role === "debugger";
  const raw = params.get("category");
  const category: Category = raw === "sector" ? "A" : CATEGORIES.includes(raw as Category) ? (raw as Category) : "main";
  const [showKpi, setShowKpi] = useState(false);
  // Shu sektorning bosh muvofiqlashtiruvchisi (respublika koordinatori + yo'nalish)
  const leadsThis = isSuper || (category !== "main" && direction === category);

  const choose = (value: Category) => {
    const next = new URLSearchParams(params);
    if (value === "main") next.delete("category");
    else next.set("category", value);
    setParams(next, { replace: true });
  };

  return (
    <div className="space-y-5">
      <div className="inline-flex flex-wrap rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1">
        {CATEGORIES.map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => choose(value)}
            aria-pressed={category === value}
            className={cn(
              "rounded-md px-4 py-2 text-sm font-semibold transition-colors",
              category === value ? "bg-brand-600 text-white" : "text-[rgb(var(--text-muted))] hover:text-brand-600",
            )}
          >
            {t(`admin.reports.category.${value}`)}
          </button>
        ))}
      </div>

      {category === "main" ? (
        <MainReports />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t(`admin.reports.category.${category}`)}</h1>
              <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
                {leadsThis ? t("admin.reports.sectorSubtitleSuper") : t("admin.reports.sectorSubtitle")}
              </p>
            </div>
            {leadsThis && (
              <Button size="sm" variant="outline" onClick={() => setShowKpi(!showKpi)}>
                {showKpi ? t("admin.reports.hideKpi") : t("admin.reports.showKpi")}
              </Button>
            )}
          </div>
          {leadsThis && showKpi && (
            <div className="surface rounded-xl p-4">
              <KpiTab key={category} sector={isSuper ? category : undefined} />
            </div>
          )}
          <SectorReportsBoard
            key={category}
            sector={category}
            regionCodes={isSuper || leadsThis ? null : undefined}
            roles={["sector_lead", "sector_chief", "sector_coord"]}
            showTodo={leadsThis}
          />
        </div>
      )}
    </div>
  );
}
