/**
 * Uch tildagi tarjima kalitlari bir xilligini tekshiradi.
 *
 *   node scripts/check-i18n.mjs
 *
 * Bir tilda bor, boshqasida yo'q kalit topilsa — xato bilan tugaydi.
 */
import { readFileSync, writeFileSync, mkdirSync, rmSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const localesDir = resolve(here, "../src/i18n/locales");
const tmpDir = resolve(here, "../node_modules/.cache/i18n-check");
mkdirSync(tmpDir, { recursive: true });

const langs = ["uz", "ru", "en"];
const keys = {};

for (const lang of langs) {
  const source = readFileSync(`${localesDir}/${lang}.ts`, "utf8");
  const body = source
    .replace(/^\s*export\s+(default\s+|const\s+\w+\s*=\s*)/m, "export default ")
    .replace(/\bas const\b/g, "");
  const file = `${tmpDir}/${lang}.mjs`;
  writeFileSync(file, body);
  const mod = await import(`file://${file}?t=${Date.now()}`);

  const flat = [];
  (function walk(node, prefix) {
    for (const [key, value] of Object.entries(node)) {
      const path = prefix ? `${prefix}.${key}` : key;
      if (value && typeof value === "object" && !Array.isArray(value)) walk(value, path);
      else flat.push(path);
    }
  })(mod.default, "");
  keys[lang] = new Set(flat);
}

let problems = 0;
for (const a of langs) {
  for (const b of langs) {
    if (a === b) continue;
    const missing = [...keys[a]].filter((key) => !keys[b].has(key));
    if (missing.length) {
      problems += missing.length;
      console.log(`❌ ${b} da yo'q (${a} da bor): ${missing.slice(0, 30).join(", ")}`);
    }
  }
}

rmSync(tmpDir, { recursive: true, force: true });
console.log(problems === 0 ? `✅ Kalitlar mos: ${keys.uz.size} ta` : `❌ ${problems} ta nomuvofiqlik`);
process.exit(problems === 0 ? 0 : 1);
