/**
 * «Oyning eng faol koordinatori» sertifikati — canvas'da chiziladi.
 *
 * Kabinetdagi animatsiyali oynada ham, yuklab olinadigan PNG'da ham aynan
 * shu rasm ishlatiladi. O'lcham A4 (landshaft) nisbatida: 2000 × 1414.
 *
 * Fon (hoshiya, girih naqshi, ikkala logotip) tayyor rasm sifatida
 * `/static/images/award-certificate-bg.jpg` da turadi; ustiga sarlavha, ism,
 * matn, sana, QR va tekshirish kodi chiziladi.
 */
import QRCode from "qrcode";

export const CERT_W = 2000;
export const CERT_H = 1414;

const BACKGROUND = "/static/images/award-certificate-bg.jpg";
const FONT_DIR = "/fonts/cert/";

const NAVY = "#142059";
const NAVY_SOFT = "#2b3568";
const MUTED = "#5d6281";
const GOLD = "#c49a3c";

const SANS = "CertInter, Inter, system-ui, sans-serif";
const SCRIPT = "CertScript, 'Dancing Script', cursive";

export interface AwardData {
  fullName: string;
  region: string | null;
  monthLabel: string;
  code: string;
  issuedAt: string;
}

/** Sertifikat matnlari — admin panelda tahrirlanadi (backend: AwardTemplate). */
export interface AwardTemplate {
  title: string;
  organization: string;
  category: string;
  presented: string;
  /** {month}, {name}, {region} o'rniga qiymat qo'yiladi */
  body: string;
  issued_label: string;
  verify_label: string;
  footer: string;
}

/** Avvalgi standart matn — eski e'lonlarda shu saqlangan bo'lishi mumkin */
const LEGACY_BODY =
  "{month} oyining eng faol koordinatorlari qatoriga kirgani va namunali faoliyati uchun taqdim etiladi.";

export const DEFAULT_AWARD_TEMPLATE: AwardTemplate = {
  title: "Sertifikat",
  organization: "Yoshlar Front-Ofisi",
  category: "Oyning eng faol koordinatori",
  presented: "Ushbu sertifikat",
  body:
    "{month} oyining eng faol koordinatorlari qatoridan o'rin egallaganingiz uchun taqdim etildi. " +
    "Kelgusidagi faoliyatingizda ulkan muvaffaqiyatlar, yangi zafarlar va ezgu tashabbuslaringizda " +
    "bardavom yutuqlar tilaymiz!",
  issued_label: "Berilgan sana",
  verify_label: "Tekshirish kodi",
  footer: "frontofis.uz",
};

/** Eski (saqlangan) shablonni yangi standartga moslaydi */
export function normalizeAwardTemplate(template?: Partial<AwardTemplate> | null): AwardTemplate {
  const merged = { ...DEFAULT_AWARD_TEMPLATE, ...(template ?? {}) };
  if (merged.body.trim() === LEGACY_BODY) merged.body = DEFAULT_AWARD_TEMPLATE.body;
  return merged;
}

// ------------------------------------------------------------------ ism

/** «o'g'li» / «qizi» kabi otasining ismi qo'shimchalari (apostrofsiz, kichik harfda) */
const PATRONYMIC_SUFFIXES = new Set(["ogli", "ugli", "qizi", "kizi", "ўғли", "угли", "огли", "қизи", "кизи"]);
const RU_PATRONYMIC = /(vich|vna|ovich|evich|ovna|evna|ichna|вич|вна|ична)$/i;

