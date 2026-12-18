/**
 * 3D uslubidagi ikonkalar (SVG): har bir shakl — yorug'dan to'qqa gradient,
 * pastki «qalinlik» qatlami, yaltiroq yorug'lik va yerga tushgan soya.
 * Tashqi fayl yuklanmaydi, har qanday o'lchamda tiniq ko'rinadi.
 */
import { useId, type ReactNode } from "react";

import { cn } from "@/lib/utils";

type Tone = [light: string, base: string, dark: string];

const T: Record<string, Tone> = {
  gold: ["#fff1a8", "#f5b40b", "#b97806"],
  orange: ["#ffc477", "#ff6a1f", "#b8400c"],
  yellow: ["#fff8c4", "#ffd23a", "#d39a00"],
  blue: ["#8fc6ff", "#1f6fe0", "#123f8f"],
  navy: ["#6d8ce0", "#27408f", "#16245a"],
  red: ["#ff9c9c", "#e53935", "#9c1717"],
  green: ["#9af5b5", "#1fb257", "#0c6b31"],
  purple: ["#d2b8ff", "#7c3aed", "#4b1c99"],
  pink: ["#ffb3d6", "#e23a8a", "#97164f"],
  cyan: ["#a3f3ff", "#10a5c8", "#0b5d72"],
  slate: ["#f1f5f9", "#a9b6c8", "#66758c"],
  white: ["#ffffff", "#e9eef6", "#a7b3c6"],
  brown: ["#e7b98a", "#a86a35", "#64391a"],
};

function circle(cx: number, cy: number, r: number) {
  return `M${cx - r} ${cy}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`;
}

function starPath(cx: number, cy: number, outer: number, inner: number) {
  const pts: string[] = [];
  for (let i = 0; i < 10; i++) {
    const r = i % 2 ? inner : outer;
    const a = (Math.PI / 5) * i - Math.PI / 2;
    pts.push(`${(cx + r * Math.cos(a)).toFixed(2)} ${(cy + r * Math.sin(a)).toFixed(2)}`);
  }
  return `M${pts.join("L")}Z`;
}

const STAR = starPath(32, 31, 26, 12);

/** Bitta 3D qism: qalinlik + gradient + yaltiroqlik */
interface Part {
  d: string;
  tone: keyof typeof T;
  depth?: number;
  gloss?: boolean;
}

type IconDef = { parts: Part[]; extra?: (id: string) => ReactNode };

