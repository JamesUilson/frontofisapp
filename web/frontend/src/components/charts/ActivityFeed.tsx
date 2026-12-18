/** Jonli faoliyat lentasi — so'nggi tizim hodisalari. */
import { useLang } from "@/components/ui/LanguageSwitcher";
import { formatDateTime } from "@/lib/utils";
import { cn } from "@/lib/utils";

interface Item {
  action: string;
  details?: string | null;
  user?: string | null;
  timestamp: string;
}

const TONE: Record<string, string> = {
  login: "bg-emerald-500",
  logout: "bg-slate-400",
  login_failed: "bg-red-500",
  report_submitted: "bg-brand-600",
  report_reviewed: "bg-indigo-500",
  task_created: "bg-amber-500",
  task_submitted: "bg-brand-500",
  submission_reviewed: "bg-indigo-500",
  user_created: "bg-emerald-500",
  password_reset: "bg-amber-500",
  broadcast_sent: "bg-violet-500",
};

export function ActivityFeed({ items, labelOf }: { items: Item[]; labelOf: (action: string) => string }) {
  const lang = useLang();

  if (!items.length) {
    return <p className="py-8 text-center text-sm text-[rgb(var(--text-muted))]">—</p>;
  }

  return (
    <ul className="divide-y divide-[rgb(var(--border))]">
      {items.map((item, index) => (
        <li key={index} className="flex items-start gap-3 py-3">
          <span className={cn("mt-1.5 h-2 w-2 shrink-0 rounded-full", TONE[item.action] ?? "bg-slate-400")} aria-hidden />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium">{labelOf(item.action)}</span>
            {(item.details || item.user) && (
              <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                {[item.user, item.details].filter(Boolean).join(" · ")}
              </span>
            )}
          </span>
          <span className="shrink-0 text-[11px] text-[rgb(var(--text-muted))]">
            {formatDateTime(item.timestamp, lang).split(", ")[1] ?? formatDateTime(item.timestamp, lang)}
          </span>
        </li>
      ))}
    </ul>
  );
}
