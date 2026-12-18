/** Maqola fayli: ko'rib chiqish (PDF) va yuklab olish. */
import { Download, Eye, FileText, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { mediaUrl } from "@/lib/utils";

export function FilePreview({ path, name }: { path: string; name?: string | null }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  const url = mediaUrl(path);
  if (!url) return null;

  const fileName = name || url.split("/").pop() || "file";
  const isPdf = /\.pdf($|\?)/i.test(url);

  return (
    <>
      <div className="surface flex flex-wrap items-center gap-3 rounded-lg p-4">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
          <FileText className="h-5 w-5" aria-hidden />
        </span>

        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold">{fileName}</span>
          <span className="block text-xs text-[rgb(var(--text-muted))]">
            {isPdf ? t("site.file.pdfHint") : t("site.file.downloadHint")}
          </span>
        </span>

        {isPdf && (
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="inline-flex h-10 items-center gap-1.5 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
          >
            <Eye className="h-4 w-4" aria-hidden />
            {t("site.file.preview")}
          </button>
        )}

        <a
          href={url}
          download={fileName}
          className="inline-flex h-10 items-center gap-1.5 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600"
        >
          <Download className="h-4 w-4" aria-hidden />
          {t("site.file.download")}
        </a>
      </div>

      {open && isPdf && (
        <div className="fixed inset-0 z-[70] flex flex-col bg-black/85 p-3 sm:p-6">
          <div className="mb-3 flex items-center justify-between gap-3 text-white">
            <p className="truncate text-sm font-semibold">{fileName}</p>
            <div className="flex shrink-0 gap-2">
              <a
                href={url}
                download={fileName}
                className="inline-flex h-9 items-center gap-1.5 rounded-md bg-white/10 px-3 text-sm hover:bg-white/20"
              >
                <Download className="h-4 w-4" aria-hidden />
                {t("site.file.download")}
              </a>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="flex h-9 w-9 items-center justify-center rounded-md bg-white/10 hover:bg-white/20"
                aria-label={t("common.close")}
              >
                <X className="h-4 w-4" aria-hidden />
              </button>
            </div>
          </div>

          <iframe src={`${url}#toolbar=1`} title={fileName} className="flex-1 rounded-lg bg-white" />
        </div>
      )}
    </>
  );
}
