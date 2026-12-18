/**
 * Topshiriqlarning mavzu bo'yicha toifalari (backend: app/services/task_categories.py).
 * Nomlari `taskCategories.<kalit>` tarjima kalitlarida.
 */
export const TASK_CATEGORIES = [
  "narkotika",
  "qurol",
  "kiber",
  "firibgarlik",
  "huquqbuzarlik",
  "odam_savdosi",
  "tadbir",
  "targibot",
  "talim",
  "volontyor",
  "hisobot",
  "other",
] as const;

export type TaskCategory = (typeof TASK_CATEGORIES)[number];

/** Toifa belgisi uchun rang (yumshoq fon + to'q matn) */
export const CATEGORY_TONE: Record<string, string> = {
  narkotika: "bg-rose-50 text-rose-700",
  qurol: "bg-red-50 text-red-700",
  kiber: "bg-indigo-50 text-indigo-700",
  firibgarlik: "bg-cyan-50 text-cyan-700",
  huquqbuzarlik: "bg-amber-50 text-amber-800",
  odam_savdosi: "bg-pink-50 text-pink-700",
  tadbir: "bg-emerald-50 text-emerald-700",
  targibot: "bg-violet-50 text-violet-700",
  talim: "bg-sky-50 text-sky-700",
  volontyor: "bg-lime-50 text-lime-800",
  hisobot: "bg-slate-100 text-slate-700",
  other: "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
};
