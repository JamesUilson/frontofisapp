import { Building2, CalendarDays, Mail, MapPin, Phone, UserRound } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { AnnouncementsPanel } from "@/components/site/AnnouncementsPanel";
import { ArticlesBlock } from "@/components/site/ArticlesBlock";
import { EventsCalendar } from "@/components/site/EventsCalendar";
import { HeroSlider } from "@/components/site/HeroSlider";
import { MediaBlock } from "@/components/site/MediaBlock";
import { MemberCard } from "@/components/site/MemberCard";
import { NewsCard } from "@/components/site/NewsCard";
import { LeopardBuddy } from "@/components/mascot/LeopardBuddy";
import { PresentationLauncher } from "@/components/presentation/PresentationLauncher";
import { ReceptionCta } from "@/components/site/ReceptionCta";
import { MapLegend, MapMetricSwitch, RegionMap } from "@/components/site/RegionMap";
import { ServicesGrid } from "@/components/site/ServicesGrid";
import { StatsBand } from "@/components/site/StatsBand";
import { UsefulLinks } from "@/components/site/UsefulLinks";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Container } from "@/components/ui/Container";
import { ErrorState } from "@/components/ui/ErrorState";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { CardSkeleton, Skeleton } from "@/components/ui/Skeleton";
import { useLanding, useMedia, useMembers, useOffices } from "@/hooks/useSite";
import { formatDate, mediaUrl } from "@/lib/utils";

