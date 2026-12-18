import { QueryClient } from "@tanstack/react-query";

/** Ilova bo'yicha yagona so'rovlar keshi. */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 60 * 1000,
    },
  },
});

/**
 * Hisob almashganda (kirish, chiqish, boshqa foydalanuvchi nomidan kirish)
 * oldingi foydalanuvchining ma'lumotlari ekranda qolmasligi uchun keshni tozalaydi.
 */
export function resetUserCache() {
  queryClient.cancelQueries();
  queryClient.clear();
}
