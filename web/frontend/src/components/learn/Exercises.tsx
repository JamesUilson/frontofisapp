/**
 * Mashq turlari (Duolingo uslubi): test, to'g'ri/noto'g'ri, juftlash, tartiblash,
 * bo'sh joyni to'ldirish, yozma javob va «vaziyatdan qoidabuzarlikni top».
 *
 * `local` — oddiy dars: to'g'ri javob ma'lum, juftlash darhol tekshiriladi.
 * `remote` — imtihon: javob serverda tekshiriladi, to'g'ri javoblar yuborilmaydi.
 */
import { ArrowDownUp, Check, FileText, Lightbulb, Link2, ListChecks, PenLine, Puzzle, Scale, Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { grade, shuffle } from "@/lib/learnGrade";
import { cn } from "@/lib/utils";
import type { Exercise, ExerciseValue } from "@/types/learn";

import { Icon3D } from "./Icon3D";

export type CheckStatus = null | "correct" | "wrong";

interface Props {
  ex: Exercise;
  value: ExerciseValue;
  setValue: (value: ExerciseValue) => void;
  status: CheckStatus;
  mode: "local" | "remote";
  /** Juftlash (local) — hammasi topilganda avtomatik tekshirish */
  onComplete?: (value: ExerciseValue) => void;
  onWrongTap?: () => void;
}

/** **qalin** matnni ko'rsatish */
export function Rich({ text }: { text: string }) {
  const parts = text.split(/\*\*(.+?)\*\*/g);
  return (
    <>
      {parts.map((part, i) => (i % 2 ? <b key={i}>{part}</b> : <span key={i}>{part}</span>))}
    </>
  );
}

const optionBase =
  "flex min-h-[54px] w-full items-center gap-3 rounded-2xl border-2 bg-white px-3.5 py-3 text-left text-[15px] font-bold leading-snug sm:px-4 sm:py-3.5 text-ink-900 transition-all duration-100 active:translate-y-[3px] disabled:cursor-default disabled:active:translate-y-0";
const optionIdle = "border-slate-200 shadow-[0_4px_0_#e2e8f0] hover:bg-slate-50";
const optionSel = "border-brand-500 bg-brand-50 text-brand-700 shadow-[0_4px_0_#93c5fd]";
const optionOk = "border-emerald-500 bg-emerald-50 text-emerald-700 shadow-[0_4px_0_#6ee7b7]";
const optionBad = "border-red-400 bg-red-50 text-red-700 shadow-[0_4px_0_#fca5a5]";

function Key({ n, className }: { n: number | string; className?: string }) {
  return (
    <span className={cn("flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border-2 border-current/30 text-xs font-black opacity-70", className)}>
      {n}
    </span>
  );
}

const TYPE_ICONS = { mcq: ListChecks, tf: Scale, match: Link2, order: ArrowDownUp, fill: Puzzle, input: PenLine, spot: Search };

export function TypeTag({ ex }: { ex: Exercise }) {
  const { t } = useTranslation();
  const Icon = TYPE_ICONS[ex.type] ?? ListChecks;
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 py-1 pl-1 pr-3 text-[11px] font-black uppercase tracking-wider text-brand-700">
      <span className="flex h-6 w-6 items-center justify-center rounded-full bg-gradient-to-b from-brand-400 to-brand-600 text-white shadow-[0_2px_0_#0b3a75]">
        <Icon className="h-3.5 w-3.5" />
      </span>
      {t(`learn.types.${ex.type}`)}
    </span>
  );
}

export function ExerciseView(props: Props) {
  const { ex } = props;
  switch (ex.type) {
    case "mcq":
      return <Mcq {...props} />;
    case "tf":
      return <TrueFalse {...props} />;
    case "match":
      return <Match {...props} />;
    case "order":
      return <Order {...props} />;
    case "fill":
      return <Fill {...props} />;
    case "input":
      return <Input {...props} />;
    case "spot":
      return <Spot {...props} />;
  }
  return null;
}

