import {
  Clock,
  Facebook,
  Mail,
  MapPin,
  Phone,
  Send,
  ShieldCheck,
  Youtube,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Container } from "@/components/ui/Container";
import type { MenuNode } from "@/types/api";

interface Props {
  settings: Record<string, string | null>;
  menu: MenuNode[];
}

const SOCIALS = [
  { key: "telegram", Icon: Send, label: "Telegram" },
  { key: "facebook", Icon: Facebook, label: "Facebook" },
  { key: "instagram", Icon: Send, label: "Instagram" },
  { key: "youtube", Icon: Youtube, label: "YouTube" },
] as const;

/** Asosiy bo'limlar — menyu bo'sh bo'lsa ham footer to'liq ko'rinadi. */
const QUICK_LINKS = [
  { to: "/about", key: "about" },
  { to: "/news", key: "news" },
  { to: "/events", key: "events" },
  { to: "/members", key: "members" },
  { to: "/offices", key: "offices" },
  { to: "/documents", key: "documents" },
];

const SERVICE_LINKS = [
  { to: "/reception", key: "reception" },
  { to: "/learn", key: "learn" },
  { to: "/verify", key: "verify" },
  { to: "/rating", key: "rating" },
  { to: "/faq", key: "faq" },
  { to: "/statistics", key: "statistics" },
  { to: "/sitemap", key: "sitemap" },
];

export function SiteFooter({ settings, menu }: Props) {
  const { t } = useTranslation();
  const year = new Date().getFullYear();

  // Sayt yaratuvchisi — sozlamalardan olinadi (nomi va havolasi tahrirlanadi)
  const developerName = settings.developer_name || "BaxaTech";
  const developerUrl = settings.developer_url || "";

  // Menyudan birinchi bo'lim (bo'lsa) — qolgan ustunlar doimiy
  const section = menu.find((item) => (item.children?.length ?? 0) > 0);

  return (
    <footer className="mt-16 border-t-4 border-gold-500 bg-brand-800 text-white/75">
      <Container className="grid gap-10 py-12 md:grid-cols-2 lg:grid-cols-4">
        {/* Tashkilot */}
        <div>
          <div className="mb-4 flex items-center gap-3">
            <img
              src="/static/images/logo.png"
              alt=""
              className="h-12 w-12 object-contain"
              onError={(event) => {
                (event.currentTarget as HTMLImageElement).style.display = "none";
              }}
            />
            <span className="font-display text-sm font-bold uppercase leading-tight text-white">
              {settings.site_name ?? t("common.siteName")}
            </span>
          </div>
          <p className="text-sm leading-relaxed">{settings.site_tagline}</p>

          <div className="mt-5 flex gap-2">
            {SOCIALS.map(({ key, Icon, label }) =>
              settings[key] ? (
                <a
                  key={key}
                  href={settings[key] as string}
                  target="_blank"
                  rel="noreferrer noopener"
                  aria-label={label}
                  className="flex h-9 w-9 items-center justify-center rounded-md bg-white/10 transition-colors hover:bg-gold-500 hover:text-brand-900"
                >
                  <Icon className="h-4 w-4" aria-hidden />
                </a>
              ) : null,
            )}
          </div>

          {settings.hotline && (
            <a
              href={`tel:${settings.hotline}`}
              className="mt-5 inline-flex items-center gap-2 rounded-md bg-white/10 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-gold-500 hover:text-brand-900"
            >
              <Phone className="h-4 w-4" aria-hidden />
              {t("nav.hotline")}: {settings.hotline}
            </a>
          )}
        </div>

        {/* Bo'limlar */}
        <div>
          <h3 className="mb-4 font-display text-sm font-bold uppercase tracking-wide text-white">
            {t("footer.sections")}
          </h3>
          <ul className="space-y-2 text-sm">
            {QUICK_LINKS.map((item) => (
              <li key={item.to}>
                <Link to={item.to} className="transition-colors hover:text-gold-400">
                  {t(`footer.links.${item.key}`)}
                </Link>
              </li>
            ))}
          </ul>
        </div>

        {/* Xizmatlar */}
        <div>
          <h3 className="mb-4 font-display text-sm font-bold uppercase tracking-wide text-white">
            {t("footer.services")}
          </h3>
          <ul className="space-y-2 text-sm">
            {SERVICE_LINKS.map((item) => (
              <li key={item.to}>
                <Link to={item.to} className="transition-colors hover:text-gold-400">
                  {t(`footer.links.${item.key}`)}
                </Link>
              </li>
            ))}
          </ul>

          {section && (
            <ul className="mt-4 space-y-2 border-t border-white/10 pt-4 text-sm">
              {section.children.slice(0, 3).map((child) => (
                <li key={child.id}>
                  <Link to={child.url} className="transition-colors hover:text-gold-400">
                    {child.title}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Aloqa */}
        <div>
          <h3 className="mb-4 font-display text-sm font-bold uppercase tracking-wide text-white">
            {t("footer.contacts")}
          </h3>
          <ul className="space-y-3 text-sm">
            {settings.address && (
              <li className="flex gap-2">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-gold-400" aria-hidden />
                <span>{settings.address}</span>
              </li>
            )}
            {settings.phone && (
              <li className="flex gap-2">
                <Phone className="mt-0.5 h-4 w-4 shrink-0 text-gold-400" aria-hidden />
                <a href={`tel:${settings.phone}`} className="hover:text-gold-400">
                  {settings.phone}
                </a>
              </li>
            )}
            {settings.email && (
              <li className="flex gap-2">
                <Mail className="mt-0.5 h-4 w-4 shrink-0 text-gold-400" aria-hidden />
                <a href={`mailto:${settings.email}`} className="hover:text-gold-400">
                  {settings.email}
                </a>
              </li>
            )}
            {settings.work_hours && (
              <li className="flex gap-2">
                <Clock className="mt-0.5 h-4 w-4 shrink-0 text-gold-400" aria-hidden />
                <span>{settings.work_hours}</span>
              </li>
            )}
          </ul>

          <Link
            to="/verify"
            className="mt-5 inline-flex items-center gap-2 text-sm font-medium text-gold-400 hover:underline"
          >
            <ShieldCheck className="h-4 w-4" aria-hidden />
            {t("footer.links.verify")}
          </Link>
        </div>
      </Container>

      {/* Pastki qator */}
      <div className="border-t border-white/10 py-4 text-xs">
        <Container className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p>
            © {year} {settings.site_name ?? t("common.siteName")}. {t("footer.rights")}
          </p>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="text-white/50">{t("footer.errorNotice")}</span>
            <span className="text-white/60">
              {t("footer.developedBy")}:{" "}
              {developerUrl ? (
                <a
                  href={developerUrl}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="font-semibold text-gold-400 transition-colors hover:text-gold-300 hover:underline"
                >
                  {developerName}
                </a>
              ) : (
                <span className="font-semibold text-gold-400">{developerName}</span>
              )}
            </span>
          </div>
        </Container>
      </div>
    </footer>
  );
}
