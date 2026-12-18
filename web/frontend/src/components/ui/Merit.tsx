/**
 * «Oy faoli» nishoni va toj.
 *
 * - Toj — oxirgi e'lon qilingan oyning eng faol koordinatorlari avatarida;
 * - Nishon — necha marta «oyning eng faol koordinatorlari» qatoriga kirgani.
 */
import { useQuery } from "@tanstack/react-query";
import { Crown } from "lucide-react";
import { useTranslation } from "react-i18next";

import { awardsApi } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Joriy foydalanuvchining nishon ma'lumoti */
export function useMyMerit(enabled = true) {
  return useQuery({ queryKey: ["my-merit"], queryFn: awardsApi.merit, staleTime: 5 * 60_000, enabled });
}

const CROWN_SIZES = {
  sm: { box: "-right-1.5 -top-2 h-4 w-4", icon: "h-4 w-4" },
  md: { box: "-right-2 -top-3 h-6 w-6", icon: "h-6 w-6" },
  lg: { box: "-right-3 -top-5 h-9 w-9", icon: "h-9 w-9" },
} as const;

/**
 * Avatar burchagidagi toj. Ota element `relative` bo'lishi kerak.
 */
export function CrownMark({
  size = "md",
  title,
  className,
}: {
  size?: keyof typeof CROWN_SIZES;
  title?: string;
  className?: string;
}) {
  const { t } = useTranslation();
  const label = title ?? t("merit.crown");
  const sizes = CROWN_SIZES[size];
  return (
    <span
      className={cn("pointer-events-none absolute z-10 flex items-center justify-center", sizes.box, className)}
      title={label}
      role="img"
      aria-label={label}
    >
      <Crown className={cn("crown-float fill-amber-400 text-amber-600", sizes.icon)} strokeWidth={1.8} aria-hidden />
    </span>
  );
}

/** «Oy faoli ×2» ko'rinishidagi kichik oltin nishon */
export function MeritChip({
  count,
  crowned,
  className,
  onDark = false,
}: {
  count: number;
  crowned?: boolean;
  className?: string;
  /** To'q fonda (gradient bloklarda) */
  onDark?: boolean;
}) {
  const { t } = useTranslation();
  if (count <= 0) return null;
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-bold leading-none",
        onDark
          ? "bg-amber-300/95 text-amber-950 shadow-sm"
          : "border border-amber-300 bg-gradient-to-r from-amber-50 to-yellow-50 text-amber-800",
        className,
      )}
      title={crowned ? t("merit.crown") : t("merit.hint", { count })}
    >
      <Crown className={cn("h-3 w-3", onDark ? "fill-amber-600 text-amber-800" : "fill-amber-400 text-amber-600")} aria-hidden />
      {t("merit.title")}
      {count > 1 && <span className="font-extrabold">×{count}</span>}
    </span>
  );
}
