import { FileText, Lock, Mail, Phone, Send } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { cn, mediaUrl } from "@/lib/utils";
import type { MemberItem } from "@/types/api";

function initials(name: string) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export function MemberCard({ member, compact }: { member: MemberItem; compact?: boolean }) {
  const { t } = useTranslation();
  const photo = mediaUrl(member.photo);

  const avatar = photo ? (
    <img
      src={photo}
      alt=""
      loading="lazy"
      className={cn("shrink-0 rounded-full object-cover", compact ? "h-11 w-11" : "h-16 w-16")}
    />
  ) : (
    <span
      className={cn(
        "flex shrink-0 items-center justify-center rounded-full bg-brand-50 font-display font-bold text-brand-600",
        compact ? "h-11 w-11 text-sm" : "h-16 w-16 text-lg",
      )}
    >
      {initials(member.full_name)}
    </span>
  );

  if (compact) {
    return (
      <Link
        to={`/members/${member.id}`}
        className="flex items-center gap-3 border-b border-[rgb(var(--border))] py-3 last:border-0"
      >
        {avatar}
        <span className="min-w-0">
          <span className="block truncate text-sm font-semibold">{member.full_name}</span>
          <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{member.position}</span>
        </span>
      </Link>
    );
  }

  return (
    <div className="surface flex h-full flex-col gap-3 rounded-lg p-4 transition-all hover:-translate-y-0.5 hover:shadow-card">
      <div className="flex items-start gap-3">
        {avatar}
        <div className="min-w-0">
          <Link
            to={`/members/${member.id}`}
            title={member.full_name}
            className="line-clamp-2 block min-h-[2.6rem] font-display text-base font-bold leading-tight hover:text-brand-600"
          >
            {member.full_name}
          </Link>
          <p className="mt-0.5 line-clamp-2 min-h-[2.4rem] text-sm leading-snug text-[rgb(var(--text-muted))]">
            {member.position}
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            {member.region_name && (
              <span className="inline-block rounded bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-700">
                {member.region_name}
              </span>
            )}
            {(member.supervised?.length ?? 0) > 0 &&
              member.supervised?.map((region) => (
                <span
                  key={region}
                  className="inline-block rounded bg-gold-50 px-2 py-0.5 text-xs font-medium text-gold-700"
                >
                  {region}
                </span>
              ))}
            {member.articles_count > 0 && (
              <span className="inline-flex items-center gap-1 rounded bg-[rgb(var(--bg))] px-2 py-0.5 text-xs font-medium text-[rgb(var(--text-muted))]">
                <FileText className="h-3 w-3" aria-hidden />
                {member.articles_count}
              </span>
            )}
          </div>
        </div>
      </div>

      {(member.phone || member.email || member.telegram) && (
        <div className="mt-auto flex flex-wrap gap-3 border-t border-[rgb(var(--border))] pt-3 text-xs text-[rgb(var(--text-muted))]">
          {member.phone && (
            <a
              href={`tel:${member.phone}`}
              title={t("site.members.phonePrivate")}
              className="inline-flex items-center gap-1.5 font-medium text-[rgb(var(--text))] hover:text-brand-600"
            >
              <Phone className="h-3.5 w-3.5 text-brand-600" aria-hidden />
              {member.phone}
              <Lock className="h-3 w-3 text-[rgb(var(--text-muted))]" aria-hidden />
            </a>
          )}
          {member.email && (
            <a href={`mailto:${member.email}`} className="inline-flex items-center gap-1.5 hover:text-brand-600">
              <Mail className="h-3.5 w-3.5" aria-hidden />
              {member.email}
            </a>
          )}
          {member.telegram && (
            <a
              href={`https://t.me/${member.telegram.replace("@", "")}`}
              target="_blank"
              rel="noreferrer noopener"
              className="inline-flex items-center gap-1.5 hover:text-brand-600"
            >
              <Send className="h-3.5 w-3.5" aria-hidden />
              {member.telegram}
            </a>
          )}
        </div>
      )}
    </div>
  );
}
