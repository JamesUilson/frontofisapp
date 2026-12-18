import jsQR from "jsqr";
import {
  Award,
  Camera,
  CameraOff,
  CheckCircle2,
  Download,
  KeyRound,
  QrCode,
  XCircle,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";

import { inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { useMyAttendance } from "@/hooks/useCabinet";
import { attendanceApi, errorMessage } from "@/lib/api";
import { cn, mediaUrl } from "@/lib/utils";
import type { JoinResult } from "@/types/cabinet";

type Result = { ok: boolean; text: string } | null;

/** QR ichidagi havoladan tadbir kodi va tokenini ajratib oladi. */
function parsePayload(raw: string): { code: string; token: string } | null {
  const value = raw.trim();
  try {
    const url = new URL(value);
    const code = url.searchParams.get("e");
    const token = url.searchParams.get("t");
    if (code && token) return { code, token };
  } catch {
    /* havola emas — quyida boshqa ko'rinishlarni tekshiramiz */
  }
  const match = value.match(/^([A-Z0-9]{4,16})[:|\s]+([a-f0-9]{8,32})$/i);
  if (match) return { code: match[1], token: match[2] };
  return null;
}

export default function ScanPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const loopRef = useRef<number | null>(null);
  const busyRef = useRef(false);

  const [active, setActive] = useState(false);
  const [result, setResult] = useState<Result>(null);
  const [manual, setManual] = useState("");
  const [joined, setJoined] = useState<JoinResult | null>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const history = useMyAttendance();

  const send = useCallback(
    async (code: string, token: string) => {
      if (busyRef.current) return;
      busyRef.current = true;
      try {
        const res = await attendanceApi.scan(code, token);
        setResult({ ok: true, text: res.detail });
        void history.refetch();
      } catch (error) {
        setResult({ ok: false, text: errorMessage(error) });
      } finally {
        setTimeout(() => {
          busyRef.current = false;
        }, 2500);
      }
    },
    [history],
  );

  const stopCamera = useCallback(() => {
    if (loopRef.current) cancelAnimationFrame(loopRef.current);
    loopRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setActive(false);
  }, []);

  const tick = useCallback(() => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (video && canvas && video.readyState === video.HAVE_ENOUGH_DATA) {
      const context = canvas.getContext("2d", { willReadFrequently: true });
      if (context) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        context.drawImage(video, 0, 0, canvas.width, canvas.height);
        const image = context.getImageData(0, 0, canvas.width, canvas.height);
        const found = jsQR(image.data, image.width, image.height, { inversionAttempts: "dontInvert" });
        if (found?.data) {
          const parsed = parsePayload(found.data);
          if (parsed) void send(parsed.code, parsed.token);
        }
      }
    }
    loopRef.current = requestAnimationFrame(tick);
  }, [send]);

  const startCamera = useCallback(async () => {
    setCameraError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setActive(true);
      loopRef.current = requestAnimationFrame(tick);
    } catch (error) {
      setCameraError((error as Error).name === "NotAllowedError" ? t("scan.denied") : t("scan.noCamera"));
    }
  }, [t, tick]);

  // QR kod telefon kamerasi orqali ochilgan bo'lsa — havoladan o'qiymiz
  useEffect(() => {
    const code = params.get("e");
    const token = params.get("t");
    if (code && token) {
      void send(code, token);
      setParams({}, { replace: true });
    }
  }, [params, send, setParams]);

  useEffect(() => stopCamera, [stopCamera]);

  /**
   * Faqat tadbir kodi kiritilganda (QR havolasiz) — saytdagi va botdagi
   * tadbirlar bo'yicha qidiriladi, topilsa qatnashuv yoziladi va sertifikat
   * havolasi qaytariladi.
   */
  const joinByCode = useCallback(
    async (code: string) => {
      if (busyRef.current) return;
      busyRef.current = true;
      setJoined(null);
      try {
        const res = await attendanceApi.join(code);
        setResult({ ok: true, text: res.detail });
        setJoined(res);
        void history.refetch();
      } catch (error) {
        setResult({ ok: false, text: errorMessage(error) });
      } finally {
        setTimeout(() => {
          busyRef.current = false;
        }, 1500);
      }
    },
    [history],
  );

  const submitManual = (event: React.FormEvent) => {
    event.preventDefault();
    const value = manual.trim();
    if (!value) return;
    const parsed = parsePayload(value);
    if (parsed) {
      void send(parsed.code, parsed.token);
      setManual("");
      return;
    }
    // Token yo'q — bu oddiy tadbir kodi (botdan yoki e'londan olingan)
    if (/^[A-Za-z0-9-]{3,32}$/.test(value)) {
      void joinByCode(value.toUpperCase());
      setManual("");
      return;
    }
    setResult({ ok: false, text: t("scan.badFormat") });
  };

  return (
    <div className="space-y-6">
      <header>
        <h1 className="font-display text-2xl font-extrabold">{t("scan.title")}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("scan.subtitle")}</p>
      </header>

      {result && (
        <div
          className={cn(
            "flex items-start gap-3 rounded-lg p-4 text-sm",
            result.ok ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800",
          )}
          role="status"
        >
          {result.ok ? (
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" aria-hidden />
          ) : (
            <XCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden />
          )}
          <p className="font-medium">{result.text}</p>
        </div>
      )}

      {/* Kod bo'yicha olingan sertifikat */}
      {joined?.cert_code && (
        <section className="surface overflow-hidden rounded-lg">
          <div className="flex items-center gap-2 border-b border-[rgb(var(--border))] p-4">
            <Award className="h-5 w-5 text-brand-600" aria-hidden />
            <p className="font-semibold">{joined.event_title ?? t("scan.certificate")}</p>
          </div>
          {joined.image_url && (
            <img
              src={mediaUrl(joined.image_url) ?? undefined}
              alt={joined.event_title ?? t("scan.certificate")}
              className="w-full bg-[rgb(var(--bg))] object-contain"
              loading="lazy"
            />
          )}
          <div className="flex flex-wrap gap-2 p-4">
            <a
              href={mediaUrl(joined.image_url) ?? undefined}
              download={`${joined.cert_code}.png`}
              className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
            >
              <Download className="h-4 w-4" aria-hidden />
              {t("scan.download")}
            </a>
            <Link
              to={`/certificates/${joined.cert_code}`}
              className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600"
            >
              <QrCode className="h-4 w-4" aria-hidden />
              {t("scan.openCertificate")}
            </Link>
          </div>
        </section>
      )}

      <section className="surface overflow-hidden rounded-lg">
        <div className="relative aspect-[4/3] w-full bg-ink-900">
          <video
            ref={videoRef}
            className={cn("h-full w-full object-cover", !active && "opacity-0")}
            playsInline
            muted
          />
          <canvas ref={canvasRef} className="hidden" />

          {active && (
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <div className="h-52 w-52 rounded-2xl border-4 border-white/80 shadow-[0_0_0_9999px_rgba(0,0,0,0.35)]" />
            </div>
          )}

          {!active && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-4 p-6 text-center">
              <QrCode className="h-12 w-12 text-white/60" aria-hidden />
              <p className="max-w-xs text-sm text-white/70">{cameraError ?? t("scan.hint")}</p>
              <button
                type="button"
                onClick={() => void startCamera()}
                className="inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
              >
                <Camera className="h-4 w-4" aria-hidden />
                {t("scan.start")}
              </button>
            </div>
          )}
        </div>

        {active && (
          <div className="flex items-center justify-between gap-3 p-4">
            <p className="text-sm text-[rgb(var(--text-muted))]">{t("scan.scanning")}</p>
            <button
              type="button"
              onClick={stopCamera}
              className="inline-flex h-9 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 text-sm font-medium transition-colors hover:border-rose-500 hover:text-rose-600"
            >
              <CameraOff className="h-4 w-4" aria-hidden />
              {t("scan.stop")}
            </button>
          </div>
        )}
      </section>

      {/* Kamera ishlamasa — kodni qo'lda kiritish */}
      <form onSubmit={submitManual} className="surface rounded-lg p-4">
        <label className="mb-2 flex items-center gap-2 text-sm font-medium">
          <KeyRound className="h-4 w-4 text-brand-600" aria-hidden />
          {t("scan.manual")}
        </label>
        <div className="flex gap-2">
          <input
            className={inputClass}
            value={manual}
            onChange={(event) => setManual(event.target.value)}
            placeholder={t("scan.manualPlaceholder")}
          />
          <button
            type="submit"
            className="h-11 shrink-0 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
          >
            {t("scan.send")}
          </button>
        </div>
        <p className="mt-2 text-xs text-[rgb(var(--text-muted))]">{t("scan.manualHint")}</p>
      </form>

      <section>
        <h2 className="mb-3 font-display text-base font-bold">{t("scan.history")}</h2>
        {history.isLoading ? (
          <Skeleton className="h-24" />
        ) : (history.data?.length ?? 0) === 0 ? (
          <p className="surface rounded-lg p-6 text-center text-sm text-[rgb(var(--text-muted))]">
            {t("scan.noHistory")}
          </p>
        ) : (
          <ul className="space-y-2">
            {history.data?.map((row) => (
              <li key={row.id} className="surface flex items-center justify-between gap-3 rounded-lg p-3">
                <div className="min-w-0">
                  <p className="truncate font-medium">{row.full_name ?? "—"}</p>
                  <p className="text-xs text-[rgb(var(--text-muted))]">
                    {row.check_in_at ? new Date(row.check_in_at).toLocaleString() : "—"}
                  </p>
                </div>
                <div className="shrink-0 text-right">
                  <span
                    className={cn(
                      "rounded px-2 py-0.5 text-xs font-medium",
                      row.status === "present"
                        ? "bg-emerald-50 text-emerald-700"
                        : row.status === "late"
                          ? "bg-amber-50 text-amber-700"
                          : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
                    )}
                  >
                    {t(`attendance.status.${row.status}`)}
                  </span>
                  {row.points_awarded > 0 && (
                    <p className="mt-1 text-xs font-semibold text-brand-600">+{row.points_awarded}</p>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
