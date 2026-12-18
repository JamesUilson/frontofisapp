/** Koordinatorga berilgan ogohlantirishlar va «Tanishdim». */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ShieldAlert, ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { hrApi } from "@/lib/api";
import { cn, formatDateTime } from "@/lib/utils";

const LEVEL_STYLE: Record<number, string> = {
  1: "border-amber-300 bg-amber-50",
  2: "border-orange-300 bg-orange-50",
  3: "border-red-300 bg-red-50",
};

export default function WarningsPage() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as "uz" | "ru" | "en";
  const queryClient = useQueryClient();
  const list = useQuery({ queryKey: ["my-warnings"], queryFn: hrApi.myWarnings });
  const ack = useMutation({
    mutationFn: (id: number) => hrApi.ackWarning(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["my-warnings"] });
      void queryClient.invalidateQueries({ queryKey: ["my-warnings-count"] });
    },
  });

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header>
        <h1 className="flex items-center gap-2 font-display text-2xl font-bold">
          <ShieldAlert className="h-6 w-6 text-amber-600" aria-hidden />
          {t("warnings.title")}
        </h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("warnings.subtitle")}</p>
      </header>

      {list.isLoading && <Skeleton className="h-40 w-full" />}
      {list.data?.length === 0 && (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-emerald-300 bg-emerald-50 px-4 py-12 text-center text-emerald-800">
          <ShieldCheck className="h-10 w-10" aria-hidden />
          <p className="text-sm font-medium">{t("warnings.none")}</p>
        </div>
      )}

      <ul className="space-y-3">
        {list.data?.map((row) => (
          <li key={row.id} className={cn("rounded-xl border-l-4 border p-4", LEVEL_STYLE[row.level] ?? LEVEL_STYLE[1])}>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-display text-base font-bold">{t(`hr.level.${row.level}`)}</span>
              <span className="text-xs text-[rgb(var(--text-muted))]">
                {formatDateTime(row.created_at, lang)} · {row.issued_by_name ?? row.issued_by}
              </span>
            </div>
            <p className="mt-2 whitespace-pre-wrap text-sm">{row.reason}</p>
            <div className="mt-3">
              {row.acknowledged_at ? (
                <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700">
                  <CheckCircle2 className="h-4 w-4" aria-hidden />
                  {t("warnings.acknowledged", { date: formatDateTime(row.acknowledged_at, lang) })}
                </span>
              ) : (
                <Button size="sm" variant="outline" loading={ack.isPending} onClick={() => ack.mutate(row.id)}>
                  {t("warnings.ack")}
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>
      <p className="rounded-lg bg-[rgb(var(--surface))] px-4 py-3 text-xs text-[rgb(var(--text-muted))]">{t("warnings.rule")}</p>
    </div>
  );
}