const ICONS: Record<string, IconDef> = {
  star: { parts: [{ d: STAR, tone: "gold", depth: 4 }] },
  flame: {
    parts: [
      { d: "M33 4C40 16 52 23 52 39C52 51 43 60 32 60C21 60 12 51 12 39C12 29 19 24 22 13C27 19 29 22 33 4Z", tone: "orange", depth: 3 },
      { d: "M32 29C37 35 42 39 42 46C42 53 37.5 57 32 57C26.5 57 22 53 22 46C22 40 27 37 32 29Z", tone: "yellow", depth: 0 },
    ],
  },
  bolt: { parts: [{ d: "M37 3L13 36H29L25 61L51 26H35Z", tone: "gold", depth: 4 }] },
  trophy: {
    parts: [
      { d: "M17 10H9V17C9 25 14 30 21 31L21 26C16.5 25 14 21.5 14 17V15H17ZM47 10H55V17C55 25 50 30 43 31L43 26C47.5 25 50 21.5 50 17V15H47Z", tone: "gold", depth: 2 },
      { d: "M16 6H48V24C48 34.5 41 41 32 41C23 41 16 34.5 16 24Z", tone: "gold", depth: 4 },
      { d: "M28 40H36V49H28Z", tone: "gold", depth: 2 },
      { d: "M18 49H46Q49 49 49 52V58H15V52Q15 49 18 49Z", tone: "brown", depth: 3 },
      { d: starPath(32, 22, 8, 3.6), tone: "white", depth: 0, gloss: false },
    ],
  },
  crown: {
    parts: [
      { d: "M8 20L21 31L32 10L43 31L56 20L50 52H14Z", tone: "gold", depth: 4 },
      { d: circle(32, 39, 5), tone: "red", depth: 1 },
      { d: circle(19, 41, 3.4), tone: "blue", depth: 1 },
      { d: circle(45, 41, 3.4), tone: "green", depth: 1 },
    ],
  },
  target: {
    parts: [
      { d: circle(32, 32, 27), tone: "red", depth: 4 },
      { d: circle(32, 32, 20), tone: "white", depth: 0, gloss: false },
      { d: circle(32, 32, 13), tone: "red", depth: 0, gloss: false },
      { d: circle(32, 32, 6), tone: "white", depth: 0 },
    ],
  },
  lock: {
    parts: [
      { d: "M19 28V20C19 12 25 6 32 6C39 6 45 12 45 20V28H39V20C39 15.5 36 12 32 12C28 12 25 15.5 25 20V28Z", tone: "slate", depth: 2 },
      { d: "M14 26H50Q55 26 55 31V53Q55 58 50 58H14Q9 58 9 53V31Q9 26 14 26Z", tone: "gold", depth: 4 },
      { d: "M32 35A4.5 4.5 0 0 1 34.5 43.3V49H29.5V43.3A4.5 4.5 0 0 1 32 35Z", tone: "brown", depth: 0, gloss: false },
    ],
  },
  medal: {
    parts: [
      { d: "M18 3H29L36 26H25Z", tone: "blue", depth: 2 },
      { d: "M46 3H35L28 26H39Z", tone: "red", depth: 2 },
      { d: circle(32, 39, 20), tone: "gold", depth: 4 },
      { d: starPath(32, 39.5, 11, 5), tone: "yellow", depth: 1 },
    ],
  },
  book: {
    parts: [
      { d: "M16 8H46Q52 8 52 14V52H20Q14 52 14 46V10Q14 8 16 8Z", tone: "blue", depth: 4 },
      { d: "M18 44H52V56H20Q14 56 14 50Q14 44 18 44Z", tone: "white", depth: 2 },
      { d: "M24 14H44V22H24Z", tone: "white", depth: 0, gloss: false },
    ],
  },
  play: {
    parts: [
      { d: circle(32, 32, 27), tone: "red", depth: 4 },
      { d: "M26 19L46 32L26 45Z", tone: "white", depth: 1 },
    ],
  },
  check: {
    parts: [
      { d: circle(32, 32, 27), tone: "green", depth: 4 },
      { d: "M17 33L22 28L28.5 34.5L42 20L47 25L28.5 44Z", tone: "white", depth: 1 },
    ],
  },
  cross: {
    parts: [
      { d: circle(32, 32, 27), tone: "red", depth: 4 },
      { d: "M21 25L25 21L32 28L39 21L43 25L36 32L43 39L39 43L32 36L25 43L21 39L28 32Z", tone: "white", depth: 1 },
    ],
  },
  landmark: {
    parts: [
      { d: "M32 4L59 19V23H5V19Z", tone: "blue", depth: 3 },
      { d: "M10 26H17V47H10ZM22 26H29V47H22ZM35 26H42V47H35ZM47 26H54V47H47Z", tone: "white", depth: 2 },
      { d: "M6 48H58V53H6ZM3 54H61V59H3Z", tone: "navy", depth: 3 },
    ],
  },
  cap: {
    parts: [
      { d: "M16 29V42C16 48 48 48 48 42V29L32 36Z", tone: "navy", depth: 3 },
      { d: "M32 9L61 22L32 35L3 22Z", tone: "purple", depth: 4 },
      { d: "M49 26H52V44H49Z", tone: "gold", depth: 1 },
      { d: circle(50.5, 46, 3.6), tone: "gold", depth: 1 },
    ],
  },
  briefcase: {
    parts: [
      { d: "M23 16V11Q23 7 27 7H37Q41 7 41 11V16H36V12H28V16Z", tone: "brown", depth: 2 },
      { d: "M10 16H54Q59 16 59 21V51Q59 56 54 56H10Q5 56 5 51V21Q5 16 10 16Z", tone: "green", depth: 4 },
      { d: "M5 30H59V35H5Z", tone: "brown", depth: 0, gloss: false },
      { d: "M27 27H37V39H27Z", tone: "gold", depth: 1 },
    ],
  },
  home: {
    parts: [
      { d: "M13 28H51V56H13Z", tone: "white", depth: 3 },
      { d: "M32 5L60 29L55 34L32 14L9 34L4 29Z", tone: "pink", depth: 4 },
      { d: "M32 50C25 45 21 41 21 36.5C21 33 23.5 30.5 26.7 30.5C29 30.5 31 31.8 32 33.8C33 31.8 35 30.5 37.3 30.5C40.5 30.5 43 33 43 36.5C43 41 39 45 32 50Z", tone: "red", depth: 1 },
    ],
  },
  shield: {
    parts: [
      { d: "M32 3L55 11V30C55 45 45 55 32 61C19 55 9 45 9 30V11Z", tone: "red", depth: 4 },
      { d: "M32 10L48 16V30C48 41 41 48.5 32 53C23 48.5 16 41 16 30V16Z", tone: "white", depth: 0, gloss: false },
      { d: "M23 32L27 28L31 32L40 22L44 26L31 40Z", tone: "red", depth: 1 },
    ],
  },
  laptop: {
    parts: [
      { d: "M12 10H52Q55 10 55 13V42H9V13Q9 10 12 10Z", tone: "slate", depth: 3 },
      { d: "M14 15H50V38H14Z", tone: "cyan", depth: 0 },
      { d: "M3 44H61L57 52H7Z", tone: "slate", depth: 3 },
    ],
  },
  ballot: {
    parts: [
      { d: "M19 4H45V30H19Z", tone: "white", depth: 2 },
      { d: "M24 17L27.5 13.5L30.5 16.5L38 9L41.5 12.5L30.5 23.5Z", tone: "green", depth: 0 },
      { d: "M8 24H56V56Q56 59 53 59H11Q8 59 8 56Z", tone: "gold", depth: 4 },
      { d: "M18 28H46V32H18Z", tone: "brown", depth: 0, gloss: false },
    ],
  },
  umbrella: {
    parts: [
      { d: "M30 30H34V52Q34 59 27.5 59Q21 59 21 52H25Q25 55 27.5 55Q30 55 30 52Z", tone: "brown", depth: 2 },
      { d: "M32 5C47 5 59 16 60 32C56 28 51 28 46 32C42 28 36 28 32 32C28 28 22 28 18 32C13 28 8 28 4 32C5 16 17 5 32 5Z", tone: "orange", depth: 4 },
    ],
  },
  clock: {
    parts: [
      { d: circle(32, 32, 27), tone: "cyan", depth: 4 },
      { d: circle(32, 32, 20), tone: "white", depth: 0, gloss: false },
      { d: "M30 15H34V31.2L43 36.4L41 39.8L30 33.4Z", tone: "navy", depth: 0, gloss: false },
      { d: circle(32, 32, 3), tone: "red", depth: 0 },
    ],
  },
  gem: {
    parts: [
      { d: "M18 8H46L60 24L32 58L4 24Z", tone: "cyan", depth: 4 },
      { d: "M4 24H60L32 58Z", tone: "blue", depth: 0, gloss: false },
    ],
  },
  rocket: {
    parts: [
      { d: "M18 40L8 46L14 32ZM46 40L56 46L50 32Z", tone: "red", depth: 2 },
      { d: "M32 3C42 11 46 23 46 34V46H18V34C18 23 22 11 32 3Z", tone: "white", depth: 4 },
      { d: circle(32, 25, 6), tone: "blue", depth: 1 },
      { d: "M24 48H40L36 60H28Z", tone: "orange", depth: 0 },
    ],
  },
};

