/** Dars va imtihon o'yinchisining umumiy qismlari: progress, pastki panel, konfetti, maskot. */
import { Volume2, VolumeX, X } from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { Leopard, type LeopardAnim, preloadLeopard } from "@/components/mascot/Leopard";
import { useIsMobile } from "@/hooks/useMediaQuery";
import { setSound, soundOn } from "@/lib/learnSound";
import { cn } from "@/lib/utils";

import { Rich, type CheckStatus } from "./Exercises";
import { Icon3D } from "./Icon3D";

export function ProgressBar({ value, color = "#22c55e" }: { value: number; color?: string }) {
  return (
    <div className="relative h-4 flex-1 overflow-hidden rounded-full bg-slate-200">
      <i
        className="absolute inset-y-0 left-0 rounded-full transition-[width] duration-500 ease-out"
        style={{ width: `${Math.max(3, Math.min(100, value * 100))}%`, background: color }}
      >
        <span className="absolute left-2 right-2 top-[3px] h-1 rounded-full bg-white/40" />
      </i>
    </div>
  );
}

export function TopBar({ progress, onQuit, combo, color, right }: {
  progress: number;
  onQuit: () => void;
  combo: number;
  color?: string;
  right?: ReactNode;
}) {
  const { t } = useTranslation();
  const [sound, setSoundState] = useState(soundOn());
  return (
    <div className="sticky top-0 z-30 mx-auto flex w-full max-w-4xl items-center gap-2 bg-[#f7f9fc]/95 px-3 pb-2 pt-[max(0.75rem,env(safe-area-inset-top))] backdrop-blur sm:static sm:gap-4 sm:bg-transparent sm:px-4 sm:pt-5">
      <button type="button" onClick={onQuit} className="-ml-1 rounded-xl p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600" aria-label={t("learn.quit")}>
        <X className="h-6 w-6" />
      </button>
      <ProgressBar value={progress} color={color} />
      {combo >= 3 && (
        <span key={combo} className="learn-pop inline-flex items-center gap-0.5 rounded-full bg-orange-100 py-0.5 pl-1 pr-2.5 text-sm font-black text-orange-600">
          <Icon3D name="flame" size={22} shadow={false} className="learn-flicker" /> {combo}
        </span>
      )}
      {right}
      <button
        type="button"
        onClick={() => {
          setSound(!sound);
          setSoundState(!sound);
        }}
        className="rounded-xl p-2 text-slate-400 hover:bg-slate-100"
        aria-label={sound ? t("learn.soundOff") : t("learn.soundOn")}
      >
        {sound ? <Volume2 className="h-5 w-5" /> : <VolumeX className="h-5 w-5" />}
      </button>
    </div>
  );
}

export function FeedbackFooter({
  status,
  praise,
  explain,
  correct,
  ready,
  busy,
  canSkip,
  onCheck,
  onSkip,
  onNext,
}: {
  status: CheckStatus;
  praise: string;
  explain?: string | null;
  correct?: string;
  ready: boolean;
  busy?: boolean;
  canSkip: boolean;
  onCheck: () => void;
  onSkip: () => void;
  onNext: () => void;
}) {
  const { t } = useTranslation();
  if (status === "correct" || status === "wrong") {
    const ok = status === "correct";
    return (
      <div className={cn("learn-slide-up learn-footer sticky bottom-0 z-30 border-t-2", ok ? "border-emerald-200 bg-emerald-50" : "border-red-200 bg-red-50")}>
        <div className="mx-auto flex max-w-4xl flex-col gap-3 px-4 py-4 sm:flex-row sm:items-center sm:gap-4 sm:py-5">
          <div className="flex min-w-0 flex-1 items-start gap-3 sm:gap-4">
            <span className="learn-pop shrink-0">
              <Icon3D name={ok ? "check" : "cross"} size={44} shadow={false} />
            </span>
            <div className="max-h-[34vh] min-w-0 overflow-y-auto sm:max-h-none">
              <h3 className={cn("font-display text-lg font-black sm:text-xl", ok ? "text-emerald-700" : "text-red-700")}>
                {ok ? praise : t("learn.correctAnswer")}
              </h3>
              {!ok && correct && (
                <p className="mt-0.5 font-bold text-red-800">
                  <Rich text={correct} />
                </p>
              )}
              {explain && <p className={cn("mt-1 text-sm leading-snug", ok ? "text-emerald-800" : "text-red-800")}>{explain}</p>}
            </div>
          </div>
          <button type="button" autoFocus onClick={onNext} disabled={busy} className={cn("duo-btn w-full sm:w-auto sm:min-w-[170px]", ok ? "green" : "red")}>
            {busy ? "…" : ok ? t("learn.continue") : t("learn.gotIt")}
          </button>
        </div>
      </div>
    );
  }
  return (
    <div className="learn-footer sticky bottom-0 z-30 border-t-2 border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-4xl items-center gap-3 px-4 py-3 sm:py-5">
        {canSkip && (
          <button type="button" onClick={onSkip} className="duo-btn ghost shrink-0 !px-4 sm:!px-6">
            {t("learn.skip")}
          </button>
        )}
        <div className="hidden flex-1 sm:block" />
        <button type="button" onClick={onCheck} disabled={!ready || busy} className="duo-btn green flex-1 sm:flex-none sm:min-w-[170px]">
          {busy ? "…" : t("learn.check")}
        </button>
      </div>
    </div>
  );
}

