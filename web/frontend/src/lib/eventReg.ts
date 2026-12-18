/** Tadbirga ro'yxatdan o'tish — umumiy yordamchilar. */

/** Bedjikdagi ism: «Familiya Ism»; familiya bo'lmasa — «Ism Otasining ismi» (katta harflarda). */
export function badgeNamePreview(lastName: string, firstName: string, middleName: string): string {
  const clean = (value: string) => value.trim().replace(/\s+/g, " ");
  const last = clean(lastName);
  const first = clean(firstName);
  const middle = clean(middleName);
  const parts = last ? [last, first] : [first, middle];
  return parts.filter(Boolean).join(" ").toUpperCase();
}

const KEY = "frontofis.event-applications";

export interface RememberedApplication {
  code: string;
  phone: string;
  eventTitle: string | null;
  savedAt: string;
}

/** Shu qurilmada saqlangan arizalar (ariza raqami + telefon) — holatni tez tekshirish uchun */
export function rememberedApplications(): RememberedApplication[] {
  try {
    const raw = window.localStorage.getItem(KEY);
    const list = raw ? (JSON.parse(raw) as RememberedApplication[]) : [];
    return Array.isArray(list) ? list.filter((item) => item && item.code && item.phone) : [];
  } catch {
    return [];
  }
}

export function rememberApplication(item: Omit<RememberedApplication, "savedAt">): void {
  try {
    const list = rememberedApplications().filter((row) => row.code !== item.code);
    list.unshift({ ...item, savedAt: new Date().toISOString() });
    window.localStorage.setItem(KEY, JSON.stringify(list.slice(0, 20)));
  } catch {
    /* saqlab bo'lmasa — muhim emas */
  }
}

export function forgetApplication(code: string): void {
  try {
    const list = rememberedApplications().filter((row) => row.code !== code);
    window.localStorage.setItem(KEY, JSON.stringify(list));
  } catch {
    /* e'tiborsiz */
  }
}

/** Server vaqtlari UTC'da (oxirida «Z» bo'lmasa ham) */
export function parseUtc(value: string): Date {
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`);
}

export const STATUS_TONE: Record<string, string> = {
  pending: "bg-amber-50 text-amber-800 ring-amber-200",
  approved: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  rejected: "bg-red-50 text-red-700 ring-red-200",
};

/** Yangi savol uchun qisqa identifikator */
export function newQuestionId(): string {
  return Math.random().toString(36).slice(2, 10).padEnd(6, "0").replace(/[^a-z0-9]/g, "0");
}
