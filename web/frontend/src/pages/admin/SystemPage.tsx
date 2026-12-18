import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Database, HardDrive, KeyRound, RefreshCw, ScrollText, Server, Settings2, Users, XCircle } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { adminApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

function uptime(seconds: number): string {
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  return [d ? `${d}d` : "", h ? `${h}h` : "", `${m}m`].filter(Boolean).join(" ");
}

function Card({ icon: Icon, title, children, className }: { icon: typeof Server; title: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn("surface rounded-lg p-4", className)}>
      <h2 className="mb-3 flex items-center gap-2 text-sm font-bold">
        <Icon className="h-4 w-4 text-brand-600" aria-hidden />
        {title}
      </h2>
      {children}
    </section>
  );
}

function Row({ label, value }: { label: React.ReactNode; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-[rgb(var(--border))] py-1.5 text-sm last:border-0">
      <span className="text-[rgb(var(--text-muted))]">{label}</span>
      <span className="min-w-0 break-all text-right font-medium">{value ?? "—"}</span>
    </div>
  );
}

/** Raqamli tizimlar mas'uli va bosh administrator uchun: server, baza, sozlamalar (faqat ko'rish). */
export default function SystemPage() {
  const { t } = useTranslation();
  const [filter, setFilter] = useState("");
  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ["admin-system"],
    queryFn: adminApi.system,
    refetchInterval: 60_000,
  });

  if (isLoading) return <Skeleton className="h-96" />;
  if (isError || !data) {
    return <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(error)}</p>;
  }

  const needle = filter.trim().toLowerCase();
  const settings = data.site_settings.filter(
    (row) => !needle || row.key.toLowerCase().includes(needle) || row.value.toLowerCase().includes(needle),
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.system.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("admin.system.subtitle")}</p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/admin/logs"
            className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-3 text-sm font-semibold text-white hover:bg-brand-700"
          >
            <ScrollText className="h-4 w-4" aria-hidden />
            {t("admin.nav.logs")}
          </Link>
          <button
            type="button"
            onClick={() => void refetch()}
            className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 text-sm hover:border-brand-600 hover:text-brand-600"
          >
            <RefreshCw className={cn("h-4 w-4", isFetching && "animate-spin")} aria-hidden />
            {t("admin.logs.refresh")}
          </button>
        </div>
      </div>

      {data.warnings.length > 0 ? (
        <div className="space-y-1 rounded-lg border-l-4 border-red-500 bg-red-50 p-3 text-sm text-red-800">
          {data.warnings.map((warning) => (
            <p key={warning} className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
              {warning}
            </p>
          ))}
        </div>
      ) : (
        <p className="flex items-center gap-2 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4" aria-hidden />
          {t("admin.system.allGood")}
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card icon={Server} title={t("admin.system.server")}>
          <Row label={t("admin.system.uptime")} value={uptime(data.server.uptime_seconds)} />
          <Row label="Python" value={data.server.python} />
          <Row label={t("admin.system.workers")} value={data.server.workers} />
          <Row label={t("admin.system.platform")} value={<span className="text-xs">{data.server.platform}</span>} />
          {data.server.disk && (
            <Row
              label={t("admin.system.disk")}
              value={
                <span className={cn(data.server.disk.free_gb < 3 && "text-red-600")}>
                  <HardDrive className="mr-1 inline h-3.5 w-3.5" aria-hidden />
                  {t("admin.system.diskFree", { free: data.server.disk.free_gb, total: data.server.disk.total_gb })}
                </span>
              }
            />
          )}
        </Card>

        <Card icon={Database} title={t("admin.system.database")}>
          <Row label={t("admin.system.engine")} value={`${data.database.dialect} ${data.database.version ?? ""}`} />
          <Row label={t("admin.system.size")} value={data.database.size} />
          <Row label={t("admin.system.connections")} value={data.database.connections} />
          <Row label={t("admin.system.tables")} value={data.database.tables.length} />
        </Card>

        <Card icon={Users} title={t("admin.system.users")}>
          <Row label={t("admin.system.total")} value={data.users.total} />
          <Row label={t("admin.system.active")} value={data.users.active} />
          <Row label={t("admin.system.locked")} value={<span className={cn(data.users.locked > 0 && "text-red-600")}>{data.users.locked}</span>} />
          <Row label={t("admin.system.sessions")} value={data.users.active_sessions} />
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card icon={Settings2} title={t("admin.system.config")}>
          {Object.entries(data.config).map(([key, value]) => (
            <Row key={key} label={key} value={<span className="font-mono text-xs">{Array.isArray(value) ? value.join(", ") : String(value ?? "—")}</span>} />
          ))}
        </Card>
        <Card icon={KeyRound} title={t("admin.system.secrets")}>
          <p className="mb-2 text-xs text-[rgb(var(--text-muted))]">{t("admin.system.secretsHint")}</p>
          {Object.entries(data.secrets).map(([key, set]) => (
            <Row
              key={key}
              label={key}
              value={
                set ? (
                  <span className="inline-flex items-center gap-1 text-emerald-700">
                    <CheckCircle2 className="h-4 w-4" aria-hidden /> {t("admin.system.set")}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-red-600">
                    <XCircle className="h-4 w-4" aria-hidden /> {t("admin.system.notSet")}
                  </span>
                )
              }
            />
          ))}
          <p className="mt-4 mb-1 text-sm font-semibold">{t("admin.system.byRole")}</p>
          <div className="flex flex-wrap gap-1.5">
            {data.users.by_role.map((item) => (
              <span key={item.role} className="rounded-full bg-[rgb(var(--surface-muted))] px-2.5 py-1 text-xs">
                {t(`roles.${item.role}`, { defaultValue: item.role })}: <b>{item.count}</b>
              </span>
            ))}
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card icon={Database} title={t("admin.system.tableRows")}>
          <div className="max-h-[420px] overflow-y-auto">
            {data.database.tables.map((table) => (
              <Row key={table.name} label={<span className="font-mono text-xs">{table.name}</span>} value={table.rows?.toLocaleString("ru-RU") ?? "—"} />
            ))}
          </div>
        </Card>
        <Card icon={Settings2} title={t("admin.system.siteSettings")}>
          <input className={cn(inputClass, "mb-2 h-9")} placeholder={t("admin.system.filter")} value={filter} onChange={(e) => setFilter(e.target.value)} />
          <div className="max-h-[380px] space-y-1 overflow-y-auto">
            {settings.map((row) => (
              <div key={row.key} className="rounded border border-[rgb(var(--border))] px-2 py-1.5">
                <p className="font-mono text-xs font-semibold">
                  {row.key} <span className="font-normal text-[rgb(var(--text-muted))]">· {row.group}</span>
                </p>
                <p className="break-all text-xs text-[rgb(var(--text-muted))]">{row.value || "—"}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
