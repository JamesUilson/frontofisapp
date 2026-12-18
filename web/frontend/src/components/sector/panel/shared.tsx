/** Sektor paneli uchun umumiy kichik komponentlar. */
import type { LucideIcon } from "lucide-react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";

export function Tile({
  label,
  value,
  icon: Icon,
  tone = "brand",
  hint,
}: {
  label: string;
  value: string | number;
  icon: LucideIcon;
  tone?: "brand" | "emerald" | "amber" | "red";
  hint?: string;
}) {
  const tones = {
    brand: "bg-brand-50 text-brand-600",
    emerald: "bg-emerald-50 text-emerald-600",
    amber: "bg-amber-50 text-amber-600",
    red: "bg-red-50 text-red-600",
  };
  return (
    <div className="surface flex items-center gap-3 rounded-lg p-4">
      <span className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-lg", tones[tone])}>
        <Icon className="h-5 w-5" aria-hidden />
      </span>
      <div className="min-w-0">
        <p className="font-display text-xl font-extrabold leading-none">{value}</p>
        <p className="mt-1 truncate text-xs text-[rgb(var(--text-muted))]">{label}</p>
        {hint && <p className="truncate text-[11px] text-[rgb(var(--text-muted))]">{hint}</p>}
      </div>
    </div>
  );
}

const ROLE_TONE: Record<string, string> = {
  sector_head: "bg-brand-700 text-white",
  sector_lead: "bg-brand-100 text-brand-800",
  sector_chief: "bg-gold-500/20 text-amber-800",
  sector_coord: "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
};

export function RoleBadge({ role }: { role: string }) {
  const { t } = useTranslation();
  return (
    <span className={cn("inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold", ROLE_TONE[role] ?? ROLE_TONE.sector_coord)}>
      {t(`sectorPanel.roleShort.${role}`, t(`roles.${role}`))}
    </span>
  );
}

/** Rol → lavozimlar ro'yxatidagi daraja. */
export const LEVEL_OF: Record<string, string> = {
  sector_head: "head",
  sector_lead: "lead",
  sector_chief: "chief",
  sector_coord: "coord",
};

export function recentMonths(count: number, offset = 0): string[] {
  const result: string[] = [];
  const now = new Date();
  for (let index = 0; index < count; index += 1) {
    const date = new Date(now.getFullYear(), now.getMonth() - index - offset, 1);
    result.push(`${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`);
  }
  return result;
}
