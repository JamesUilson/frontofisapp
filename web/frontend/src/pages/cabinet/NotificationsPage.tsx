import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useNotifications } from "@/hooks/useCabinet";
import { cabinetApi } from "@/lib/api";
import { cn, formatDateTime } from "@/lib/utils";

const TONES: Record<string, string> = {
  info: "bg-brand-50 text-brand-600",
  success: "bg-emerald-50 text-emerald-600",
  warning: "bg-amber-50 text-amber-600",
  danger: "bg-red-50 text-red-600",
};

export default function NotificationsPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const queryClient = useQueryClient();
  const { data, isLoading } = useNotifications();

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ["notifications"] });
  const readOne = useMutation({ mutationFn: cabinetApi.markRead, onSuccess: invalidate });
  const readAll = useMutation({ mutationFn: cabinetApi.markAllRead, onSuccess: invalidate });

  const unread = (data ?? []).filter((item) => !item.is_read).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("cabinet.nav.notifications")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
            {unread > 0 ? t("notifications.unread", { count: unread }) : t("notifications.allRead")}
          </p>
        </div>
        {unread > 0 && (
          <Button variant="outline" size="sm" loading={readAll.isPending} onClick={() => readAll.mutate()}>
            <CheckCheck className="h-4 w-4" aria-hidden />
            {t("notifications.markAll")}
          </Button>
        )}
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-20" />
          ))}
        </div>
      ) : (data?.length ?? 0) === 0 ? (
        <EmptyState message={t("notifications.empty")} />
      ) : (
        <ul className="space-y-2">
          {data?.map((item) => (
            <li
              key={item.id}
              className={cn(
                "surface flex items-start gap-3 rounded-lg p-4",
                !item.is_read && "border-l-4 border-l-brand-600",
              )}
            >
              <span className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-lg", TONES[item.type] ?? TONES.info)}>
                <Bell className="h-4 w-4" aria-hidden />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold">{item.title}</p>
                {item.body && <p className="mt-0.5 text-sm text-[rgb(var(--text-muted))]">{item.body}</p>}
                <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{formatDateTime(item.created_at, lang)}</p>
                {item.link && (
                  <Link to={item.link} className="mt-1 inline-block text-xs font-medium text-brand-600 hover:underline">
                    {t("common.more")}
                  </Link>
                )}
              </div>
              {!item.is_read && (
                <button
                  type="button"
                  onClick={() => readOne.mutate(item.id)}
                  className="shrink-0 text-xs font-medium text-brand-600 hover:underline"
                >
                  {t("notifications.markRead")}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
