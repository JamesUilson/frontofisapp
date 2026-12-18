/** «Huquqingni bil» interaktiv kurslariga taklif — testlar sahifalarida. */
import { ArrowRight, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Leopard } from "@/components/mascot/Leopard";
import { Icon3D } from "./Icon3D";
import { cn } from "@/lib/utils";

export function LearnBanner({ className }: { className?: string }) {
  const { t } = useTranslation();
  return (
    <Link
      to="/learn"
      className={cn(
        "group relative flex flex-col items-center gap-4 overflow-hidden rounded-2xl bg-gradient-to-r from-brand-800 via-brand-600 to-brand-500 p-5 text-white shadow-[0_5px_0_#00336a] transition-transform hover:-translate-y-0.5 sm:flex-row sm:p-6",
        className,
      )}
    >
      <span className="absolute -right-8 -top-10 h-40 w-40 rounded-full bg-white/10" aria-hidden />
      <Leopard anim="excited" size={120} className="shrink-0" />
      <div className="relative min-w-0 flex-1 text-center sm:text-left">
        <p className="inline-flex items-center gap-1 rounded-full bg-gold-500 px-2.5 py-0.5 text-[11px] font-black uppercase tracking-wider text-ink-900">
          <Sparkles className="h-3 w-3" /> {t("learn.bannerBadge")}
        </p>
        <h2 className="mt-2 font-display text-xl font-black sm:text-2xl">{t("learn.bannerTitle")}</h2>
        <p className="mt-1 text-sm text-white/85">{t("learn.bannerText")}</p>
        <div className="mt-3 flex flex-wrap justify-center gap-3 text-xs font-bold text-white/90 sm:justify-start">
          <span className="inline-flex items-center gap-1"><Icon3D name="flame" size={20} shadow={false} /> {t("learn.bannerStreak")}</span>
          <span className="inline-flex items-center gap-1"><Icon3D name="medal" size={20} shadow={false} /> {t("learn.bannerCert")}</span>
        </div>
      </div>
      <span className="relative inline-flex w-full items-center justify-center gap-2 rounded-xl bg-white px-5 py-3 sm:w-auto font-black uppercase tracking-wide text-brand-700 shadow-[0_4px_0_#c7d2fe] transition-transform group-hover:translate-x-1">
        {t("learn.bannerCta")} <ArrowRight className="h-4 w-4" />
      </span>
    </Link>
  );
}
