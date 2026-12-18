/**
 * Bosh sahifadagi kichik «Taqdimot» tugmasi.
 *
 * Bosilganda taqdimot sayt ichida ochiladi. Manzil `?taqdimot=N` ko'rinishida
 * yangilanadi — havolani ulashsa, aynan shu slayd ochiladi; brauzerdagi
 * «orqaga» tugmasi taqdimotni yopadi.
 */
import { Loader2, Presentation } from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";

const loadViewer = () => import("./PresentationViewer");
const PresentationViewer = lazy(loadViewer);

const PARAM = "taqdimot";
const HINT_KEY = "pz-hint-seen";

export function PresentationLauncher() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const [params, setParams] = useSearchParams();
  const raw = params.get(PARAM);
  const open = raw !== null;
  const start = Math.max(0, (Number.parseInt(raw ?? "1", 10) || 1) - 1);
  const [hint, setHint] = useState(false);

  // Birinchi tashrifda bir necha soniya «Taqdimotni ko'ring» yozuvi
  useEffect(() => {
    let seen = false;
    try {
      seen = sessionStorage.getItem(HINT_KEY) === "1";
      sessionStorage.setItem(HINT_KEY, "1");
    } catch {
      /* saqlab bo'lmasa ham ishlayveradi */
    }
    if (seen) return;
    const show = window.setTimeout(() => setHint(true), 1800);
    const hide = window.setTimeout(() => setHint(false), 8000);
    return () => {
      window.clearTimeout(show);
      window.clearTimeout(hide);
    };
  }, []);

  const openPresentation = () => {
    setHint(false);
    const next = new URLSearchParams(params);
    next.set(PARAM, "1");
    navigate({ search: next.toString() }, { state: { pz: true } });
  };

  const onChange = useCallback(
    (index: number) => {
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          next.set(PARAM, String(index + 1));
          return next;
        },
        { replace: true, state: location.state },
      );
    },
    [setParams, location.state],
  );

  const onClose = useCallback(() => {
    if ((location.state as { pz?: boolean } | null)?.pz) {
      navigate(-1);
      return;
    }
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        next.delete(PARAM);
        return next;
      },
      { replace: true },
    );
  }, [location.state, navigate, setParams]);

  return (
    <>
      <div className="fixed bottom-5 left-5 z-40 hidden items-center gap-3 print:hidden md:flex">
        <button
          type="button"
          onClick={openPresentation}
          onMouseEnter={() => void loadViewer()}
          onFocus={() => void loadViewer()}
          className="group relative flex h-14 items-center rounded-full bg-gradient-to-br from-brand-600 to-brand-800 pl-4 pr-4 text-white shadow-pop ring-1 ring-white/20 transition-all duration-300 hover:pr-5 hover:shadow-[0_16px_40px_rgba(0,67,135,0.45)] focus-visible:pr-5"
          aria-label={t("presentation.open")}
          title={t("presentation.open")}
        >
          <span className="pz-launch-ring pointer-events-none absolute left-0 top-0 h-14 w-14 rounded-full bg-brand-500/40" aria-hidden />
          <span className="pz-launch-ring delay pointer-events-none absolute left-0 top-0 h-14 w-14 rounded-full bg-brand-500/30" aria-hidden />
          <Presentation className="relative h-6 w-6 shrink-0" aria-hidden />
          <span className="relative max-w-0 overflow-hidden whitespace-nowrap text-sm font-semibold opacity-0 transition-all duration-300 group-hover:ml-2 group-hover:max-w-[160px] group-hover:opacity-100 group-focus-visible:ml-2 group-focus-visible:max-w-[160px] group-focus-visible:opacity-100">
            {t("presentation.short")}
          </span>
        </button>
        {hint && (
          <button
            type="button"
            onClick={openPresentation}
            className="animate-fade-up rounded-xl bg-white px-4 py-2.5 text-left text-sm shadow-pop ring-1 ring-black/5"
          >
            <span className="block font-semibold text-brand-700">{t("presentation.hintTitle")}</span>
            <span className="block text-xs text-ink-500">{t("presentation.hintText")}</span>
          </button>
        )}
      </div>

      {open && (
        <Suspense
          fallback={
            <div className="fixed inset-0 z-[90] flex items-center justify-center bg-[#030714]">
              <Loader2 className="h-8 w-8 animate-spin text-white/70" aria-hidden />
            </div>
          }
        >
          <PresentationViewer start={start} onClose={onClose} onChange={onChange} />
        </Suspense>
      )}
    </>
  );
}
