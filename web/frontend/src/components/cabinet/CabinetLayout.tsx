import {
  MessageSquareText,
  BarChart3,
  Bell,
  CalendarCheck,
  ClipboardList,
  FileText,
  Gauge,
  GraduationCap,
  Home,
  Hourglass,
  IdCard,
  QrCode,
  Users,
  LayoutDashboard,
  Layers,
  LogOut,
  Menu,
  Calculator,
  MessagesSquare,
  Settings,
  Shield,
  ShieldAlert,
  X,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Navigate, Outlet, useNavigate } from "react-router-dom";

import { AwardCelebration } from "@/components/cabinet/AwardCelebration";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { CrownMark, useMyMerit } from "@/components/ui/Merit";
import { useNotifications } from "@/hooks/useCabinet";
import { chatApi, hrApi } from "@/lib/api";
import { hasSectorPanel, isSectorRole, isSupervisor } from "@/lib/roles";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";

interface NavItem {
  to: string;
  end?: boolean;
  icon: typeof LayoutDashboard;
  key: string;
}

/** Tumanga mas'ul koordinator: hisobot topshiradi, tadbirlarda qatnashadi. */
const NAV: NavItem[] = [
  { to: "/cabinet", end: true, icon: LayoutDashboard, key: "dashboard" },
  { to: "/cabinet/reports", icon: FileText, key: "reports" },
  { to: "/cabinet/tasks", icon: ClipboardList, key: "tasks" },
  { to: "/cabinet/tests", icon: GraduationCap, key: "tests" },
  { to: "/cabinet/scan", icon: QrCode, key: "scan" },
  { to: "/cabinet/team", icon: Users, key: "team" },
  { to: "/cabinet/rating", icon: BarChart3, key: "rating" },
  { to: "/cabinet/reception", icon: MessageSquareText, key: "reception" },
  { to: "/cabinet/card", icon: IdCard, key: "card" },
  { to: "/cabinet/notifications", icon: Bell, key: "notifications" },
  { to: "/cabinet/profile", icon: Settings, key: "profile" },
];

/**
 * Hudud administratori (bosh koordinator): tadbir tashkil qiladi, o'zi ham
 * hisobot topshiradi va yuqoridan kelgan topshiriqlarni bajaradi.
 */
const ADMIN_NAV: NavItem[] = [
  { to: "/cabinet", end: true, icon: LayoutDashboard, key: "dashboard" },
  { to: "/cabinet/reports", icon: FileText, key: "reports" },
  { to: "/cabinet/tasks", icon: ClipboardList, key: "tasks" },
  { to: "/cabinet/tests", icon: GraduationCap, key: "tests" },
  { to: "/cabinet/events", icon: CalendarCheck, key: "events" },
  { to: "/cabinet/team", icon: Users, key: "team" },
  { to: "/cabinet/reception", icon: MessageSquareText, key: "reception" },
  { to: "/cabinet/card", icon: IdCard, key: "card" },
  { to: "/cabinet/notifications", icon: Bell, key: "notifications" },
  { to: "/cabinet/profile", icon: Settings, key: "profile" },
];

/** A'zo: QR skaner orqali davomatdan o'tadi. */
const MEMBER_NAV: NavItem[] = [
  { to: "/cabinet", end: true, icon: LayoutDashboard, key: "dashboard" },
  { to: "/cabinet/tests", icon: GraduationCap, key: "tests" },
  { to: "/cabinet/scan", icon: QrCode, key: "scan" },
  { to: "/cabinet/reception", icon: MessageSquareText, key: "reception" },
  { to: "/cabinet/card", icon: IdCard, key: "card" },
  { to: "/cabinet/tasks", icon: ClipboardList, key: "tasks" },
  { to: "/cabinet/rating", icon: BarChart3, key: "rating" },
  { to: "/cabinet/notifications", icon: Bell, key: "notifications" },
  { to: "/cabinet/profile", icon: Settings, key: "profile" },
];

/**
 * Respublika koordinatori: o'ziga biriktirilgan hududlarni baholaydi va
 * umumlashtirilgan hisobotini bosh administratorga topshiradi.
 */
