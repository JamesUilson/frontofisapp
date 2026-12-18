import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BellRing,
  Camera,
  Check,
  Download,
  ImageOff,
  Loader2,
  Megaphone,
  MousePointerClick,
  ScrollText,
  RotateCcw,
  Trophy,
  Undo2,
  UserRoundCog,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { AwardTemplateEditor } from "@/components/admin/AwardTemplateEditor";
import { Button } from "@/components/ui/Button";
import { Field, inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { cabinetApi, errorMessage, topCoordinatorsApi } from "@/lib/api";
import {
  COLUMNS,
  POSTER_H,
  POSTER_W,
  RADIUS,
  RING_COLORS,
  ROWS,
  TEXT_MAX,
  TITLE_BOX,
  clamp,
  downscale,
  drawPoster,
  normalizeApostrophes,
  photoPlacement,
  shortName,
  slotCenter,
  type PosterDraft,
  type PosterSlot,
} from "@/lib/topPoster";
import { cn, mediaUrl } from "@/lib/utils";
import type { TopCoordinator, TopCoordinatorsResponse } from "@/types/admin";

/** Oxirgi 12 oy: o'tgan oydan boshlab. */
function lastMonths(count = 12): string[] {
  const result: string[] = [];
  const today = new Date();
  let year = today.getFullYear();
  let month = today.getMonth(); // 0-based → bitta oldingi oy
  for (let index = 0; index < count; index += 1) {
    if (month === 0) {
      month = 12;
      year -= 1;
    }
    result.push(`${year}-${String(month).padStart(2, "0")}`);
    month -= 1;
  }
  return result;
}

const STORAGE_PREFIX = "fo-top-coordinators:";

function loadDraft(month: string): PosterDraft | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_PREFIX + month);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as PosterDraft;
    return parsed?.slots?.length === 10 ? parsed : null;
  } catch {
    return null;
  }
}

function saveDraft(draft: PosterDraft) {
  try {
    window.localStorage.setItem(STORAGE_PREFIX + draft.month, JSON.stringify(draft));
  } catch {
    /* saqlab bo'lmasa — muharrir baribir ishlayveradi */
  }
}

function clearDraft(month: string) {
  try {
    window.localStorage.removeItem(STORAGE_PREFIX + month);
  } catch {
    /* e'tiborsiz */
  }
}

function slotFrom(row: TopCoordinator | null, suffix: string): PosterSlot {
  if (!row) {
    return { userId: null, name: "FIO", line1: "", line2: suffix, photo: null, originalPhoto: null, zoom: 1, fx: 0.5, fy: 0.42 };
  }
  const photo = mediaUrl(row.photo_url);
  return {
    userId: row.user_id,
    name: normalizeApostrophes(shortName(row.full_name)),
    line1: normalizeApostrophes(row.region ?? ""),
    line2: suffix,
    photo,
    originalPhoto: photo,
    zoom: 1,
    fx: 0.5,
    fy: 0.4,
  };
}

function buildDraft(data: TopCoordinatorsResponse, suffix: string, titleSuffix: string): PosterDraft {
  const slots = Array.from({ length: 10 }, (_, index) => slotFrom(data.items[index] ?? null, suffix));
  return {
    month: data.month,
    title1: `${data.month_label.toUpperCase()} ${titleSuffix}`,
    title2: "FAOL KOORDINATORLARI",
    ring: RING_COLORS[0],
    slots,
  };
}

/** Foiz ko'rinishidagi joylashuv — shablon ustidagi bosiladigan maydonlar uchun. */
const pct = (value: number, total: number) => `${(value / total) * 100}%`;

type Selection = { kind: "slot"; index: number } | { kind: "title" } | null;

/**
 * «Oyning eng faol koordinatorlari» — matbuot xizmati uchun e'lon muharriri.
 *
 * Reyting bo'yicha 10 nafar koordinator avtomatik joylashtiriladi. Rasm
 * ustiga bosilsa — yangi rasm tanlanadi, surilsa — joylashuvi o'zgaradi.
 * Ism, hudud va sarlavha matnlari tahrirlanadi, koordinator ro'yxatdagi
 * boshqasiga almashtiriladi. Natija PNG sifatida yuklab olinadi.
 */
