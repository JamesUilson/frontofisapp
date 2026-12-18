import { Building2, MapPin, Phone } from "lucide-react";
import { Link } from "react-router-dom";

import { useOffices } from "@/hooks/useSite";
import { EmptyState } from "@/components/ui/ErrorState";
import { CardSkeleton } from "@/components/ui/Skeleton";
import type { Office } from "@/types/api";

function OfficeCard({ office }: { office: Office }) {
  return (
    <Link
      to={`/offices?region=${office.region_code}`}
      className="surface group flex flex-col gap-2 rounded-lg p-4 transition-all hover:-translate-y-0.5 hover:border-brand-600 hover:shadow-card"
    >
      <span className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-gold-600">
        <Building2 className="h-3.5 w-3.5" aria-hidden />
        {office.region_name}
      </span>
      <span className="font-display text-sm font-bold leading-snug text-[rgb(var(--text))] transition-colors group-hover:text-brand-600">
        {office.name}
      </span>
      {office.address && (
        <span className="flex items-start gap-1.5 text-xs text-[rgb(var(--text-muted))]">
          <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
          {office.address}
        </span>
      )}
      {office.phone && (
        <span className="flex items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]">
          <Phone className="h-3.5 w-3.5 shrink-0" aria-hidden />
          {office.phone}
        </span>
      )}
    </Link>
  );
}

export function OfficesSection({ limit, regionCode }: { limit?: number; regionCode?: string }) {
  const { data, isLoading } = useOffices(regionCode || undefined);
  const offices = limit ? (data ?? []).slice(0, limit) : data ?? [];

  if (isLoading) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, index) => (
          <CardSkeleton key={index} />
        ))}
      </div>
    );
  }

  if (!offices.length) {
    return <EmptyState message="Ma'lumot topilmadi" />;
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {offices.map((office) => (
        <OfficeCard key={office.id} office={office} />
      ))}
    </div>
  );
}
