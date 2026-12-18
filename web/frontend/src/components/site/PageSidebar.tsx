/** Ichki sahifalarning o'ng ustuni: bo'lim navigatsiyasi va tezkor havolalar. */
import { Mail, Phone } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router-dom";

import { useLanding } from "@/hooks/useSite";
import { cn } from "@/lib/utils";
import type { MenuNode } from "@/types/api";

/** Joriy manzil qaysi bo'limga tegishli ekanini aniqlaydi. */
function findSection(menu: MenuNode[], pathname: string): MenuNode | null {
  const clean = pathname.replace(/\/+$/, "") || "/";

  for (const section of menu) {
    if (section.children.some((child) => child.url.replace(/\/+$/, "") === clean)) return section;
  }
  for (const section of menu) {
    if (section.url.replace(/\/+$/, "") === clean) return section;
  }
  // Bo'lim topilmasa, prefiks bo'yicha qidiramiz (masalan /about/mission → /about)
  for (const section of menu) {
    if (clean.startsWith(`${section.url.replace(/\/+$/, "")}/`)) return section;
  }
  return null;
}

export function PageSidebar({ className }: { className?: string }) {
  const { t } = useTranslation();
  const location = useLocation();
  const { data } = useLanding();

  const menu = data?.menu ?? [];
  const settings = data?.settings ?? {};
  const section = findSection(menu, location.pathname);
  const current = location.pathname.replace(/\/+$/, "") || "/";

  return (
    <aside className={cn("space-y-4", className)}>
      {section && section.children.length > 0 && (
        <nav className="overflow-hidden rounded-lg bg-brand-700" aria-label={section.title ?? ""}>
          <p className="border-b border-white/15 px-5 py-3 text-xs font-bold uppercase tracking-wide text-white/60">
            {section.title}
          </p>
          <ul>
            {section.children.map((child) => {
              const isActive = child.url.replace(/\/+$/, "") === current;
              return (
                <li key={child.id}>
                  <Link
                    to={child.url}
                    className={cn(
                      "block border-l-4 px-5 py-3 text-sm leading-snug transition-colors",
                      isActive
                        ? "border-gold-500 bg-white/10 font-semibold text-white"
                        : "border-transparent text-white/80 hover:bg-white/10 hover:text-white",
                    )}
                  >
                    {child.title}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      )}

      <Link
        to="/reception"
        className="surface group flex flex-col items-center gap-3 rounded-lg p-6 text-center transition-all hover:-translate-y-0.5 hover:shadow-card"
      >
        <span className="flex h-14 w-14 items-center justify-center rounded-full bg-brand-600 text-white transition-colors group-hover:bg-brand-700">
          <Mail className="h-6 w-6" aria-hidden />
        </span>
        <span className="font-display text-sm font-bold text-brand-700">{t("nav.reception")}</span>
        <span className="text-xs text-[rgb(var(--text-muted))]">{t("home.receptionText")}</span>
      </Link>

      {(settings.hotline || settings.phone) && (
        <div className="surface rounded-lg p-5">
          <p className="mb-3 text-xs font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]">
            {t("footer.contacts")}
          </p>
          {settings.hotline && (
            <a
              href={`tel:${settings.hotline}`}
              className="mb-2 flex items-center gap-2.5 text-sm font-semibold text-brand-700 hover:underline"
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gold-500/15 text-gold-600">
                <Phone className="h-4 w-4" aria-hidden />
              </span>
              {settings.hotline}
              <span className="text-xs font-normal text-[rgb(var(--text-muted))]">{t("footer.hotline")}</span>
            </a>
          )}
          {settings.phone && (
            <a
              href={`tel:${settings.phone}`}
              className="flex items-center gap-2.5 text-sm text-[rgb(var(--text))] hover:text-brand-600"
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-brand-600">
                <Phone className="h-4 w-4" aria-hidden />
              </span>
              {settings.phone}
            </a>
          )}
        </div>
      )}
    </aside>
  );
}
