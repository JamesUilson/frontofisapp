import { Globe, LogOut, ShieldAlert } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, Outlet, useNavigate } from "react-router-dom";

import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { useAuthStore } from "@/store/auth";

/**
 * Nazorat organi paneli uchun sodda ramka.
 *
 * Koordinator kabineti yoki admin paneli menyusi ko'rsatilmaydi — bu
 * foydalanuvchi faqat nazorat bo'limida ishlaydi.
 */
export function AgencyLayout() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { user, logout } = useAuthStore();

  const signOut = async () => {
    await logout();
    navigate("/nazorat/kirish", { replace: true });
  };

  return (
    <div className="min-h-screen bg-[rgb(var(--surface-muted))]">
      <header className="sticky top-0 z-40 border-b border-[rgb(var(--border))] bg-[rgb(var(--surface))] print:hidden">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 lg:px-6">
          <Link to="/nazorat" className="flex min-w-0 items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-700 text-white">
              <ShieldAlert className="h-5 w-5" aria-hidden />
            </span>
            <span className="min-w-0">
              <span className="block truncate font-display text-sm font-bold uppercase leading-tight">
                {t("agency.shortTitle")}
              </span>
              <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                {user?.full_name ?? user?.user_id}
              </span>
            </span>
          </Link>

          <div className="flex items-center gap-2">
            <LanguageSwitcher className="text-[rgb(var(--text))]" />
            <Link
              to="/"
              className="rounded-md p-2 text-[rgb(var(--text-muted))] transition-colors hover:bg-[rgb(var(--surface-muted))] hover:text-brand-600"
              aria-label={t("cabinet.nav.site")}
            >
              <Globe className="h-5 w-5" aria-hidden />
            </Link>
            <button
              type="button"
              onClick={() => void signOut()}
              className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 text-sm font-medium transition-colors hover:border-red-300 hover:text-red-600"
            >
              <LogOut className="h-4 w-4" aria-hidden />
              <span className="hidden sm:inline">{t("common.logout")}</span>
            </button>
          </div>
        </div>
      </header>

      <main className="min-w-0 overflow-x-hidden">
        <Outlet />
      </main>
    </div>
  );
}
