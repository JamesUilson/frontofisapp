import { MessageSquareText, Phone, Map } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { AccessibilityMenu } from "@/components/ui/AccessibilityMenu";
import { Container } from "@/components/ui/Container";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";

interface TopBarProps {
  hotline?: string | null;
  /** Ishonch telefoni hali ochilmagan — vaqtincha aloqa raqami ko'rsatiladi. */
  phone?: string | null;
}

export function TopBar({ hotline, phone }: TopBarProps) {
  const { t } = useTranslation();
  const number = hotline || phone;

  return (
    <div className="bg-brand-800 text-white/90">
      <Container className="flex h-10 items-center justify-between gap-4 text-xs">
        <div className="flex items-center gap-4">
          <Link to="/reception" className="inline-flex items-center gap-1.5 hover:text-gold-400">
            <MessageSquareText className="h-3.5 w-3.5" aria-hidden />
            <span className="hidden sm:inline">{t("nav.reception")}</span>
          </Link>
          <Link to="/sitemap" className="hidden items-center gap-1.5 hover:text-gold-400 md:inline-flex">
            <Map className="h-3.5 w-3.5" aria-hidden />
            {t("nav.sitemap")}
          </Link>
          {number && (
            <a href={`tel:${number}`} className="inline-flex items-center gap-1.5 hover:text-gold-400">
              <Phone className="h-3.5 w-3.5" aria-hidden />
              <span className="font-semibold">{number}</span>
              <span className="hidden lg:inline">
                — {hotline ? t("nav.hotline") : t("nav.contactPhone")}
              </span>
            </a>
          )}
        </div>

        <div className="flex items-center gap-1">
          <AccessibilityMenu />
          <span className="h-4 w-px bg-white/20" aria-hidden />
          <LanguageSwitcher />
        </div>
      </Container>
    </div>
  );
}
