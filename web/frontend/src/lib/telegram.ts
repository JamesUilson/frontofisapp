/**
 * Telegram WebApp bilan ishlash.
 *
 * Sayt Telegram bot ichida ochilganda:
 *   • foydalanuvchi parolsiz, Telegram hisobi orqali kiradi
 *   • oyna to'liq ekranga yoyiladi, mavzu ranglari moslashadi
 *   • «orqaga» tugmasi Telegram interfeysida ishlaydi
 *
 * Brauzerda ochilganda bu modul hech narsa qilmaydi.
 */

interface TelegramWebApp {
  initData: string;
  initDataUnsafe?: { user?: { id: number; first_name?: string; last_name?: string } };
  version: string;
  platform: string;
  colorScheme: "light" | "dark";
  themeParams?: Record<string, string>;
  isExpanded: boolean;
  viewportHeight: number;
  ready: () => void;
  expand: () => void;
  close: () => void;
  openLink: (url: string, options?: { try_instant_view?: boolean }) => void;
  BackButton: { show: () => void; hide: () => void; onClick: (cb: () => void) => void };
  MainButton: { show: () => void; hide: () => void };
  HapticFeedback?: {
    impactOccurred: (style: "light" | "medium" | "heavy") => void;
    notificationOccurred: (type: "error" | "success" | "warning") => void;
  };
  setHeaderColor?: (color: string) => void;
  setBackgroundColor?: (color: string) => void;
  disableVerticalSwipes?: () => void;
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

export function tg(): TelegramWebApp | null {
  if (typeof window === "undefined") return null;
  return window.Telegram?.WebApp ?? null;
}

/** Sayt Telegram ichida ochilganmi? */
export function isTelegram(): boolean {
  const app = tg();
  return Boolean(app?.initData);
}

export function initData(): string {
  return tg()?.initData ?? "";
}

/** Telegram oynasini tayyorlash: yoyish, ranglar, tananing sinfi. */
export function setupTelegram(): void {
  const app = tg();
  // Telegram skripti oddiy brauzerda ham yuklanadi, lekin initData bo'sh bo'ladi.
  // Shu sababli faqat haqiqiy WebApp ichida sozlaymiz.
  if (!app || !isTelegram()) return;

  try {
    app.ready();
    app.expand();
    app.disableVerticalSwipes?.();
    app.setHeaderColor?.("#004387");
    app.setBackgroundColor?.("#ffffff");
  } catch {
    /* eski Telegram versiyalarida ba'zi metodlar yo'q */
  }

  document.body.classList.add("in-telegram");
  if (app.colorScheme === "dark") document.body.classList.add("tg-dark");
}

/** Tugma bosilganda yengil tebranish (mobil qurilmada). */
export function haptic(type: "success" | "error" | "warning" = "success"): void {
  try {
    tg()?.HapticFeedback?.notificationOccurred(type);
  } catch {
    /* qo'llab-quvvatlanmasa — e'tiborsiz qoldiramiz */
  }
}

/** Telegram ichidan tashqi havolani ochish. */
export function openLink(url: string): void {
  const app = tg();
  if (app) app.openLink(url);
  else window.open(url, "_blank", "noopener");
}