const CONFETTI_COLORS = ["#004387", "#c8a45c", "#22c55e", "#ef4444", "#7cc0ff", "#f59e0b", "#a855f7", "#ec4899"];

/** Konfetti: tepadan yomg'ir + markazdan otilib chiqadigan uchqunlar */
export function Confetti({ pieces = 90, burst = true }: { pieces?: number; burst?: boolean }) {
  const rain = useMemo(
    () =>
      Array.from({ length: pieces }, (_, i) => ({
        left: Math.random() * 100,
        delay: Math.random() * 1.2,
        duration: 2.4 + Math.random() * 2,
        color: CONFETTI_COLORS[i % CONFETTI_COLORS.length],
        rotate: Math.random() * 360,
        w: 6 + Math.random() * 7,
        h: 8 + Math.random() * 10,
        round: i % 4 === 0,
      })),
    [pieces],
  );
  const sparks = useMemo(
    () =>
      Array.from({ length: burst ? 26 : 0 }, (_, i) => {
        const a = (Math.PI * 2 * i) / 26 + Math.random() * 0.2;
        const d = 120 + Math.random() * 140;
        return { dx: Math.cos(a) * d, dy: Math.sin(a) * d, color: CONFETTI_COLORS[i % CONFETTI_COLORS.length], delay: Math.random() * 0.15 };
      }),
    [burst],
  );
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 z-[70] overflow-hidden">
      {sparks.map((p, i) => (
        <span
          key={`s${i}`}
          className="learn-spark"
          style={{ background: p.color, top: "38%", animationDelay: `${p.delay}s`, ["--dx" as string]: `${p.dx}px`, ["--dy" as string]: `${p.dy}px` }}
        />
      ))}
      {rain.map((p, i) => (
        <span
          key={i}
          className="learn-confetti"
          style={{
            left: `${p.left}%`,
            width: p.w,
            height: p.round ? p.w : p.h,
            borderRadius: p.round ? 9999 : 2,
            background: p.color,
            animationDelay: `${p.delay}s`,
            animationDuration: `${p.duration}s`,
            transform: `rotate(${p.rotate}deg)`,
          }}
        />
      ))}
    </div>
  );
}

/**
 * Maskot kayfiyati: savolda — o'ylaydi; to'g'ri — xursand (ketma-ket 2 — hayajon,
 * 3+ — bayram); xato — xafa bo'ladi; uzoq kutilsa — uxlab qoladi.
 */
export function useMascotMood(status: CheckStatus, combo: number, questionKey: string) {
  const [anim, setAnim] = useState<LeopardAnim>("thinking");
  useEffect(() => {
    preloadLeopard("thinking", "happy", "excited", "celebrate", "wrong", "sleeping");
  }, []);
  useEffect(() => {
    if (status === "correct") setAnim(combo >= 3 ? "celebrate" : combo === 2 ? "excited" : "happy");
    else if (status === "wrong") setAnim("wrong");
    else setAnim("thinking");
  }, [status, combo]);
  useEffect(() => {
    if (status) return;
    setAnim("thinking");
    const timer = window.setTimeout(() => setAnim("sleeping"), 40_000);
    return () => window.clearTimeout(timer);
  }, [questionKey, status]);
  return { anim, onDone: () => setAnim("idle") };
}

export function MascotPrompt({ anim, onDone, children }: { anim: LeopardAnim; onDone: () => void; children: ReactNode }) {
  const mobile = useIsMobile();
  return (
    <div className="mb-5 flex items-end gap-2 sm:mb-6 sm:gap-4">
      <Leopard anim={anim} size={mobile ? 88 : 108} onDone={onDone} />
      <div className="relative mb-4 min-w-0 flex-1 rounded-2xl border-2 border-slate-200 bg-white px-3.5 py-3 shadow-[0_3px_0_#e2e8f0] sm:mb-6 sm:px-4">
        <span className="absolute -left-2 bottom-4 h-4 w-4 rotate-45 border-b-2 border-l-2 border-slate-200 bg-white" aria-hidden />
        {children}
      </div>
    </div>
  );
}

export function QuitDialog({ open, onStay, onQuit }: { open: boolean; onStay: () => void; onQuit: () => void }) {
  const { t } = useTranslation();
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[80] flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4">
      <div className="learn-pop w-full max-w-sm rounded-t-3xl bg-white p-6 text-center sm:rounded-3xl">
        <div className="flex justify-center">
          <Leopard anim="wrong" size={120} />
        </div>
        <h2 className="mt-2 font-display text-xl font-black">{t("learn.quitTitle")}</h2>
        <p className="mt-1 text-sm text-slate-500">{t("learn.quitText")}</p>
        <div className="mt-5 flex flex-col gap-3">
          <button type="button" className="duo-btn" onClick={onStay} autoFocus>
            {t("learn.keepLearning")}
          </button>
          <button type="button" className="duo-btn plain !text-red-600" onClick={onQuit}>
            {t("learn.quit")}
          </button>
        </div>
      </div>
    </div>
  );
}
