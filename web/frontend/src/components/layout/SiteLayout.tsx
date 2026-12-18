import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Outlet, useLocation } from "react-router-dom";

import { PromoModal } from "@/components/site/PromoModal";
import { SplashScreen } from "@/components/site/SplashScreen";
import { useLanding } from "@/hooks/useSite";

import { MainNav } from "./MainNav";
import { MobileMenu } from "./MobileMenu";
import { SiteFooter } from "./SiteFooter";
import { SiteHeader } from "./SiteHeader";
import { TopBar } from "./TopBar";

export function SiteLayout() {
  const { t } = useTranslation();
  const { data, isFetched } = useLanding();
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setMobileOpen(false);
    window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
  }, [location.pathname, location.search]);

  const settings = data?.settings ?? {};
  const menu = data?.menu ?? [];

  return (
    <div className="flex min-h-screen flex-col">
      <SplashScreen ready={isFetched} siteName={settings.site_name} />
      <PromoModal />

      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-brand-600 focus:px-4 focus:py-2 focus:text-white"
      >
        {t("a11y.skipToContent")}
      </a>

      <header className="site-chrome sticky top-0 z-40 shadow-sm">
        {/* Telegram ichida yuqori panel ko'rsatilmaydi — Telegram o'z sarlavhasini chizadi */}
        <div className="tg-hidden">
          <TopBar hotline={settings.hotline} phone={settings.phone} />
        </div>
        <SiteHeader
          siteName={settings.site_name ?? t("common.siteName")}
          tagline={settings.site_tagline}
          mobileOpen={mobileOpen}
          onToggleMenu={() => setMobileOpen((value) => !value)}
        />
        <MainNav menu={menu} />
        <MobileMenu open={mobileOpen} menu={menu} onClose={() => setMobileOpen(false)} />
      </header>

      <main id="main" className="flex-1">
        <Outlet />
      </main>

      <div className="site-chrome tg-hidden">
        <SiteFooter settings={settings} menu={menu} />
      </div>
    </div>
  );
}
