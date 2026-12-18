import { ChevronDown, Search } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { cn } from "@/lib/utils";
import type { MenuNode } from "@/types/api";

interface Props {
  open: boolean;
  menu: MenuNode[];
  onClose: () => void;
}

export function MobileMenu({ open, menu, onClose }: Props) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [expanded, setExpanded] = useState<number | null>(null);
  const [query, setQuery] = useState("");

  if (!open) return null;

  return (
    <div className="border-t border-white/10 bg-brand-700 lg:hidden">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (query.trim()) {
            navigate(`/news?q=${encodeURIComponent(query.trim())}`);
            onClose();
          }
        }}
        className="border-b border-white/10 p-3"
      >
        <label className="relative block">
          <span className="sr-only">{t("common.search")}</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-white/60" aria-hidden />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("common.searchPlaceholder")}
            className="h-10 w-full rounded-md border border-white/20 bg-white/10 pl-9 pr-3 text-sm text-white placeholder:text-white/60 outline-none focus:border-white/50"
          />
        </label>
      </form>

      <ul className="max-h-[70vh] divide-y divide-white/10 overflow-y-auto">
        {menu.map((item) => (
          <li key={item.id}>
            <div className="flex items-stretch">
              <Link
                to={item.url}
                onClick={onClose}
                className="flex-1 px-4 py-3 text-sm font-medium text-white"
              >
                {item.title}
              </Link>
              {item.children.length > 0 && (
                <button
                  type="button"
                  onClick={() => setExpanded(expanded === item.id ? null : item.id)}
                  className="px-4 text-white/70"
                  aria-label={item.title ?? ""}
                  aria-expanded={expanded === item.id}
                >
                  <ChevronDown
                    className={cn("h-4 w-4 transition-transform", expanded === item.id && "rotate-180")}
                    aria-hidden
                  />
                </button>
              )}
            </div>

            {expanded === item.id && item.children.length > 0 && (
              <ul className="bg-brand-800/60 pb-1">
                {item.children.map((child) => (
                  <li key={child.id}>
                    <Link
                      to={child.url}
                      onClick={onClose}
                      className="block px-6 py-2.5 text-sm text-white/80 hover:text-white"
                    >
                      {child.title}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
