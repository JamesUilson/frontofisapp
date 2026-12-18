import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/utils";

interface Props {
  title: string;
  subtitle?: string;
  linkTo?: string;
  linkLabel?: string;
  align?: "left" | "center";
  className?: string;
  light?: boolean;
}

export function SectionHeading({
  title,
  subtitle,
  linkTo,
  linkLabel,
  align = "left",
  className,
  light,
}: Props) {
  return (
    <div
      className={cn(
        "mb-7 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between",
        align === "center" && "sm:flex-col sm:items-center sm:text-center",
        className,
      )}
    >
      <div className={cn(align === "center" && "text-center")}>
        <div
          className={cn(
            "mb-2 h-1 w-12 rounded-full bg-gold-500",
            align === "center" && "mx-auto",
          )}
        />
        <h2 className={cn("section-title", light && "text-white")}>{title}</h2>
        {subtitle && (
          <p className={cn("mt-1 text-sm text-[rgb(var(--text-muted))]", light && "text-white/75")}>
            {subtitle}
          </p>
        )}
      </div>

      {linkTo && linkLabel && (
        <Link
          to={linkTo}
          className={cn(
            "group inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold text-brand-600 transition-colors hover:text-brand-700",
            light && "text-white hover:text-gold-400",
          )}
        >
          {linkLabel}
          <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden />
        </Link>
      )}
    </div>
  );
}
