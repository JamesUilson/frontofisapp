import { useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, Camera, CheckCircle2, ImageIcon, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { Skeleton } from "@/components/ui/Skeleton";
import { usePhoto } from "@/hooks/useCabinet";
import { cabinetApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

/** 3×4 rasm: namuna, talablar va yuklash. Guvohnomadagi rasm shu yerdan olinadi. */
export function PhotoUpload() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const { data, isLoading, refetch } = usePhoto();
  const fileRef = useRef<HTMLInputElement>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  const upload = async (file: File) => {
    setError(null);
    setDone(false);
    setBusy(true);
    try {
      await cabinetApi.uploadPhoto(file);
      await refetch();
      queryClient.invalidateQueries({ queryKey: ["bot-profile"] });
      setDone(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setBusy(true);
    try {
      await cabinetApi.deletePhoto();
      await refetch();
    } finally {
      setBusy(false);
    }
  };

  if (isLoading) return <Skeleton className="h-72" />;

  return (
    <section className="surface rounded-lg p-5">
      <h2 className="mb-1 flex items-center gap-2 font-display text-base font-bold">
        <Camera className="h-5 w-5 text-brand-600" aria-hidden />
        {t("photo.title")}
      </h2>
      <p className="mb-4 text-sm text-[rgb(var(--text-muted))]">{t("photo.subtitle")}</p>

      {error && <p className="mb-4 rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}
      {done && (
        <p className="mb-4 flex items-center gap-2 rounded bg-emerald-50 p-3 text-sm text-emerald-700">
          <CheckCircle2 className="h-4 w-4" aria-hidden />
          {data?.on_card ? t("photo.savedOnCard") : t("photo.saved")}
        </p>
      )}

      <div className="grid gap-5 sm:grid-cols-[auto,auto,1fr]">
        {/* Joriy rasm */}
        <div className="text-center">
          <p className="mb-2 text-xs font-medium text-[rgb(var(--text-muted))]">{t("photo.current")}</p>
          <div className="mx-auto flex h-[200px] w-[150px] items-center justify-center overflow-hidden rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))]">
            {data?.url ? (
              <img src={data.url} alt="" className="h-full w-full object-cover" />
            ) : (
              <ImageIcon className="h-8 w-8 text-[rgb(var(--text-muted))]" aria-hidden />
            )}
          </div>
          {data?.on_card && (
            <p className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
              <BadgeCheck className="h-3.5 w-3.5" aria-hidden />
              {t("photo.usedOnCard")}
            </p>
          )}
        </div>

        {/* Namuna */}
        <div className="text-center">
          <p className="mb-2 text-xs font-medium text-[rgb(var(--text-muted))]">{t("photo.sample")}</p>
          <a href={data?.sample_url} target="_blank" rel="noreferrer noopener" className="block">
            <img
              src={data?.sample_url}
              alt={t("photo.sample")}
              className="mx-auto h-[200px] w-[150px] rounded-md border border-[rgb(var(--border))] object-cover"
            />
          </a>
        </div>

        {/* Talablar */}
        <div>
          <p className="mb-2 text-xs font-medium text-[rgb(var(--text-muted))]">{t("photo.requirements")}</p>
          <ul className="space-y-1.5">
            {(data?.requirements ?? []).map((item) => (
              <li key={item} className="flex items-start gap-2 text-sm">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-600" aria-hidden />
                {item}
              </li>
            ))}
          </ul>

          <div className="mt-4 flex flex-wrap gap-2">
            <input
              ref={fileRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) void upload(file);
                event.target.value = "";
              }}
            />
            <button
              type="button"
              disabled={busy}
              onClick={() => fileRef.current?.click()}
              className={cn(
                "inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700",
                busy && "opacity-60",
              )}
            >
              <Upload className="h-4 w-4" aria-hidden />
              {data?.url ? t("photo.replace") : t("photo.upload")}
            </button>
            {data?.url && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void remove()}
                className="inline-flex h-11 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium transition-colors hover:border-rose-500 hover:text-rose-600"
              >
                <Trash2 className="h-4 w-4" aria-hidden />
                {t("common.delete")}
              </button>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