export type Icon3DName = keyof typeof ICONS;
export const ICON3D_NAMES = Object.keys(ICONS) as Icon3DName[];

/** Kurs belgisi sifatida tanlanadigan ikonkalar (admin) */
export const COURSE_ICONS: Icon3DName[] = [
  "landmark", "cap", "briefcase", "home", "shield", "laptop", "ballot", "umbrella",
  "book", "medal", "target", "gem", "rocket", "star", "flame", "trophy",
];

/** Avvalgi emoji belgilarni 3D ikonkaga moslash */
const EMOJI: Record<string, Icon3DName> = {
  "🏛️": "landmark", "🏛": "landmark", "🎓": "cap", "💼": "briefcase", "👨‍👩‍👧": "home", "🏠": "home",
  "🛡️": "shield", "🛡": "shield", "💻": "laptop", "🗳️": "ballot", "🗳": "ballot", "🤝": "umbrella",
  "📘": "book", "📚": "book", "🏆": "trophy", "⭐": "star", "🔥": "flame", "🎯": "target", "🏅": "medal",
  "💎": "gem", "🚀": "rocket", "⚡": "bolt",
};

export function resolveIcon(icon: string | null | undefined): Icon3DName | null {
  if (!icon) return null;
  if (icon in ICONS) return icon as Icon3DName;
  return EMOJI[icon.trim()] ?? null;
}

