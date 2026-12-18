/** Faollar peshtaxtasi: HR e'lon qilgan eng faol koordinatorlar. */
import { useQuery } from "@tanstack/react-query";
import { Crown, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";

import { hrApi } from "@/lib/api";
import { cn, mediaUrl } from "@/lib/utils";
import type { HonorBoard as HonorBoardData, HonorItem } from "@/types/hr";

function Photo({ item, size }: { item: HonorItem; size: "lg" | "md" }) {
  const photo = mediaUrl(item.avatar);
  const cls = size === "lg" ? "h-16 w-16 text-lg" : "h-11 w-11 text-sm";
  if (photo) return <img src={photo} alt="" loading="lazy" className={cn("rounded-full object-cover ring-2 ring-white", cls)} />;
  const initials = (item.full_name ?? "?").split(" ").slice(0, 2).map((w) => w.charAt(0)).join("").toUpperCase();
  return <span className={cn("flex items-center justify-center rounded-full bg-white/20 font-bold text-white ring-2 ring-white", cls)}>{initials}</span>;
}

export function HonorBoardView({ board, compact = false }: { board: HonorBoardData; compact?: boolean }) {
  const { t } = useTranslation();
  const top = board.items.slice(0, 3);
  const rest = board.items.slice(3, compact ? 6 : 20);
  const scopeName = board.items[0]?.scope_name;
  return (
    <div className="overflow-hidden rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
      <div className="relative bg-gradient-to-br from-brand-900 via-brand-700 to-brand-600 px-5 pb-5 pt-4 text-white">
        <Sparkles className="absolute right-4 top-4 h-5 w-5 text-gold-400" aria-hidden />
        <p className="text-xs font-semibold uppercase tracking-wider text-gold-400">{t("honor.title")}</p>
        <p className="font-display text-lg font-bold">
          {scopeName ? `${scopeName} · ` : ""}
          {board.month}
        </p>
        <div className="mt-4 grid grid-cols-3 items-end gap-2">
          {[top[1], top[0], top[2]].map((item, index) =>
            item ? (
              <div key={item.user_id} className={cn("flex flex-col items-center text-center", index === 1 && "-translate-y-2")}>
                <div className="relative">
                  {item.rank === 1 && <Crown className="absolute -top-4 left-1/2 h-5 w-5 -translate-x-1/2 text-gold-400" aria-hidden />}
                  <Photo item={item} size={item.rank === 1 ? "lg" : "md"} />
                </div>
                <p className="mt-2 line-clamp-2 text-xs font-semibold leading-tight">{item.full_name}</p>
                <p className="text-[10px] text-white/70">{item.region_name}</p>
                <span className="mt-1 rounded-full bg-gold-500 px-2 py-0.5 text-[10px] font-bold text-brand-900">
                  {item.rank}-{t("honor.place")}
                </span>
              </div>
            ) : (
              <div key={index} />
            ),
          )}
        </div>
      </div>
      {rest.length > 0 && (
        <ol className="divide-y divide-[rgb(var(--border))]">
          {rest.map((item) => (
            <li key={item.user_id} className="flex items-center gap-3 px-4 py-2">
              <span className="w-6 text-center font-display text-sm font-bold text-[rgb(var(--text-muted))]">{item.rank}</span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold">{item.full_name}</span>
                <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                  {item.position}
                  {item.region_name ? ` · ${item.region_name}` : ""}
                </span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

/** O'zi yuklanadigan peshtaxta (kabinet bosh sahifasi va sayt uchun). */
export function HonorBoardWidget({ compact = false, className }: { compact?: boolean; className?: string }) {
  const { data } = useQuery({ queryKey: ["honor-board"], queryFn: () => hrApi.honorBoard(), staleTime: 5 * 60_000 });
  if (!data?.month || data.items.length === 0) return null;
  return (
    <div className={className}>
      <HonorBoardView board={data} compact={compact} />
    </div>
  );
}
