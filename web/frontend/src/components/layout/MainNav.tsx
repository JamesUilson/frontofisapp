import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { NavLink } from "react-router-dom";

import { Container } from "@/components/ui/Container";
import { cn } from "@/lib/utils";
import type { MenuNode } from "@/types/api";

function isExternal(url: string) {
  return /^https?:\/\//.test(url);
}

function TopLevelItem({ item }: { item: MenuNode }) {
  const [open, setOpen] = useState(false);
  const hasChildren = item.children.length > 0;

  const label = (
    <span className="inline-flex items-center gap-1">
      {item.title}
      {hasChildren && (
        <ChevronDown
          className={cn("h-3.5 w-3.5 transition-transform", open && "rotate-180")}
          aria-hidden
        />
      )}
    </span>
  );

  return (
    <li
      className="relative"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      {isExternal(item.url) ? (
        <a
          href={item.url}
          target={item.open_in_new_tab ? "_blank" : undefined}
          rel="noreferrer noopener"
          className="flex h-12 items-center rounded-t-md px-5 text-[15px] font-medium text-white/90 transition-colors hover:bg-white/10 hover:text-white"
        >
          {label}
        </a>
      ) : (
        <NavLink
          to={item.url}
          className={({ isActive }) =>
            cn(
              "flex h-12 items-center rounded-t-md px-5 text-[15px] font-medium text-white/90 transition-colors hover:bg-white/10 hover:text-white",
              isActive && "bg-white/10 text-white",
            )
          }
        >
          {label}
        </NavLink>
      )}

      {hasChildren && open && (
        <ul className="absolute left-1/2 top-full z-40 w-64 -translate-x-1/2 overflow-hidden rounded-b-md border border-t-0 border-[rgb(var(--border))] bg-[rgb(var(--surface))] py-1 shadow-pop">
          {item.children.map((child) => (
            <li key={child.id}>
              <NavLink
                to={child.url}
                className={({ isActive }) =>
                  cn(
                    "block border-l-2 border-transparent px-4 py-2.5 text-sm text-[rgb(var(--text))] transition-colors hover:border-gold-500 hover:bg-brand-50 hover:text-brand-700",
                    isActive && "border-gold-500 bg-brand-50 font-semibold text-brand-700",
                  )
                }
              >
                {child.title}
              </NavLink>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

export function MainNav({ menu }: { menu: MenuNode[] }) {
  if (!menu.length) {
    return <div className="h-12 bg-brand-600" aria-hidden />;
  }

  return (
    <nav className="hidden bg-brand-600 lg:block" aria-label="Asosiy menyu">
      <Container>
        <ul className="flex flex-wrap items-center justify-center gap-x-1 sm:gap-x-2">
          {menu.map((item) => (
            <TopLevelItem key={item.id} item={item} />
          ))}
        </ul>
      </Container>
    </nav>
  );
}
