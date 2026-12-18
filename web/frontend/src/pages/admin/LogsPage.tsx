import { useQuery } from "@tanstack/react-query";
import { Activity, AlertTriangle, Clock, LogIn, RefreshCw, Search, ShieldAlert, ShieldX, XCircle } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { Pagination } from "@/components/admin/DataTable";
import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { adminApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { LogItem, RequestLogItem } from "@/types/admin";

type Tab = "actions" | "requests";

/** Bazadagi vaqt UTC — Toshkent vaqtida, soniyagacha ko'rsatiladi. */
function stamp(value: string): { date: string; time: string } {
  const raw = /[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`;
  const date = new Date(raw);
  if (Number.isNaN(date.getTime())) return { date: value, time: "" };
  const opts = { timeZone: "Asia/Tashkent" } as const;
  return {
    date: date.toLocaleDateString("ru-RU", { ...opts, day: "2-digit", month: "2-digit", year: "numeric" }),
    time: date.toLocaleTimeString("ru-RU", { ...opts, hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false }),
  };
}

function flag(country?: string | null): string {
  if (!country || country.length !== 2) return "";
  return String.fromCodePoint(...[...country.toUpperCase()].map((c) => 127397 + c.charCodeAt(0)));
}

function statusTone(status: number): string {
  if (status >= 500 || status === 429) return "bg-red-600 text-white";
  if (status === 401 || status === 403 || status === 423) return "bg-red-100 text-red-700";
  if (status >= 400) return "bg-amber-100 text-amber-800";
  if (status >= 300) return "bg-sky-100 text-sky-700";
  return "bg-emerald-100 text-emerald-700";
}

function rowTone(level: string): string {
  if (level === "danger") return "bg-red-50/80 dark:bg-red-950/30";
  if (level === "warning") return "bg-amber-50/70 dark:bg-amber-950/20";
  return "";
}

function useDebounced<T>(value: T, delay = 400): T {
  const [state, setState] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setState(value), delay);
    return () => window.clearTimeout(timer);
  }, [value, delay]);
  return state;
}

function Place({ ip, country, city, onIp }: { ip?: string | null; country?: string | null; city?: string | null; onIp: (ip: string) => void }) {
  return (
    <div className="min-w-0">
      {ip ? (
        <button type="button" onClick={() => onIp(ip)} className="font-mono text-xs hover:text-brand-600 hover:underline">
          {ip}
        </button>
      ) : (
        <span className="text-xs">—</span>
      )}
      {(country || city) && (
        <p className="truncate text-[11px] text-[rgb(var(--text-muted))]">
          {flag(country)} {[country, city].filter(Boolean).join(" · ")}
        </p>
      )}
    </div>
  );
}

function When({ value }: { value: string }) {
  const { date, time } = stamp(value);
  return (
    <div className="whitespace-nowrap">
      <p className="font-mono text-xs font-semibold">{time}</p>
      <p className="text-[11px] text-[rgb(var(--text-muted))]">{date}</p>
    </div>
  );
}

export default function LogsPage() {
  const { t } = useTranslation();
  const [params] = useSearchParams();
  const [tab, setTab] = useState<Tab>("actions");
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [level, setLevel] = useState("");
  const [action, setAction] = useState("");
  const [status, setStatus] = useState("");
  const [method, setMethod] = useState("");
  const [ip, setIp] = useState("");
  // «Foydalanuvchilar»dan o'tilganda: /admin/logs?user=1125
  const [userId, setUserId] = useState(() => params.get("user") ?? "");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [slow, setSlow] = useState(false);
  const [live, setLive] = useState(false);
  const search = useDebounced(q);
  const ipFilter = useDebounced(ip);
  const userFilter = useDebounced(userId);

  useEffect(() => setPage(1), [tab, search, level, action, status, method, ipFilter, userFilter, dateFrom, dateTo, slow]);

  const refetchInterval = live ? 15_000 : false;
  const stats = useQuery({ queryKey: ["log-stats"], queryFn: () => adminApi.logStats(24), refetchInterval });
  const actions = useQuery({ queryKey: ["log-actions"], queryFn: adminApi.logActions, staleTime: 60_000 });

  const common = {
    q: search || undefined,
    ip: ipFilter || undefined,
    user_id: userFilter || undefined,
    date_from: dateFrom || undefined,
    date_to: dateTo || undefined,
    page,
  };
  const actionLogs = useQuery({
    queryKey: ["admin-logs", common, level, action],
    queryFn: () => adminApi.logs({ ...common, level: level || undefined, action: action || undefined }),
    enabled: tab === "actions",
    refetchInterval,
  });
  const requestLogs = useQuery({
    queryKey: ["admin-request-logs", common, status, method, slow],
    queryFn: () =>
      adminApi.requestLogs({ ...common, status: status || undefined, method: method || undefined, slow: slow || undefined }),
    enabled: tab === "requests",
    refetchInterval,
  });

  const reset = () => {
    setQ("");
    setLevel("");
    setAction("");
    setStatus("");
    setMethod("");
    setIp("");
    setUserId("");
    setDateFrom("");
    setDateTo("");
    setSlow(false);
  };
  const filtered = Boolean(q || level || action || status || method || ip || userId || dateFrom || dateTo || slow);

  const s = stats.data;
  const cards = useMemo(
    () =>
      s
        ? [
            { key: "requests", icon: Activity, value: s.requests, tone: "text-brand-600", go: () => { setTab("requests"); setStatus(""); } },
            { key: "server", icon: XCircle, value: s.server_errors, tone: "text-red-600", go: () => { setTab("requests"); setStatus("5xx"); } },
            { key: "client", icon: AlertTriangle, value: s.client_errors, tone: "text-amber-600", go: () => { setTab("requests"); setStatus("4xx"); } },
            { key: "rateLimited", icon: ShieldX, value: s.rate_limited, tone: "text-red-600", go: () => { setTab("requests"); setStatus("429"); } },
            { key: "failedLogins", icon: ShieldAlert, value: s.failed_logins, tone: "text-red-600", go: () => { setTab("actions"); setLevel("danger"); } },
            { key: "logins", icon: LogIn, value: s.logins, tone: "text-emerald-600", go: () => { setTab("actions"); setAction("login,login_telegram"); } },
            { key: "avg", icon: Clock, value: `${s.avg_ms} ms`, tone: s.avg_ms > 800 ? "text-amber-600" : "text-[rgb(var(--text))]", go: () => { setTab("requests"); setSlow(true); } },
          ]
        : [],
    [s],
  );

  const actionLabel = (value: string | null) => t(`admin.logs.act.${value ?? ""}`, { defaultValue: value ?? "—" });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.logs.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("admin.logs.subtitle")}</p>
        </div>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={live} onChange={(e) => setLive(e.target.checked)} className="h-4 w-4 accent-brand-600" />
            {t("admin.logs.live")}
          </label>
          <button
            type="button"
            onClick={() => {
              void stats.refetch();
              void (tab === "actions" ? actionLogs.refetch() : requestLogs.refetch());
            }}
            className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 text-sm hover:border-brand-600 hover:text-brand-600"
          >
            <RefreshCw className={cn("h-4 w-4", (actionLogs.isFetching || requestLogs.isFetching) && "animate-spin")} aria-hidden />
            {t("admin.logs.refresh")}
          </button>
        </div>
      </div>

      {/* So'nggi 24 soat */}
      <section>
        <p className="mb-2 text-xs font-bold uppercase tracking-wider text-[rgb(var(--text-muted))]">{t("admin.logs.last24")}</p>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-7">
          {stats.isLoading
            ? Array.from({ length: 7 }).map((_, i) => <Skeleton key={i} className="h-20" />)
            : cards.map(({ key, icon: Icon, value, tone, go }) => (
                <button key={key} type="button" onClick={go} className="surface rounded-lg p-3 text-left transition-shadow hover:shadow-card">
                  <Icon className={cn("h-4 w-4", tone)} aria-hidden />
                  <p className={cn("mt-1 font-display text-xl font-extrabold", tone)}>{value}</p>
                  <p className="text-[11px] leading-tight text-[rgb(var(--text-muted))]">{t(`admin.logs.cards.${key}`)}</p>
                </button>
              ))}
        </div>
        {s && (s.top_errors.length > 0 || s.suspicious_ips.length > 0) && (
          <div className="mt-3 grid gap-3 lg:grid-cols-2">
            {s.top_errors.length > 0 && (
              <div className="surface rounded-lg p-3">
                <p className="mb-2 text-sm font-semibold">{t("admin.logs.topErrors")}</p>
                <ul className="space-y-1">
                  {s.top_errors.map((item) => (
                    <li key={`${item.label}-${item.extra}`} className="flex items-center gap-2 text-xs">
                      <span className={cn("rounded px-1.5 py-0.5 font-mono font-bold", statusTone(Number(item.extra)))}>{item.extra}</span>
                      <button
                        type="button"
                        className="min-w-0 flex-1 truncate text-left font-mono hover:text-brand-600"
                        onClick={() => {
                          setTab("requests");
                          setStatus(item.extra ?? "");
                          setQ(item.label.split(" ").slice(1).join(" "));
                        }}
                      >
                        {item.label}
                      </button>
                      <span className="font-semibold">{item.value}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {s.suspicious_ips.length > 0 && (
              <div className="surface rounded-lg border-l-4 border-red-500 p-3">
                <p className="mb-2 text-sm font-semibold text-red-700">{t("admin.logs.suspicious")}</p>
                <ul className="space-y-1">
                  {s.suspicious_ips.map((item) => (
                    <li key={item.label} className="flex items-center gap-2 text-xs">
                      <button
                        type="button"
                        className="flex-1 text-left font-mono hover:text-brand-600"
                        onClick={() => {
                          setTab("actions");
                          setIp(item.label);
                        }}
                      >
                        {flag(item.extra)} {item.label}
                      </button>
                      <span className="rounded bg-red-100 px-1.5 py-0.5 font-semibold text-red-700">
                        {t("admin.logs.failedTimes", { count: item.value })}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Bo'limlar */}
      <div className="flex gap-1 border-b border-[rgb(var(--border))]">
        {(["actions", "requests"] as Tab[]).map((key) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={cn(
              "-mb-px border-b-2 px-4 py-2 text-sm font-semibold transition-colors",
              tab === key ? "border-brand-600 text-brand-600" : "border-transparent text-[rgb(var(--text-muted))] hover:text-[rgb(var(--text))]",
            )}
          >
            {t(`admin.logs.tabs.${key}`)}
          </button>
        ))}
      </div>

      {/* Filtrlar */}
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6">
        <label className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
          <input className={cn(inputClass, "pl-9")} placeholder={t(`admin.logs.search.${tab}`)} value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        {tab === "actions" ? (
          <>
            <select className={inputClass} value={level} onChange={(e) => setLevel(e.target.value)} aria-label={t("admin.logs.level")}>
              <option value="">{t("admin.logs.allLevels")}</option>
              <option value="danger">🔴 {t("admin.logs.levels.danger")}</option>
              <option value="warning">🟡 {t("admin.logs.levels.warning")}</option>
              <option value="info">⚪ {t("admin.logs.levels.info")}</option>
            </select>
            <select className={inputClass} value={action} onChange={(e) => setAction(e.target.value)} aria-label={t("admin.logs.action")}>
              <option value="">{t("admin.logs.allActions")}</option>
              {action.includes(",") && <option value={action}>{action}</option>}
              {(actions.data ?? []).map((item) => (
                <option key={item.label} value={item.label}>
                  {actionLabel(item.label)} ({item.value})
                </option>
              ))}
            </select>
          </>
        ) : (
          <>
            <select className={inputClass} value={status} onChange={(e) => setStatus(e.target.value)} aria-label={t("admin.logs.status")}>
              <option value="">{t("admin.logs.allStatuses")}</option>
              <option value="2xx">2xx — {t("admin.logs.statuses.ok")}</option>
              <option value="4xx">4xx — {t("admin.logs.statuses.client")}</option>
              <option value="5xx">5xx — {t("admin.logs.statuses.server")}</option>
              {["201", "400", "401", "403", "404", "409", "413", "422", "423", "429", "500", "502", "503"].map((code) => (
                <option key={code} value={code}>
                  {code} — {t(`admin.logs.codes.${code}`)}
                </option>
              ))}
            </select>
            <select className={inputClass} value={method} onChange={(e) => setMethod(e.target.value)} aria-label="HTTP">
              <option value="">{t("admin.logs.allMethods")}</option>
              {["POST", "PUT", "PATCH", "DELETE", "GET"].map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </>
        )}
        <input className={inputClass} placeholder={t("admin.logs.userPlaceholder")} value={userId} onChange={(e) => setUserId(e.target.value)} />
        <input className={inputClass} placeholder="IP" value={ip} onChange={(e) => setIp(e.target.value)} />
        <input type="date" className={inputClass} value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} aria-label={t("admin.logs.from")} title={t("admin.logs.from")} />
        <input type="date" className={inputClass} value={dateTo} onChange={(e) => setDateTo(e.target.value)} aria-label={t("admin.logs.to")} title={t("admin.logs.to")} />
        {tab === "requests" && (
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={slow} onChange={(e) => setSlow(e.target.checked)} className="h-4 w-4 accent-brand-600" />
            {t("admin.logs.slowOnly")}
          </label>
        )}
        {filtered && (
          <button type="button" onClick={reset} className="h-11 rounded-md px-3 text-sm text-brand-600 hover:bg-brand-50">
            {t("admin.logs.reset")}
          </button>
        )}
      </div>

      {tab === "actions" ? (
        <ActionsTable
          rows={actionLogs.data?.items ?? []}
          loading={actionLogs.isLoading}
          total={actionLogs.data?.total ?? 0}
          label={actionLabel}
          onIp={setIp}
          onUser={setUserId}
        />
      ) : (
        <RequestsTable rows={requestLogs.data?.items ?? []} loading={requestLogs.isLoading} total={requestLogs.data?.total ?? 0} onIp={setIp} onUser={setUserId} />
      )}
      <Pagination
        page={page}
        pages={(tab === "actions" ? actionLogs.data?.pages : requestLogs.data?.pages) ?? 1}
        onChange={setPage}
      />
    </div>
  );
}

function ActionsTable({
  rows,
  loading,
  total,
  label,
  onIp,
  onUser,
}: {
  rows: LogItem[];
  loading: boolean;
  total: number;
  label: (value: string | null) => string;
  onIp: (ip: string) => void;
  onUser: (id: string) => void;
}) {
  const { t } = useTranslation();
  if (loading) return <Skeleton className="h-96" />;
  return (
    <div className="surface overflow-x-auto rounded-lg">
      <p className="border-b border-[rgb(var(--border))] px-4 py-2 text-xs text-[rgb(var(--text-muted))]">
        {t("admin.logs.found", { count: total })}
      </p>
      <table className="w-full min-w-[960px] text-sm">
        <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs uppercase tracking-wide text-[rgb(var(--text-muted))]">
          <tr>
            <th className="px-3 py-2">{t("admin.logs.time")}</th>
            <th className="px-3 py-2">{t("admin.logs.action")}</th>
            <th className="px-3 py-2">{t("admin.logs.user")}</th>
            <th className="px-3 py-2">{t("admin.logs.details")}</th>
            <th className="px-3 py-2">{t("admin.logs.api")}</th>
            <th className="px-3 py-2">{t("admin.logs.place")}</th>
            <th className="px-3 py-2">{t("admin.logs.device")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[rgb(var(--border))]">
          {rows.length === 0 && (
            <tr>
              <td colSpan={7} className="px-3 py-10 text-center text-[rgb(var(--text-muted))]">
                {t("admin.logs.empty")}
              </td>
            </tr>
          )}
          {rows.map((row) => (
            <tr key={row.id} className={cn("align-top", rowTone(row.level))}>
              <td className="px-3 py-2">
                <When value={row.timestamp} />
              </td>
              <td className="px-3 py-2">
                <span
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded px-2 py-0.5 text-xs font-semibold",
                    row.level === "danger"
                      ? "bg-red-600 text-white"
                      : row.level === "warning"
                        ? "bg-amber-100 text-amber-800"
                        : "bg-[rgb(var(--surface-muted))]",
                  )}
                >
                  {label(row.action)}
                </span>
                <p className="mt-0.5 font-mono text-[10px] text-[rgb(var(--text-muted))]">{row.action}</p>
              </td>
              <td className="px-3 py-2">
                {row.user_id ? (
                  <button type="button" onClick={() => onUser(row.user_id ?? "")} className="text-left hover:text-brand-600">
                    <p className="max-w-[180px] truncate">{row.full_name ?? row.user_id}</p>
                    <p className="font-mono text-[11px] text-[rgb(var(--text-muted))]">
                      {row.user_id}
                      {row.role ? ` · ${t(`roles.${row.role}`, { defaultValue: row.role })}` : ""}
                    </p>
                  </button>
                ) : (
                  "—"
                )}
              </td>
              <td className="max-w-[280px] px-3 py-2 text-xs">{row.details || "—"}</td>
              <td className="px-3 py-2 font-mono text-[11px] text-[rgb(var(--text-muted))]">{row.endpoint ?? "—"}</td>
              <td className="px-3 py-2">
                <Place ip={row.ip_address} country={row.country} city={row.city} onIp={onIp} />
              </td>
              <td className="px-3 py-2 text-xs" title={row.user_agent ?? undefined}>
                {row.device ?? "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RequestsTable({
  rows,
  loading,
  total,
  onIp,
  onUser,
}: {
  rows: RequestLogItem[];
  loading: boolean;
  total: number;
  onIp: (ip: string) => void;
  onUser: (id: string) => void;
}) {
  const { t } = useTranslation();
  if (loading) return <Skeleton className="h-96" />;
  return (
    <div className="surface overflow-x-auto rounded-lg">
      <p className="border-b border-[rgb(var(--border))] px-4 py-2 text-xs text-[rgb(var(--text-muted))]">
        {t("admin.logs.found", { count: total })}
      </p>
      <table className="w-full min-w-[1000px] text-sm">
        <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs uppercase tracking-wide text-[rgb(var(--text-muted))]">
          <tr>
            <th className="px-3 py-2">{t("admin.logs.time")}</th>
            <th className="px-3 py-2">{t("admin.logs.status")}</th>
            <th className="px-3 py-2">{t("admin.logs.api")}</th>
            <th className="px-3 py-2">{t("admin.logs.user")}</th>
            <th className="px-3 py-2">{t("admin.logs.duration")}</th>
            <th className="px-3 py-2">{t("admin.logs.place")}</th>
            <th className="px-3 py-2">{t("admin.logs.device")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[rgb(var(--border))]">
          {rows.length === 0 && (
            <tr>
              <td colSpan={7} className="px-3 py-10 text-center text-[rgb(var(--text-muted))]">
                {t("admin.logs.empty")}
              </td>
            </tr>
          )}
          {rows.map((row) => (
            <tr key={row.id} className={cn("align-top", rowTone(row.status >= 500 || row.status === 429 ? "danger" : row.status >= 400 ? "warning" : "info"))}>
              <td className="px-3 py-2">
                <When value={row.timestamp} />
              </td>
              <td className="px-3 py-2">
                <span className={cn("rounded px-2 py-0.5 font-mono text-xs font-bold", statusTone(row.status))}>{row.status}</span>
                <p className="mt-0.5 max-w-[120px] text-[10px] leading-tight text-[rgb(var(--text-muted))]">
                  {t(`admin.logs.codes.${row.status}`, { defaultValue: "" })}
                </p>
              </td>
              <td className="max-w-[360px] px-3 py-2">
                <p className="font-mono text-xs">
                  <span className="font-bold">{row.method}</span> {row.path}
                  {row.query ? <span className="text-[rgb(var(--text-muted))]">?{row.query}</span> : null}
                </p>
                {row.error && <p className="mt-1 text-xs font-medium text-red-700">{row.error}</p>}
              </td>
              <td className="px-3 py-2">
                {row.user_id ? (
                  <button type="button" onClick={() => onUser(row.user_id ?? "")} className="text-left hover:text-brand-600">
                    <p className="max-w-[160px] truncate">{row.full_name ?? row.user_id}</p>
                    <p className="font-mono text-[11px] text-[rgb(var(--text-muted))]">{row.user_id}</p>
                  </button>
                ) : (
                  <span className="text-xs text-[rgb(var(--text-muted))]">{t("admin.logs.guest")}</span>
                )}
              </td>
              <td className={cn("px-3 py-2 font-mono text-xs", row.duration_ms >= 1000 && "font-bold text-red-600")}>{row.duration_ms} ms</td>
              <td className="px-3 py-2">
                <Place ip={row.ip_address} country={row.country} city={row.city} onIp={onIp} />
              </td>
              <td className="px-3 py-2 text-xs" title={row.user_agent ?? undefined}>
                {row.device ?? "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
