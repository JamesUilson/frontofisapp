import { LogIn, Menu, Search, ShieldCheck, UserRound, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { Container } from "@/components/ui/Container";
import { useAuthStore } from "@/store/auth";
import { homeForRole, homeLabelKey, isSupervisor } from "@/lib/roles";
import { cn } from "@/lib/utils";

interface Props {
  siteName: string;
  tagline?: string | null;
  onToggleMenu: () => void;
  mobileOpen: boolean;
}

export function SiteHeader({ siteName, tagline, onToggleMenu, mobileOpen }: Props) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const [query, setQuery] = useState("");

  const submitSearch = (event: React.FormEvent) => {
    event.preventDefault();
    const value = query.trim();
    if (value) navigate(`/news?q=${encodeURIComponent(value)}`);
  };

  return (
    <div className="bg-[rgb(var(--surface))]">
      <Container className="flex items-center justify-between gap-4 py-3 lg:py-4">
        <Link to="/" className="flex min-w-0 items-center gap-3">
          <img
            src="/static/images/logo.png"
            alt=""
            className="h-11 w-11 shrink-0 object-contain lg:h-14 lg:w-14"
            onError={(event) => {
              (event.currentTarget as HTMLImageElement).style.display = "none";
            }}
          />
          <span className="min-w-0">
            <span className="block truncate font-display text-sm font-extrabold uppercase leading-tight tracking-tight text-brand-700 sm:text-base lg:text-lg">
              {siteName}
            </span>
            {tagline && (
              <span className="hidden truncate text-xs text-[rgb(var(--text-muted))] sm:block">
                {tagline}
              </span>
            )}
          </span>
        </Link>

        <div className="flex items-center gap-2">
          <form onSubmit={submitSearch} className="hidden lg:block">
            <label className="relative block">
              <span className="sr-only">{t("common.search")}</span>
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]"
                aria-hidden
              />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={t("common.searchPlaceholder")}
                className="h-10 w-64 rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))] pl-9 pr-3 text-sm outline-none transition-colors focus:border-brand-600 focus:bg-[rgb(var(--surface))]"
              />
            </label>
          </form>

          {user ? (
            /* Har bir rol o'z paneliga tushadi: nazorat organi vakili
               koordinator kabinetiga kirib qolmaydi */
            <Link
              to={homeForRole(user.role)}
              className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-medium text-white transition-colors hover:bg-brand-700"
            >
              {isSupervisor(user.role) ? (
                <ShieldCheck className="h-4 w-4" aria-hidden />
              ) : (
                <UserRound className="h-4 w-4" aria-hidden />
              )}
              <span className="hidden sm:inline">{t(homeLabelKey(user.role))}</span>
            </Link>
          ) : (
            <Link
              to="/login"
              className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-medium text-white transition-colors hover:bg-brand-700"
            >
              <LogIn className="h-4 w-4" aria-hidden />
              <span className="hidden sm:inline">{t("common.login")}</span>
            </Link>
          )}

          <button
            type="button"
            onClick={onToggleMenu}
            className={cn(
              "inline-flex h-10 w-10 items-center justify-center rounded-md border border-[rgb(var(--border))] text-brand-700 lg:hidden",
              mobileOpen && "bg-brand-600 text-white",
            )}
            aria-label={t("common.menu")}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="h-5 w-5" aria-hidden /> : <Menu className="h-5 w-5" aria-hidden />}
          </button>
        </div>
      </Container>
    </div>
  );
}
