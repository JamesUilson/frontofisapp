/**
 * Bedjikni yuklab olmasdan ko'rish va darhol chop etish.
 *
 * PDF sahifa ichidagi iframe'da ochiladi va yuklangach brauzerning chop etish
 * oynasi avtomatik chiqadi. Safari PDF'ni iframe ichidan ishonchli chop
 * etmagani uchun u yerda «Chop etish» PDF'ni yangi oynada ochadi (⌘P).
 */
import { Download, ExternalLink, Loader2, Printer, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { BadgeLayoutPicker } from "@/components/admin/BadgeLayoutPicker";
import { Button } from "@/components/ui/Button";
import { blobErrorMessage, downloadBlob } from "@/lib/api";
import type { BadgeLayout } from "@/types/eventReg";

export interface BadgePrintSource {
  title: string;
  /** Fayl nomi (.pdf) — oxiriga shablon nomi qo'shiladi */
  filename: string;
  /** Tadbir sozlamasidagi standart shablon */
  layout: BadgeLayout;
  load: (layout: BadgeLayout) => Promise<Blob>;
}

const isSafari = (() => {
  if (typeof navigator === "undefined") return false;
  const ua = navigator.userAgent;
  return /Safari\//.test(ua) && !/Chrome\/|Chromium\/|CriOS\/|FxiOS\/|Edg\//.test(ua);
})();

/** Brauzer PDF'ni sahifa ichida ko'rsata oladimi (telefonlarda ko'pincha yo'q) */
const hasPdfViewer = (() => {
  if (typeof navigator === "undefined") return true;
  const flag = (navigator as Navigator & { pdfViewerEnabled?: boolean }).pdfViewerEnabled;
  return flag !== false;
})();

export function BadgePrintModal({ source, onClose }: { source: BadgePrintSource | null; onClose: () => void }) {
  const { t } = useTranslation();
  const frame = useRef<HTMLIFrameElement>(null);
  const autoPrinted = useRef(false);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [layout, setLayout] = useState<BadgeLayout>(source?.layout ?? "fold");

  // Yangi bedjik ochilganda — tadbirning standart shabloni, chop etish oynasi bir marta
  useEffect(() => {
    if (!source) return;
    autoPrinted.current = false;
    setLayout(source.layout);
  }, [source]);

  // PDF'ni yuklash (shablon almashtirilsa — qayta yuklanadi)
  useEffect(() => {
    if (!source) return;
    let alive = true;
    let objectUrl: string | null = null;
    setBlob(null);
    setUrl(null);
    setError(null);
    source
      .load(layout)
      .then((data) => {
        if (!alive) return;
        objectUrl = URL.createObjectURL(data);
        setBlob(data);
        setUrl(objectUrl);
      })
      .catch(async (err) => {
        if (alive) setError(await blobErrorMessage(err));
      });
    return () => {
      alive = false;
      // Yangi oynada ochilgan nusxa ulgurib yuklansin
      if (objectUrl) {
        const stale = objectUrl;
        window.setTimeout(() => URL.revokeObjectURL(stale), 60_000);
      }
    };
  }, [source, layout]);

  // Esc va sahifa aylanmasligi
  useEffect(() => {
    if (!source) return;
    const onEsc = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    const previous = document.body.style.overflow;
    document.addEventListener("keydown", onEsc);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onEsc);
      document.body.style.overflow = previous;
    };
  }, [source, onClose]);

  const openInTab = useCallback(() => {
    if (url) window.open(url, "_blank", "noopener");
  }, [url]);

  const print = useCallback(() => {
    if (!url) return;
    const win = frame.current?.contentWindow;
    if (isSafari || !hasPdfViewer || !win) {
      openInTab();
      return;
    }
    try {
      win.focus();
      win.print();
    } catch {
      openInTab();
    }
  }, [url, openInTab]);

  const onFrameLoad = () => {
    if (autoPrinted.current || isSafari || !url) return;
    autoPrinted.current = true;
    // PDF ko'ruvchisi to'liq chizib bo'lishi uchun qisqa kutish
    window.setTimeout(print, 450);
  };

  if (!source) return null;
  const inlineView = hasPdfViewer;

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-black/60 p-0 sm:p-4">
      <div className="absolute inset-0" onClick={onClose} aria-hidden />
      <div
        role="dialog"
        aria-modal="true"
        aria-label={source.title}
        className="relative flex h-full w-full flex-col overflow-hidden bg-[rgb(var(--surface))] shadow-pop sm:h-[94vh] sm:max-w-5xl sm:rounded-xl"
      >
        <div className="flex flex-wrap items-center gap-2 border-b border-[rgb(var(--border))] px-4 py-3">
          <Printer className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
          <h2 className="mr-auto min-w-0 flex-1 truncate font-display text-base font-bold">{source.title}</h2>
          <Button size="sm" disabled={!url} onClick={print}>
            <Printer className="h-4 w-4" aria-hidden />
            {t("eventRegAdmin.print")}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={!blob}
            onClick={() => blob && downloadBlob(blob, source.filename.replace(/\.pdf$/i, `-${layout}.pdf`))}
          >
            <Download className="h-4 w-4" aria-hidden />
            <span className="hidden sm:inline">{t("eventRegAdmin.download")}</span>
          </Button>
          <Button size="sm" variant="ghost" disabled={!url} onClick={openInTab} title={t("eventRegAdmin.openTab")}>
            <ExternalLink className="h-4 w-4" aria-hidden />
            <span className="hidden md:inline">{t("eventRegAdmin.openTab")}</span>
          </Button>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] transition-colors hover:bg-[rgb(var(--surface-muted))] hover:text-[rgb(var(--text))]"
            aria-label={t("common.close")}
          >
            <X className="h-5 w-5" aria-hidden />
          </button>
        </div>

        <div className="border-b border-[rgb(var(--border))] px-4 py-2.5">
          <BadgeLayoutPicker value={layout} onChange={setLayout} compact />
          <p className="mt-1.5 text-xs text-[rgb(var(--text-muted))]">{t(`badgeLayout.${layout}.print`)}</p>
        </div>

        {isSafari && url && (
          <p className="border-b border-[rgb(var(--border))] bg-amber-50 px-4 py-2 text-xs text-amber-800">{t("eventRegAdmin.safariPrintHint")}</p>
        )}

        <div className="relative flex-1 bg-[rgb(var(--surface-muted))]">
          {error ? (
            <div className="flex h-full items-center justify-center p-6">
              <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
            </div>
          ) : !url ? (
            <div className="flex h-full flex-col items-center justify-center gap-3 text-sm text-[rgb(var(--text-muted))]">
              <Loader2 className="h-7 w-7 animate-spin text-brand-600" aria-hidden />
              {t("eventRegAdmin.previewLoading")}
            </div>
          ) : inlineView ? (
            <iframe ref={frame} src={url} title={source.title} onLoad={onFrameLoad} className="h-full w-full border-0" />
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-4 p-6 text-center">
              <p className="max-w-sm text-sm text-[rgb(var(--text-muted))]">{t("eventRegAdmin.noPdfViewer")}</p>
              <Button onClick={openInTab}>
                <ExternalLink className="h-4 w-4" aria-hidden />
                {t("eventRegAdmin.openTab")}
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