// ------------------------------------------------------------------ test
function Mcq({ ex, value, setValue, status, mode }: Props) {
  const options = ex.options ?? [];
  useEffect(() => {
    if (status) return;
    const onKey = (event: KeyboardEvent) => {
      const n = Number(event.key);
      if (n >= 1 && n <= options.length && !(event.target instanceof HTMLInputElement)) setValue(n - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [options.length, setValue, status]);
  return (
    <div className="grid gap-3">
      {options.map((option, index) => {
        const selected = value === index;
        const isAnswer = mode === "local" && Number(ex.answer) === index;
        const tone = status
          ? isAnswer
            ? optionOk
            : selected
              ? status === "correct"
                ? optionOk
                : optionBad
              : optionIdle
          : selected
            ? optionSel
            : optionIdle;
        return (
          <button key={index} type="button" disabled={Boolean(status)} onClick={() => setValue(index)} className={cn(optionBase, tone)}>
            <Key n={index + 1} />
            <span className="flex-1">{option}</span>
          </button>
        );
      })}
    </div>
  );
}

// ------------------------------------------------------------------ to'g'ri / noto'g'ri
function TrueFalse({ ex, value, setValue, status, mode }: Props) {
  const { t } = useTranslation();
  return (
    <div className="grid grid-cols-2 gap-3">
      {[true, false].map((option) => {
        const selected = value === option;
        const isAnswer = mode === "local" && Boolean(ex.answer) === option;
        const tone = status
          ? isAnswer || (selected && status === "correct")
            ? optionOk
            : selected
              ? optionBad
              : optionIdle
          : selected
            ? optionSel
            : optionIdle;
        return (
          <button
            key={String(option)}
            type="button"
            disabled={Boolean(status)}
            onClick={() => setValue(option)}
            className={cn(optionBase, tone, "flex-col justify-center gap-2 py-5 text-center text-lg sm:py-6")}
          >
            <Icon3D name={option ? "check" : "cross"} size={46} shadow={false} />
            {option ? t("learn.true") : t("learn.false")}
          </button>
        );
      })}
    </div>
  );
}

// ------------------------------------------------------------------ juftlash
function Match({ ex, value, setValue, status, mode, onComplete, onWrongTap }: Props) {
  const seed = ex.key ?? ex.id;
  const lefts = useMemo(() => (mode === "local" ? shuffle((ex.pairs ?? []).map((p) => p[0]), `${seed}-l`) : ex.left ?? []), [ex, mode, seed]);
  const rights = useMemo(() => (mode === "local" ? shuffle((ex.pairs ?? []).map((p) => p[1]), `${seed}-r`) : ex.right ?? []), [ex, mode, seed]);
  const pairs = (value as [string, string][]) ?? [];
  const [left, setLeft] = useState<string | null>(null);
  const [shake, setShake] = useState<string | null>(null);
  const expected = useMemo(() => new Map((ex.pairs ?? []).map(([l, r]) => [l, r])), [ex]);
  const pairIndex = (side: 0 | 1, text: string) => pairs.findIndex((p) => p[side] === text);
  const COLORS = ["bg-sky-100 border-sky-400 text-sky-800", "bg-violet-100 border-violet-400 text-violet-800", "bg-amber-100 border-amber-400 text-amber-800", "bg-pink-100 border-pink-400 text-pink-800", "bg-teal-100 border-teal-400 text-teal-800", "bg-lime-100 border-lime-400 text-lime-800"];

  const pickRight = (right: string) => {
    if (status || !left) return;
    if (mode === "local") {
      if (expected.get(left) === right) {
        const next: [string, string][] = [...pairs, [left, right]];
        setValue(next);
        setLeft(null);
        if (next.length === lefts.length) onComplete?.(next);
      } else {
        setShake(right);
        onWrongTap?.();
        window.setTimeout(() => setShake(null), 400);
        setLeft(null);
      }
      return;
    }
    // imtihon: juftlarni erkin tuzish
    const next = pairs.filter((p) => p[0] !== left && p[1] !== right);
    next.push([left, right]);
    setValue(next);
    setLeft(null);
  };

  const cell = (text: string, side: 0 | 1) => {
    const index = pairIndex(side, text);
    const matched = index >= 0;
    const active = side === 0 && left === text;
    let tone = optionIdle;
    if (mode === "local" && matched) tone = "border-slate-200 bg-slate-50 text-slate-400 opacity-60 shadow-none";
    else if (mode === "remote" && matched) tone = cn(COLORS[index % COLORS.length], "shadow-none");
    if (active) tone = optionSel;
    if (shake === text) tone = cn(optionBad, "animate-[learn-shake_0.35s]");
    if (status === "wrong" && mode === "remote" && matched) tone = optionBad;
    if (status === "correct" && matched) tone = optionOk;
    return (
      <button
        key={`${side}-${text}`}
        type="button"
        disabled={Boolean(status) || (mode === "local" && matched)}
        onClick={() => {
          if (side === 0) {
            if (mode === "remote" && matched) setValue(pairs.filter((p) => p[0] !== text));
            setLeft(left === text ? null : text);
          } else {
            if (mode === "remote" && matched && !left) setValue(pairs.filter((p) => p[1] !== text));
            else pickRight(text);
          }
        }}
        className={cn(optionBase, tone, "min-h-[64px] justify-center break-words px-2 text-center text-[13px] sm:px-4 sm:text-sm")}
      >
        {text}
      </button>
    );
  };

  return (
    <div className="grid grid-cols-2 gap-2 sm:gap-3">
      <div className="grid content-start gap-2 sm:gap-3">{lefts.map((text) => cell(text, 0))}</div>
      <div className="grid content-start gap-2 sm:gap-3">{rights.map((text) => cell(text, 1))}</div>
    </div>
  );
}

// ------------------------------------------------------------------ tartiblash
function Order({ ex, value, setValue, status }: Props) {
  const { t } = useTranslation();
  const seed = ex.key ?? ex.id;
  const bank = useMemo(() => (ex.answer === undefined && ex.key ? ex.items ?? [] : shuffle(ex.items ?? [], seed)), [ex, seed]);
  const chosen = (value as string[]) ?? [];
  return (
    <div className="space-y-5">
      <div
        className={cn(
          "min-h-[140px] space-y-2 rounded-2xl border-2 border-dashed p-3",
          status === "correct" ? "border-emerald-400 bg-emerald-50/50" : status === "wrong" ? "border-red-300 bg-red-50/50" : "border-slate-300",
        )}
      >
        {chosen.length === 0 && <p className="py-10 text-center text-sm font-bold text-slate-400">{t("learn.orderHint")}</p>}
        {chosen.map((item, index) => (
          <button
            key={item}
            type="button"
            disabled={Boolean(status)}
            onClick={() => setValue(chosen.filter((x) => x !== item))}
            className={cn(optionBase, status === "correct" ? optionOk : status === "wrong" ? optionBad : optionSel, "py-2.5")}
          >
            <Key n={index + 1} />
            <span className="flex-1">{item}</span>
          </button>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        {bank.map((item) => {
          const used = chosen.includes(item);
          return (
            <button
              key={item}
              type="button"
              disabled={Boolean(status) || used}
              onClick={() => setValue([...chosen, item])}
              className={cn(
                "rounded-xl border-2 px-3.5 py-2.5 text-sm font-bold transition active:translate-y-[2px]",
                used ? "border-slate-200 bg-slate-100 text-transparent shadow-none" : "border-slate-200 bg-white text-ink-900 shadow-[0_3px_0_#e2e8f0] hover:bg-slate-50",
              )}
            >
              {item}
            </button>
          );
        })}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ bo'sh joy
function Fill({ ex, value, setValue, status }: Props) {
  const seed = ex.key ?? ex.id;
  const parts = (ex.text ?? "").split("___");
  const slots = (value as string[]) ?? [];
  const options = useMemo(() => (ex.key ? ex.options ?? [] : shuffle(ex.options ?? [], seed)), [ex, seed]);
  const place = (word: string) => {
    const index = slots.findIndex((s) => !s);
    if (index < 0) return;
    const next = [...slots];
    next[index] = word;
    setValue(next);
  };
  return (
    <div className="space-y-6">
      <p className="text-lg font-bold leading-[2.5] text-ink-900 sm:text-xl sm:leading-[2.6]">
        {parts.map((part, index) => (
          <span key={index}>
            {part}
            {index < parts.length - 1 && (
              <button
                type="button"
                disabled={Boolean(status) || !slots[index]}
                onClick={() => {
                  const next = [...slots];
                  next[index] = "";
                  setValue(next);
                }}
                className={cn(
                  "mx-1 inline-flex min-w-[80px] items-center justify-center rounded-xl border-b-4 px-2.5 py-0.5 align-middle text-base sm:min-w-[96px] sm:px-3 sm:text-lg",
                  slots[index]
                    ? status === "correct"
                      ? "border-emerald-500 bg-emerald-50 text-emerald-700"
                      : status === "wrong"
                        ? "border-red-400 bg-red-50 text-red-700"
                        : "border-brand-500 bg-brand-50 text-brand-700"
                    : "border-slate-300 bg-slate-100 text-transparent",
                )}
              >
                {slots[index] || "…"}
              </button>
            )}
          </span>
        ))}
      </p>
      <div className="flex flex-wrap gap-2">
        {options.map((word) => {
          const used = slots.filter((s) => s === word).length >= options.filter((o) => o === word).length;
          return (
            <button
              key={word}
              type="button"
              disabled={Boolean(status) || used}
              onClick={() => place(word)}
              className={cn(
                "rounded-xl border-2 px-4 py-2.5 text-base font-bold transition active:translate-y-[2px]",
                used ? "border-slate-200 bg-slate-100 text-transparent" : "border-slate-200 bg-white shadow-[0_3px_0_#e2e8f0] hover:bg-slate-50",
              )}
            >
              {word}
            </button>
          );
        })}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ yozma javob
function Input({ ex, value, setValue, status }: Props) {
  const { t } = useTranslation();
  const [hint, setHint] = useState(false);
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => ref.current?.focus(), []);
  return (
    <div className="space-y-3">
      <input
        ref={ref}
        value={String(value ?? "")}
        disabled={Boolean(status)}
        onChange={(event) => setValue(event.target.value)}
        placeholder={ex.placeholder ?? t("learn.typeAnswer")}
        className={cn(
          "w-full rounded-2xl border-2 bg-white px-4 py-4 text-lg font-bold outline-none transition focus:border-brand-500 [font-size:max(18px,1rem)]",
          status === "correct" ? "border-emerald-500 text-emerald-700" : status === "wrong" ? "border-red-400 text-red-700" : "border-slate-200",
        )}
        maxLength={200}
        autoComplete="off"
      />
      {ex.hint && !status && (
        <button type="button" onClick={() => setHint((v) => !v)} className="inline-flex items-center gap-1.5 text-sm font-bold text-amber-600">
          <Lightbulb className="h-4 w-4" />
          {hint ? ex.hint : t("learn.showHint")}
        </button>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ vaziyat tahlili
function Spot({ ex, value, setValue, status, mode }: Props) {
  const { t } = useTranslation();
  const chosen = (value as number[]) ?? [];
  const segments = ex.segments ?? [];
  const need = ex.flags ?? segments.filter((s) => s.flag).length;
  const toggle = (index: number) => {
    if (status) return;
    if (chosen.includes(index)) setValue(chosen.filter((i) => i !== index));
    else if (chosen.length < need) setValue([...chosen, index]);
  };
  const usable = (text: string) => text.trim().length > 2;
  return (
    <div className="space-y-3">
      <div className="rounded-2xl border-2 border-slate-200 bg-white p-3.5 text-base leading-[2.05] shadow-[0_4px_0_#e2e8f0] sm:p-4 sm:text-[17px] sm:leading-[2.1]">
        <p className="mb-2 flex items-center gap-2 text-xs font-black uppercase tracking-wider text-slate-400">
          <FileText className="h-4 w-4" /> {t("learn.situation")}
        </p>
        {segments.map((segment, index) => {
          const picked = chosen.includes(index);
          const flagged = mode === "local" && Boolean(segment.flag);
          let tone = picked ? "bg-brand-100 text-brand-800 ring-2 ring-brand-400" : "hover:bg-amber-50";
          if (status && flagged) tone = "bg-emerald-100 text-emerald-800 ring-2 ring-emerald-400";
          if (status && picked && !flagged && mode === "local") tone = "bg-red-100 text-red-700 ring-2 ring-red-300 line-through";
          if (status && mode === "remote" && picked) tone = status === "correct" ? "bg-emerald-100 ring-2 ring-emerald-400" : "bg-red-100 ring-2 ring-red-300";
          return usable(segment.t) ? (
            <span
              key={index}
              role="button"
              tabIndex={status ? -1 : 0}
              onClick={() => toggle(index)}
              onKeyDown={(event) => (event.key === " " || event.key === "Enter") && toggle(index)}
              className={cn("cursor-pointer rounded-md px-0.5 py-1 font-semibold transition [-webkit-tap-highlight-color:transparent]", tone)}
              title={status && flagged ? segment.flag : undefined}
            >
              {segment.t}
            </span>
          ) : (
            <span key={index}>{segment.t}</span>
          );
        })}
      </div>
      <p className="text-sm font-bold text-slate-500">
        {t("learn.spotCounter", { picked: chosen.length, need })}
      </p>
      {status && mode === "local" && (
        <ul className="space-y-1.5">
          {segments.filter((s) => s.flag).map((s) => (
            <li key={s.t} className="flex items-start gap-2 rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
              <Check className="mt-0.5 h-4 w-4 shrink-0" />
              <span>
                <b>«{s.t.trim()}»</b> — {s.flag}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Mahalliy tekshiruv yordamchisi (dars o'yinchisi uchun) */
export function checkLocal(ex: Exercise, value: ExerciseValue): boolean {
  return grade(ex, value);
}

