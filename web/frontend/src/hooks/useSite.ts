import { useQuery } from "@tanstack/react-query";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { publicApi } from "@/lib/api";

/** Bosh sahifa va layout uchun umumiy ma'lumot (keshlanadi, bir marta yuklanadi). */
export function useLanding() {
  const lang = useLang();
  return useQuery({
    queryKey: ["landing", lang],
    queryFn: () => publicApi.landing(lang),
    staleTime: 5 * 60 * 1000,
  });
}

export function useRegions() {
  const lang = useLang();
  return useQuery({
    queryKey: ["regions", lang],
    queryFn: () => publicApi.regions(lang),
    staleTime: 60 * 60 * 1000,
  });
}

export function useNews(params: { category?: string; q?: string; page?: number; per_page?: number }) {
  const lang = useLang();
  return useQuery({
    queryKey: ["news", lang, params],
    queryFn: () => publicApi.news({ lang, ...params }),
  });
}

export function useNewsDetail(slug: string | undefined) {
  const lang = useLang();
  return useQuery({
    queryKey: ["news-detail", lang, slug],
    queryFn: () => publicApi.newsDetail(slug as string, lang),
    enabled: Boolean(slug),
  });
}

export function useOffices(regionCode?: string) {
  const lang = useLang();
  return useQuery({
    queryKey: ["offices", lang, regionCode],
    queryFn: () => publicApi.offices(lang, regionCode),
    staleTime: 10 * 60 * 1000,
  });
}

// ------------------------------------------------------------- sayt kontenti
export function useDocuments(docType?: string) {
  const lang = useLang();
  return useQuery({
    queryKey: ["documents", lang, docType],
    queryFn: () => publicApi.documents(lang, docType),
    staleTime: 10 * 60 * 1000,
  });
}

export function useMedia(kind: "photo" | "video", page = 1) {
  const lang = useLang();
  return useQuery({ queryKey: ["media", lang, kind, page], queryFn: () => publicApi.media(lang, kind, page) });
}

export function useFaq() {
  const lang = useLang();
  return useQuery({ queryKey: ["faq", lang], queryFn: () => publicApi.faq(lang), staleTime: 10 * 60 * 1000 });
}

export function useMembers(params: Record<string, unknown> = {}) {
  const lang = useLang();
  return useQuery({ queryKey: ["members", lang, params], queryFn: () => publicApi.members(lang, params) });
}

export function useMember(id: number | undefined) {
  const lang = useLang();
  return useQuery({
    queryKey: ["member", lang, id],
    queryFn: () => publicApi.member(id as number, lang),
    enabled: Boolean(id),
  });
}

export function useRegionMap() {
  const lang = useLang();
  return useQuery({ queryKey: ["region-map", lang], queryFn: () => publicApi.regionMap(lang) });
}

export function useEvents(params: Record<string, unknown> = {}) {
  const lang = useLang();
  return useQuery({ queryKey: ["events", lang, params], queryFn: () => publicApi.events(lang, params) });
}

export function useArticles(page = 1, memberId?: number) {
  const lang = useLang();
  return useQuery({
    queryKey: ["articles", lang, page, memberId ?? null],
    queryFn: () => publicApi.articles(lang, page, memberId),
  });
}

/** Koordinatorlar reytingi — ochiq sahifa uchun. */
export function useCoordinators(regionCode?: string) {
  const lang = useLang();
  return useQuery({
    queryKey: ["coordinators", lang, regionCode ?? null],
    queryFn: () => publicApi.coordinators(lang, regionCode),
    staleTime: 5 * 60 * 1000,
  });
}

export function usePage(slug: string) {
  const lang = useLang();
  return useQuery({
    queryKey: ["page", lang, slug],
    queryFn: () => publicApi.page(slug, lang),
    retry: false,
  });
}