function bare(word: string): string {
  return word.toLowerCase().replace(/['‘’ʻʼ`´]/g, "");
}

/**
 * Sertifikatga yoziladigan ism: «Ism Otasining ismi» (familiyasiz).
 * Otasining ismi bo'lmasa — «Familiya Ism» o'zgarishsiz qoladi.
 *
 *   «Muqumjonova Shaxnozaxon Muqumjon qizi» → «Shaxnozaxon Muqumjon qizi»
 *   «Karimov Anvar Rustamovich»            → «Anvar Rustamovich»
 *   «Karimov Anvar»                         → «Karimov Anvar»
 */
export function certificateName(fullName: string): string {
  const words = fullName.trim().split(/\s+/).filter(Boolean);
  if (words.length < 3) return words.join(" ");
  const last = words[words.length - 1];
  if (PATRONYMIC_SUFFIXES.has(bare(last))) {
    // ... Ism Ota o'g'li/qizi — oxirgi uch so'z
    return words.slice(-3).join(" ");
  }
  if (RU_PATRONYMIC.test(last)) {
    // ... Ism Otchestvo — oxirgi ikki so'z
    return words.slice(-2).join(" ");
  }
  // Familiya Ism Ota — familiya tushib qoladi
  return words.slice(1).join(" ");
}

// --------------------------------------------------------------- shriftlar

const LATIN =
  "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD";
const LATIN_EXT =
  "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF";
const CYRILLIC = "U+0301,U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116";
const CYRILLIC_EXT = "U+0460-052F,U+1C80-1C8A,U+20B4,U+2DE0-2DFF,U+A640-A69F,U+FE2E-FE2F";

const SUBSETS: [string, string][] = [
  ["latin", LATIN],
  ["latin-ext", LATIN_EXT],
  ["cyrillic", CYRILLIC],
  ["cyrillic-ext", CYRILLIC_EXT],
];

let fontsReady: Promise<void> | null = null;

/** Sertifikat shriftlarini bir marta yuklaydi (o'z serverimizdan). */
function loadFonts(): Promise<void> {
  if (fontsReady) return fontsReady;
  if (typeof FontFace === "undefined" || !document.fonts) {
    fontsReady = Promise.resolve();
    return fontsReady;
  }
  const faces: FontFace[] = [];
  for (const [subset, range] of SUBSETS.slice(0, 2)) {
    faces.push(
      new FontFace("CertScript", `url(${FONT_DIR}dancing-script-${subset}-700-normal.woff2) format("woff2")`, {
        weight: "700",
        unicodeRange: range,
      }),
    );
  }
  for (const [weight, style] of [
    ["500", "normal"],
    ["600", "normal"],
    ["700", "normal"],
    ["600", "italic"],
  ] as const) {
    for (const [subset, range] of SUBSETS) {
      faces.push(
        new FontFace("CertInter", `url(${FONT_DIR}inter-${subset}-${weight}-${style}.woff2) format("woff2")`, {
          weight,
          style,
          unicodeRange: range,
        }),
      );
    }
  }
  fontsReady = Promise.all(
    faces.map((face) =>
      face
        .load()
        .then((loaded) => {
          document.fonts.add(loaded);
        })
        .catch(() => undefined),
    ),
  ).then(() => undefined);
  return fontsReady;
}

// ------------------------------------------------------------- yordamchi

function fill(text: string, data: AwardData): string {
  return text
    .split("{month}").join(data.monthLabel)
    .split("{name}").join(certificateName(data.fullName))
    .split("{region}").join(data.region ?? "");
}

function loadImage(src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => resolve(null);
    image.src = src;
  });
}

/** Shrift o'lchamini matn kenglikka sig'guncha kichraytiradi; tanlangan o'lchamni qaytaradi */
function fitFont(ctx: CanvasRenderingContext2D, text: string, font: (size: number) => string, size: number, maxWidth: number, min = 20): number {
  let current = size;
  ctx.font = font(current);
  while (current > min && ctx.measureText(text).width > maxWidth) {
    current -= 2;
    ctx.font = font(current);
  }
  return current;
}

/** Matnni bir necha qatorga bo'ladi */
function wrap(ctx: CanvasRenderingContext2D, text: string, maxWidth: number): string[] {
  const lines: string[] = [];
  for (const paragraph of text.split(/\n+/)) {
    let line = "";
    for (const word of paragraph.split(/\s+/).filter(Boolean)) {
      const next = line ? `${line} ${word}` : word;
      if (ctx.measureText(next).width > maxWidth && line) {
        lines.push(line);
        line = word;
      } else {
        line = next;
      }
    }
    if (line) lines.push(line);
  }
  return lines;
}

