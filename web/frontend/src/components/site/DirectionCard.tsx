import {
  Award,
  BookOpen,
  CreditCard,
  FileQuestion,
  Lock,
  Pill,
  ShieldAlert,
  Siren,
  Users,
} from "lucide-react";

import type { QuizDirection } from "@/types/quiz";

/** Yo'nalish ikonkasi — bazadagi qisqa nom bo'yicha tanlanadi. */
const ICONS: Record<string, typeof ShieldAlert> = {
  shield: ShieldAlert,
  card: CreditCard,
  lock: Lock,
  siren: Siren,
  users: Users,
  pill: Pill,
  book: BookOpen,
};

const FALLBACK = ["#4f46e5", "#0891b2", "#ca8a04", "#db2777", "#dc2626", "#16a34a"];

export function directionColor(item: QuizDirection, index = 0): string {
  return item.color || FALLBACK[index % FALLBACK.length];
}

export function directionIcon(item: QuizDirection) {
  return ICONS[(item.icon || "").toLowerCase()] ?? BookOpen;
}

interface Props {
  item: QuizDirection;
  index?: number;
  /** Kartani bosganda nima bo'ladi */
  onSelect: () => void;
  /** Pastdagi yozuv: «Batafsil →» */
  actionLabel: string;
  testsLabel: string;
}

/**
 * Yo'nalish kartasi — burchakdagi rangli uchburchak, ikonka va tavsif bilan.
 * Testlar bo'limida ham, shaxsiy kabinetda ham shu karta ishlatiladi.
 */
export function DirectionCard({ item, index = 0, onSelect, actionLabel, testsLabel }: Props) {
  const color = directionColor(item, index);
  const Icon = directionIcon(item);

  return (
    <button
      type="button"
      onClick={onSelect}
      className="group relative flex min-h-[220px] flex-col overflow-hidden rounded-xl bg-[#111827] p-6 text-left text-white shadow-pop transition-transform duration-200 hover:-translate-y-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400"
    >
      {/* Burchakdagi rangli uchburchak va ikonka */}
      <span
        aria-hidden
        className="pointer-events-none absolute right-0 top-0 h-32 w-32"
        style={{
          background: color,
          clipPath: "polygon(100% 0, 0 0, 100% 100%)",
        }}
      />
      <Icon
        className="pointer-events-none absolute right-5 top-5 h-8 w-8 text-white/90"
        aria-hidden
      />

      <h3 className="relative z-10 max-w-[70%] font-display text-xl font-bold leading-snug">
        {item.title}
      </h3>
      {item.description && (
        <p className="relative z-10 mt-3 line-clamp-3 text-sm leading-relaxed text-white/70">
          {item.description}
        </p>
      )}

      <div className="relative z-10 mt-auto flex items-center justify-between gap-3 pt-6 text-xs text-white/60">
        <span className="inline-flex items-center gap-1.5">
          <FileQuestion className="h-3.5 w-3.5" aria-hidden />
          {item.quiz_count} {testsLabel}
        </span>
        <span className="inline-flex items-center gap-1 font-semibold text-white transition-transform group-hover:translate-x-0.5">
          {actionLabel}
          <span aria-hidden>→</span>
        </span>
      </div>

      {/* Sertifikat belgisi — pastki chap burchakda nozik ishora */}
      <Award
        className="pointer-events-none absolute -bottom-4 -left-4 h-24 w-24 text-white/5"
        aria-hidden
      />
    </button>
  );
}
