/**
 * «Oyning eng faol koordinatorlari» e'loni — canvas'da chiziladigan shablon.
 *
 * Muharrirda ko'rinadigan rasm va yuklab olinadigan PNG aynan bitta
 * funksiya (`drawPoster`) bilan chiziladi, shuning uchun ekrandagi holat
 * bilan fayl o'rtasida farq bo'lmaydi.
 *
 * Barcha o'lchamlar shablonning haqiqiy pikselida (2000 × 1125).
 */

export const POSTER_W = 2000;
export const POSTER_H = 1125;

/** Ustunlar markazi (5 ta) */
export const COLUMNS = [317, 658, 999, 1340, 1681];

/** Qatorlar: aylana markazi, ism va hudud qatorlari (matn o'rtasi) */
export const ROWS = [
  { cy: 397, name: 556, line1: 609, line2: 636 },
  { cy: 817, name: 977, line1: 1030, line2: 1057 },
];

/** Aylana radiusi va hoshiya qalinligi */
export const RADIUS = 113;
export const RING = 7;

/** Matn kengligi chegarasi (qo'shni ustunga o'tib ketmasligi uchun) */
export const TEXT_MAX = 316;

/** Sarlavha maydoni */
export const TITLE_BOX = { x: 740, y: 40, w: 1110, h: 205 };

export const RING_COLORS = ["#5ac48d", "#d6b25e", "#ffffff", "#4aa3df"];

export interface PosterSlot {
  userId: string | null;
  name: string;
  line1: string;
  line2: string;
  /** Joriy rasm (profil rasmi yoki yuklangan) */
  photo: string | null;
  /** Reytingdan kelgan asl profil rasmi */
  originalPhoto: string | null;
  zoom: number;
  /** Aylana markaziga to'g'ri keladigan rasm nuqtasi (0..1) */
  fx: number;
  fy: number;
}

export interface PosterDraft {
  month: string;
  title1: string;
  title2: string;
  ring: string;
  slots: PosterSlot[];
}

export function slotCenter(index: number): { cx: number; cy: number; row: (typeof ROWS)[number] } {
  const row = ROWS[index < 5 ? 0 : 1];
  return { cx: COLUMNS[index % 5], cy: row.cy, row };
}

/** Rasm aylanani to'liq qoplashi uchun joylashuv (fx/fy chegaralangan holda). */
export function photoPlacement(
  image: { width: number; height: number },
  slot: Pick<PosterSlot, "zoom" | "fx" | "fy">,
  cx: number,
  cy: number,
  radius = RADIUS - RING / 2,
) {
  const size = radius * 2;
  const scale = Math.max(size / image.width, size / image.height) * Math.max(1, slot.zoom);
  const dw = image.width * scale;
  const dh = image.height * scale;
  const fx = clamp(slot.fx, radius / dw, 1 - radius / dw);
  const fy = clamp(slot.fy, radius / dh, 1 - radius / dh);
  return { dx: cx - fx * dw, dy: cy - fy * dh, dw, dh, fx, fy };
}

export function clamp(value: number, min: number, max: number): number {
  if (min > max) return 0.5;
  return Math.min(max, Math.max(min, value));
}

/** Matnni berilgan kenglikka sig'diradi — kerak bo'lsa shriftni kichraytiradi. */
function fitFont(
  ctx: CanvasRenderingContext2D,
  text: string,
  weight: number,
  size: number,
  family: string,
  maxWidth: number,
  minSize = Math.round(size * 0.6),
): void {
  let current = size;
  ctx.font = `${weight} ${current}px ${family}`;
  while (current > minSize && ctx.measureText(text).width > maxWidth) {
    current -= 1;
    ctx.font = `${weight} ${current}px ${family}`;
  }
}

const DISPLAY = "Manrope, Inter, system-ui, sans-serif";
const BODY = "Inter, Manrope, system-ui, sans-serif";

