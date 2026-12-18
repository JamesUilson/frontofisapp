import { ArrowLeft, Maximize2, RefreshCw, Users } from "lucide-react";
import QRCode from "qrcode";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { attendanceApi, errorMessage } from "@/lib/api";
import type { QrPayload } from "@/types/api";

/**
 * Tadbir QR kodi — ekranga chiqarish uchun.
 * Kod har 30 soniyada yangilanadi, shuning uchun uni suratga olib
 * boshqa joyga yuborib bo'lmaydi.
 */
export default function QrDisplayPage() {
  const { t } = useTranslation();
  const { code } = useParams();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);

  const [data, setData] = useState<QrPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [left, setLeft] = useState(30);

  // Tokenni muntazam yangilab turamiz
  useEffect(() => {
    if (!code) return;
    let stopped = false;

    const load = async () => {
      try {
        const res = await attendanceApi.qr(code);
        if (!stopped) {
          setData(res);
          setLeft(res.expires_in);
          setError(null);
        }
      } catch (err) {
        // Tadbir vaqti tugagan bo'lsa sabab aniq yoziladi
        if (!stopped) setError(errorMessage(err));
      }
    };

    void load();
    const timer = setInterval(load, 10_000);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [code]);

  // Sanoqni ko'rsatish
  useEffect(() => {
    const timer = setInterval(() => setLeft((value) => (value > 0 ? value - 1 : 0)), 1000);
    return () => clearInterval(timer);
  }, []);

  // QR kodni chizamiz
  useEffect(() => {
    if (data && canvasRef.current) {
      void QRCode.toCanvas(canvasRef.current, data.payload, {
        width: 460,
        margin: 1,
        errorCorrectionLevel: "M",
        color: { dark: "#0b2a4a", light: "#ffffff" },
      });
    }
  }, [data]);

  if (error) return <EmptyState message={error || t("events.qrError")} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/cabinet/events"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-600 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden />
          {t("events.title")}
        </Link>
        <button
          type="button"
          onClick={() => void wrapRef.current?.requestFullscreen?.()}
          className="inline-flex h-9 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600"
        >
          <Maximize2 className="h-4 w-4" aria-hidden />
          {t("events.fullscreen")}
        </button>
      </div>

      <div
        ref={wrapRef}
        className="surface flex flex-col items-center gap-5 rounded-lg bg-white p-8 text-center"
      >
        <div>
          <p className="text-sm text-[rgb(var(--text-muted))]">{t("events.scanToConfirm")}</p>
          <p className="mt-1 font-display text-3xl font-black tracking-tight">
            {t("events.eventCode")}: {code}
          </p>
        </div>

        {data ? (
          <canvas ref={canvasRef} className="h-auto w-full max-w-[460px] rounded-lg" />
        ) : (
          <Skeleton className="h-[460px] w-[460px] max-w-full" />
        )}

        <div className="flex flex-wrap items-center justify-center gap-6">
          <span className="inline-flex items-center gap-2 text-sm text-[rgb(var(--text-muted))]">
            <RefreshCw className="h-4 w-4" aria-hidden />
            {t("events.refreshIn", { seconds: left })}
          </span>
          <span className="inline-flex items-center gap-2 font-display text-xl font-extrabold">
            <Users className="h-5 w-5 text-brand-600" aria-hidden />
            {data?.checked_in ?? 0}
            <span className="text-sm font-medium text-[rgb(var(--text-muted))]">
              {t("events.checkedIn")}
            </span>
          </span>
        </div>

        <p className="max-w-md text-xs text-[rgb(var(--text-muted))]">{t("events.qrHint")}</p>
      </div>
    </div>
  );
}
