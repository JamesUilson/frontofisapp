/** Faollar peshtaxtasi: tavsiya etilgan eng faollar va e'lon qilish. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Crown, Medal, Megaphone, Trophy } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { HonorBoardView } from "@/components/cabinet/HonorBoard";
import { Button } from "@/components/ui/Button";
import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, hrApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { HrAccess } from "@/types/hr";

import { MonthBars, PersonAvatar } from "./hrUi";

const REPUBLIC = "00";

function thisMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

export function HrHonor({ access }: { access: HrAccess }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const canRepublic = access.codes === null;
  const [scope, setScope] = useState<string>(canRepublic ? REPUBLIC : access.regions[0]?.code ?? "");
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const board = useQuery({
    queryKey: ["hr", "leaderboard", scope],
    queryFn: () => hrApi.leaderboard(scope === REPUBLIC ? null : scope, 15),
    enabled: Boolean(scope),
  });
  const announced = useQuery({ queryKey: ["hr", "honors", scope], queryFn: () => hrApi.honors(scope) });

  useEffect(() => {
    setPicked(new Set((board.data?.items ?? []).slice(0, 10).map((i) => i.user_id)));
  }, [board.data]);

  const items = board.data?.items ?? [];
  const chosen = useMemo(() => items.filter((i) => picked.has(i.user_id)), [items, picked]);

  const announce = useMutation({
    mutationFn: () =>
      hrApi.announce({
        month: thisMonth(),
        scope_code: scope,
        entries: chosen.map((i) => ({ user_id: i.user_id, score: i.average })),
      }),
    onSuccess: (data) => {
      setMessage({ ok: true, text: t("hr.honorDone", { count: data.announced }) });
      void queryClient.invalidateQueries({ queryKey: ["hr", "honors"] });
    },
    onError: (err) => setMessage({ ok: false, text: errorMessage(err) }),
  });

  return (
    <div className="grid gap-6 xl:grid-cols-[1.3fr_1fr]">
      <section className="space-y-4 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-5">
        <div className="flex flex-wrap items-center gap-3">
          <Trophy className="h-5 w-5 text-gold-500" aria-hidden />
          <h3 className="font-display text-base font-bold">{t("hr.honorCandidates")}</h3>
          <select
            className={cn(inputClass, "ml-auto h-9 w-auto py-0 text-sm")}
            value={scope}
            onChange={(e) => setScope(e.target.value)}
          >
            {canRepublic && <option value={REPUBLIC}>{t("hr.republic")}</option>}
            {access.regions.map((r) => (
              <option key={r.code} value={r.code}>{r.name}</option>
            ))}
          </select>
        </div>
        <p className="text-sm text-[rgb(var(--text-muted))]">{t("hr.honorRule")}</p>
        {board.isLoading && <Skeleton className="h-64 w-full" />}
        {items.length === 0 && !board.isLoading && (
          <p className="py-8 text-center text-sm text-[rgb(var(--text-muted))]">{t("hr.honorEmpty")}</p>
        )}
        <ol className="space-y-1.5">
          {items.map((item, index) => {
            const rankIcon = index === 0 ? <Crown className="h-4 w-4 text-gold-500" /> : index < 3 ? <Medal className="h-4 w-4 text-slate-400" /> : null;
            return (
              <li
                key={item.user_id}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 ring-1",
                  picked.has(item.user_id) ? "bg-gold-500/10 ring-gold-400" : "ring-[rgb(var(--border))]",
                )}
              >
                {access.can_announce && (
                  <input
                    type="checkbox"
                    className="h-4 w-4 rounded"
                    checked={picked.has(item.user_id)}
                    onChange={() => {
                      const next = new Set(picked);
                      if (next.has(item.user_id)) next.delete(item.user_id);
                      else next.add(item.user_id);
                      setPicked(next);
                    }}
                  />
                )}
                <span className="flex w-7 items-center justify-center font-display text-sm font-bold">{rankIcon ?? index + 1}</span>
                <PersonAvatar name={item.full_name} avatar={item.avatar} size="sm" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold">{item.full_name}</span>
                  <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                    {item.position}
                    {scope === REPUBLIC && item.region_name ? ` · ${item.region_name}` : ""}
                  </span>
                </span>
                <MonthBars months={item.months} />
                <span className="w-12 text-right font-display text-base font-bold text-emerald-700">{item.average}</span>
              </li>
            );
          })}
        </ol>
        {message && (
          <p className={cn("rounded-md px-3 py-2 text-sm", message.ok ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700")}>
            {message.text}
          </p>
        )}
        {access.can_announce && (
          <Button variant="gold" disabled={chosen.length === 0} loading={announce.isPending} onClick={() => announce.mutate()}>
            <Megaphone className="h-4 w-4" aria-hidden />
            {t("hr.announce", { count: chosen.length })}
          </Button>
        )}
      </section>

      <section className="space-y-3">
        <h3 className="font-display text-base font-bold">{t("hr.honorAnnounced")}</h3>
        {announced.data?.month ? (
          <HonorBoardView board={announced.data} />
        ) : (
          <p className="rounded-xl border border-dashed border-[rgb(var(--border))] px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">
            {t("hr.honorNone")}
          </p>
        )}
      </section>
    </div>
  );
}
