/** Gorizontal ustunlar — hududlar/xodimlar taqqoslash uchun. */
import { cn } from "@/lib/utils";

interface Row {
  label: string;
  value: number;
  hint?: string;
  highlight?: boolean;
}

export function HorizontalBars({ rows, unit = "" }: { rows: Row[]; unit?: string }) {
  const max = Math.max(...rows.map((row) => row.value), 1);

  return (
    <ul className="space-y-2.5">
      {rows.map((row) => (
        <li key={row.label}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-sm">
            <span className={cn("min-w-0 truncate", row.highlight && "font-semibold text-brand-600")}>
              {row.label}
            </span>
            <span className="shrink-0 font-semibold">
              {row.value}
              {unit}
              {row.hint && (
                <span className="ml-1.5 text-xs font-normal text-[rgb(var(--text-muted))]">{row.hint}</span>
              )}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
            <div
              className={cn("h-full rounded-full transition-all", row.highlight ? "bg-gold-500" : "bg-brand-600")}
              style={{ width: `${Math.max((row.value / max) * 100, 2)}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}
