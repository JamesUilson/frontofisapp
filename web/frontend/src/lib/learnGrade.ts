/**
 * Mashqlarni brauzerda tekshirish — backend `services/learn_grade.py` bilan bir xil qoidalar.
 * Natija serverda qayta tekshiriladi (yulduz, XP, sertifikat).
 */
import type { Exercise, ExerciseValue } from "@/types/learn";

const APOSTROPHES = /[‘’ʻʼ`´']/g;

export function norm(value: unknown): string {
  return String(value ?? "")
    .normalize("NFC")
    .trim()
    .toLowerCase()
    .replace(APOSTROPHES, "'")
    .replace(/\s+/g, " ")
    .replace(/^[\s.!?,;:"]+|[\s.!?,;:"]+$/g, "");
}

export function grade(ex: Exercise, value: ExerciseValue): boolean {
  try {
    switch (ex.type) {
      case "mcq":
        return value !== null && value !== "" && Number(value) === Number(ex.answer);
      case "tf":
        return typeof value === "boolean" && value === Boolean(ex.answer);
      case "match": {
        if (!Array.isArray(value) || !ex.pairs) return false;
        const given = new Map((value as [string, string][]).map(([l, r]) => [String(l), String(r)]));
        return given.size === ex.pairs.length && ex.pairs.every(([l, r]) => given.get(l) === r);
      }
      case "order":
        return Array.isArray(value) && JSON.stringify(value.map(String)) === JSON.stringify((ex.items ?? []).map(String));
      case "fill": {
        const answer = (ex.answer as string[]) ?? [];
        return Array.isArray(value) && value.length === answer.length && answer.every((a, i) => norm(a) === norm((value as string[])[i]));
      }
      case "input": {
        const given = norm(value);
        if (!given) return false;
        if ((ex.answers ?? []).some((a) => norm(a) === given)) return true;
        return (ex.patterns ?? []).some((p) => new RegExp(p).test(given));
      }
      case "spot": {
        if (!Array.isArray(value) || !ex.segments) return false;
        const chosen = new Set((value as number[]).map(Number));
        const flagged = ex.segments.map((s, i) => (s.flag ? i : -1)).filter((i) => i >= 0);
        return chosen.size === flagged.length && flagged.every((i) => chosen.has(i));
      }
    }
  } catch {
    return false;
  }
  return false;
}

export function correctText(ex: Exercise): string {
  switch (ex.type) {
    case "mcq":
      return String(ex.options?.[Number(ex.answer)] ?? "");
    case "tf":
      return ex.answer ? "To'g'ri" : "Noto'g'ri";
    case "match":
      return (ex.pairs ?? []).map(([l, r]) => `${l} — ${r}`).join("; ");
    case "order":
      return (ex.items ?? []).join(" → ");
    case "fill": {
      const parts = (ex.text ?? "").split("___");
      return parts.reduce((out, part, i) => out + part + (i < (ex.answer as string[]).length ? `**${(ex.answer as string[])[i]}**` : ""), "");
    }
    case "input":
      return ex.answers?.[0] ?? "";
    case "spot":
      return (ex.segments ?? []).filter((s) => s.flag).map((s) => `«${s.t.trim()}» — ${s.flag}`).join("; ");
  }
  return "";
}

/** Javob «Tekshirish» uchun tayyormi */
export function ready(ex: Exercise, value: ExerciseValue): boolean {
  switch (ex.type) {
    case "mcq":
      return typeof value === "number";
    case "tf":
      return typeof value === "boolean";
    case "match":
      return Array.isArray(value) && value.length === (ex.pairs?.length ?? ex.left?.length ?? 0);
    case "order":
      return Array.isArray(value) && value.length === (ex.items?.length ?? 0);
    case "fill":
      return Array.isArray(value) && value.length > 0 && (value as string[]).every(Boolean);
    case "input":
      return typeof value === "string" && value.trim().length > 0;
    case "spot": {
      const need = ex.flags ?? ex.segments?.filter((s) => s.flag).length ?? 1;
      return Array.isArray(value) && value.length === need;
    }
  }
  return false;
}

export function initialValue(ex: Exercise): ExerciseValue {
  switch (ex.type) {
    case "fill":
      return new Array((ex.text ?? "").split("___").length - 1).fill("");
    case "match":
    case "order":
    case "spot":
      return [];
    case "input":
      return "";
    default:
      return null;
  }
}

export function shuffle<T>(items: T[], seed: string): T[] {
  // Barqaror aralashtirish (qayta chizilganda tartib o'zgarmasin)
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) h = Math.imul(h ^ seed.charCodeAt(i), 16777619);
  const rand = () => {
    h ^= h << 13;
    h ^= h >>> 17;
    h ^= h << 5;
    return ((h >>> 0) % 10000) / 10000;
  };
  const out = [...items];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

export const PRAISE = ["Barakalla!", "Zo'r!", "Ajoyib!", "To'ppa-to'g'ri!", "Qoyil!", "Mukammal!", "Davom eting!"];