/** Rasmsiz joy uchun neytral siluet */
function drawPlaceholder(ctx: CanvasRenderingContext2D, cx: number, cy: number, radius: number) {
  const gradient = ctx.createLinearGradient(cx, cy - radius, cx, cy + radius);
  gradient.addColorStop(0, "#e3f1fb");
  gradient.addColorStop(1, "#b9d9f0");
  ctx.fillStyle = gradient;
  ctx.fillRect(cx - radius, cy - radius, radius * 2, radius * 2);

  ctx.fillStyle = "#8db4d3";
  ctx.beginPath();
  ctx.arc(cx, cy - radius * 0.2, radius * 0.3, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.ellipse(cx, cy + radius * 0.72, radius * 0.62, radius * 0.5, 0, Math.PI, 0);
  ctx.fill();
}

export interface PosterAssets {
  /** Kichraytirilgan logotip (canvas yoki rasm) */
  logo: CanvasImageSource | null;
  /** Yuklangan rasmlar: manzil → rasm */
  photos: Map<string, HTMLImageElement>;
}

/** Butun shablonni chizadi. */
export function drawPoster(ctx: CanvasRenderingContext2D, draft: PosterDraft, assets: PosterAssets): void {
  const W = POSTER_W;
  const H = POSTER_H;
  ctx.save();
  ctx.clearRect(0, 0, W, H);

  // ----------------------------------------------------------- fon
  const background = ctx.createLinearGradient(0, H, W, 0);
  background.addColorStop(0, "#0e1846");
  background.addColorStop(0.55, "#17256a");
  background.addColorStop(1, "#24387f");
  ctx.fillStyle = background;
  ctx.fillRect(0, 0, W, H);

  // O'ng tomondagi nozik to'lqinsimon chiziqlar
  ctx.lineWidth = 2;
  for (let index = 0; index < 22; index += 1) {
    ctx.strokeStyle = `rgba(255,255,255,${0.035 + (index % 3) * 0.008})`;
    ctx.beginPath();
    const offset = index * 38;
    ctx.moveTo(900 + offset * 0.4, -20);
    ctx.bezierCurveTo(1400 + offset * 0.3, 260 + offset * 0.2, 1500 + offset, 620, W + 40, 520 + offset);
    ctx.stroke();
  }

  // Katta, xira qo'l izi (logotip)
  if (assets.logo) {
    ctx.save();
    ctx.globalAlpha = 0.13;
    ctx.translate(560, 640);
    ctx.rotate(-0.16);
    ctx.drawImage(assets.logo, -470, -470, 940, 940);
    ctx.restore();
  }

  // Fon yozuvi
  ctx.fillStyle = "rgba(255,255,255,0.075)";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = `800 236px ${DISPLAY}`;
  ctx.fillText("YOSHLAR", 1255, 290);
  ctx.fillText("FRONT", 1395, 565);
  ctx.fillText("OFISI", 1480, 850);

  // ----------------------------------------------------- logotip bloki
  if (assets.logo) {
    ctx.drawImage(assets.logo, 140, 72, 168, 168);
  }
  ctx.fillStyle = "#ffffff";
  ctx.textAlign = "right";
  // Matn logotipga tegib ketmasligi uchun kenglik chegaralanadi
  fitFont(ctx, "YOSHLAR", 800, 50, DISPLAY, 225, 36);
  ctx.fillText("YOSHLAR", 545, 96);
  ctx.fillText("FRONT", 545, 156);
  ctx.fillText("OFISI", 545, 216);

  // ----------------------------------------------------------- sarlavha
  ctx.textAlign = "center";
  const titleX = TITLE_BOX.x + TITLE_BOX.w / 2;
  for (const [text, y] of [
    [draft.title1, 95],
    [draft.title2, 200],
  ] as const) {
    fitFont(ctx, text, 800, 84, DISPLAY, TITLE_BOX.w, 40);
    ctx.fillStyle = "#f4f6fb";
    ctx.fillText(text, titleX, y);
  }

  // Ajratuvchi chiziqlar
  ctx.strokeStyle = "rgba(255,255,255,0.32)";
  ctx.lineWidth = 2;
  for (const y of [262, 697]) {
    ctx.beginPath();
    ctx.moveTo(112, y);
    ctx.lineTo(1888, y);
    ctx.stroke();
  }

  // ---------------------------------------------------- koordinatorlar
  draft.slots.forEach((slot, index) => {
    const { cx, cy, row } = slotCenter(index);
    const inner = RADIUS - RING / 2;

    // Yengil soya
    ctx.save();
    ctx.shadowColor = "rgba(0,0,0,0.35)";
    ctx.shadowBlur = 28;
    ctx.shadowOffsetY = 10;
    ctx.fillStyle = draft.ring;
    ctx.beginPath();
    ctx.arc(cx, cy, RADIUS + RING / 2, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    // Rasm
    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, inner, 0, Math.PI * 2);
    ctx.clip();
    const image = slot.photo ? assets.photos.get(slot.photo) : undefined;
    if (image && image.complete && image.naturalWidth > 0) {
      const place = photoPlacement(
        { width: image.naturalWidth, height: image.naturalHeight },
        slot,
        cx,
        cy,
      );
      ctx.drawImage(image, place.dx, place.dy, place.dw, place.dh);
    } else {
      drawPlaceholder(ctx, cx, cy, inner);
    }
    ctx.restore();

    // Hoshiya
    ctx.strokeStyle = draft.ring;
    ctx.lineWidth = RING;
    ctx.beginPath();
    ctx.arc(cx, cy, RADIUS, 0, Math.PI * 2);
    ctx.stroke();

    // Ism
    ctx.fillStyle = "#ffffff";
    ctx.textAlign = "center";
    fitFont(ctx, slot.name, 800, 31, DISPLAY, TEXT_MAX, 20);
    ctx.fillText(slot.name, cx, row.name);

    // Hudud (ikki qator)
    ctx.fillStyle = "rgba(255,255,255,0.9)";
    fitFont(ctx, slot.line1, 500, 23, BODY, TEXT_MAX, 15);
    ctx.fillText(slot.line1, cx, row.line1);
    fitFont(ctx, slot.line2, 500, 23, BODY, TEXT_MAX, 15);
    ctx.fillText(slot.line2, cx, row.line2);
  });

  ctx.restore();
}

/** Juda katta logotipni bir marta kichraytirib oladi (chizish tezligi uchun). */
export function downscale(image: HTMLImageElement, size = 480): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    const scale = Math.min(size / image.naturalWidth, size / image.naturalHeight);
    const w = image.naturalWidth * scale;
    const h = image.naturalHeight * scale;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(image, (size - w) / 2, (size - h) / 2, w, h);
  }
  return canvas;
}

/** «Familiya Ism Otasining ismi» → «Familiya Ism» */
export function shortName(fullName: string): string {
  return fullName.trim().split(/\s+/).slice(0, 2).join(" ");
}

/** «ʻ» va «ʼ» belgilarini shriftlarda bor «‘» va «’» ga almashtiradi. */
export function normalizeApostrophes(text: string): string {
  return text.replace(/\u02BB/g, "\u2018").replace(/\u02BC/g, "\u2019");
}