/** Harflar orasini kengaytirib, markazga tekislab yozadi */
function drawTracked(ctx: CanvasRenderingContext2D, text: string, centerX: number, y: number, tracking: number) {
  const chars = Array.from(text);
  const widths = chars.map((char) => ctx.measureText(char).width);
  const total = widths.reduce((sum, width) => sum + width, 0) + tracking * (chars.length - 1);
  let x = centerX - total / 2;
  const align = ctx.textAlign;
  ctx.textAlign = "left";
  chars.forEach((char, index) => {
    ctx.fillText(char, x, y);
    x += widths[index] + tracking;
  });
  ctx.textAlign = align;
}

/** Fon rasmi topilmasa — oddiy hoshiya chiziladi */
function drawFallbackFrame(ctx: CanvasRenderingContext2D) {
  const background = ctx.createLinearGradient(0, 0, CERT_W, CERT_H);
  background.addColorStop(0, "#fffdf7");
  background.addColorStop(1, "#f6efdf");
  ctx.fillStyle = background;
  ctx.fillRect(0, 0, CERT_W, CERT_H);
  ctx.strokeStyle = NAVY;
  ctx.lineWidth = 26;
  ctx.strokeRect(40, 40, CERT_W - 80, CERT_H - 80);
  ctx.strokeStyle = GOLD;
  ctx.lineWidth = 4;
  ctx.strokeRect(78, 78, CERT_W - 156, CERT_H - 156);
  ctx.lineWidth = 1.5;
  ctx.strokeRect(92, 92, CERT_W - 184, CERT_H - 184);
}

// ------------------------------------------------------------------ chizish

