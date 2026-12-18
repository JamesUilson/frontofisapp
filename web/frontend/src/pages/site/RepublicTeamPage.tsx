import { useTranslation } from "react-i18next";

import { MemberCard } from "@/components/site/MemberCard";
import { PageSidebar } from "@/components/site/PageSidebar";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { CardSkeleton } from "@/components/ui/Skeleton";
import { useMembers, usePage } from "@/hooks/useSite";
import { sanitizeHtml } from "@/lib/sanitize";

/**
 * Respublika tarkibi — hududga biriktirilmagan («00») koordinatorlar:
 * respublika koordinatorlari, matbuot xizmati va bosh koordinator.
 *
 * Ro'yxat admin panelga qo'shilgan hisoblardan avtomatik yig'iladi.
 */
export default function RepublicTeamPage() {
  const { t } = useTranslation();
  const { data, isLoading } = useMembers({ group_type: "republic" });
  const page = usePage("about/republic");
  const body = (page.data as { body?: string } | undefined)?.body;

  return (
    <Container className="py-10">
      <div className="grid gap-8 lg:grid-cols-4">
        <div className="lg:col-span-3">
          <h1 className="section-title mb-2">{t("site.republic.title")}</h1>
          <p className="mb-8 text-sm text-[rgb(var(--text-muted))]">{t("site.republic.subtitle")}</p>

          {body && (
            <div
              className="prose-content surface mb-8 rounded-lg p-6"
              dangerouslySetInnerHTML={{ __html: sanitizeHtml(body) }}
            />
          )}

          {isLoading ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {Array.from({ length: 3 }).map((_, index) => (
                <CardSkeleton key={index} />
              ))}
            </div>
          ) : (data?.length ?? 0) === 0 ? (
            <EmptyState message={t("site.republic.empty")} />
          ) : (
            <div className="grid auto-rows-fr gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {data?.map((member) => (
                <MemberCard key={member.id} member={member} />
              ))}
            </div>
          )}
        </div>

        <PageSidebar className="lg:col-span-1" />
      </div>
    </Container>
  );
}
