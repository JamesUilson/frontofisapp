/** Ulashish — Telegram, Facebook, X va havolani nusxalash. */
import { Check, Copy, Facebook, Send, Share2, X as XIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";

interface Props {
  title?: string | null;
  url?: string;
  className?: string;
}

/** Clipboard API mavjud bo'lmasa ham ishlaydigan nusxalash. */
async function copyToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    /* quyidagi zaxira usulga o'tamiz */
  }

  try {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const done = document.execCommand("copy");
    document.body.removeChild(area);
    return done;
  } catch {
    return false;
  }
}

export function ShareButton({ title, url, className }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  const link = url ?? (typeof window !== "undefined" ? window.location.href : "");
  const text = title ?? document.title;

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  useEffect(() => {
    if (!copied) return;
    const timer = window.setTimeout(() => setCopied(false), 2000);
    return () => window.clearTimeout(timer);
  }, [copied]);

  const share = async () => {
    // Telefonlarda tizimning o'z ulashish oynasini ochamiz
    if (navigator.share) {
      try {
        await navigator.share({ title: text, url: link });
        return;
      } catch {
        /* foydalanuvchi bekor qildi — menyuni ochamiz */
      }
    }
    setOpen((value) => !value);
  };

  const targets = [
    {
      key: "telegram",
      label: "Telegram",
      icon: Send,
      href: `https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(text)}`,
    },
    {
      key: "facebook",
      label: "Facebook",
      icon: Facebook,
      href: `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(link)}`,
    },
    {
      key: "x",
      label: "X",
      icon: XIcon,
      href: `https://twitter.com/intent/tweet?url=${encodeURIComponent(link)}&text=${encodeURIComponent(text)}`,
    },
  ];

  return (
    <div ref={ref} className={cn("relative inline-block", className)}>
      <button
        type="button"
        onClick={() => void share()}
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm font-medium transition-colors",
          copied
            ? "border-emerald-200 bg-emerald-50 text-emerald-700"
            : "border-[rgb(var(--border))] text-[rgb(var(--text-muted))] hover:border-brand-600 hover:text-brand-600",
        )}
        aria-haspopup="menu"
        aria-expanded={open}
      >
        {copied ? <Check className="h-4 w-4" aria-hidden /> : <Share2 className="h-4 w-4" aria-hidden />}
        {copied ? t("site.share.copied") : t("site.share.button")}
      </button>

      {open && (
        <div
          role="menu"
          className="absolute left-0 z-50 mt-2 w-52 overflow-hidden rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--surface))] py-1 shadow-pop"
        >
          {targets.map(({ key, label, icon: Icon, href }) => (
            <a
              key={key}
              href={href}
              target="_blank"
              rel="noreferrer noopener"
              onClick={() => setOpen(false)}
              className="flex items-center gap-2.5 px-3 py-2.5 text-sm transition-colors hover:bg-brand-50 hover:text-brand-700"
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden />
              {label}
            </a>
          ))}

          <button
            type="button"
            onClick={async () => {
              const done = await copyToClipboard(link);
              setCopied(done);
              setOpen(false);
            }}
            className="flex w-full items-center gap-2.5 border-t border-[rgb(var(--border))] px-3 py-2.5 text-left text-sm transition-colors hover:bg-brand-50 hover:text-brand-700"
          >
            <Copy className="h-4 w-4 shrink-0" aria-hidden />
            {t("site.share.copy")}
          </button>
        </div>
      )}
    </div>
  );
}
