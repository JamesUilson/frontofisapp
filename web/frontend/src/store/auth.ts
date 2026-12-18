/** Autentifikatsiya holati. */
import { create } from "zustand";

import { adminApi, authApi, impersonationStore, tokenStore } from "@/lib/api";
import { resetUserCache } from "@/lib/queryClient";
import { initData, isTelegram, setupTelegram } from "@/lib/telegram";
import type { AuthUser } from "@/types/api";

interface AuthState {
  user: AuthUser | null;
  status: "idle" | "loading" | "authenticated" | "anonymous";
  login: (userId: string, password: string) => Promise<AuthUser>;
  loginWithTelegram: () => Promise<AuthUser | null>;
  logout: () => Promise<void>;
  bootstrap: () => Promise<void>;
  /** Bosh administrator: foydalanuvchi nomidan kirish (parol o'zgarmaydi) */
  impersonate: (userId: string) => Promise<AuthUser>;
  /** O'z hisobiga qaytish */
  stopImpersonation: () => Promise<AuthUser | null>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  status: "idle",

  login: async (userId, password) => {
    const data = await authApi.login(userId, password);
    tokenStore.set(data.access_token, data.refresh_token);
    resetUserCache();
    set({ user: data.user, status: "authenticated" });
    return data.user;
  },

  /** Telegram WebApp ichida parolsiz kirish. */
  loginWithTelegram: async () => {
    if (!isTelegram()) return null;
    try {
      const data = await authApi.telegram(initData());
      tokenStore.set(data.access_token, data.refresh_token);
      resetUserCache();
      set({ user: data.user, status: "authenticated" });
      return data.user;
    } catch {
      set({ status: "anonymous" });
      return null;
    }
  },

  impersonate: async (userId) => {
    const data = await adminApi.impersonate(userId);
    impersonationStore.backup();
    tokenStore.set(data.access_token, data.refresh_token);
    resetUserCache();
    set({ user: data.user, status: "authenticated" });
    return data.user;
  },

  stopImpersonation: async () => {
    resetUserCache();
    if (!impersonationStore.restore()) {
      tokenStore.clear();
      set({ user: null, status: "anonymous" });
      return null;
    }
    try {
      const user = await authApi.me();
      set({ user, status: "authenticated" });
      return user;
    } catch {
      tokenStore.clear();
      set({ user: null, status: "anonymous" });
      return null;
    }
  },

  logout: async () => {
    // Keyingi kirgan odamga oldingi hisob ma'lumotlari (guvohnoma va h.k.) ko'rinmasin
    resetUserCache();
    // Kuzatuv rejimida «Chiqish» — administratorning o'z hisobiga qaytish
    if (impersonationStore.active()) {
      const restored = impersonationStore.restore();
      if (restored) {
        try {
          const user = await authApi.me();
          set({ user, status: "authenticated" });
          return;
        } catch {
          /* administrator sessiyasi ham tugagan — oddiy chiqish */
        }
      }
    }
    try {
      await authApi.logout();
    } catch {
      /* server javob bermasa ham lokal sessiyani tozalaymiz */
    }
    tokenStore.clear();
    set({ user: null, status: "anonymous" });
  },

  bootstrap: async () => {
    setupTelegram();

    // Telegram ichida ochilgan bo'lsa — parolsiz kiramiz
    if (!tokenStore.get() && isTelegram()) {
      set({ status: "loading" });
      try {
        const data = await authApi.telegram(initData());
        tokenStore.set(data.access_token, data.refresh_token);
        set({ user: data.user, status: "authenticated" });
        return;
      } catch {
        set({ status: "anonymous" });
        return;
      }
    }

    if (!tokenStore.get()) {
      set({ status: "anonymous" });
      return;
    }
    set({ status: "loading" });
    try {
      const user = await authApi.me();
      set({ user, status: "authenticated" });
    } catch {
      tokenStore.clear();
      set({ user: null, status: "anonymous" });
    }
  },
}));

/** Token muddati tugaganda sessiyani tozalash. */
if (typeof window !== "undefined") {
  window.addEventListener("auth:expired", () => {
    // Kuzatuv sessiyasi (2 soat) tugasa — administratorning o'z hisobiga qaytamiz
    if (impersonationStore.active()) {
      void useAuthStore.getState().stopImpersonation();
      return;
    }
    tokenStore.clear();
    useAuthStore.setState({ user: null, status: "anonymous" });
  });
}