export function Icon3D({
  name,
  size = 32,
  className,
  shadow = true,
  title,
}: {
  name: Icon3DName;
  size?: number;
  className?: string;
  shadow?: boolean;
  title?: string;
}) {
  const uid = useId().replace(/:/g, "");
  const def = ICONS[name];
  if (!def) return null;
  const tones = [...new Set(def.parts.map((p) => p.tone))];
  return (
    <svg
      viewBox="-2 -2 68 70"
      width={size}
      height={(size * 70) / 68}
      className={cn("inline-block shrink-0 align-middle", className)}
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
    >
      {title && <title>{title}</title>}
      <defs>
        {tones.map((tone) => (
          <linearGradient key={tone} id={`${uid}-${tone}`} x1="0.2" y1="0" x2="0.75" y2="1">
            <stop offset="0" stopColor={T[tone][0]} />
            <stop offset="0.55" stopColor={T[tone][1]} />
            <stop offset="1" stopColor={T[tone][1]} />
          </linearGradient>
        ))}
        <linearGradient id={`${uid}-gloss`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#fff" stopOpacity="0.55" />
          <stop offset="0.45" stopColor="#fff" stopOpacity="0.08" />
          <stop offset="0.46" stopColor="#fff" stopOpacity="0" />
        </linearGradient>
        <radialGradient id={`${uid}-shadow`}>
          <stop offset="0" stopColor="#0f172a" stopOpacity="0.28" />
          <stop offset="1" stopColor="#0f172a" stopOpacity="0" />
        </radialGradient>
      </defs>
      {shadow && <ellipse cx="32" cy="63.5" rx="24" ry="3.6" fill={`url(#${uid}-shadow)`} />}
      {def.parts.map((part, i) => {
        const depth = part.depth ?? 3;
        return (
          <g key={i}>
            {depth > 0 && <path d={part.d} fill={T[part.tone][2]} transform={`translate(0 ${depth})`} />}
            <path d={part.d} fill={`url(#${uid}-${part.tone})`} stroke={T[part.tone][2]} strokeOpacity="0.35" strokeWidth="0.8" strokeLinejoin="round" />
            {part.gloss !== false && <path d={part.d} fill={`url(#${uid}-gloss)`} />}
          </g>
        );
      })}
      {def.extra?.(uid)}
    </svg>
  );
}

/** Kurs belgisi: 3D ikonka (yoki tanilmagan bo'lsa — matn sifatida) */
export function CourseIcon({ icon, size = 32, className }: { icon: string | null | undefined; size?: number; className?: string }) {
  const name = resolveIcon(icon);
  if (name) return <Icon3D name={name} size={size} className={className} />;
  return (
    <span className={cn("inline-flex items-center justify-center leading-none", className)} style={{ fontSize: size * 0.8, width: size, height: size }} aria-hidden>
      {icon}
    </span>
  );
}
