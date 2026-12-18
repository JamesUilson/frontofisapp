import { Home } from "lucide-react";
import { useTranslation } from "react-i18next";

import { LinkButton } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";

export default function NotFoundPage() {
  const { t } = useTranslation();

  return (
    <Container className="flex min-h-[60vh] flex-col items-center justify-center py-20 text-center">
      <span className="font-display text-[6rem] font-black leading-none text-brand-600/15">404</span>
      <h1 className="mt-2 font-display text-2xl font-bold">{t("errors.notFoundTitle")}</h1>
      <p className="mt-2 max-w-md text-sm text-[rgb(var(--text-muted))]">{t("errors.notFoundText")}</p>
      <LinkButton to="/" className="mt-6">
        <Home className="h-4 w-4" aria-hidden />
        {t("errors.goHome")}
      </LinkButton>
    </Container>
  );
}
