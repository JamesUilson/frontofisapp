/**
 * «Huquqingni bil» yakuniy (final) testi — yo'l oxiridagi tugun va kirish ekrani.
 *
 * Yuqoridagi barcha kurslar (yakuniy testlari bilan) tugagach ochiladi;
 * o'tganlarga umumiy sertifikat beriladi.
 */
import { Award, Crown, Lock } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { Hero } from "@/components/learn/ResultParts";
import { Icon3D } from "@/components/learn/Icon3D";
import { Leopard } from "@/components/mascot/Leopard";
import { cn } from "@/lib/utils";
import type { FinalInfo } from "@/types/learn";

/** Yo'l oxiridagi yakuniy test tuguni */
export function FinalPathSection({ info, signedIn }: { info?: FinalInfo; signedIn: boolean }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  if (!info || info.total === 0) return null;
  const earned = Boolean(info.cert_code);
  const open = info.unlocked || earned;
  const lit = open;

  const onClick = () => {
    if (earned) navigate(`/certificates/${info.cert_code}`);
    else navigate(signedIn ? "/learn/final" : "/login", { state: { from: "/learn" } });
  };

  return (
    <section className="flex flex-col items-center pb-8 pt-2">
      <span className="mb-6 inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-[11px] font-black uppercase tracking-[0.18em] text-slate-500">
        <Crown className="h-3.5 w-3.5 text-gold-500" aria-hidden /> {t("learn.final.kicker")}
      </span>
      <button
        type="button"
        onClick={onClick}
        disabled={signedIn && !open}
        aria-label={t("learn.final.title")}
        className={cn(
          "relative flex h-[96px] w-[104px] items-center justify-center rounded-[50%] transition-transform active:translate-y-[7px] disabled:cursor-not-allowed",
          info.unlocked && !earned && "learn-ring",
        )}
        style={{
          background: lit ? "linear-gradient(180deg,#f3d58a,#c8a45c)" : "#e2e8f0",
          boxShadow: `0 8px 0 ${lit ? "#8a6d33" : "#cbd5e1"}`,
          ["--depth" as string]: lit ? "#8a6d33" : "#cbd5e1",
        }}
      >
        {earned ? (
          <Award className="h-11 w-11 text-white" strokeWidth={2.4} aria-hidden />
        ) : open ? (
          <Crown className="h-11 w-11 text-white" strokeWidth={2.4} aria-hidden />
        ) : (
          <Lock className="h-10 w-10 text-slate-400" strokeWidth={2.4} aria-hidden />
        )}
      </button>
      <p className="mt-4 font-display text-lg font-black text-ink-900">{t("learn.final.title")}</p>
      <p className="mt-0.5 text-center text-xs font-semibold text-slate-400">
        {earned
          ? t("learn.certificateReady")
          : open
            ? t("learn.final.meta", { questions: info.questions, minutes: info.minutes, percent: info.pass_percent })
            : t("learn.final.lockedText", { done: info.done, total: info.total })}
      </p>
      {info.best !== null && !earned && <p className="text-xs text-slate-400">{t("learn.bestResult", { percent: info.best })}</p>}
    </section>
  );
}

/** /learn/final — kirish ekrani (oddiy kurs imtihoni bilan bir xil uslubda) */
export function FinalIntro({
  info,
  onStart,
  starting,
  error,
  facts,
}: {
  info: FinalInfo;
  onStart: () => void;
  starting: boolean;
  error?: ReactNode;
  facts: ReactNode;
}) {
  const { t } = useTranslation();
  const earned = Boolean(info.cert_code);
  return (
    <div className="learn-screen bg-[#f7f9fc] font-sans text-ink-900">
      <div className="mx-auto flex max-w-md flex-col items-center justify-center gap-4 px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-6 text-center">
        <Hero size={250} color="rgba(255, 205, 80, 0.4)">
          <Leopard anim={earned ? "celebrate" : info.unlocked ? "confident" : "thinking"} size={160} />
        </Hero>
        <h1 className="-mt-4 flex items-center gap-2 font-display text-3xl font-black text-brand-700">
          <Icon3D name="crown" size={40} shadow={false} /> {t("learn.final.title")}
        </h1>
        <p className="text-slate-500">
          {earned
            ? t("learn.final.earnedText")
            : info.unlocked
              ? t("learn.final.introText")
              : t("learn.final.lockedText", { done: info.done, total: info.total })}
        </p>
        {info.unlocked && facts}
        {info.preview && info.done < info.total && <p className="text-xs text-slate-400">{t("learn.final.previewHint")}</p>}
        {error}
        {earned ? (
          <div className="flex w-full flex-col gap-3">
            <Link to={`/certificates/${info.cert_code}`} className="duo-btn gold w-full">
              {t("learn.openCertificate")}
            </Link>
            <button type="button" className="duo-btn ghost w-full" onClick={onStart} disabled={starting}>
              {starting ? "…" : t("learn.final.retake")}
            </button>
          </div>
        ) : info.unlocked ? (
          <button type="button" className="duo-btn gold w-full" onClick={onStart} disabled={starting}>
            {starting ? "…" : t("learn.startExam")}
          </button>
        ) : null}
        <Link to="/learn" className="duo-btn plain">{t("learn.backToPath")}</Link>
      </div>
    </div>
  );
}
