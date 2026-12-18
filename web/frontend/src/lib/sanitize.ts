/**
 * CMS dan kelgan HTML'ni sahifaga qo'yishdan oldin tozalash (XSS himoyasi).
 *
 * Kontent paneldan kiritilgan matn (yangilik, sahifa, rahbar haqida) to'g'ridan-
 * to'g'ri `dangerouslySetInnerHTML` ga berilardi. Hisob o'g'irlansa yoki matnga
 * begona kod qo'shilsa, u har bir tashrifchida ishga tushib, tokenni olib ketishi
 * mumkin edi. Bu yerda brauzerning o'z DOMParser'i bilan xavfli teg va
 * atributlar olib tashlanadi; oddiy formatlash (jadval, rasm, havola, stil)
 * saqlanadi.
 */

const BLOCKED_TAGS = new Set([
  "script",
  "noscript",
  "object",
  "embed",
  "applet",
  "base",
  "meta",
  "link",
  "frame",
  "frameset",
  "form",
  "input",
  "button",
  "textarea",
  "select",
  "template",
  "svg",
  "math",
]);

/** Faqat shu manzillardan video ramka (iframe) qo'yish mumkin */
const IFRAME_HOSTS = [
  "www.youtube-nocookie.com",
  "www.youtube.com",
  "youtube.com",
  "player.vimeo.com",
];

const URL_ATTRS = new Set(["href", "src", "xlink:href", "action", "formaction", "poster", "background"]);

function safeUrl(value: string, attr: string, tag: string): boolean {
  const compact = value.replace(/[\u0000- ]/g, "").toLowerCase();
  if (compact.startsWith("javascript:") || compact.startsWith("vbscript:")) return false;
  if (compact.startsWith("data:")) {
    // Faqat rasm uchun data: (base64 rasm) ruxsat
    return tag === "img" && attr === "src" && compact.startsWith("data:image/") && !compact.startsWith("data:image/svg");
  }
  return true;
}

function allowedIframe(el: Element): boolean {
  const src = el.getAttribute("src") || "";
  try {
    const url = new URL(src, window.location.origin);
    return url.protocol === "https:" && IFRAME_HOSTS.includes(url.hostname);
  } catch {
    return false;
  }
}

function clean(node: Element): void {
  for (const child of Array.from(node.children)) {
    const tag = child.tagName.toLowerCase();
    if (BLOCKED_TAGS.has(tag) || (tag === "iframe" && !allowedIframe(child))) {
      child.remove();
      continue;
    }
    for (const attr of Array.from(child.attributes)) {
      const name = attr.name.toLowerCase();
      if (name.startsWith("on") || name === "srcdoc" || name === "formaction") {
        child.removeAttribute(attr.name);
      } else if (URL_ATTRS.has(name) && !safeUrl(attr.value, name, tag)) {
        child.removeAttribute(attr.name);
      }
    }
    if (tag === "a" && child.getAttribute("target") === "_blank") {
      child.setAttribute("rel", "noopener noreferrer");
    }
    if (tag === "iframe") {
      child.setAttribute("sandbox", "allow-scripts allow-same-origin allow-presentation allow-popups");
    }
    clean(child);
  }
}

export function sanitizeHtml(html: string | null | undefined): string {
  if (!html) return "";
  if (typeof window === "undefined" || typeof DOMParser === "undefined") return "";
  const doc = new DOMParser().parseFromString(`<body>${html}</body>`, "text/html");
  clean(doc.body);
  return doc.body.innerHTML;
}
