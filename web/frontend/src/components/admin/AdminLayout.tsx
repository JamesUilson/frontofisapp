import {
  IdCard,
  Award,
  Bell,
  ClipboardCheck,
  FileText,
  Globe,
  LayoutDashboard,
  LineChart,
  LogOut,
  Menu,
  Megaphone,
  MessageSquareText,
  MousePointerClick,
  Newspaper,
  ScrollText,
  CalendarDays,
  FileSignature,
  FileStack,
  GraduationCap,
  HelpCircle,
  Images,
  Link2,
  PenLine,
  Settings2,
  Server,
  ShieldAlert,
  Trophy,
  Layers,
  FileBarChart,
  Shield,
  Sparkles,
  UserCheck,
  UserCog,
  Landmark,
  MessagesSquare,
  UsersRound,
  UserRound,
  Users,
  X,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { hrApi } from "@/lib/api";
import { hasCuratorPanel, hasHrPanel, hasSectorPanel, isHrRole } from "@/lib/roles";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";

/** Menyu ikki guruhga bo'lingan: kundalik ish va (faqat bosh administrator uchun) sayt boshqaruvi. */
const NAV = [
  { to: "/admin", end: true, icon: LayoutDashboard, key: "dashboard" },
  { to: "/admin/analytics", icon: LineChart, key: "analytics" },
  { to: "/admin/traffic", icon: MousePointerClick, key: "traffic" },
  { to: "/admin/users", icon: Users, key: "users" },
  { to: "/admin/reports", icon: FileText, key: "reports" },
  { to: "/admin/tasks", icon: ClipboardCheck, key: "tasks" },
  { to: "/admin/reception", icon: MessageSquareText, key: "reception" },
  { to: "/admin/applications", icon: FileSignature, key: "applications" },
  { to: "/admin/sector-units", icon: Layers, key: "sectorUnits" },
  { to: "/admin/event-registrations", icon: IdCard, key: "eventRegistrations" },
];

/** Sayt kontenti — matbuot xizmati va bosh administrator uchun. */
const CONTENT_NAV = [
  { to: "/admin/cms", icon: Newspaper, key: "cms" },
  { to: "/admin/event-registrations", icon: IdCard, key: "eventRegistrations" },
  { to: "/admin/quizzes", icon: GraduationCap, key: "quizzes" },
  { to: "/admin/learn", icon: Sparkles, key: "learn" },
  { to: "/admin/learn-stats", icon: LineChart, key: "learnStats" },
  { to: "/admin/top-coordinators", icon: Trophy, key: "topCoordinators" },
  { to: "/admin/public-reports", icon: FileBarChart, key: "publicReports" },
  { to: "/admin/content/slides", icon: Images, key: "slides" },
  { to: "/admin/content/pages", icon: FileStack, key: "pages" },
  { to: "/admin/content/members", icon: UsersRound, key: "members" },
  { to: "/admin/content/events", icon: CalendarDays, key: "events" },
  { to: "/admin/content/articles", icon: PenLine, key: "articles" },
  { to: "/admin/content/documents", icon: ScrollText, key: "documents" },
  { to: "/admin/content/materials", icon: FileStack, key: "materials" },
  { to: "/admin/content/media", icon: Images, key: "media" },
  { to: "/admin/content/faq", icon: HelpCircle, key: "faq" },
  { to: "/admin/content/links", icon: Link2, key: "links" },
  { to: "/admin/content/promo", icon: Megaphone, key: "promo" },
  { to: "/admin/settings", icon: Settings2, key: "settings" },
];

/** IT uchun ochilmaydigan kontent bo'limlari (boshqa rollarga tegishli) */
const IT_HIDDEN = new Set(["eventRegistrations", "quizzes", "learnStats", "topCoordinators"]);

const SUPER_NAV = [
  { to: "/admin/membership", icon: UserCheck, key: "membership" },
  { to: "/admin/agency-reports", icon: ShieldAlert, key: "agencyReports" },
  { to: "/admin/certificates", icon: Award, key: "certificates" },
  { to: "/admin/certificate-layout", icon: PenLine, key: "certificateLayout" },
  { to: "/admin/logs", icon: ScrollText, key: "logs" },
  { to: "/admin/system", icon: Server, key: "system" },
];

export function AdminLayout() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { user, logout } = useAuthStore();
  const [open, setOpen] = useState(false);

  const isSuper = user?.role === "debugger";
  /** Raqamli tizimlar mas'uli — faqat jurnallar va tizim holati */
  const isIt = user?.role === "it";
  const isContent = user?.role === "content";
  const isRepublic = user?.role === "republic";
  const canManageStaff = user?.role === "admin" || isRepublic || isSuper;
  const canManageContent = isContent || isSuper;
  /** Raqamli tizimlar mas'uli kontentni ko'radi (o'zgartira olmaydi) */
  const canViewContent = canManageContent || isIt;
  const isHr = isHrRole(user?.role);
  const showHr = hasHrPanel(user?.role);
  const hrCount = useQuery({
    queryKey: ["hr", "req-count"],
    queryFn: hrApi.requestsCount,
    enabled: showHr,
    refetchInterval: 120_000,
  });

  const signOut = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const sidebar = (
    <div className="flex h-full flex-col bg-ink-900 text-white">
      <div className="flex items-center gap-3 border-b border-white/10 px-5 py-4">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-gold-500 text-brand-900">
          <Shield className="h-5 w-5" aria-hidden />
        </span>
        <span>
          <span className="block font-display text-sm font-bold uppercase leading-tight">
            {t("admin.title")}
          </span>
          <span className="block text-[11px] text-white/50">
            {isSuper
              ? t("roles.debugger")
              : isIt
                ? t("roles.it")
              : isHr
                ? t(`roles.${user?.role}`)
                : isContent
                ? t("roles.content")
                : isRepublic
                  ? t("roles.republic")
                  : t("roles.admin")}
          </span>
        </span>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto p-3">
        {/* Respublika koordinatoriga «Sektor bosh muvofiqlashtiruvchisi» yo'nalishi berilgan bo'lsa */}
        {isRepublic && hasSectorPanel(user?.role, user?.sector) && (
          <NavLink
            to="/cabinet/sector"
            onClick={() => setOpen(false)}
            className="mb-2 flex items-center gap-3 rounded-md bg-gold-500/15 px-3 py-2.5 text-sm font-semibold text-gold-400 transition-colors hover:bg-gold-500/25"
          >
            <Layers className="h-4.5 w-4.5 shrink-0" aria-hidden />
            {t("admin.nav.sectorPanel", { sector: user?.sector })}
          </NavLink>
        )}
        {/* Kadrlar (HR) paneli — HR, mas'ul xodim va rahbarlar uchun */}
        {showHr && (
          <NavLink
            to="/admin/hr"
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium text-white/70 transition-colors hover:bg-white/10 hover:text-white",
                isActive && "bg-gold-500/20 text-gold-400",
              )
            }
          >
            <UserCog className="h-4.5 w-4.5 shrink-0" aria-hidden />
            <span className="flex-1">{t("admin.nav.hr")}</span>
            {(hrCount.data?.count ?? 0) > 0 && (
              <span className="rounded-full bg-red-500 px-1.5 text-[10px] font-bold text-white">{hrCount.data?.count}</span>
            )}
          </NavLink>
        )}
        {hasCuratorPanel(user?.role) && (
          <NavLink
            to="/admin/curator"
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium text-white/70 transition-colors hover:bg-white/10 hover:text-white",
                isActive && "bg-gold-500/20 text-gold-400",
              )
            }
          >
            <Landmark className="h-4.5 w-4.5 shrink-0" aria-hidden />
            {t("admin.nav.curator")}
          </NavLink>
        )}
        {(user?.role === "hr_head" || user?.role === "hr" || isSuper) && (
          <NavLink
            to="/cabinet/hr-reports"
            onClick={() => setOpen(false)}
            className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium text-white/70 transition-colors hover:bg-white/10 hover:text-white"
          >
            <FileText className="h-4.5 w-4.5 shrink-0" aria-hidden />
            {t("admin.nav.hrReports")}
          </NavLink>
        )}
        {/* HR: foydalanuvchilarni to'liq ko'rish va (respublika HR) eng faollarni e'lon qilish */}
        {(user?.role === "hr_head" || user?.role === "hr") &&
          [
            { to: "/admin/users", icon: Users, key: "users" },
            ...(user?.role === "hr_head" ? [{ to: "/admin/top-coordinators", icon: Trophy, key: "topCoordinators" }] : []),
          ].map(({ to, icon: Icon, key }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium text-white/70 transition-colors hover:bg-white/10 hover:text-white",
                  isActive && "bg-gold-500/20 text-gold-400",
                )
              }
            >
              <Icon className="h-4.5 w-4.5 shrink-0" aria-hidden />
              {t(`admin.nav.${key}`)}
            </NavLink>
          ))}
        {[...(canManageStaff ? NAV : []), ...(isRepublic ? [{ to: "/admin/learn-stats", end: false, icon: LineChart, key: "learnStats" }] : [])].map(({ to, end, icon: Icon, key }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium text-white/70 transition-colors hover:bg-white/10 hover:text-white",
                isActive && "bg-gold-500/20 text-gold-400",
              )
            }
          >
            <Icon className="h-4.5 w-4.5 shrink-0" aria-hidden />
            {t(`admin.nav.${key}`)}
          </NavLink>
        ))}

        {canViewContent && (
          <>
            <p className="px-3 pb-1 pt-4 text-[10px] font-bold uppercase tracking-wider text-white/35">
              {t("admin.nav.siteGroup")}
            </p>
            {CONTENT_NAV.filter((item) => !(canManageStaff && item.key === "eventRegistrations") && !(isIt && IT_HIDDEN.has(item.key))).map(({ to, icon: Icon, key }) => (
              <NavLink
                key={to}
                to={to}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium text-white/70 transition-colors hover:bg-white/10 hover:text-white",
                    isActive && "bg-gold-500/20 text-gold-400",
                  )
                }
              >
                <Icon className="h-4.5 w-4.5 shrink-0" aria-hidden />
                {t(`admin.nav.${key}`)}
              </NavLink>
            ))}
          </>
        )}

        {(isSuper || isIt) && (
          <>
            <p className="px-3 pb-1 pt-4 text-[10px] font-bold uppercase tracking-wider text-white/35">
              {t("admin.nav.systemGroup")}
            </p>
            {(isIt
              ? [
                  ...SUPER_NAV.filter((item) => item.key === "system" || item.key === "logs"),
                  { to: "/admin/users", icon: Users, key: "users" },
                  { to: "/admin/traffic", icon: MousePointerClick, key: "traffic" },
                ]
              : SUPER_NAV
            ).map(({ to, icon: Icon, key }) => (
              <NavLink
                key={to}
                to={to}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium text-white/70 transition-colors hover:bg-white/10 hover:text-white",
                    isActive && "bg-gold-500/20 text-gold-400",
                  )
                }
              >
                <Icon className="h-4.5 w-4.5 shrink-0" aria-hidden />
                {t(`admin.nav.${key}`)}
              </NavLink>
            ))}
          </>
        )}
      </nav>

      <div className="border-t border-white/10 p-3">
        <Link
          to="/cabinet/chat"
          className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm text-white/70 transition-colors hover:bg-white/10 hover:text-white"
        >
          <MessagesSquare className="h-4.5 w-4.5" aria-hidden />
          {t("cabinet.nav.chat")}
        </Link>
        <Link
          to="/cabinet"
          className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm text-white/70 transition-colors hover:bg-white/10 hover:text-white"
        >
          <UserRound className="h-4.5 w-4.5" aria-hidden />
          {t("admin.nav.cabinet")}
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

      <div className="min-w-0 lg:pl-64">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[rgb(var(--border))] bg-[rgb(var(--surface))] px-4 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setOpen((value) => !value)}
              className="rounded-md border border-[rgb(var(--border))] p-2 lg:hidden"
              aria-label={t("common.menu")}
            >
              {open ? <X className="h-5 w-5" aria-hidden /> : <Menu className="h-5 w-5" aria-hidden />}
            </button>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">{user?.full_name ?? user?.user_id}</p>
              <p className="truncate text-xs text-[rgb(var(--text-muted))]">
                {isSuper
                ? t("admin.allRegions")
                : isHr
                  ? t(`roles.${user?.role}`)
                  : isContent
                  ? t("admin.contentScope")
                  : t("admin.regionScope", { region: user?.district ?? "" })}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <LanguageSwitcher className="text-[rgb(var(--text))]" />
            <Link
              to="/"
              className="rounded-md p-2 text-[rgb(var(--text-muted))] transition-colors hover:bg-[rgb(var(--surface-muted))] hover:text-brand-600"
              aria-label={t("cabinet.nav.site")}
            >
              <Globe className="h-5 w-5" aria-hidden />
            </Link>
            <Link
              to="/cabinet/notifications"
              className="rounded-md p-2 text-[rgb(var(--text-muted))] transition-colors hover:bg-[rgb(var(--surface-muted))] hover:text-brand-600"
              aria-label={t("cabinet.nav.notifications")}
            >
              <Bell className="h-5 w-5" aria-hidden />
            </Link>
          </div>
        </header>

        <main className="main-clip min-w-0 p-3 sm:p-4 lg:p-6">
          {isIt && /^\/admin\/(cms|content|learn|public-reports)/.test(location.pathname) && (
            <p className="mb-4 rounded-md border-l-4 border-sky-500 bg-sky-50 px-4 py-2.5 text-sm text-sky-900">
              {t("admin.system.readOnlyContent")}
            </p>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
