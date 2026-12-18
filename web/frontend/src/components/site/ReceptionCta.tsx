import { ArrowRight, MessageSquareText, Search } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Container } from "@/components/ui/Container";

export function ReceptionCta() {
  const { t } = useTranslation();

  return (
    <section className="relative overflow-hidden bg-brand-600">
      <div
        className="pointer-events-none absolute inset-0 opacity-20"
        style={{
          backgroundImage:
            "radial-gradient(circle at 20% 20%, rgba(255,255,255,.35) 0, transparent 45%), radial-gradient(circle at 80% 60%, rgba(200,164,92,.5) 0, transparent 40%)",
        }}
        aria-hidden
      />
      <Container className="relative flex flex-col items-start gap-6 py-12 lg:flex-row lg:items-center lg:justify-between">
        <div className="max-w-2xl">
          <span className="mb-3 inline-flex items-center gap-2 rounded bg-white/15 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-white backdrop-blur">
            <MessageSquareText className="h-3.5 w-3.5" aria-hidden />
            {t("nav.reception")}
          </span>
          <h2 className="font-display text-2xl font-extrabold text-white sm:text-3xl">
            {t("home.receptionTitle")}
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-white/85 sm:text-base">
            {t("home.receptionText")}
          </p>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row">
          <Link
            to="/reception"
            className="inline-flex h-12 items-center justify-center gap-2 rounded-md bg-gold-500 px-6 text-sm font-semibold text-brand-900 transition-colors hover:bg-gold-400"
          >
            {t("home.receptionButton")}
            <ArrowRight className="h-4 w-4" aria-hidden />
          </Link>
          <Link
            to="/reception#track"
            className="inline-flex h-12 items-center justify-center gap-2 rounded-md border border-white/40 px-6 text-sm font-semibold text-white transition-colors hover:bg-white/10"
          >
            <Search className="h-4 w-4" aria-hidden />
            {t("home.trackButton")}
          </Link>
        </div>
      </Container>
    </section>
  );
}
