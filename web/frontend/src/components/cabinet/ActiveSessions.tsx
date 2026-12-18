/**
 * «Faol seanslar» — hisobingizga kirilgan barcha qurilmalar.
 *
 * Ma'lumot serverdagi seanslar jadvalidan olinadi: har bir kirish alohida
 * seans, yakunlangan seans tokeni darhol ishlamay qoladi. Ro'yxat har
 * 30 soniyada yangilanadi.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LogOut, Monitor, MonitorSmartphone, ShieldCheck, Smartphone, Tablet } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { authApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { SessionItem } from "@/types/api";

const LOCALES: Record<string, string> = { uz: "uz-UZ", ru: "ru-RU", en: "en-GB" };

/** Server vaqtlari UTC'da (oxirida «Z» bo'lmasa ham) */
function parseUtc(value: string): Date {
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`);
}

function useNow(intervalMs = 30_000) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), intervalMs);
    return () => window.clearInterval(timer);
  }, [intervalMs]);
  return now;
}

const ICONS = {
  desktop: Monitor,
  mobile: Smartphone,
  tablet: Tablet,
  unknown: MonitorSmartphone,
} as const;

export function ActiveSessions() {
  const { t, i18n } = useTranslation();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const logout = useAuthStore((state) => state.logout);
  const impersonated = useAuthStore((state) => Boolean(state.user?.impersonated_by));
  const now = useNow();
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  const sessions = useQuery({
    queryKey: ["my-sessions"],
    queryFn: authApi.sessions,
    refetchInterval: 30_000,
    refetchOnWindowFocus: true,
    enabled: !impersonated,
  });

  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["my-sessions"] });

  const endOne = useMutation({
    mutationFn: authApi.endSession,
    onSuccess: (result) => {
      setMessage({ tone: "ok", text: result.detail });
      refresh();
    },
    onError: (err) => {
      setMessage({ tone: "error", text: errorMessage(err) });
      refresh();
    },
  });

  const endOthers = useMutation({
    mutationFn: authApi.endOtherSessions,
    onSuccess: (result) => {
      setMessage({ tone: "ok", text: result.detail });
      refresh();
    },
    onError: (err) => setMessage({ tone: "error", text: errorMessage(err) }),
  });

  const locale = LOCALES[i18n.language] ?? "uz-UZ";
  const dateFormat = new Intl.DateTimeFormat(locale, {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  const lastSeen = (item: SessionItem) => {
    const seconds = Math.max(0, Math.round((now - parseUtc(item.last_seen_at).getTime()) / 1000));
    // Faollik har daqiqada yoziladi — 2 daqiqa ichida bo'lsa «hozir»
    if (item.current || seconds < 120) return t("sessions.activeNow");
    const relative = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
    if (seconds < 3600) return relative.format(-Math.round(seconds / 60), "minute");
    if (seconds < 86400) return relative.format(-Math.round(seconds / 3600), "hour");
    if (seconds < 86400 * 7) return relative.format(-Math.round(seconds / 86400), "day");
    return dateFormat.format(parseUtc(item.last_seen_at));
  };

  const title = (item: SessionItem) => {
    const parts = [item.browser, item.os].filter(Boolean).join(" · ");
    return parts || t("sessions.unknownDevice");
  };

  if (impersonated) return null;

  const items = sessions.data?.items ?? [];
  const others = items.filter((item) => !item.current).length;

  return (
    <section className="surface rounded-lg p-5">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 font-display text-base font-bold">
            <ShieldCheck className="h-4 w-4 text-brand-600" aria-hidden />
            {t("sessions.title")}
            {items.length > 0 && (
              <span className="rounded-full bg-brand-50 px-2 py-0.5 text-xs font-semibold text-brand-700">
                {items.length}
              </span>
            )}
          </h2>
          <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{t("sessions.subtitle")}</p>
        </div>
        {others > 0 && sessions.data?.current_known && (
          <Button
            size="sm"
            variant="ghost"
            loading={endOthers.isPending}
            onClick={() => {
              if (window.confirm(t("sessions.confirmOthers", { count: others }))) endOthers.mutate();
            }}
            className="text-red-600 hover:bg-red-50"
          >
            <LogOut className="h-4 w-4" aria-hidden />
            {t("sessions.endOthers")}
          </Button>
        )}
      </div>

      {message && (
        <p
          className={cn(
            "mb-4 rounded-md px-4 py-3 text-sm",
            message.tone === "ok" ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700",
          )}
        >
          {message.text}
        </p>
      )}

      {sessions.data && !sessions.data.current_known && (
        <p className="mb-4 rounded-md bg-amber-50 px-4 py-3 text-xs leading-relaxed text-amber-800">
          {t("sessions.currentUnknown")}
        </p>
      )}

      {sessions.isLoading ? (
        <Skeleton className="h-32" />
      ) : sessions.isError ? (
        <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(sessions.error)}</p>
      ) : (
        <ul className="divide-y divide-[rgb(var(--border))]">
          {items.map((item) => {
            const Icon = ICONS[item.kind] ?? MonitorSmartphone;
            return (
              <li key={item.id} className="flex flex-wrap items-center gap-3 py-3 sm:flex-nowrap">
                <span
                  className={cn(
                    "flex h-11 w-11 shrink-0 items-center justify-center rounded-full",
                    item.current ? "bg-emerald-50 text-emerald-600" : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
                  )}
                >
                  <Icon className="h-5 w-5" aria-hidden />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="flex flex-wrap items-center gap-2 text-sm font-semibold">
                    {title(item)}
                    {item.model && <span className="font-normal text-[rgb(var(--text-muted))]">({item.model})</span>}
                    {item.current && (
                      <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-bold text-emerald-700">
                        {t("sessions.current")}
                      </span>
                    )}
                  </p>
                  <p className="mt-0.5 text-xs text-[rgb(var(--text-muted))]">
                    {item.ip ? `IP ${item.ip}` : t("sessions.noIp")}
                    {" · "}
                    {item.method === "telegram" ? t("sessions.viaTelegram") : t("sessions.viaPassword")}
                  </p>
                  <p className="mt-0.5 text-xs text-[rgb(var(--text-muted))]">
                    {t("sessions.signedIn")}: {dateFormat.format(parseUtc(item.created_at))}
                    {" · "}
                    <span className={cn(item.current || now - parseUtc(item.last_seen_at).getTime() < 120_000 ? "font-semibold text-emerald-600" : "")}>
                      {t("sessions.lastActive")}: {lastSeen(item)}
                    </span>
                  </p>
                </div>
                {item.current ? (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={async () => {
                      await logout();
                      navigate("/login", { replace: true });
                    }}
                  >
                    <LogOut className="h-4 w-4" aria-hidden />
                    {t("sessions.signOut")}
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-red-600 hover:bg-red-50"
                    loading={endOne.isPending && endOne.variables === item.id}
                    onClick={() => {
                      if (window.confirm(t("sessions.confirmOne", { device: title(item) }))) endOne.mutate(item.id);
                    }}
                  >
                    {t("sessions.end")}
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
