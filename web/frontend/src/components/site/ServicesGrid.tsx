import {
  BarChart3,
  ClipboardList,
  FileText,
  HelpCircle,
  MessageSquareText,
  Scale,
  type LucideIcon,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

const SERVICES: { key: string; to: string; Icon: LucideIcon }[] = [
  { key: "reception", to: "/reception", Icon: MessageSquareText },
  { key: "reports", to: "/cabinet/reports", Icon: FileText },
  { key: "tasks", to: "/cabinet/tasks", Icon: ClipboardList },
  { key: "rating", to: "/rating", Icon: BarChart3 },
  { key: "documents", to: "/documents", Icon: Scale },
  { key: "faq", to: "/faq", Icon: HelpCircle },
];

export function ServicesGrid() {
  const { t } = useTranslation();

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {SERVICES.map(({ key, to, Icon }) => (
        <Link
          key={key}
          to={to}
          className="surface group flex items-start gap-4 rounded-lg p-5 transition-all hover:-translate-y-0.5 hover:border-brand-600 hover:shadow-card"
        >
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600 transition-colors group-hover:bg-brand-600 group-hover:text-white">
            <Icon className="h-6 w-6" aria-hidden />
          </span>
          <span>
            <span className="block font-display text-base font-bold text-[rgb(var(--text))]">
              {t(`services.${key}`)}
            </span>
            <span className="mt-1 block text-sm leading-relaxed text-[rgb(var(--text-muted))]">
              {t(`services.${key}Desc`)}
            </span>
          </span>
        </Link>
      ))}
    </div>
  );
}