const REPUBLIC_NAV: NavItem[] = [
  { to: "/cabinet", end: true, icon: LayoutDashboard, key: "dashboard" },
  { to: "/cabinet/scorecard", icon: Gauge, key: "scorecard" },
  { to: "/cabinet/reports", icon: FileText, key: "reports" },
  { to: "/cabinet/tasks", icon: ClipboardList, key: "tasks" },
  { to: "/cabinet/tests", icon: GraduationCap, key: "tests" },
  { to: "/cabinet/events", icon: CalendarCheck, key: "events" },
  { to: "/cabinet/reception", icon: MessageSquareText, key: "reception" },
  { to: "/cabinet/card", icon: IdCard, key: "card" },
  { to: "/cabinet/notifications", icon: Bell, key: "notifications" },
  { to: "/cabinet/profile", icon: Settings, key: "profile" },
];

/**
 * Sektor koordinatori (OTM yoki tuman): oddiy koordinator kabi ishlaydi —
 * hisobot, topshiriq, test, davomat, reyting va guvohnoma.
 */
const SECTOR_NAV: NavItem[] = [
  { to: "/cabinet", end: true, icon: LayoutDashboard, key: "dashboard" },
  { to: "/cabinet/reports", icon: FileText, key: "reports" },
  { to: "/cabinet/tasks", icon: ClipboardList, key: "tasks" },
  { to: "/cabinet/tests", icon: GraduationCap, key: "tests" },
  { to: "/cabinet/scan", icon: QrCode, key: "scan" },
  { to: "/cabinet/rating", icon: BarChart3, key: "rating" },
  { to: "/cabinet/reception", icon: MessageSquareText, key: "reception" },
  { to: "/cabinet/card", icon: IdCard, key: "card" },
  { to: "/cabinet/notifications", icon: Bell, key: "notifications" },
  { to: "/cabinet/profile", icon: Settings, key: "profile" },
];

/** Sektor rahbari va muvofiqlashtiruvchisi — qo'shimcha «Sektor paneli». */
const SECTOR_LEAD_NAV: NavItem[] = [
  SECTOR_NAV[0],
  { to: "/cabinet/sector", icon: Layers, key: "sector" },
  ...SECTOR_NAV.slice(1),
];

/** Kontent koordinatori: baholash bo'limlari umuman ko'rinmaydi. */
const CONTENT_NAV: NavItem[] = [
  { to: "/cabinet", end: true, icon: LayoutDashboard, key: "dashboard" },
  { to: "/cabinet/reception", icon: MessageSquareText, key: "reception" },
  { to: "/cabinet/card", icon: IdCard, key: "card" },
  { to: "/cabinet/notifications", icon: Bell, key: "notifications" },
  { to: "/cabinet/profile", icon: Settings, key: "profile" },
];

/** HR: topshiriq oladi, oylik kadrlar hisobotini topshiradi, buxgalteriya bo'limi. */
const HR_NAV: NavItem[] = [
  { to: "/cabinet", end: true, icon: LayoutDashboard, key: "dashboard" },
  { to: "/cabinet/tasks", icon: ClipboardList, key: "tasks" },
  { to: "/cabinet/reports", icon: FileText, key: "hrReports" },
  { to: "/cabinet/tests", icon: GraduationCap, key: "tests" },
  { to: "/cabinet/accounting", icon: Calculator, key: "accounting" },
  { to: "/cabinet/card", icon: IdCard, key: "card" },
  { to: "/cabinet/notifications", icon: Bell, key: "notifications" },
  { to: "/cabinet/profile", icon: Settings, key: "profile" },
];

/** Kurator (hududiy mas'ul xodim): asosiy ish — Kurator panelida. */
const CURATOR_NAV: NavItem[] = [
  { to: "/cabinet", end: true, icon: LayoutDashboard, key: "dashboard" },
  { to: "/cabinet/tasks", icon: ClipboardList, key: "tasks" },
  { to: "/cabinet/tests", icon: GraduationCap, key: "tests" },
  { to: "/cabinet/notifications", icon: Bell, key: "notifications" },
  { to: "/cabinet/profile", icon: Settings, key: "profile" },
];

const CHAT_ITEM: NavItem = { to: "/cabinet/chat", icon: MessagesSquare, key: "chat" };
const WARNINGS_ITEM: NavItem = { to: "/cabinet/warnings", icon: ShieldAlert, key: "warnings" };
/** Ogohlantirishlar bo'limi ko'rinadigan (nazoratdagi) rollar */
const WARNED_ROLES = ["user", "admin", "sector_lead", "sector_chief", "sector_coord"];

