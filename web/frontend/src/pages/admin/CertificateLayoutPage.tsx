import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Eye,
  EyeOff,
  Image as ImageIcon,
  Move,
  RotateCcw,
  Save,
  Type as TypeIcon,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { Skeleton } from "@/components/ui/Skeleton";
import { certificateApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { CertificateLayout, FontOption, LayoutField } from "@/types/cabinet";

/** Tahrirlanadigan maydonlar va namunaviy matnlar */
const FIELDS = [
  { key: "name", labelKey: "name", sample: "Baxodirov Baxtiyor Shuhrat o‘g‘li" },
  { key: "title", labelKey: "eventTitle", sample: "Yoshlar front-ofisi tadbiri" },
  { key: "date", labelKey: "date", sample: "29.08.2026" },
  { key: "code", labelKey: "code", sample: "NAMUNA-2026" },
  { key: "note", labelKey: "note", sample: "" },
  { key: "hint", labelKey: "hint", sample: "" },
  { key: "qr", labelKey: "qr", sample: "" },
] as const;

/** Doimiy yozuvlar — matni sozlamada turadi */
const STATIC_TEXT = new Set<string>(["note", "hint"]);

/** Oltin gradient — kurs sertifikatlaridagi ism uchun tayyor variant */
const GOLD = ["#FDAE29", "#FDD67F", "#FDE8B2", "#F9C75A", "#F2BD45"];

type FieldKey = (typeof FIELDS)[number]["key"];

const inputClass =
  "h-9 w-full rounded-md border border-ink-200 px-2 text-sm tabular-nums focus:border-brand-500 focus:outline-none";

/** Shrift fayllarini brauzerga yuklaydi — namuna aynan chizilganidek ko'rinadi. */
function useFontFaces(fonts: FontOption[]) {
  useEffect(() => {
    if (!fonts.length) return;
    const style = document.createElement("style");
    style.dataset.certFonts = "true";
    style.textContent = fonts
      .map(
        (font) =>
          `@font-face{font-family:"${font.file}";src:url("${font.url}") format("truetype");font-display:swap;}`,
      )
      .join("\n");
    document.head.appendChild(style);
    return () => {
      style.remove();
    };
  }, [fonts]);
}

/**
 * Sertifikat tahrirchisi — Canva uslubida.
 *
 *   • chapda shablonlar ro'yxati: har biri o'z ko'rinishiga ega
 *   • o'rtada shablon ustida matnlarni **sichqoncha bilan surib** joylashtirish
 *   • o'ngda aniq qiymatlar (rang, shrift, o'lcham) — surilganda o'zi yangilanadi
 *   • pastda haqiqiy natija: har o'zgarishdan keyin avtomatik qayta chiziladi
 */
export default function CertificateLayoutPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [templateId, setTemplateId] = useState<number | null>(null);
  const [layout, setLayout] = useState<CertificateLayout | null>(null);
  const [selected, setSelected] = useState<FieldKey>("name");
  const [message, setMessage] = useState<string | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [showReal, setShowReal] = useState(true);

  const canvasRef = useRef<HTMLDivElement>(null);
  const dragRef = useRef<{ key: FieldKey; dx: number; dy: number } | null>(null);
  //: Tahrirchi maydonining balandligi — matn o'lchami shunga nisbatan hisoblanadi
  const [canvasHeight, setCanvasHeight] = useState(600);

  const templates = useQuery({
    queryKey: ["certificate-templates"],
    queryFn: certificateApi.templates,
  });

  useEffect(() => {
    if (templateId === null && templates.data?.length) setTemplateId(templates.data[0].id);
  }, [templates.data, templateId]);

  const info = useQuery({
    queryKey: ["template-layout", templateId],
    queryFn: () => certificateApi.templateLayout(templateId as number),
    enabled: templateId !== null,
  });

  useEffect(() => {
    if (info.data) setLayout(info.data.layout);
  }, [info.data]);

  useFontFaces(info.data?.fonts ?? []);

  useEffect(() => {
    const element = canvasRef.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) =>
      setCanvasHeight(entry.contentRect.height || 600),
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [info.data]);

  // ------------------------------------------------ jonli natija (avtomatik)
  const render = useMutation({
    mutationFn: (value: CertificateLayout) =>
      certificateApi.render(templateId as number, value),
    onSuccess: (url) =>
      setPreview((old) => {
        if (old) URL.revokeObjectURL(old);
        return url;
      }),
  });

  useEffect(() => {
    if (!layout || templateId === null || !showReal) return;
    const timer = window.setTimeout(() => render.mutate(layout), 600);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layout, templateId, showReal]);

  // ------------------------------------------------------------ o'zgartirish
  const update = useCallback((key: string, patch: Partial<LayoutField>) => {
    setLayout((current) =>
      current ? { ...current, [key]: { ...current[key], ...patch } } : current,
    );
  }, []);

  // ------------------------------------------------------- sichqoncha bilan
  const onPointerDown = (key: FieldKey) => (event: React.PointerEvent) => {
    if (!canvasRef.current || !layout) return;
    event.preventDefault();
    (event.target as HTMLElement).setPointerCapture(event.pointerId);
    const box = canvasRef.current.getBoundingClientRect();
    const field = layout[key] ?? {};
    dragRef.current = {
      key,
      dx: (event.clientX - box.left) / box.width - (field.x ?? 0.5),
      dy: (event.clientY - box.top) / box.height - (field.y ?? 0.5),
    };
    setSelected(key);
  };

  const onPointerMove = (event: React.PointerEvent) => {
    const drag = dragRef.current;
    if (!drag || !canvasRef.current) return;
    const box = canvasRef.current.getBoundingClientRect();
    const x = Math.min(1, Math.max(0, (event.clientX - box.left) / box.width - drag.dx));
    const y = Math.min(1, Math.max(0, (event.clientY - box.top) / box.height - drag.dy));
    update(drag.key, { x: Number(x.toFixed(3)), y: Number(y.toFixed(3)) });
  };

  const stopDrag = () => {
    dragRef.current = null;
  };

  // Klaviatura bilan aniq surish (1 piksel = 0.002)
  const nudge = (event: React.KeyboardEvent) => {
    if (!layout) return;
    const step = event.shiftKey ? 0.02 : 0.002;
    const field = layout[selected] ?? {};
    const moves: Record<string, [number, number]> = {
      ArrowLeft: [-step, 0],
      ArrowRight: [step, 0],
      ArrowUp: [0, -step],
      ArrowDown: [0, step],
    };
    const move = moves[event.key];
    if (!move) return;
    event.preventDefault();
    update(selected, {
      x: Number(Math.min(1, Math.max(0, (field.x ?? 0.5) + move[0])).toFixed(3)),
      y: Number(Math.min(1, Math.max(0, (field.y ?? 0.5) + move[1])).toFixed(3)),
    });
  };

  // ------------------------------------------------------------ saqlash
  const save = useMutation({
    mutationFn: () =>
      certificateApi.saveTemplateLayout(templateId as number, layout as CertificateLayout),
    onSuccess: (data) => {
      setMessage(data.detail);
      queryClient.invalidateQueries({ queryKey: ["template-layout", templateId] });
    },
    onError: (err) => setMessage(errorMessage(err)),
  });

  const reset = useMutation({
    mutationFn: () => certificateApi.resetTemplateLayout(templateId as number),
    onSuccess: (data) => {
      setLayout(data.layout);
      setMessage(data.detail);
    },
    onError: (err) => setMessage(errorMessage(err)),
  });

  const dirty = useMemo(
    () => JSON.stringify(layout) !== JSON.stringify(info.data?.layout),
    [layout, info.data],
  );

  if (templates.isLoading) return <Skeleton className="h-96" />;
  if (!templates.data?.length) {
    return (
      <p className="rounded-xl border border-ink-100 bg-white p-8 text-center text-sm text-ink-500">
        {t("certLayout.noTemplates")}
      </p>
    );
  }

  const field = layout?.[selected] ?? {};
  const isQr = selected === "qr";
  const ratio = info.data ? info.data.height / info.data.width : 0.707;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink-900">{t("certLayout.title")}</h1>
          <p className="mt-1 text-sm text-ink-500">{t("certLayout.dragHint")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setShowReal((value) => !value)}
            className="inline-flex h-10 items-center gap-2 rounded-md border border-ink-200 px-4 text-sm font-medium hover:border-brand-500 hover:text-brand-700"
          >
            {showReal ? <EyeOff className="h-4 w-4" aria-hidden /> : <Eye className="h-4 w-4" aria-hidden />}
            {showReal ? t("certLayout.hideReal") : t("certLayout.showReal")}
          </button>
          <button
            type="button"
            onClick={() => reset.mutate()}
            disabled={reset.isPending}
            className="inline-flex h-10 items-center gap-2 rounded-md border border-ink-200 px-4 text-sm font-medium hover:border-rose-400 hover:text-rose-700 disabled:opacity-60"
          >
            <RotateCcw className="h-4 w-4" aria-hidden />
            {t("certLayout.reset")}
          </button>
          <button
            type="button"
            onClick={() => save.mutate()}
            disabled={save.isPending || !dirty}
            className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-700 px-4 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
          >
            <Save className="h-4 w-4" aria-hidden />
            {dirty ? t("common.save") : t("certLayout.saved")}
          </button>
        </div>
      </header>

      {message && (
        <p className="rounded-lg border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-800">
          {message}
        </p>
      )}

      <div className="grid gap-5 xl:grid-cols-[210px_minmax(0,1fr)_290px]">
        {/* ----------------------------------------------- shablonlar ro'yxati */}
        <aside className="space-y-2">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-ink-500">
            {t("certLayout.templates")}
          </h2>
          <ul className="space-y-2">
            {templates.data.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => {
                    setTemplateId(item.id);
                    setPreview(null);
                  }}
                  className={cn(
                    "flex w-full items-center gap-3 rounded-lg border p-2 text-left transition-colors",
                    item.id === templateId
                      ? "border-brand-500 bg-brand-50"
                      : "border-ink-100 hover:border-brand-300",
                  )}
                >
                  <span className="flex h-10 w-14 shrink-0 items-center justify-center rounded bg-ink-50">
                    <ImageIcon className="h-4 w-4 text-ink-400" aria-hidden />
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium text-ink-900">
                      {item.name}
                    </span>
                    <span className="block text-xs text-ink-400">
                      {item.source === "bot" ? t("certLayout.fromBot") : t("certLayout.fromSite")}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </aside>

        {/* --------------------------------------------------------- tahrirchi */}
        <div className="space-y-4">
          {info.isLoading || !layout || !info.data ? (
            <Skeleton className="aspect-[1.414/1] w-full" />
          ) : (
            <>
              <div
                ref={canvasRef}
                onPointerMove={onPointerMove}
                onPointerUp={stopDrag}
                onPointerLeave={stopDrag}
                onKeyDown={nudge}
                tabIndex={0}
                className="relative w-full select-none overflow-hidden rounded-xl border border-ink-200 bg-white shadow-card focus:outline-none focus:ring-2 focus:ring-brand-400"
                style={{ aspectRatio: `${info.data.width} / ${info.data.height}` }}
              >
                <img
                  src={info.data.image_url}
                  alt={info.data.name}
                  className="pointer-events-none absolute inset-0 h-full w-full object-fill"
                  draggable={false}
                />

                {FIELDS.map(({ key, sample }) => {
                  const item = layout[key] ?? {};
                  if (item.enabled === false) return null;
                  const active = selected === key;

                  if (key === "qr") {
                    const side = `${(item.size ?? 0.16) * 100 * (ratio < 1 ? ratio : 1)}%`;
                    return (
                      <button
                        key={key}
                        type="button"
                        onPointerDown={onPointerDown(key)}
                        onClick={() => setSelected(key)}
                        style={{
                          left: `${(item.x ?? 0.88) * 100}%`,
                          top: `${(item.y ?? 0.84) * 100}%`,
                          width: side,
                          aspectRatio: "1 / 1",
                          transform: "translate(-50%, -50%)",
                        }}
                        className={cn(
                          "absolute cursor-move rounded border-2 bg-white/85",
                          active ? "border-brand-500" : "border-dashed border-ink-400",
                        )}
                        aria-label="QR"
                      >
                        <span className="grid h-full w-full grid-cols-3 grid-rows-3 gap-[2px] p-[8%]">
                          {Array.from({ length: 9 }).map((_, index) => (
                            <span
                              key={index}
                              className={cn(
                                "rounded-[1px]",
                                [0, 2, 4, 6, 8].includes(index) ? "bg-ink-900" : "bg-ink-200",
                              )}
                            />
                          ))}
                        </span>
                      </button>
                    );
                  }

                  const body = STATIC_TEXT.has(key) ? item.text ?? "" : sample;
                  if (!body) return null;
                  const text = `${item.prefix ?? ""}${body}${item.suffix ?? ""}`;
                  const align = item.align ?? "center";
                  const gradient = (item.gradient ?? []).filter(Boolean);
                  return (
                    <button
                      key={key}
                      type="button"
                      onPointerDown={onPointerDown(key)}
                      onClick={() => setSelected(key)}
                      style={{
                        left: `${(item.x ?? 0.5) * 100}%`,
                        top: `${(item.y ?? 0.5) * 100}%`,
                        maxWidth: `${(item.width ?? 0.8) * 100}%`,
                        fontFamily: `"${item.font_file ?? "Lato-Regular.ttf"}", system-ui, sans-serif`,
                        fontSize: `${(item.size ?? 0.03) * canvasHeight}px`,
                        color: gradient.length ? "transparent" : item.color ?? "#111827",
                        backgroundImage: gradient.length ? `linear-gradient(90deg, ${gradient.join(", ")})` : undefined,
                        WebkitBackgroundClip: gradient.length ? "text" : undefined,
                        backgroundClip: gradient.length ? "text" : undefined,
                        textShadow: item.shadow && !gradient.length ? "2px 2px 2px rgba(0,0,0,.35)" : undefined,
                        filter: item.shadow && gradient.length ? `drop-shadow(2px 3px ${item.shadow_blur ?? 2}px rgba(0,0,0,.55))` : undefined,
                        textTransform: item.uppercase ? "uppercase" : "none",
                        transform:
                          align === "center"
                            ? "translate(-50%, -88%)"
                            : align === "right"
                              ? "translate(-100%, -88%)"
                              : "translate(0, -88%)",
                      }}
                      className={cn(
                        "absolute cursor-move whitespace-nowrap rounded px-1 leading-none transition-colors",
                        active
                          ? "outline outline-2 outline-brand-500"
                          : "hover:outline hover:outline-1 hover:outline-ink-300",
                      )}
                    >
                      {text}
                    </button>
                  );
                })}
              </div>

              <p className="flex items-center gap-2 text-xs text-ink-500">
                <Move className="h-3.5 w-3.5" aria-hidden />
                {t("certLayout.keyboardHint")}
              </p>

              {/* Haqiqiy natija — avtomatik yangilanadi */}
              {showReal && (
                <div className="rounded-xl border border-ink-100 bg-white p-3">
                  <div className="mb-2 flex items-center justify-between">
                    <h2 className="text-xs font-semibold uppercase tracking-wide text-ink-500">
                      {t("certLayout.realResult")}
                    </h2>
                    {render.isPending && (
                      <span className="text-xs text-ink-400">{t("certLayout.rendering")}</span>
                    )}
                  </div>
                  {preview ? (
                    <img
                      src={preview}
                      alt={t("certLayout.realResult")}
                      className={cn(
                        "w-full rounded-lg border border-ink-100 transition-opacity",
                        render.isPending && "opacity-60",
                      )}
                    />
                  ) : (
                    <Skeleton className="aspect-[1.414/1] w-full" />
                  )}
                </div>
              )}
            </>
          )}
        </div>

        {/* ------------------------------------------------- tanlangan maydon */}
        <aside className="space-y-3 xl:sticky xl:top-6 xl:self-start">
          <div className="flex flex-wrap gap-1">
            {FIELDS.map(({ key, labelKey }) => (
              <button
                key={key}
                type="button"
                onClick={() => setSelected(key)}
                className={cn(
                  "rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors",
                  selected === key
                    ? "bg-brand-600 text-white"
                    : "bg-ink-50 text-ink-600 hover:bg-ink-100",
                )}
              >
                {t(`certLayout.fields.${labelKey}`)}
              </button>
            ))}
          </div>

          {layout && (
            <section className="space-y-3 rounded-xl border border-ink-100 bg-white p-4">
              <label className="flex items-center justify-between text-sm">
                <span className="font-medium text-ink-900">{t("certLayout.enabled")}</span>
                <input
                  type="checkbox"
                  checked={field.enabled !== false}
                  onChange={(event) => update(selected, { enabled: event.target.checked })}
                />
              </label>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label className="text-sm">
                  <span className="mb-1 block text-ink-600">{t("certLayout.x")}</span>
                  <input
                    type="number"
                    step="0.005"
                    min="0"
                    max="1"
                    className={inputClass}
                    value={field.x ?? 0.5}
                    onChange={(event) => update(selected, { x: Number(event.target.value) })}
                  />
                </label>
                <label className="text-sm">
                  <span className="mb-1 block text-ink-600">{t("certLayout.y")}</span>
                  <input
                    type="number"
                    step="0.005"
                    min="0"
                    max="1"
                    className={inputClass}
                    value={field.y ?? 0.5}
                    onChange={(event) => update(selected, { y: Number(event.target.value) })}
                  />
                </label>
              </div>

              <label className="block text-sm">
                <span className="mb-1 flex items-center justify-between text-ink-600">
                  {t("certLayout.size")}
                  <span className="tabular-nums text-ink-400">
                    {((field.size ?? 0.03) * 100).toFixed(1)}%
                  </span>
                </span>
                <input
                  type="range"
                  min={isQr ? 4 : 1}
                  max={isQr ? 40 : 20}
                  step="0.5"
                  className="w-full accent-brand-600"
                  value={(field.size ?? 0.03) * 100}
                  onChange={(event) =>
                    update(selected, { size: Number(event.target.value) / 100 })
                  }
                />
              </label>

              {!isQr && (
                <>
                  <label className="block text-sm">
                    <span className="mb-1 block text-ink-600">{t("certLayout.font")}</span>
                    <select
                      className={inputClass}
                      value={field.font_file ?? "Lato-Regular.ttf"}
                      onChange={(event) =>
                        update(selected, { font_file: event.target.value })
                      }
                    >
                      {(info.data?.fonts ?? []).map((font) => (
                        <option key={font.file} value={font.file}>
                          {font.label}
                          {font.cyrillic ? "" : " · faqat lotin"}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="block text-sm">
                    <span className="mb-1 block text-ink-600">{t("certLayout.color")}</span>
                    <span className="flex items-center gap-2">
                      <input
                        type="color"
                        className="h-9 w-12 shrink-0 rounded border border-ink-200"
                        value={field.color ?? "#111827"}
                        onChange={(event) => update(selected, { color: event.target.value })}
                      />
                      <input
                        className={inputClass}
                        value={field.color ?? "#111827"}
                        onChange={(event) => update(selected, { color: event.target.value })}
                      />
                    </span>
                  </label>

                  {STATIC_TEXT.has(selected) && (
                    <label className="block text-sm">
                      <span className="mb-1 block text-ink-600">{t("certLayout.text")}</span>
                      <input
                        className={inputClass}
                        value={field.text ?? ""}
                        onChange={(event) => update(selected, { text: event.target.value })}
                      />
                    </label>
                  )}

                  <div className="space-y-2 rounded-lg border border-ink-100 p-2.5">
                    <label className="flex items-center justify-between text-sm">
                      <span className="text-ink-600">{t("certLayout.gradient")}</span>
                      <input
                        type="checkbox"
                        checked={Boolean(field.gradient?.length)}
                        onChange={(event) =>
                          update(selected, { gradient: event.target.checked ? [...GOLD] : [] })
                        }
                      />
                    </label>
                    {Boolean(field.gradient?.length) && (
                      <>
                        <div className="flex flex-wrap items-center gap-1.5">
                          {(field.gradient ?? []).map((stop, index) => (
                            <input
                              key={index}
                              type="color"
                              title={stop}
                              className="h-8 w-9 rounded border border-ink-200"
                              value={stop}
                              onChange={(event) => {
                                const next = [...(field.gradient ?? [])];
                                next[index] = event.target.value;
                                update(selected, { gradient: next });
                              }}
                            />
                          ))}
                          <button
                            type="button"
                            className="h-8 w-8 rounded border border-ink-200 text-sm hover:border-brand-500"
                            onClick={() => update(selected, { gradient: [...(field.gradient ?? []), field.color ?? "#FFFFFF"] })}
                            disabled={(field.gradient?.length ?? 0) >= 6}
                          >
                            +
                          </button>
                          <button
                            type="button"
                            className="h-8 w-8 rounded border border-ink-200 text-sm hover:border-rose-400"
                            onClick={() => update(selected, { gradient: (field.gradient ?? []).slice(0, -1) })}
                            disabled={(field.gradient?.length ?? 0) <= 2}
                          >
                            −
                          </button>
                        </div>
                        <p className="text-xs text-ink-400">{t("certLayout.gradientHint")}</p>
                      </>
                    )}
                  </div>

                  <label className="block text-sm">
                    <span className="mb-1 block text-ink-600">{t("certLayout.prefix")}</span>
                    <input
                      className={inputClass}
                      value={field.prefix ?? ""}
                      placeholder={t("certLayout.prefixHint")}
                      onChange={(event) => update(selected, { prefix: event.target.value })}
                    />
                  </label>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <label className="text-sm">
                      <span className="mb-1 block text-ink-600">{t("certLayout.align")}</span>
                      <select
                        className={inputClass}
                        value={field.align ?? "center"}
                        onChange={(event) =>
                          update(selected, {
                            align: event.target.value as "left" | "center" | "right",
                          })
                        }
                      >
                        <option value="left">{t("certLayout.left")}</option>
                        <option value="center">{t("certLayout.center")}</option>
                        <option value="right">{t("certLayout.right")}</option>
                      </select>
                    </label>
                    <label className="text-sm">
                      <span className="mb-1 block text-ink-600">{t("certLayout.width")}</span>
                      <input
                        type="number"
                        step="0.02"
                        min="0.1"
                        max="1"
                        className={inputClass}
                        value={field.width ?? 0.8}
                        onChange={(event) => update(selected, { width: Number(event.target.value) })}
                      />
                    </label>
                  </div>

                  <div className="flex flex-wrap gap-4 pt-1">
                    <label className="inline-flex items-center gap-2 text-sm text-ink-600">
                      <input
                        type="checkbox"
                        checked={Boolean(field.uppercase)}
                        onChange={(event) => update(selected, { uppercase: event.target.checked })}
                      />
                      <TypeIcon className="h-3.5 w-3.5" aria-hidden />
                      {t("certLayout.uppercase")}
                    </label>
                    <label className="inline-flex items-center gap-2 text-sm text-ink-600">
                      <input
                        type="checkbox"
                        checked={Boolean(field.shadow)}
                        onChange={(event) => update(selected, { shadow: event.target.checked })}
                      />
                      {t("certLayout.shadow")}
                    </label>
                  </div>
                  {field.shadow && (
                    <label className="block text-sm">
                      <span className="mb-1 flex items-center justify-between text-ink-600">
                        {t("certLayout.shadowBlur")}
                        <span className="tabular-nums text-ink-400">{field.shadow_blur ?? 0}</span>
                      </span>
                      <input
                        type="range"
                        min={0}
                        max={12}
                        step={1}
                        className="w-full accent-brand-600"
                        value={field.shadow_blur ?? 0}
                        onChange={(event) => update(selected, { shadow_blur: Number(event.target.value) })}
                      />
                    </label>
                  )}
                </>
              )}

              {isQr && (
                <label className="block text-sm">
                  <span className="mb-1 block text-ink-600">{t("certLayout.caption")}</span>
                  <input
                    className={inputClass}
                    value={field.caption ?? ""}
                    onChange={(event) => update(selected, { caption: event.target.value })}
                  />
                </label>
              )}
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}
