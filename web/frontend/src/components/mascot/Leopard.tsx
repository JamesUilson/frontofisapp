/**
 * «Qoplonbek» — qor qoploni maskoti (sprite-sheet animatsiya).
 *
 * Har bir animatsiya — bitta PNG varaq (`/leopard/<nom>.png`), kadr 180×188,
 * 8 ustun, 24 kadr/soniya. Bir marta o'ynaydiganlar (blink, jump, wrong,
 * surprised) tugagach `onDone` chaqiriladi — ota komponent keyingi holatni tanlaydi.
 *
 * Tavsiya etilgan holatlar (test o'yini uchun):
 *   savol — thinking · to'g'ri — happy → excited → celebrate (ketma-ket)
 *   xato — wrong → idle · kutish — idle, uzoq kutish — sleeping
 *   dars/o'qish — reading · natija — laptop · boshlash — start
 */
import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";

export type LeopardAnim =
  | "idle"
  | "blink"
  | "happy"
  | "jump"
  | "excited"
  | "wrong"
  | "angry"
  | "thinking"
  | "surprised"
  | "celebrate"
  | "reading"
  | "start"
  | "laptop"
  | "confident"
  | "sleeping"
  | "back";

const FRAME_W = 180;
const FRAME_H = 188;
const FPS = 24;

const ANIMS: Record<LeopardAnim, { frames: number; columns: number; rows: number; loop: boolean }> = {
  idle: { frames: 72, columns: 8, rows: 9, loop: true },
  blink: { frames: 30, columns: 8, rows: 4, loop: false },
  happy: { frames: 40, columns: 8, rows: 5, loop: true },
  jump: { frames: 28, columns: 8, rows: 4, loop: false },
  excited: { frames: 32, columns: 8, rows: 4, loop: true },
  wrong: { frames: 66, columns: 8, rows: 9, loop: false },
  angry: { frames: 32, columns: 8, rows: 4, loop: true },
  thinking: { frames: 72, columns: 8, rows: 9, loop: true },
  surprised: { frames: 32, columns: 8, rows: 4, loop: false },
  celebrate: { frames: 48, columns: 8, rows: 6, loop: true },
  reading: { frames: 72, columns: 8, rows: 9, loop: true },
  start: { frames: 48, columns: 8, rows: 6, loop: true },
  laptop: { frames: 72, columns: 8, rows: 9, loop: true },
  confident: { frames: 60, columns: 8, rows: 8, loop: true },
  sleeping: { frames: 96, columns: 8, rows: 12, loop: true },
  back: { frames: 60, columns: 8, rows: 8, loop: true },
};

const loaded = new Set<string>();

function sheet(anim: LeopardAnim) {
  return `/leopard/${anim}.png`;
}

/** Animatsiya varag'ini oldindan yuklab qo'yish (almashganda miltillamasin). */
export function preloadLeopard(...anims: LeopardAnim[]) {
  for (const anim of anims) {
    if (loaded.has(anim)) continue;
    const img = new Image();
    img.onload = () => loaded.add(anim);
    img.src = sheet(anim);
  }
}

function reducedMotion() {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

interface Props {
  anim?: LeopardAnim;
  /** Kenglik (px). Balandlik nisbat bo'yicha hisoblanadi. */
  size?: number;
  /** Bir marta o'ynaydigan animatsiya tugaganda */
  onDone?: () => void;
  className?: string;
  /** Ekran o'quvchilar uchun */
  label?: string;
  /** Aylantirish (o'ngga qaratish) */
  flip?: boolean;
}

/** Kadr ichidagi maskotni kattalashtirish va markazi */
const ZOOM = 1.32;
const CENTER_X = 88;

export function Leopard({ anim = "idle", size = 120, onDone, className, label, flip }: Props) {
  // Yangi varaq yuklanmaguncha eskisi ko'rinib turadi
  const [shown, setShown] = useState<LeopardAnim>(anim);
  const [frame, setFrame] = useState(0);
  const doneRef = useRef(onDone);
  doneRef.current = onDone;

  useEffect(() => {
    if (anim === shown) return;
    if (loaded.has(anim)) {
      setShown(anim);
      setFrame(0);
      return;
    }
    let alive = true;
    const img = new Image();
    img.onload = () => {
      loaded.add(anim);
      if (alive) {
        setShown(anim);
        setFrame(0);
      }
    };
    img.src = sheet(anim);
    return () => {
      alive = false;
    };
  }, [anim, shown]);

  useEffect(() => {
    const meta = ANIMS[shown];
    if (reducedMotion()) {
      setFrame(0);
      if (!meta.loop) doneRef.current?.();
      return;
    }
    let raf = 0;
    let start = performance.now();
    let last = -1;
    const tick = (now: number) => {
      const index = Math.floor(((now - start) / 1000) * FPS);
      if (!meta.loop && index >= meta.frames) {
        setFrame(meta.frames - 1);
        doneRef.current?.();
        return;
      }
      const f = index % meta.frames;
      if (f !== last) {
        last = f;
        setFrame(f);
      }
      raf = requestAnimationFrame(tick);
    };
    start = performance.now();
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [shown]);

  const meta = ANIMS[shown];
  // Kadrda maskot atrofida ko'p bo'sh joy bor (tepada ~30%, yonlarda ~20%).
  // Shuning uchun kadr kattalashtirilib, maskot tanasi qutini to'ldiradi;
  // sakrash kabi chetga chiqadigan harakatlar quti tashqarisiga ko'rinadi.
  const scale = (size / FRAME_W) * ZOOM;
  const w = size;
  const h = Math.round(FRAME_H * (size / FRAME_W));
  const fw = FRAME_W * scale;
  const fh = FRAME_H * scale;
  const x0 = (CENTER_X - FRAME_W / ZOOM / 2) * scale;
  const y0 = (FRAME_H - FRAME_H / ZOOM) * scale;
  const col = frame % meta.columns;
  const row = Math.floor(frame / meta.columns);

  return (
    <div
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      className={cn("pointer-events-none relative shrink-0 select-none", className)}
      style={{ width: w, height: h, transform: flip ? "scaleX(-1)" : undefined }}
    >
      <div
        style={{
          position: "absolute",
          left: -x0,
          top: -y0,
          width: fw,
          height: fh,
          backgroundImage: `url(${sheet(shown)})`,
          backgroundRepeat: "no-repeat",
          backgroundSize: `${meta.columns * fw}px ${meta.rows * fh}px`,
          backgroundPosition: `${-col * fw}px ${-row * fh}px`,
        }}
      />
    </div>
  );
}
