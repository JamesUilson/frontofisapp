/**
 * Bitta tadbirning ro'yxatdan o'tishi: arizalar va forma sozlamalari.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays, CheckCircle2, Clock, MapPin, Settings2, Users, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { RegApplications } from "@/components/admin/RegApplications";
import { RegFormBuilder } from "@/components/admin/RegFormBuilder";
import { Skeleton } from "@/components/ui/Skeleton";
import { errorMessage, eventRegApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { RegFormSettings } from "@/types/eventReg";

type Tab = "applications" | "settings";

export default function EventRegistrationAdminPage() {
  const { t } = useTranslation();
  const { eventId } = useParams();
  const id = Number(eventId);
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<Tab>("applications");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [savedAt, setSavedAt] = useState<number | null>(null);

  const form = useQuery({ queryKey: ["event-reg-admin", id], queryFn: () => eventRegApi.adminForm(id), enabled: Number.isFinite(id) });

  // Hali sozlanmagan bo'lsa — darhol sozlamalar ochiladi
  useEffect(() => {
    if (form.data && !form.data.exists) setTab("settings");
  }, [form.data]);

  const save = useMutation({
    mutationFn: (settings: RegFormSettings) => eventRegApi.saveForm(id, settings),
    onSuccess: (data) => {
      queryClient.setQueryData(["event-reg-admin", id], data);
      void queryClient.invalidateQueries({ queryKey: ["event-reg-overview"] });
      setSaveError(null);
      setSavedAt(Date.now());
    },
    onError: (error) => setSaveError(errorMessage(error)),
  });

  if (form.isLoading) return <Skeleton className="h-96" />;
  if (form.isError || !form.data) {
    return <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(form.error)}</p>;
  }
  const data = form.data;
  const stats = [
    { key: "total", value: data.counts.total, icon: Users, tone: "text-brand-600 bg-brand-50" },
    { key: "pending", value: data.counts.pending, icon: Clock, tone: "text-amber-600 bg-amber-50" },
    { key: "approved", value: data.counts.approved, icon: CheckCircle2, tone: "text-emerald-600 bg-emerald-50" },
    { key: "rejected", value: data.counts.rejected, icon: XCircle, tone: "text-red-600 bg-red-50" },
  ];

  return (
    <div className="space-y-5">
      <Link to="/admin/event-registrations" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-600 hover:underline">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        {t("eventRegAdmin.title")}
      </Link>

      <header className="surface rounded-xl p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="font-display text-xl font-extrabold">{data.event.title}</h1>
            <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-[rgb(var(--text-muted))]">
              <span className="inline-flex items-center gap-1.5">
                <CalendarDays className="h-4 w-4" aria-hidden />
                {data.event.date_text}
              </span>
              {data.event.location && (
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="h-4 w-4" aria-hidden />
                  {data.event.location}
                </span>
              )}
            </div>
          </div>
          <span
            className={cn(
              "rounded-full px-3 py-1 text-xs font-bold",
              data.effective_open ? "bg-emerald-50 text-emerald-700" : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
            )}
          >
            {data.effective_open ? t("eventRegAdmin.openNow") : t(`eventReg.closed.${data.closed_reason ?? "closed"}`)}
          </span>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {stats.map((item) => (
            <div key={item.key} className="flex items-center gap-3 rounded-lg border border-[rgb(var(--border))] px-3 py-2.5">
              <span className={cn("flex h-9 w-9 items-center justify-center rounded-lg", item.tone)}>
                <item.icon className="h-4 w-4" aria-hidden />
              </span>
              <div>
                <p className="font-display text-lg font-extrabold leading-none">{item.value}</p>
                <p className="text-xs text-[rgb(var(--text-muted))]">{t(`eventRegAdmin.tabs.${item.key === "total" ? "all" : item.key}`)}</p>
              </div>
            </div>
          ))}
        </div>
        {data.capacity && (
          <div className="mt-3">
            <div className="h-2 overflow-hidden rounded-full bg-[rgb(var(--surface-muted))]">
              <div
                className="h-full rounded-full bg-emerald-500 transition-all"
                style={{ width: `${Math.min(100, (data.counts.approved / data.capacity) * 100)}%` }}
              />
            </div>
            <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">
              {t("eventRegAdmin.capacityUsed", { approved: data.counts.approved, capacity: data.capacity })}
            </p>
          </div>
        )}
      </header>

      <div className="inline-flex rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1">
        {(["applications", "settings"] as const).map((key) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            aria-pressed={tab === key}
            className={cn(
              "inline-flex items-center gap-1.5 rounded px-4 py-1.5 text-sm font-medium transition-colors",
              tab === key ? "bg-brand-600 text-white" : "hover:text-brand-600",
            )}
          >
            {key === "applications" ? <Users className="h-4 w-4" aria-hidden /> : <Settings2 className="h-4 w-4" aria-hidden />}
            {t(`eventRegAdmin.tab.${key}`)}
          </button>
        ))}
      </div>

      {tab === "applications" ? (
        data.exists ? (
          <RegApplications form={data} />
        ) : (
          <p className="surface rounded-lg px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">{t("eventRegAdmin.notConfiguredLong")}</p>
        )
      ) : (
        <RegFormBuilder
          data={data}
          saving={save.isPending}
          error={saveError}
          savedAt={savedAt}
          onSave={(settings) => save.mutate(settings)}
        />
      )}
    </div>
  );
}
