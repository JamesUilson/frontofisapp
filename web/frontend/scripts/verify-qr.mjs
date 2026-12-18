/**
 * QR zanjirini tekshirish: server bergan havola → QR kod → kamera o'qishi.
 *
 * Skript QR kodni yaratadi, uni piksellarga aylantiradi va aynan
 * saytdagi kutubxona (jsQR) bilan qayta o'qiydi. Shu tariqa «QR chiqdi,
 * lekin skaner o'qimadi» degan holat oldindan aniqlanadi.
 *
 * Ishga tushirish:  node scripts/verify-qr.mjs
 */
import jsQR from "jsqr";
import QRCode from "qrcode";

const SCALE = 6;      // bitta modul necha piksel
const QUIET = 4;      // chetdagi bo'sh maydon (modul)

/** QR matritsasini jsQR kutadigan RGBA massivga aylantiradi. */
function rasterize(qr) {
  const size = qr.modules.size;
  const width = (size + QUIET * 2) * SCALE;
  const data = new Uint8ClampedArray(width * width * 4).fill(255);

  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      if (!qr.modules.get(x, y)) continue;
      for (let dy = 0; dy < SCALE; dy += 1) {
        for (let dx = 0; dx < SCALE; dx += 1) {
          const px = (x + QUIET) * SCALE + dx;
          const py = (y + QUIET) * SCALE + dy;
          const index = (py * width + px) * 4;
          data[index] = data[index + 1] = data[index + 2] = 0;
        }
      }
    }
  }
  return { data, width };
}

const cases = [
  "https://frontofis.uz/cabinet/scan?e=AB12CD34&t=9f2c1a7b3e55",
  "https://front-ofis.uz/cabinet/scan?e=XY9Z&t=00ff11aa22bb",
  "http://localhost:5173/cabinet/scan?e=TEST0001&t=abcdef123456",
];

let failed = 0;
for (const payload of cases) {
  const qr = QRCode.create(payload, { errorCorrectionLevel: "M" });
  const { data, width } = rasterize(qr);
  const decoded = jsQR(data, width, width, { inversionAttempts: "dontInvert" });

  const ok = decoded?.data === payload;
  if (!ok) failed += 1;

  const url = ok ? new URL(decoded.data) : null;
  const parsed = url ? `${url.searchParams.get("e")} / ${url.searchParams.get("t")}` : "—";
  console.log(`  ${ok ? "✅" : "❌"} ${payload}`);
  console.log(`     o'qildi: ${decoded?.data ?? "yo'q"}  →  kod/token: ${parsed}`);
}

console.log(`\nNatija: ${cases.length - failed} ta o'tdi, ${failed} ta xato`);
process.exit(failed ? 1 : 0);
