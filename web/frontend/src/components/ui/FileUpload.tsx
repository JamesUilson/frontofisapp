import { FileCheck2, Paperclip, Trash2 } from "lucide-react";
import { useRef, useState } from "react";

import { cabinetApi, errorMessage } from "@/lib/api";

interface Props {
  value: string | null;
  onChange: (path: string | null) => void;
  accept?: string;
  hint?: string;
}

export function FileUpload({ value, onChange, accept, hint }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const pick = async (file: File) => {
    setError(null);
    setProgress(0);
    try {
      const result = await cabinetApi.upload(file, setProgress);
      onChange(result.url);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setProgress(null);
    }
  };

  if (value) {
    return (
      <div className="flex items-center justify-between gap-3 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2.5">
        <span className="flex min-w-0 items-center gap-2 text-sm text-emerald-800">
          <FileCheck2 className="h-4 w-4 shrink-0" aria-hidden />
          <span className="truncate">{value.split("/").pop()}</span>
        </span>
        <button
          type="button"
          onClick={() => onChange(null)}
          className="shrink-0 text-emerald-700 hover:text-red-600"
          aria-label="Faylni olib tashlash"
        >
          <Trash2 className="h-4 w-4" aria-hidden />
        </button>
      </div>
    );
  }

  return (
    <div>
      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        disabled={progress !== null}
        className="flex w-full items-center justify-center gap-2 rounded-md border border-dashed border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))] px-3 py-4 text-sm text-[rgb(var(--text-muted))] transition-colors hover:border-brand-600 hover:text-brand-600 disabled:opacity-60"
      >
        <Paperclip className="h-4 w-4" aria-hidden />
        {progress !== null ? `Yuklanmoqda… ${progress}%` : "Fayl biriktirish"}
      </button>

      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) void pick(file);
          event.target.value = "";
        }}
      />

      {progress !== null && (
        <div className="mt-2 h-1 overflow-hidden rounded-full bg-[rgb(var(--border))]">
          <div className="h-full bg-brand-600 transition-all" style={{ width: `${progress}%` }} />
        </div>
      )}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
      {hint && !error && <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{hint}</p>}
    </div>
  );
}