export default function HomePage() {
  const { t } = useTranslation();
  const lang = useLang();
  const { data, isLoading, isError, refetch } = useLanding();

  const [mapMetric, setMapMetric] = useState<"members" | "employees" | "offices">("members");
  const [activeRegion, setActiveRegion] = useState<string | null>(null);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);

  const regionMembers = useMembers({ region_code: activeRegion ?? undefined });
  const offices = useOffices();
  const photos = useMedia("photo", 1);
  const videos = useMedia("video", 1);

  if (isError) {
    return (
      <Container className="py-16">
        <ErrorState onRetry={() => void refetch()} />
      </Container>
    );
  }

  const events = (data?.upcoming_events ?? []).map((event) => ({
    id: event.id,
    title: event.title,
    description: event.description,
    location: event.location,
    starts_at: event.starts_at ?? "",
    ends_at: null,
    cover: null,
    region_code: null,
    event_type: event.event_type,
  }));
  const selectedRegion = (data?.region_map ?? []).find((row) => row.code === activeRegion);
  const selectedOffice = (offices.data ?? []).find((office) => office.region_code === activeRegion);

  const visibleEvents = selectedDate
    ? events.filter((event) => event.starts_at.slice(0, 10) === selectedDate)
    : events;

  return (
    <>
      {/* ======================= 1. Slayder va e'lonlar ======================= */}
      <Container className="py-6 lg:py-8">
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="lg:col-span-2">
            {isLoading ? <Skeleton className="h-[340px] w-full lg:h-[460px]" /> : <HeroSlider slides={data?.slides ?? []} />}
          </div>
          <div className="lg:col-span-1">
            {isLoading ? (
              <Skeleton className="h-[340px] w-full lg:h-[460px]" />
            ) : (
              <AnnouncementsPanel items={data?.announcements ?? []} />
            )}
          </div>
        </div>
      </Container>

      {/* ============================ 2. Raqamlar ============================ */}
      {!isLoading && <StatsBand stats={data?.stats ?? []} />}

      {/* =========================== 3. Yangiliklar =========================== */}
      <Container className="py-12">
        <SectionHeading
          title={t("home.news")}
          subtitle={t("home.newsSubtitle")}
          linkTo="/news"
          linkLabel={t("common.allNews")}
        />

        {isLoading ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 6 }).map((_, index) => (
              <CardSkeleton key={index} />
            ))}
          </div>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {(data?.latest_news ?? []).slice(0, 6).map((item) => (
              <NewsCard key={item.id} item={item} />
            ))}
          </div>
        )}
      </Container>

      {/* ======================= 4. A'zolar maqolalari ======================= */}
      {(data?.articles?.length ?? 0) > 0 && (
        <section className="bg-[rgb(var(--surface))] py-12">
          <Container>
            <SectionHeading
              title={t("site.articles.title")}
              subtitle={t("site.articles.subtitle")}
              linkTo="/articles"
              linkLabel={t("common.all")}
            />
            <ArticlesBlock articles={data?.articles ?? []} />
          </Container>
        </section>
      )}

      {/* ============================ 5. Tadbirlar ============================ */}
      <Container className="py-12">
        <SectionHeading
          title={t("site.events.title")}
          subtitle={t("site.events.subtitle")}
          linkTo="/events"
          linkLabel={t("common.all")}
        />

        <div className="grid gap-5 lg:grid-cols-3">
          <div className="lg:col-span-1">
            <EventsCalendar events={events} selectedDate={selectedDate} onSelectDate={setSelectedDate} />
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:col-span-2">
            {isLoading ? (
              Array.from({ length: 4 }).map((_, index) => <Skeleton key={index} className="h-40" />)
            ) : visibleEvents.length === 0 ? (
              <p className="surface col-span-full rounded-lg p-8 text-center text-sm text-[rgb(var(--text-muted))]">
                {t("site.events.empty")}
              </p>
            ) : (
              visibleEvents.slice(0, 4).map((event) => (
                <Link
                  key={event.id}
                  to="/events"
                  className="surface group flex flex-col rounded-lg p-5 transition-all hover:-translate-y-0.5 hover:shadow-card"
                >
                  <span className="flex items-center justify-between text-xs text-[rgb(var(--text-muted))]">
                    <span className="inline-flex items-center gap-1.5">
                      <CalendarDays className="h-3.5 w-3.5" aria-hidden />
                      {formatDate(event.starts_at, lang)}
                    </span>
                    <span>{event.starts_at.slice(11, 16)}</span>
                  </span>

                  <span className="mt-3 line-clamp-2 border-t border-[rgb(var(--border))] pt-3 font-display text-[15px] font-bold leading-snug transition-colors group-hover:text-brand-600">
                    {event.title}
                  </span>

                  {event.description && (
                    <span className="mt-2 line-clamp-3 text-sm leading-relaxed text-[rgb(var(--text-muted))]">
                      {event.description.replace(/<[^>]*>/g, " ")}
                    </span>
                  )}

                  {event.location && (
                    <span className="mt-auto inline-flex items-center gap-1.5 pt-3 text-xs text-[rgb(var(--text-muted))]">
                      <MapPin className="h-3.5 w-3.5" aria-hidden />
                      {event.location}
                    </span>
                  )}
                </Link>
              ))
            )}
          </div>
        </div>
      </Container>

      {/* ============================ 6. Mediateka ============================ */}
      {((photos.data?.items.length ?? 0) > 0 || (videos.data?.items.length ?? 0) > 0) && (
        <section className="bg-[rgb(var(--surface))] py-12">
          <Container>
            <SectionHeading
              title={t("site.media.title")}
              subtitle={t("site.media.subtitle")}
              linkTo="/gallery"
              linkLabel={t("common.all")}
            />
            <MediaBlock photos={photos.data?.items ?? []} videos={videos.data?.items ?? []} />
          </Container>
        </section>
      )}

      {/* ============ 7. Interaktiv xarita va hududiy front-ofislar ============ */}
      <Container className="py-12">
        <SectionHeading
          title={t("site.map.title")}
          subtitle={t("home.officesSubtitle")}
          linkTo="/offices"
          linkLabel={t("home.offices")}
        />

        <div className="grid gap-5 lg:grid-cols-5">
          <div className="surface rounded-lg p-4 lg:col-span-3">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
              <MapLegend
                labels={{
                  none: t("site.map.legendNone"),
                  has: t("site.map.legendHas"),
                  selected: t("site.map.legendSelected"),
                }}
              />
              <MapMetricSwitch
                metric={mapMetric}
                onChange={setMapMetric}
                labels={{
                  members: t("site.map.members"),
                  employees: t("site.map.employees"),
                  offices: t("site.map.offices"),
                }}
              />
            </div>

            {isLoading ? (
              <Skeleton className="h-72 w-full" />
            ) : (
              <RegionMap
                regions={data?.region_map ?? []}
                activeCode={activeRegion}
                metric={mapMetric}
                onSelect={(code) => setActiveRegion(code === activeRegion ? null : code)}
              />
            )}

            <p className="mt-2 text-xs text-[rgb(var(--text-muted))]">{t("site.map.hint")}</p>
          </div>

          <div className="lg:col-span-2">
            {activeRegion ? (
              <div className="surface flex h-full flex-col rounded-lg">
                <div className="border-b border-[rgb(var(--border))] bg-brand-600 px-4 py-3 text-white">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-display text-base font-bold leading-tight">{selectedRegion?.name}</h3>
                    <button
                      type="button"
                      onClick={() => setActiveRegion(null)}
                      className="shrink-0 text-xs text-white/80 hover:text-white"
                    >
                      {t("site.map.reset")}
                    </button>
                  </div>

                  <dl className="mt-3 grid grid-cols-3 gap-2 text-center">
                    {[
                      { label: t("site.map.members"), value: selectedRegion?.members ?? 0 },
                      { label: t("site.map.employees"), value: selectedRegion?.employees ?? 0 },
                      { label: t("site.map.offices"), value: selectedRegion?.offices ?? 0 },
                    ].map((item) => (
                      <div key={item.label} className="rounded-md bg-white/10 py-1.5">
                        <dd className="font-display text-lg font-extrabold leading-none">{item.value}</dd>
                        <dt className="mt-0.5 text-[11px] text-white/75">{item.label}</dt>
                      </div>
                    ))}
                  </dl>
                </div>

                <div className="max-h-[420px] overflow-y-auto p-4">
                  {selectedOffice && (
                    <div className="mb-4 rounded-md bg-[rgb(var(--surface-muted))] p-3">
                      <p className="flex items-start gap-2 text-sm font-semibold">
                        <Building2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden />
                        {selectedOffice.name}
                      </p>
                      <div className="mt-2 space-y-1.5 pl-6 text-xs text-[rgb(var(--text-muted))]">
                        {selectedOffice.head_name && (
                          <p className="flex items-center gap-1.5">
                            <UserRound className="h-3.5 w-3.5" aria-hidden />
                            {selectedOffice.head_name}
                          </p>
                        )}
                        {selectedOffice.address && (
                          <p className="flex items-start gap-1.5">
                            <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
                            {selectedOffice.address}
                          </p>
                        )}
                        {selectedOffice.phone && (
                          <a href={`tel:${selectedOffice.phone}`} className="flex items-center gap-1.5 hover:text-brand-600">
                            <Phone className="h-3.5 w-3.5" aria-hidden />
                            {selectedOffice.phone}
                          </a>
                        )}
                        {selectedOffice.email && (
                          <a href={`mailto:${selectedOffice.email}`} className="flex items-center gap-1.5 hover:text-brand-600">
                            <Mail className="h-3.5 w-3.5" aria-hidden />
                            {selectedOffice.email}
                          </a>
                        )}
                      </div>
                    </div>
                  )}

                  <p className="mb-1 text-xs font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]">
                    {t("site.members.title")}
                  </p>

                  {(regionMembers.data ?? []).length > 0 ? (
                    regionMembers.data?.map((member) => <MemberCard key={member.id} member={member} compact />)
                  ) : (
                    <p className="py-4 text-center text-sm text-[rgb(var(--text-muted))]">{t("site.members.empty")}</p>
                  )}

                  <div className="mt-4 grid gap-2">
                    <Link
                      to={`/reception?region=${activeRegion}`}
                      className="flex h-10 items-center justify-center rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
                    >
                      {t("home.receptionButton")}
                    </Link>
                    <div className="grid grid-cols-2 gap-2">
                      <Link
                        to={`/offices?region=${activeRegion}`}
                        className="flex h-9 items-center justify-center rounded-md border border-[rgb(var(--border))] px-3 text-xs font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
                      >
                        {t("home.offices")}
                      </Link>
                      <Link
                        to={`/rating?region=${activeRegion}`}
                        className="flex h-9 items-center justify-center rounded-md border border-[rgb(var(--border))] px-3 text-xs font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
                      >
                        {t("site.coordinators.title")}
                      </Link>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <div className="surface flex h-full flex-col rounded-lg p-4">
                <h3 className="mb-3 font-display text-base font-bold">{t("site.members.leadership")}</h3>
                <div className="max-h-[420px] overflow-y-auto">
                  {(data?.leadership ?? []).map((member) => (
                    <Link
                      key={member.id}
                      to={`/members/${member.id}`}
                      className="flex items-center gap-3 border-b border-[rgb(var(--border))] py-3 last:border-0"
                    >
                      {mediaUrl(member.photo) ? (
                        <img src={mediaUrl(member.photo) ?? ""} alt="" className="h-11 w-11 rounded-full object-cover" />
                      ) : (
                        <span className="flex h-11 w-11 items-center justify-center rounded-full bg-brand-50 text-sm font-bold text-brand-600">
                          {member.full_name.slice(0, 1)}
                        </span>
                      )}
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-semibold">{member.full_name}</span>
                        <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{member.position}</span>
                      </span>
                    </Link>
                  ))}
                </div>
                <p className="mt-3 rounded-md bg-[rgb(var(--surface-muted))] p-3 text-xs text-[rgb(var(--text-muted))]">
                  {t("site.map.selectHint")}
                </p>
              </div>
            )}
          </div>
        </div>
      </Container>

      {/* ========================= 8. Foydali havolalar ========================= */}
      {(data?.links?.length ?? 0) > 0 && (
        <section className="bg-[rgb(var(--surface))] py-12">
          <Container>
            <SectionHeading title={t("home.usefulLinks")} />
            <UsefulLinks links={data?.links ?? []} />
          </Container>
        </section>
      )}

      {/* ============================ 9. Xizmatlar ============================ */}
      <Container className="py-12">
        <SectionHeading title={t("home.services")} subtitle={t("home.servicesSubtitle")} />
        <ServicesGrid />
      </Container>

      {/* ============================ 10. Murojaat ============================ */}
      <ReceptionCta />

      {/* «Taqdimot» — kichik tugma, bosilganda taqdimot sayt ichida ochiladi */}
      <PresentationLauncher />
      <LeopardBuddy />

    </>
  );
}