export default function TopCoordinatorsPage() {
  const { t } = useTranslation();
  const months = useMemo(() => lastMonths(), []);
  const [month, setMonth] = useState(months[0]);
  const [draft, setDraft] = useState<PosterDraft | null>(null);
  const [selected, setSelected] = useState<Selection>(null);
  const [uploading, setUploading] = useState<number | null>(null);
  const [notice, setNotice] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [tick, setTick] = useState(0);

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const overlayRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const pendingSlot = useRef<number | null>(null);
  const photos = useRef(new Map<string, HTMLImageElement>());
  const logo = useRef<HTMLCanvasElement | null>(null);
  const drag = useRef<{ index: number; x: number; y: number; moved: boolean } | null>(null);

  const suffix = t("topCoord.coordinatorSuffix");
  const titleSuffix = t("topCoord.titleSuffix");

  const query = useQuery({
    queryKey: ["top-coordinators", month],
    queryFn: () => topCoordinatorsApi.get(month),
  });

  // Ma'lumot kelganda — saqlangan qoralama yoki reytingdan yangi shablon
  useEffect(() => {
    if (!query.data) return;
    setDraft(loadDraft(query.data.month) ?? buildDraft(query.data, suffix, titleSuffix));
    setSelected(null);
  }, [query.data, suffix, titleSuffix]);

  // Har o'zgarishda qoralama saqlanadi
  useEffect(() => {
    if (draft) saveDraft(draft);
  }, [draft]);

  // Logotip bir marta yuklanadi
  useEffect(() => {
    const image = new Image();
    image.onload = () => {
      logo.current = downscale(image);
      setTick((value) => value + 1);
    };
    image.src = "/static/images/logo.png";
  }, []);

  // Shablondagi rasmlarni oldindan yuklab qo'yamiz
  useEffect(() => {
    if (!draft) return;
    for (const slot of draft.slots) {
      if (!slot.photo || photos.current.has(slot.photo)) continue;
      const image = new Image();
      image.onload = () => setTick((value) => value + 1);
      image.onerror = () => setTick((value) => value + 1);
      image.src = slot.photo;
      photos.current.set(slot.photo, image);
    }
  }, [draft]);

  // Shriftlar yuklangach qayta chizamiz (Manrope / Inter)
  useEffect(() => {
    if (!document.fonts) return;
    void Promise.all([
      document.fonts.load(`800 84px Manrope`),
      document.fonts.load(`800 31px Manrope`),
      document.fonts.load(`500 23px Inter`),
    ]).then(() => setTick((value) => value + 1));
  }, []);

  // Chizish
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !draft) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const frame = requestAnimationFrame(() =>
      drawPoster(ctx, draft, { logo: logo.current, photos: photos.current }),
    );
    return () => cancelAnimationFrame(frame);
  }, [draft, tick]);

  const updateSlot = useCallback((index: number, patch: Partial<PosterSlot>) => {
    setDraft((current) =>
      current
        ? { ...current, slots: current.slots.map((slot, i) => (i === index ? { ...slot, ...patch } : slot)) }
        : current,
    );
  }, []);

  const missing = useMemo(
    () => (draft?.slots ?? []).map((slot, index) => ({ slot, index })).filter(({ slot }) => !slot.photo),
    [draft],
  );
  const usedIds = useMemo(() => new Set((draft?.slots ?? []).map((slot) => slot.userId)), [draft]);
  const candidates = query.data?.candidates ?? [];

  const [templateOpen, setTemplateOpen] = useState(false);

  // E'lon holati: tasdiqlangan bo'lsa koordinatorlar kabinetida sertifikat chiqadi
  const announcement = useQuery({
    queryKey: ["top-announced", month],
    queryFn: () => topCoordinatorsApi.announced(month),
  });
  /** E'lon rasmi (yangilik muqovasi): tayyor shablon PNG qilib yuklanadi */
  const posterImage = async (): Promise<string | null> => {
    const canvas = canvasRef.current;
    if (!canvas || !draft) return null;
    try {
      await Promise.all(
        [...photos.current.values()].map((image) =>
          image.complete ? Promise.resolve() : new Promise((resolve) => {
            image.addEventListener("load", resolve, { once: true });
            image.addEventListener("error", resolve, { once: true });
          }),
        ),
      );
      const ctx = canvas.getContext("2d");
      if (!ctx) return null;
      drawPoster(ctx, draft, { logo: logo.current, photos: photos.current });
      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
      if (!blob) return null;
      const result = await cabinetApi.upload(new File([blob], `eng-faol-koordinatorlar-${draft.month}.jpg`, { type: "image/jpeg" }));
      return result.url;
    } catch {
      // Rasm yuklanmasa ham e'lon (va yangilik) chiqaveradi
      return null;
    }
  };
  const announce = useMutation({
    mutationFn: async () => {
      const ids = (draft?.slots ?? []).map((slot) => slot.userId).filter((id): id is string => Boolean(id));
      const image = await posterImage();
      return topCoordinatorsApi.announce(month, ids, image);
    },
    onSuccess: (result) => {
      void announcement.refetch();
      setNotice({ tone: "ok", text: t("topCoord.announced", { count: result.items.length }) });
    },
    onError: (err) => setNotice({ tone: "error", text: errorMessage(err) }),
  });
  const cancelAnnounce = useMutation({
    mutationFn: () => topCoordinatorsApi.cancelAnnouncement(month),
    onSuccess: () => {
      void announcement.refetch();
      setNotice({ tone: "ok", text: t("topCoord.announceCancelled") });
    },
    onError: (err) => setNotice({ tone: "error", text: errorMessage(err) }),
  });

  const remind = useMutation({
    mutationFn: () =>
      topCoordinatorsApi.remindPhoto(
        missing.map(({ slot }) => slot.userId).filter((id): id is string => Boolean(id)),
      ),
    onSuccess: (result) => setNotice({ tone: "ok", text: t("topCoord.reminded", { count: result.sent }) }),
    onError: (err) => setNotice({ tone: "error", text: errorMessage(err) }),
  });

  // ------------------------------------------------------------ rasm yuklash
  const pickPhoto = (index: number) => {
    pendingSlot.current = index;
    fileRef.current?.click();
  };

  const onFile = async (file: File) => {
    const index = pendingSlot.current;
    if (index === null) return;
    if (!file.type.startsWith("image/")) {
      setNotice({ tone: "error", text: t("topCoord.photoError") });
      return;
    }
    setUploading(index);
    setNotice(null);
    try {
      const result = await cabinetApi.upload(file);
      updateSlot(index, { photo: result.url, zoom: 1, fx: 0.5, fy: 0.42 });
    } catch (err) {
      setNotice({ tone: "error", text: `${t("topCoord.photoError")}: ${errorMessage(err)}` });
    } finally {
      setUploading(null);
    }
  };

  // -------------------------------------------------- rasmni sichqonchada surish
  const toPoster = (clientX: number, clientY: number) => {
    const rect = overlayRef.current?.getBoundingClientRect();
    if (!rect) return { x: 0, y: 0, ratio: 1 };
    const ratio = POSTER_W / rect.width;
    return { x: (clientX - rect.left) * ratio, y: (clientY - rect.top) * ratio, ratio };
  };

  const onPhotoDown = (index: number, event: React.PointerEvent) => {
    event.preventDefault();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    drag.current = { index, x: event.clientX, y: event.clientY, moved: false };
    setSelected({ kind: "slot", index });
  };

  const onPhotoMove = (event: React.PointerEvent) => {
    const state = drag.current;
    if (!state || !draft) return;
    const dxClient = event.clientX - state.x;
    const dyClient = event.clientY - state.y;
    if (!state.moved && Math.hypot(dxClient, dyClient) < 4) return;
    state.moved = true;

    const slot = draft.slots[state.index];
    const image = slot.photo ? photos.current.get(slot.photo) : undefined;
    if (!image || !image.naturalWidth) return;

    const { ratio } = toPoster(0, 0);
    const { cx, cy } = slotCenter(state.index);
    const place = photoPlacement({ width: image.naturalWidth, height: image.naturalHeight }, slot, cx, cy);
    const inner = RADIUS - 4;
    updateSlot(state.index, {
      fx: clamp(place.fx - (dxClient * ratio) / place.dw, inner / place.dw, 1 - inner / place.dw),
      fy: clamp(place.fy - (dyClient * ratio) / place.dh, inner / place.dh, 1 - inner / place.dh),
    });
    state.x = event.clientX;
    state.y = event.clientY;
  };

  const onPhotoUp = () => {
    const state = drag.current;
    drag.current = null;
    // Surilmagan bo'lsa — oddiy bosish: yangi rasm tanlash
    if (state && !state.moved) pickPhoto(state.index);
  };

  // ------------------------------------------------------------ amallar
  const swap = (index: number, userId: string) => {
    const row = candidates.find((item) => item.user_id === userId);
    if (!row || !draft) return;
    setDraft({ ...draft, slots: draft.slots.map((slot, i) => (i === index ? slotFrom(row, suffix) : slot)) });
  };

  const move = (index: number, step: -1 | 1) => {
    if (!draft) return;
    const target = index + step;
    if (target < 0 || target > 9) return;
    const slots = [...draft.slots];
    [slots[index], slots[target]] = [slots[target], slots[index]];
    setDraft({ ...draft, slots });
    setSelected({ kind: "slot", index: target });
  };

  const reset = () => {
    if (!query.data || !window.confirm(t("topCoord.confirmReset"))) return;
    clearDraft(query.data.month);
    setDraft(buildDraft(query.data, suffix, titleSuffix));
    setSelected(null);
  };

  const download = async () => {
    const canvas = canvasRef.current;
    if (!canvas || !draft) return;
    if (missing.length > 0 && !window.confirm(t("topCoord.confirmExport", { count: missing.length }))) return;
    // Barcha rasmlar yuklanganiga ishonch hosil qilamiz
    await Promise.all(
      [...photos.current.values()].map((image) =>
        image.complete ? Promise.resolve() : new Promise((resolve) => {
          image.addEventListener("load", resolve, { once: true });
          image.addEventListener("error", resolve, { once: true });
        }),
      ),
    );
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    drawPoster(ctx, draft, { logo: logo.current, photos: photos.current });
    canvas.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `eng-faol-koordinatorlar-${draft.month}.png`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    }, "image/png");
  };

  const active = selected?.kind === "slot" && draft ? draft.slots[selected.index] : null;
  const activeIndex = selected?.kind === "slot" ? selected.index : -1;

  return (
    <div className="space-y-5">
      {/* --------------------------------------------------- sarlavha */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 font-display text-xl font-extrabold sm:text-2xl">
            <Trophy className="h-6 w-6 text-gold-500" aria-hidden />
            {t("topCoord.title")}
          </h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("topCoord.subtitle")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            className={cn(inputClass, "h-10 w-auto")}
            value={month}
            onChange={(event) => setMonth(event.target.value)}
            aria-label={t("topCoord.month")}
          >
            {months.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
          <Button variant="outline" size="sm" onClick={reset} disabled={!draft}>
            <RotateCcw className="h-4 w-4" aria-hidden />
            {t("topCoord.reset")}
          </Button>
          <Button variant="outline" size="sm" onClick={() => void download()} disabled={!draft}>
            <Download className="h-4 w-4" aria-hidden />
            {t("topCoord.download")}
          </Button>
          <Button variant="outline" size="sm" onClick={() => setTemplateOpen(true)}>
            <ScrollText className="h-4 w-4" aria-hidden />
            {t("awardTemplate.open")}
          </Button>
          <Button
            size="sm"
            variant="gold"
            loading={announce.isPending}
            disabled={!draft || !draft.slots.some((slot) => slot.userId)}
            onClick={() => {
              if (window.confirm(t("topCoord.confirmAnnounce"))) announce.mutate();
            }}
          >
            <Megaphone className="h-4 w-4" aria-hidden />
            {announcement.data?.items.length ? t("topCoord.reannounce") : t("topCoord.announce")}
          </Button>
        </div>
      </div>

      {/* E'lon holati */}
      {announcement.data && announcement.data.items.length > 0 && (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          <Trophy className="h-5 w-5 shrink-0" aria-hidden />
          <p className="min-w-0 flex-1">
            {t("topCoord.announcedInfo", { count: announcement.data.items.length })}
          </p>
          <button
            type="button"
            onClick={() => {
              if (window.confirm(t("topCoord.confirmCancelAnnounce"))) cancelAnnounce.mutate();
            }}
            className="text-xs font-semibold text-red-700 hover:underline"
          >
            {t("topCoord.cancelAnnounce")}
          </button>
        </div>
      )}

      {notice && (
        <p
          className={cn(
            "rounded-md px-4 py-3 text-sm",
            notice.tone === "ok" ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700",
          )}
          role="status"
        >
          {notice.text}
        </p>
      )}

      {/* ---------------------------------------- rasmsizlar ogohlantirishi */}
      {draft && missing.length > 0 && (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden />
          <div className="min-w-0 flex-1">
            <p className="font-semibold">{t("topCoord.missing", { count: missing.length })}</p>
            <p className="text-xs text-amber-800">{t("topCoord.missingHint")}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {missing.map(({ slot, index }) => (
                <button
                  key={index}
                  type="button"
                  onClick={() => setSelected({ kind: "slot", index })}
                  className="rounded-full bg-white px-2.5 py-1 text-xs font-medium text-amber-900 ring-1 ring-amber-200 hover:bg-amber-100"
                >
                  {index + 1}. {slot.name}
                </button>
              ))}
            </div>
          </div>
          <Button
            size="sm"
            variant="gold"
            loading={remind.isPending}
            disabled={!missing.some(({ slot }) => slot.userId)}
            onClick={() => remind.mutate()}
          >
            <BellRing className="h-4 w-4" aria-hidden />
            {t("topCoord.remind")}
          </Button>
        </div>
      )}

      {query.isLoading || !draft ? (
        query.isError ? (
          <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage(query.error)}</p>
        ) : (
          <Skeleton className="aspect-[16/9] w-full" />
        )
      ) : (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
          {/* --------------------------------------------------- shablon */}
          <div className="min-w-0">
            <div className="relative overflow-hidden rounded-lg shadow-card">
              <canvas
                ref={canvasRef}
                width={POSTER_W}
                height={POSTER_H}
                className="block h-auto w-full"
                aria-label={t("topCoord.title")}
              />

              {/* Bosiladigan maydonlar */}
              <div ref={overlayRef} className="absolute inset-0 select-none">
                <button
                  type="button"
                  onClick={() => setSelected({ kind: "title" })}
                  className={cn(
                    "absolute rounded-md outline-none transition-colors hover:bg-white/5",
                    selected?.kind === "title" && "outline-dashed outline-2 outline-gold-400",
                  )}
                  style={{
                    left: pct(TITLE_BOX.x, POSTER_W),
                    top: pct(TITLE_BOX.y, POSTER_H),
                    width: pct(TITLE_BOX.w, POSTER_W),
                    height: pct(TITLE_BOX.h, POSTER_H),
                  }}
                  aria-label={t("topCoord.heading")}
                />

                {draft.slots.map((slot, index) => {
                  const cx = COLUMNS[index % 5];
                  const row = ROWS[index < 5 ? 0 : 1];
                  const isActive = activeIndex === index;
                  const size = (RADIUS + 6) * 2;
                  return (
                    <div key={index}>
                      {/* Rasm: bosish — almashtirish, surish — joylashtirish */}
                      <div
                        role="button"
                        tabIndex={0}
                        title={t("topCoord.hintClick")}
                        onPointerDown={(event) => onPhotoDown(index, event)}
                        onPointerMove={onPhotoMove}
                        onPointerUp={onPhotoUp}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") pickPhoto(index);
                        }}
                        className={cn(
                          "absolute cursor-grab touch-none rounded-full outline-none transition-shadow active:cursor-grabbing",
                          isActive ? "ring-4 ring-gold-400" : "hover:ring-2 hover:ring-white/60",
                        )}
                        style={{
                          left: pct(cx - size / 2, POSTER_W),
                          top: pct(row.cy - size / 2, POSTER_H),
                          width: pct(size, POSTER_W),
                          height: pct(size, POSTER_H),
                        }}
                      >
                        {uploading === index && (
                          <span className="absolute inset-0 flex items-center justify-center rounded-full bg-black/45">
                            <Loader2 className="h-6 w-6 animate-spin text-white" aria-hidden />
                          </span>
                        )}
                        {!slot.photo && uploading !== index && (
                          <span className="pointer-events-none absolute -bottom-1 left-1/2 inline-flex -translate-x-1/2 items-center gap-1 whitespace-nowrap rounded-full bg-red-600 px-2 py-0.5 text-[10px] font-bold text-white shadow sm:text-xs">
                            <ImageOff className="h-3 w-3" aria-hidden />
                            {t("topCoord.noPhoto")}
                          </span>
                        )}
                      </div>

                      {/* Matn */}
                      <button
                        type="button"
                        onClick={() => setSelected({ kind: "slot", index })}
                        className={cn(
                          "absolute rounded outline-none transition-colors hover:bg-white/5",
                          isActive && "outline-dashed outline-2 outline-gold-400",
                        )}
                        style={{
                          left: pct(cx - TEXT_MAX / 2, POSTER_W),
                          top: pct(row.name - 26, POSTER_H),
                          width: pct(TEXT_MAX, POSTER_W),
                          height: pct(row.line2 - row.name + 44, POSTER_H),
                        }}
                        aria-label={`${t("topCoord.slot", { n: index + 1 })}: ${slot.name}`}
                      />
                    </div>
                  );
                })}
              </div>
            </div>
            <p className="mt-2 flex items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]">
              <MousePointerClick className="h-3.5 w-3.5 shrink-0" aria-hidden />
              {t("topCoord.hintClick")} · {t("topCoord.saved")}
            </p>
          </div>

          {/* ----------------------------------------------- tahrirlash paneli */}
          <aside className="surface h-fit space-y-4 rounded-lg p-4">
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-[rgb(var(--text-muted))]">
                {t("topCoord.ring")}
              </p>
              <div className="flex gap-2">
                {RING_COLORS.map((color) => (
                  <button
                    key={color}
                    type="button"
                    onClick={() => setDraft({ ...draft, ring: color })}
                    className={cn(
                      "flex h-8 w-8 items-center justify-center rounded-full border border-black/10",
                      draft.ring === color && "ring-2 ring-brand-600 ring-offset-2",
                    )}
                    style={{ background: color }}
                    aria-label={color}
                  >
                    {draft.ring === color && <Check className="h-4 w-4 text-brand-900" aria-hidden />}
                  </button>
                ))}
              </div>
            </div>

            <hr className="border-[rgb(var(--border))]" />

            {selected?.kind === "title" && (
              <div className="space-y-3">
                <p className="font-semibold">{t("topCoord.heading")}</p>
                <Field label={t("topCoord.line1")}>
                  <input
                    className={inputClass}
                    value={draft.title1}
                    maxLength={60}
                    onChange={(event) => setDraft({ ...draft, title1: event.target.value })}
                  />
                </Field>
                <Field label={t("topCoord.line2")}>
                  <input
                    className={inputClass}
                    value={draft.title2}
                    maxLength={60}
                    onChange={(event) => setDraft({ ...draft, title2: event.target.value })}
                  />
                </Field>
              </div>
            )}

            {active && (
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-semibold">{t("topCoord.slot", { n: activeIndex + 1 })}</p>
                  <div className="flex gap-1">
                    <button
                      type="button"
                      onClick={() => move(activeIndex, -1)}
                      disabled={activeIndex === 0}
                      className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600 disabled:opacity-30"
                      aria-label={t("topCoord.moveLeft")}
                      title={t("topCoord.moveLeft")}
                    >
                      <ArrowLeft className="h-4 w-4" aria-hidden />
                    </button>
                    <button
                      type="button"
                      onClick={() => move(activeIndex, 1)}
                      disabled={activeIndex === 9}
                      className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600 disabled:opacity-30"
                      aria-label={t("topCoord.moveRight")}
                      title={t("topCoord.moveRight")}
                    >
                      <ArrowRight className="h-4 w-4" aria-hidden />
                    </button>
                  </div>
                </div>

                {!active.photo && (
                  <p className="flex items-start gap-2 rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
                    {t("topCoord.missingHint")}
                  </p>
                )}

                {/* Rasm */}
                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wide text-[rgb(var(--text-muted))]">
                    {t("topCoord.photo")}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" variant="outline" onClick={() => pickPhoto(activeIndex)} loading={uploading === activeIndex}>
                      <Camera className="h-4 w-4" aria-hidden />
                      {active.photo ? t("topCoord.changePhoto") : t("topCoord.uploadPhoto")}
                    </Button>
                    {active.photo && (
                      <Button size="sm" variant="ghost" onClick={() => updateSlot(activeIndex, { photo: null })}>
                        <ImageOff className="h-4 w-4" aria-hidden />
                        {t("topCoord.removePhoto")}
                      </Button>
                    )}
                    {active.originalPhoto && active.photo !== active.originalPhoto && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => updateSlot(activeIndex, { photo: active.originalPhoto, zoom: 1, fx: 0.5, fy: 0.4 })}
                      >
                        <Undo2 className="h-4 w-4" aria-hidden />
                        {t("topCoord.originalPhoto")}
                      </Button>
                    )}
                  </div>
                  {active.photo && (
                    <label className="block">
                      <span className="mb-1 block text-xs text-[rgb(var(--text-muted))]">
                        {t("topCoord.zoom")}: {active.zoom.toFixed(1)}×
                      </span>
                      <input
                        type="range"
                        min={1}
                        max={3}
                        step={0.05}
                        value={active.zoom}
                        onChange={(event) => updateSlot(activeIndex, { zoom: Number(event.target.value) })}
                        className="w-full accent-brand-600"
                      />
                    </label>
                  )}
                </div>

                {/* Matnlar */}
                <Field label={t("topCoord.name")}>
                  <input
                    className={inputClass}
                    value={active.name}
                    maxLength={60}
                    onChange={(event) => updateSlot(activeIndex, { name: event.target.value })}
                  />
                </Field>
                <Field label={t("topCoord.region")}>
                  <input
                    className={inputClass}
                    value={active.line1}
                    maxLength={60}
                    onChange={(event) => updateSlot(activeIndex, { line1: event.target.value })}
                  />
                </Field>
                <Field label={t("topCoord.regionLine2")}>
                  <input
                    className={inputClass}
                    value={active.line2}
                    maxLength={60}
                    onChange={(event) => updateSlot(activeIndex, { line2: event.target.value })}
                  />
                </Field>

                {/* Koordinatorni almashtirish */}
                <Field label={t("topCoord.swap")}>
                  <select
                    className={inputClass}
                    value=""
                    onChange={(event) => event.target.value && swap(activeIndex, event.target.value)}
                  >
                    <option value="">{t("topCoord.swapPlaceholder")}</option>
                    {candidates
                      .filter((row) => !usedIds.has(row.user_id))
                      .map((row) => (
                        <option key={row.user_id} value={row.user_id}>
                          {row.rank}. {shortName(row.full_name)} — {row.month_points}
                          {row.photo_url ? "" : ` (${t("topCoord.noPhoto")})`}
                        </option>
                      ))}
                  </select>
                </Field>
              </div>
            )}

            {!selected && (
              <p className="flex items-start gap-2 text-sm text-[rgb(var(--text-muted))]">
                <UserRoundCog className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                {t("topCoord.selectSlot")}
              </p>
            )}
          </aside>
        </div>
      )}

      {/* ------------------------------------------------------ oy reytingi */}
      {query.data && (
        <section className="surface overflow-hidden rounded-lg">
          <h2 className="border-b border-[rgb(var(--border))] px-4 py-3 font-display text-base font-bold">
            {t("topCoord.ranking")}
          </h2>
          {candidates.length === 0 ? (
            <p className="px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">{t("topCoord.empty")}</p>
          ) : (
            <div className="max-h-[420px] overflow-auto">
              <table className="w-full min-w-[640px] text-sm">
                <thead className="sticky top-0 bg-[rgb(var(--surface-muted))] text-left text-xs text-[rgb(var(--text-muted))]">
                  <tr>
                    <th className="px-4 py-2 font-medium">{t("topCoord.rank")}</th>
                    <th className="px-4 py-2 font-medium">{t("topCoord.name")}</th>
                    <th className="px-4 py-2 font-medium">{t("topCoord.region")}</th>
                    <th className="px-4 py-2 text-right font-medium">{t("topCoord.points")}</th>
                    <th className="px-4 py-2 text-right font-medium">{t("topCoord.reportScore")}</th>
                    <th className="px-4 py-2 font-medium">{t("topCoord.photo")}</th>
                    <th className="px-4 py-2" />
                  </tr>
                </thead>
                <tbody>
                  {candidates.map((row) => {
                    const inPoster = usedIds.has(row.user_id);
                    return (
                      <tr key={row.user_id} className="border-t border-[rgb(var(--border))]">
                        <td className="px-4 py-2 font-semibold">{row.rank}</td>
                        <td className="px-4 py-2">{row.full_name}</td>
                        <td className="px-4 py-2 text-[rgb(var(--text-muted))]">{row.region ?? "—"}</td>
                        <td className="px-4 py-2 text-right font-semibold">{row.month_points}</td>
                        <td className="px-4 py-2 text-right">{row.report_score ?? "—"}</td>
                        <td className="px-4 py-2">
                          {row.photo_url ? (
                            <Check className="h-4 w-4 text-emerald-600" aria-label="✓" />
                          ) : (
                            <span className="text-xs font-medium text-red-600">{t("topCoord.noPhoto")}</span>
                          )}
                        </td>
                        <td className="px-4 py-2 text-right">
                          {inPoster ? (
                            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                              {t("topCoord.inPoster")}
                            </span>
                          ) : (
                            activeIndex >= 0 && (
                              <button
                                type="button"
                                onClick={() => swap(activeIndex, row.user_id)}
                                className="rounded-md px-2 py-1 text-xs font-semibold text-brand-600 hover:bg-brand-50"
                              >
                                {t("topCoord.place")}
                              </button>
                            )
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      <input
        ref={fileRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) void onFile(file);
          event.target.value = "";
        }}
      />
      <AwardTemplateEditor
        open={templateOpen}
        onClose={() => setTemplateOpen(false)}
        sample={{
          fullName: draft?.slots.find((slot) => slot.userId)?.name ?? "Familiya Ism",
          region: draft?.slots.find((slot) => slot.userId)?.line1 || null,
          monthLabel: query.data ? `${query.data.month.slice(0, 4)}-yil ${query.data.month_label}` : "2026-yil oktabr",
        }}
      />
    </div>
  );
}
