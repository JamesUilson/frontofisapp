/**
 * Oylik KPI'lar. Bosh muvofiqlashtiruvchi (va bosh administrator) tahrirlaydi,
 * qolganlar ko'radi. Kiritilmagan oyga o'tgan oyniki avtomatik ko'chadi.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Camera, CheckCircle2, Plus, Save, Target, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, sectorsApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { KpiDraft } from "@/types/sector";

const AUDIENCES = ["all", "coord", "chief", "lead"] as const;

function monthOptions(): string[] {
  const now = new Date();
  return [-1, 0, 1].map((shift) => {
    const date = new Date(now.getFullYear(), now.getMonth() + shift, 1);
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
  });
}

export function KpiTab({ sector }: { sector?: "A" | "B" }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const months = monthOptions();
  const [month, setMonth] = useState(months[1]);
  const [rows, setRows] = useState<KpiDraft[]>([]);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const query = useQuery({
    queryKey: ["sector-kpis", month, sector],
    queryFn: () => sectorsApi.kpis({ month, sector }),
  });

  useEffect(() => {
    if (!query.data) return;
    setRows(
      query.data.items.map((item) => ({
        id: item.id,
        title: item.title,
        target: item.target,
        unit_label: item.unit_label,
        hint: item.hint,
        audience: item.audience,
        photo_required: item.photo_required,
      })),
    );
    setDirty(false);
  }, [query.data]);

  const save = useMutation({
    mutationFn: () =>
      sectorsApi.saveKpis({
        month,
        sector: sector ?? null,
        items: rows.map((row) => ({ ...row, title: row.title.trim(), unit_label: row.unit_label.trim() || "ta" })),
      }),
    onSuccess: (data) => {
      queryClient.setQueryData(["sector-kpis", month, sector], data);
      setSaved(true);
      setDirty(false);
      window.setTimeout(() => setSaved(false), 2500);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const update = (index: number, patch: Partial<KpiDraft>) => {
    setRows((current) => current.map((row, i) => (i === index ? { ...row, ...patch } : row)));
    setDirty(true);
  };
  const move = (index: number, shift: number) => {
    setRows((current) => {
      const next = [...current];
      const [row] = next.splice(index, 1);
      next.splice(index + shift, 0, row);
      return next;
    });
    setDirty(true);
  };

  const editable = query.data?.editable ?? false;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        {months.map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => setMonth(value)}
            className={cn(
              "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
              value === month ? "border-brand-600 bg-brand-600 text-white" : "border-[rgb(var(--border))] hover:border-brand-600",
            )}
          >
            {value}
          </button>
        ))}
        <span className="ml-auto text-xs text-[rgb(var(--text-muted))]">
          {editable ? t("sectorPanel.kpi.editableHint") : t("sectorPanel.kpi.readonlyHint")}
        </span>
      </div>

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {query.isLoading ? (
        <Skeleton className="h-64" />
      ) : (
        <div className="space-y-2">
          {rows.length === 0 && (
            <p className="surface rounded-lg px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">{t("sectorPanel.kpi.empty")}</p>
          )}
          {rows.map((row, index) =>
            editable ? (
              <div key={row.id ?? `new-${index}`} className="surface rounded-lg p-3">
                <div className="grid gap-2 sm:grid-cols-[2rem_1fr_6rem_6rem_9rem_auto]">
                  <span className="hidden h-11 items-center justify-center font-display font-bold text-brand-600 sm:flex">{index + 1}</span>
                  <input
                    className={inputClass}
                    value={row.title}
                    maxLength={255}
                    placeholder={t("sectorPanel.kpi.title")}
                    onChange={(event) => update(index, { title: event.target.value })}
                  />
                  <input
                    className={inputClass}
                    type="number"
                    min={0}
                    value={row.target}
                    title={t("sectorPanel.kpi.target")}
                    onChange={(event) => update(index, { target: Math.max(0, Number(event.target.value) || 0) })}
                  />
                  <input
                    className={inputClass}
                    value={row.unit_label}
                    maxLength={32}
                    placeholder="ta"
                    title={t("sectorPanel.kpi.unit")}
                    onChange={(event) => update(index, { unit_label: event.target.value })}
                  />
                  <select
                    className={inputClass}
                    value={row.audience}
                    onChange={(event) => update(index, { audience: event.target.value as KpiDraft["audience"] })}
                  >
                    {AUDIENCES.map((value) => (
                      <option key={value} value={value}>
                        {t(`sectorPanel.kpi.audience.${value}`)}
                      </option>
                    ))}
                  </select>
                  <div className="flex items-center gap-0.5">
                    <button type="button" disabled={index === 0} onClick={() => move(index, -1)} className="rounded p-2 text-[rgb(var(--text-muted))] hover:text-brand-600 disabled:opacity-30" aria-label="↑">
                      <ArrowUp className="h-4 w-4" aria-hidden />
                    </button>
                    <button type="button" disabled={index === rows.length - 1} onClick={() => move(index, 1)} className="rounded p-2 text-[rgb(var(--text-muted))] hover:text-brand-600 disabled:opacity-30" aria-label="↓">
                      <ArrowDown className="h-4 w-4" aria-hidden />
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setRows((current) => current.filter((_, i) => i !== index));
                        setDirty(true);
                      }}
                      className="rounded p-2 text-[rgb(var(--text-muted))] hover:text-red-600"
                      aria-label={t("common.delete")}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden />
                    </button>
                  </div>
                </div>
                <div className="mt-2 grid gap-2 sm:grid-cols-[2rem_1fr_auto]">
                  <span className="hidden sm:block" />
                  <input
                    className={cn(inputClass, "h-9 text-xs")}
                    value={row.hint ?? ""}
                    maxLength={1000}
                    placeholder={t("sectorPanel.kpi.hint")}
                    onChange={(event) => update(index, { hint: event.target.value || null })}
                  />
                  <label className="inline-flex items-center gap-2 text-xs">
                    <input
                      type="checkbox"
                      className="h-4 w-4 accent-brand-600"
                      checked={row.photo_required}
                      onChange={(event) => update(index, { photo_required: event.target.checked })}
                    />
                    <Camera className="h-3.5 w-3.5" aria-hidden />
                    {t("sectorPanel.kpi.photoRequired")}
                  </label>
                </div>
              </div>
            ) : (
              <div key={row.id ?? index} className="surface flex items-start gap-3 rounded-lg p-3">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                  <Target className="h-4 w-4" aria-hidden />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{row.title}</p>
                  {row.hint && <p className="text-xs text-[rgb(var(--text-muted))]">{row.hint}</p>}
                  <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">
                    {t(`sectorPanel.kpi.audience.${row.audience}`)}
                    {row.photo_required && ` · ${t("sectorPanel.kpi.photoRequired")}`}
                  </p>
                </div>
                <span className="shrink-0 rounded-full bg-brand-50 px-3 py-1 text-sm font-bold text-brand-700">
                  {row.target} {row.unit_label}
                </span>
              </div>
            ),
          )}
        </div>
      )}

      {editable && (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setRows((current) => [
                ...current,
                { id: null, title: "", target: 1, unit_label: "ta", hint: null, audience: "all", photo_required: true },
              ]);
              setDirty(true);
            }}
          >
            <Plus className="h-4 w-4" aria-hidden />
            {t("sectorPanel.kpi.add")}
          </Button>
          <div className="ml-auto flex items-center gap-3">
            {saved && (
              <span className="inline-flex items-center gap-1 text-sm text-emerald-700">
                <CheckCircle2 className="h-4 w-4" aria-hidden />
                {t("sectorPanel.kpi.saved")}
              </span>
            )}
            <Button
              size="sm"
              loading={save.isPending}
              disabled={!dirty || rows.some((row) => row.title.trim().length < 3)}
              onClick={() => {
                setError(null);
                save.mutate();
              }}
            >
              <Save className="h-4 w-4" aria-hidden />
              {t("common.save")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
