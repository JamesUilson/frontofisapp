/**
 * Bosh sahifa burchagidagi «Qoplonbek» — kichkina, qimirlab turadi va
 * vaqti-vaqti bilan «meni bos» deb chaqiradi. Bosilsa — O'rganish bo'limi.
 */
import { X } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Leopard, type LeopardAnim, preloadLeopard } from "@/components/mascot/Leopard";
import { useIsMobile } from "@/hooks/useMediaQuery";
import { cn } from "@/lib/utils";

const HIDE_KEY = "fo_leopard_hidden";
const TIPS = ["tip1", "tip2", "tip3", "tip4"];
/** Navbatma-navbat o'ynaydigan «chaqiruv» animatsiyalari */
const CALLS: LeopardAnim[] = ["start", "excited", "blink", "happy", "confident"];

export function LeopardBuddy() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [hidden, setHidden] = useState(() => {
    try {
      return sessionStorage.getItem(HIDE_KEY) === "1";
    } catch {
      return false;
    }
  });
  const [anim, setAnim] = useState<LeopardAnim>("idle");
  const [tip, setTip] = useState(0);
  const [bubble, setBubble] = useState(false);
  const [hover, setHover] = useState(false);
  const mobile = useIsMobile();

  useEffect(() => {
    if (hidden) return;
    preloadLeopard("start", "excited", "happy");
    let step = 0;
    // Har 8 soniyada qisqa «chaqiruv»: animatsiya + gap pufakchasi
    const timer = window.setInterval(() => {
      step += 1;
      const call = CALLS[step % CALLS.length];
      setAnim(call);
      setTip((value) => (value + 1) % TIPS.length);
      setBubble(true);
      window.setTimeout(() => {
        setBubble(false);
        setAnim((current) => (current === call ? "idle" : current));
      }, 4200);
    }, 8000);
    // Birinchi chaqiruv tezroq
    const first = window.setTimeout(() => {
      setAnim("start");
      setBubble(true);
      window.setTimeout(() => {
        setBubble(false);
        setAnim("idle");
      }, 4200);
    }, 2500);
    return () => {
      window.clearInterval(timer);
      window.clearTimeout(first);
    };
  }, [hidden]);

  if (hidden) return null;

  const close = () => {
    setHidden(true);
    try {
      sessionStorage.setItem(HIDE_KEY, "1");
    } catch {
      /* sessiya xotirasi yopiq — e'tiborsiz */
    }
  };

  return (
    <div className="fixed bottom-2 right-2 z-40 flex items-end gap-1 print:hidden sm:bottom-4 sm:right-5">
      <div
        className={cn(
          "mb-24 max-w-[170px] origin-bottom-right sm:mb-28 sm:max-w-[200px] rounded-2xl rounded-br-sm border-2 border-brand-100 bg-white px-3 py-2 text-sm font-bold text-brand-900 shadow-pop transition-all duration-300",
          bubble || hover ? "scale-100 opacity-100" : "pointer-events-none scale-75 opacity-0",
        )}
        role="status"
      >
        {hover ? t("learn.buddy.hover") : t(`learn.buddy.${TIPS[tip]}`)}
        <span className="mt-1 block text-xs font-extrabold uppercase tracking-wide text-gold-600">{t("learn.buddy.cta")} →</span>
      </div>
      <div className="relative">
        <button
          type="button"
          onClick={close}
          className="absolute -right-1 top-0 z-10 flex h-7 w-7 items-center justify-center rounded-full bg-white text-ink-500 shadow ring-1 ring-black/5 hover:text-red-600"
          aria-label={t("learn.buddy.close")}
        >
          <X className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={() => navigate("/learn")}
          onMouseEnter={() => {
            setHover(true);
            setAnim("happy");
          }}
          onMouseLeave={() => {
            setHover(false);
            setAnim("idle");
          }}
          className="group block rounded-full transition-transform hover:-translate-y-1 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-gold-400"
          aria-label={t("learn.buddy.aria")}
        >
          <span className="absolute bottom-1 left-1/2 h-3.5 w-24 -translate-x-1/2 rounded-full bg-black/15 blur-[3px]" aria-hidden />
          <Leopard anim={anim} size={mobile ? 112 : 140} onDone={() => setAnim("idle")} />
        </button>
      </div>
    </div>
  );
}