/** Har bir menyuga «Chat» (bosh sahifadan keyin) va kerak bo'lsa «Ogohlantirishlar». */
function withExtras(items: NavItem[], role: string | undefined): NavItem[] {
  const result = [items[0], CHAT_ITEM, ...items.slice(1)];
  if (role && WARNED_ROLES.includes(role)) {
    const at = result.findIndex((item) => item.key === "notifications");
    result.splice(at < 0 ? result.length : at, 0, WARNINGS_ITEM);
  }
  return result;
}

function initials(name: string | null | undefined) {
  if (!name) return "FO";
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export function CabinetLayout() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { user, logout } = useAuthStore();
  const { data: notifications } = useNotifications();
  // «Oy faoli» toji — faqat oddiy koordinatorlar g'olib bo'ladi
  const merit = useMyMerit(Boolean(user) && !isSupervisor(user?.role));
  const chatUnread = useQuery({
    queryKey: ["chat", "unread"],
    queryFn: chatApi.unread,
    enabled: Boolean(user) && !isSupervisor(user?.role),
    refetchInterval: 30_000,
  });
  const warningCount = useQuery({
    queryKey: ["my-warnings-count"],
    queryFn: hrApi.myWarningsCount,
    enabled: Boolean(user) && WARNED_ROLES.includes(user?.role ?? ""),
    refetchInterval: 120_000,
  });
  const [open, setOpen] = useState(false);

  // Nazorat organi vakiliga koordinator kabineti ko'rsatilmaydi
  if (isSupervisor(user?.role)) {
    return <Navigate to="/nazorat" replace />;
  }

  const unread = (notifications ?? []).filter((item) => !item.is_read).length;
  const baseNav =
    user?.role !== "republic" && hasSectorPanel(user?.role, user?.sector)
      ? SECTOR_LEAD_NAV
      : user?.role === "sector_coord"
        ? SECTOR_NAV
        : user?.role === "member"
      ? MEMBER_NAV
      : user?.role === "republic"
        ? hasSectorPanel(user.role, user.sector)
          ? [REPUBLIC_NAV[0], { to: "/cabinet/sector", icon: Layers, key: "sector" }, ...REPUBLIC_NAV.slice(1)]
          : REPUBLIC_NAV
        : user?.role === "admin" || user?.role === "debugger"
          ? ADMIN_NAV
          : user?.role === "content"
            ? CONTENT_NAV
            : user?.role === "hr_head" || user?.role === "hr"
              ? HR_NAV
              : user?.role === "curator"
                ? CURATOR_NAV
                : NAV;
  const nav = withExtras(baseNav, user?.role);
  if (user?.role === "debugger") {
    // Bosh administratorda barcha bo'limlar: kadrlar hisobotlari va buxgalteriya ham
    nav.splice(nav.length - 2, 0, { to: "/cabinet/hr-reports", icon: FileText, key: "hrReports" }, { to: "/cabinet/accounting", icon: Calculator, key: "accounting" });
  }

  const signOut = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const sidebar = (
    <div className="flex h-full flex-col bg-brand-800 text-white">
      <div className="flex items-center gap-3 border-b border-white/10 px-5 py-4">
        <img
          src="/static/images/logo.png"
          alt=""
          className="h-9 w-9 object-contain"
          onError={(event) => {
            (event.currentTarget as HTMLImageElement).style.display = "none";
          }}
        />
        <span className="font-display text-sm font-bold uppercase leading-tight">
          {t("cabinet.title")}
        </span>
      </div>

      <nav className="flex-1 space-y-1 p-3">
        {nav.map(({ to, end, icon: Icon, key }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium text-white/75 transition-colors hover:bg-white/10 hover:text-white",
                isActive && "bg-white/15 text-white",
              )
            }
          >
            <Icon className="h-4.5 w-4.5 shrink-0" aria-hidden />
            <span className="flex-1">{t(`cabinet.nav.${key}`)}</span>
            {key === "notifications" && unread > 0 && (
              <span className="rounded-full bg-gold-500 px-1.5 py-0.5 text-[10px] font-bold text-brand-900">
                {unread}
              </span>
            )}
            {key === "chat" && (chatUnread.data?.count ?? 0) > 0 && (
              <span className="rounded-full bg-emerald-500 px-1.5 py-0.5 text-[10px] font-bold text-white">
                {chatUnread.data!.count > 99 ? "99+" : chatUnread.data!.count}
              </span>
            )}
            {key === "warnings" && (warningCount.data?.count ?? 0) > 0 && (
              <span className="rounded-full bg-red-500 px-1.5 py-0.5 text-[10px] font-bold text-white">
                {warningCount.data!.count}
              </span>
            )}
          </NavLink>
        ))}

        {user?.role !== "user" && user?.role !== "member" && !isSectorRole(user?.role) && (
          <NavLink
            to="/admin"
            onClick={() => setOpen(false)}
            className="mt-2 flex items-center gap-3 rounded-md bg-gold-500/15 px-3 py-2.5 text-sm font-medium text-gold-400 transition-colors hover:bg-gold-500/25"
          >
            <Shield className="h-4.5 w-4.5" aria-hidden />
            {t("cabinet.nav.admin")}
          </NavLink>
        )}
      </nav>

      <div className="border-t border-white/10 p-3">
        <Link
          to="/"
          className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm text-white/70 transition-colors hover:bg-white/10 hover:text-white"
        >
          <Home className="h-4.5 w-4.5" aria-hidden />
          {t("cabinet.nav.site")}
        </Link>
        <button
          type="button"
          onClick={() => void signOut()}
          className="flex w-full items-center gap-3 rounded-md px-3 py-2.5 text-sm text-white/70 transition-colors hover:bg-red-500/20 hover:text-white"
        >
          <LogOut className="h-4.5 w-4.5" aria-hidden />
          {t("common.logout")}
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[rgb(var(--surface-muted))]">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 lg:block">{sidebar}</aside>

      {open && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} aria-hidden />
          <aside className="relative h-full w-64">{sidebar}</aside>
        </div>
      )}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[rgb(var(--border))] bg-[rgb(var(--surface))] px-4 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setOpen((value) => !value)}
              className="rounded-md border border-[rgb(var(--border))] p-2 text-brand-700 lg:hidden"
              aria-label={t("common.menu")}
            >
              {open ? <X className="h-5 w-5" aria-hidden /> : <Menu className="h-5 w-5" aria-hidden />}
            </button>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">{user?.full_name ?? user?.user_id}</p>
              <p className="truncate text-xs text-[rgb(var(--text-muted))]">
                {user?.district ? `${user.district} · ` : ""}
                {user?.user_id}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <LanguageSwitcher className="text-[rgb(var(--text))]" />
            <Link
              to="/cabinet/notifications"
              className="relative rounded-md p-2 text-[rgb(var(--text-muted))] transition-colors hover:bg-[rgb(var(--surface-muted))] hover:text-brand-600"
              aria-label={t("cabinet.nav.notifications")}
            >
              <Bell className="h-5 w-5" aria-hidden />
              {unread > 0 && (
                <span className="absolute right-1 top-1 h-2 w-2 rounded-full bg-red-500" aria-hidden />
              )}
            </Link>
            <Link
              to="/cabinet/profile"
              className={cn(
                "relative flex h-9 w-9 items-center justify-center rounded-full bg-brand-600 text-xs font-bold text-white",
                merit.data?.crowned && "ring-2 ring-amber-400 ring-offset-2 ring-offset-[rgb(var(--surface))]",
              )}
              aria-label={t("cabinet.nav.profile")}
              title={
                merit.data?.crowned
                  ? t("merit.crownMonth", { month: merit.data.latest_month_label ?? "" })
                  : undefined
              }
            >
              {initials(user?.full_name)}
              {merit.data?.crowned && <CrownMark size="sm" />}
            </Link>
          </div>
        </header>

        <main className="main-clip min-w-0 p-3 sm:p-4 lg:p-6">
          {/* Ariza ko'rib chiqilmoqda — lekin testlar shu paytda ham ochiq */}
          {user?.approval_status === "pending" && (
            <div className="mb-5 flex flex-wrap items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
              <Hourglass className="h-5 w-5 shrink-0" aria-hidden />
              <span className="flex-1">{t("cabinet.pendingNotice")}</span>
              <Link
                to="/cabinet/tests"
                className="rounded-md bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-amber-700"
              >
                {t("cabinet.nav.tests")}
              </Link>
            </div>
          )}
          <Outlet />
        </main>
        {/* «Oyning eng faol koordinatori» sertifikati — animatsiya bilan */}
        <AwardCelebration />
      </div>
    </div>
  );
}