/** Sertifikatni chizadi va canvas'ni qaytaradi. */
export async function renderAwardCertificate(
  data: AwardData,
  rawTemplate: AwardTemplate = DEFAULT_AWARD_TEMPLATE,
): Promise<HTMLCanvasElement> {
  const template = normalizeAwardTemplate(rawTemplate);
  const [background] = await Promise.all([loadImage(BACKGROUND), loadFonts()]);

  const canvas = document.createElement("canvas");
  canvas.width = CERT_W;
  canvas.height = CERT_H;
  const ctx = canvas.getContext("2d");
  if (!ctx) return canvas;

  if (background) ctx.drawImage(background, 0, 0, CERT_W, CERT_H);
  else drawFallbackFrame(ctx);

  const cx = CERT_W / 2;
  ctx.textAlign = "center";
  ctx.textBaseline = "alphabetic";

  // -------------------------------------------------------- SERTIFIKAT
  const title = template.title.trim().toUpperCase();
  ctx.fillStyle = NAVY;
  const titleSize = fitFont(ctx, title, (size) => `700 ${size}px ${SANS}`, 121, 1250, 60);
  drawTracked(ctx, title, cx, 459, titleSize * 0.02);

  // Oltin ingichka chiziq
  const lineGradient = ctx.createLinearGradient(cx - 320, 0, cx + 320, 0);
  lineGradient.addColorStop(0, "rgba(196,154,60,0)");
  lineGradient.addColorStop(0.2, "rgba(196,154,60,0.85)");
  lineGradient.addColorStop(0.5, "#b8862a");
  lineGradient.addColorStop(0.8, "rgba(196,154,60,0.85)");
  lineGradient.addColorStop(1, "rgba(196,154,60,0)");
  ctx.fillStyle = lineGradient;
  ctx.fillRect(cx - 320, 489, 640, 3);

  // «Ushbu sertifikat»
  if (template.presented.trim()) {
    ctx.fillStyle = MUTED;
    fitFont(ctx, template.presented, (size) => `600 ${size}px ${SANS}`, 32, 1000);
    ctx.fillText(template.presented, cx, 538);
  }

  // ----------------------------------------------------------------- ism
  const name = certificateName(data.fullName);
  const cyrillic = /[Ѐ-ӿ]/.test(name);
  const nameFont = (size: number) => (cyrillic ? `italic 600 ${Math.round(size * 0.82)}px ${SANS}` : `700 ${size}px ${SCRIPT}`);
  const nameSize = fitFont(ctx, name, nameFont, 116, 1340, 48);
  const baseline = 668 - Math.max(0, (116 - nameSize) * 0.25);
  const top = baseline - nameSize * 0.72;
  const bottom = baseline + nameSize * 0.32;
  const nameGradient = ctx.createLinearGradient(0, top, 0, bottom);
  nameGradient.addColorStop(0, "#c9a227");
  nameGradient.addColorStop(0.55, "#dc9a22");
  nameGradient.addColorStop(1, "#f07f22");
  ctx.save();
  ctx.shadowColor = "rgba(90, 60, 20, 0.42)";
  ctx.shadowOffsetX = 3;
  ctx.shadowOffsetY = 5;
  ctx.shadowBlur = 6;
  ctx.fillStyle = nameGradient;
  ctx.fillText(name, cx, baseline);
  ctx.restore();
  // Harflarni biroz qalinlashtirish (soyasiz)
  ctx.strokeStyle = nameGradient;
  ctx.lineWidth = Math.max(1.5, nameSize * 0.028);
  ctx.lineJoin = "round";
  ctx.strokeText(name, cx, baseline);

  // --------------------------------------------------------------- matn
  ctx.fillStyle = MUTED;
  ctx.font = `italic 600 35px ${SANS}`;
  let bodyLines = wrap(ctx, fill(template.body, data), 1270);
  let lineHeight = 50.5;
  if (bodyLines.length > 4) {
    ctx.font = `italic 600 29px ${SANS}`;
    bodyLines = wrap(ctx, fill(template.body, data), 1300).slice(0, 6);
    lineHeight = 43;
  }
  const bodyCenter = 831;
  const firstLine = bodyCenter - ((bodyLines.length - 1) * lineHeight) / 2 + 12;
  bodyLines.forEach((line, index) => ctx.fillText(line, cx, firstLine + index * lineHeight));

  // ------------------------------------- pastki qator: sana | QR | kod
  const labelY = 1080;
  const valueY = 1140;

  // Chap: berilgan sana
  const leftX = 455;
  ctx.fillStyle = MUTED;
  fitFont(ctx, template.issued_label, (size) => `600 ${size}px ${SANS}`, 36, 360);
  ctx.fillText(template.issued_label, leftX, labelY);
  ctx.fillStyle = NAVY_SOFT;
  fitFont(ctx, data.issuedAt, (size) => `600 ${size}px ${SANS}`, 45, 360);
  ctx.fillText(data.issuedAt, leftX, valueY);

  // O'ng: tekshirish kodi
  const rightX = 1514;
  ctx.fillStyle = MUTED;
  fitFont(ctx, template.verify_label, (size) => `600 ${size}px ${SANS}`, 36, 360);
  ctx.fillText(template.verify_label, rightX, labelY);
  ctx.fillStyle = NAVY_SOFT;
  fitFont(ctx, data.code, (size) => `600 ${size}px ${SANS}`, 43, 360);
  ctx.fillText(data.code, rightX, valueY);

  // O'rta: QR va sayt manzili
  const qrSize = 228;
  const qrX = cx + 2 - qrSize / 2;
  const qrY = 989;
  const verifyUrl = `${window.location.origin}/verify/${data.code}`;
  try {
    const qrUrl = await QRCode.toDataURL(verifyUrl, {
      width: 404,
      margin: 0,
      errorCorrectionLevel: "M",
      color: { dark: NAVY, light: "#ffffff" },
    });
    const qr = await loadImage(qrUrl);
    if (qr) {
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(qrX, qrY, qrSize, qrSize);
      ctx.drawImage(qr, qrX + 13, qrY + 13, qrSize - 26, qrSize - 26);
    }
  } catch {
    /* QR chizilmasa ham sertifikat chiqadi */
  }
  if (template.footer.trim()) {
    ctx.fillStyle = MUTED;
    fitFont(ctx, template.footer, (size) => `600 ${size}px ${SANS}`, 32, 420);
    ctx.fillText(template.footer, qrX + qrSize / 2, 1262);
  }

  return canvas;
}
