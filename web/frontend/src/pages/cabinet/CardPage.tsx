import {
  Award,
  BadgeCheck,
  CalendarDays,
  Download,
  FileBadge,
  IdCard,
  Link2,
  MapPin,
  Maximize2,
  RotateCw,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { AwardCertificatesSection } from "@/components/cabinet/AwardCertificatesSection";
import { EventBadgesSection } from "@/components/cabinet/EventBadgesSection";
import { EmptyState } from "@/components/ui/ErrorState";
import { Modal } from "@/components/ui/Modal";
import { Field, inputClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import {
  useBotProfile,
  useCardImages,
  useDeleteCertificate,
  useMyCertificates,
} from "@/hooks/useCabinet";
import { cabinetApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";

/** Guvohnoma va sertifikatlar — soliq.uz uslubida, telefon uchun ham qulay. */
export default function CardPage() {
  const { t } = useTranslation();
  const user = useAuthStore((state) => state.user);
  const { data, isLoading, refetch } = useBotProfile();
  const certificates = useMyCertificates();
  const removeCertificate = useDeleteCertificate();
  //: Qaysi sertifikatni o'chirish tasdiqlanmoqda
  const [confirmCode, setConfirmCode] = useState<string | null>(null);
  const images = useCardImages(Boolean(data?.card));
  // To'liq ekranda ko'rish — guvohnomadagi yozuvlar aniq ko'rinsin
  const [zoom, setZoom] = useState<string | null>(null);
  const [flipped, setFlipped] = useState(false);
  const [phone, setPhone] = useState("");
  const [linking, setLinking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-64" />
        <Skeleton className="h-40" />
      </div>
    );
  }

  const link = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setLinking(true);
    try {
      await cabinetApi.linkTelegram(phone.trim());
      await refetch();
      setPhone("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLinking(false);
    }
  };

  // --- A'zo: guvohnoma faqat koordinatorlarga beriladi ---
  if (!data?.card && user?.role === "member") {
    return (
      <div className="space-y-6">
        <header>
          <h1 className="font-display text-2xl font-extrabold">{t("card.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("card.subtitle")}</p>
        </header>

        <section className="surface rounded-lg p-6">
          <div className="mx-auto max-w-lg text-center">
            <span className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-amber-50">
              <IdCard className="h-7 w-7 text-amber-600" aria-hidden />
            </span>
            <h2 className="font-display text-lg font-bold">{t("card.memberTitle")}</h2>
            <p className="mt-2 text-sm text-[rgb(var(--text-muted))]">{t("card.memberHint")}</p>
            <p className="mt-3 rounded-md bg-[rgb(var(--surface-muted))] p-3 text-sm">
              {t("card.memberHow")}
            </p>
            <Link
              to="/cabinet/rating"
              className="mt-4 inline-flex h-10 items-center rounded-md bg-brand-600 px-4 text-sm font-semibold text-white hover:bg-brand-700"
            >
              {t("card.memberRating")}
            </Link>
          </div>
        </section>

        <AwardCertificatesSection />
        <EventBadgesSection />
      </div>
    );
  }

  // --- Guvohnoma ham, botdagi ma'lumot ham yo'q: faqat bog'lash taklifi ---
  if (!data?.linked && !data?.card) {
    return (
      <div className="space-y-6">
        <header>
          <h1 className="font-display text-2xl font-extrabold">{t("card.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("card.subtitle")}</p>
        </header>

        <section className="surface rounded-lg p-6">
          <div className="mx-auto max-w-md text-center">
            <span className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-brand-50">
              <Link2 className="h-7 w-7 text-brand-600" aria-hidden />
            </span>
            <h2 className="font-display text-lg font-bold">{t("card.linkTitle")}</h2>
            <p className="mt-2 text-sm text-[rgb(var(--text-muted))]">{t("card.linkHint")}</p>

            <form onSubmit={link} className="mt-5 space-y-3 text-left">
              {error && <p className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}
              <Field label={t("profile.phone")}>
                <input
                  className={inputClass}
                  value={phone}
                  required
                  placeholder="+998 90 123 45 67"
                  onChange={(event) => setPhone(event.target.value)}
                />
              </Field>
              <button
                type="submit"
                disabled={linking}
                className="h-11 w-full rounded-md bg-brand-600 px-5 text-sm font-semibold text-white disabled:opacity-60"
              >
                {t("card.linkButton")}
              </button>
            </form>
          </div>
        </section>

        <AwardCertificatesSection />
        <EventBadgesSection />
      </div>
    );
  }

  const card = data.card;
  const myCerts = certificates.data ?? [];

  return (
    <div className="space-y-6">
      <header>
        <h1 className="font-display text-2xl font-extrabold">{t("card.title")}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("card.subtitle")}</p>
      </header>

      {data.frozen && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {t("card.frozen")}
        </p>
      )}

      {card && !data.has_photo && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-800">
          <span>{t("card.needPhoto")}</span>
          <Link
            to="/cabinet/profile"
            className="inline-flex h-9 items-center rounded-md bg-brand-600 px-4 text-xs font-semibold text-white hover:bg-brand-700"
          >
            {t("card.uploadPhoto")}
          </Link>
        </div>
      )}

      {/* -------------------------------------------------- guvohnoma */}
      {card ? (
        <section className="space-y-4">
          <div className="mx-auto w-full max-w-[560px]">
            {/* Karta: bosilganda aylanadi */}
            {images.isLoading && <Skeleton className="aspect-[1.586/1] w-full rounded-xl" />}
            {images.isError && (
              <p className="rounded-lg bg-rose-50 p-4 text-center text-sm text-rose-700">
                {t("card.imageError")}
              </p>
            )}
            <button
              type="button"
              onClick={() => setFlipped((value) => !value)}
              className={cn("group block w-full [perspective:1600px]", !images.data && "hidden")}
              aria-label={t("card.flip")}
            >
              <div
                className={cn(
                  "relative aspect-[1.586/1] w-full transition-transform duration-700 [transform-style:preserve-3d]",
                  flipped && "[transform:rotateY(180deg)]",
                )}
              >
                <img
                  src={images.data?.front}
                  alt={t("card.front")}
                  decoding="async"
                  className="absolute inset-0 h-full w-full rounded-xl object-contain shadow-card [backface-visibility:hidden]"
                />
                <img
                  src={images.data?.back}
                  alt={t("card.back")}
                  decoding="async"
                  className="absolute inset-0 h-full w-full rounded-xl object-contain shadow-card [backface-visibility:hidden] [transform:rotateY(180deg)]"
                />
              </div>
            </button>

            <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
              <button
                type="button"
                onClick={() => setFlipped((value) => !value)}
                className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600"
              >
                <RotateCw className="h-4 w-4" aria-hidden />
                {flipped ? t("card.showFront") : t("card.showBack")}
              </button>
              <button
                type="button"
                onClick={() =>
                  setZoom((flipped ? images.data?.back : images.data?.front) ?? null)
                }
                disabled={!images.data}
                className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600 disabled:opacity-50"
              >
                <Maximize2 className="h-4 w-4" aria-hidden />
                {t("card.zoom")}
              </button>
              <a
                href={images.data?.front}
                download={`guvohnoma_${card.card_id}_old.png`}
                className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
              >
                <Download className="h-4 w-4" aria-hidden />
                {t("card.downloadFront")}
              </a>
              <a
                href={images.data?.back}
                download={`guvohnoma_${card.card_id}_orqa.png`}
                className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium transition-colors hover:border-brand-600 hover:text-brand-600"
              >
                <Download className="h-4 w-4" aria-hidden />
                {t("card.downloadBack")}
              </a>
            </div>
          </div>

          {/* Ma'lumotlar */}
          <div className="surface rounded-lg p-5">
            <div className="mb-4 flex items-center gap-2">
              <BadgeCheck className="h-5 w-5 text-emerald-600" aria-hidden />
              <span className="font-semibold text-emerald-700">{t("card.valid")}</span>
            </div>

            <dl className="grid gap-4 sm:grid-cols-2">
              {[
                { label: t("card.owner"), value: card.full_name, icon: FileBadge },
                { label: t("card.cardId"), value: card.number || card.card_id, icon: ShieldCheck, mono: true },
                { label: t("card.region"), value: card.region, icon: MapPin },
                { label: t("card.position"), value: card.position, icon: Award },
                { label: t("card.issued"), value: card.issued_date, icon: CalendarDays },
                { label: t("card.expires"), value: card.expires_date, icon: CalendarDays },
              ]
                .filter((row) => row.value)
                .map(({ label, value, icon: Icon, mono }) => (
                  <div key={label} className="flex items-start gap-3">
                    <Icon className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden />
                    <div className="min-w-0">
                      <dt className="text-xs text-[rgb(var(--text-muted))]">{label}</dt>
                      <dd className={cn("font-medium", mono && "font-mono tracking-wider")}>{value}</dd>
                    </div>
                  </div>
                ))}
            </dl>

            <Link
              to={`/verify/${card.verify_code ?? card.card_id}`}
              className="mt-5 inline-flex items-center gap-1.5 text-sm font-medium text-brand-600 hover:underline"
            >
              <ShieldCheck className="h-4 w-4" aria-hidden />
              {t("card.publicCheck")}
            </Link>
          </div>
        </section>
      ) : (
        <EmptyState message={t("card.noCard")} />
      )}

      {/* ------------------------- «Eng faol koordinator» sertifikatlari */}
      <AwardCertificatesSection />
        <EventBadgesSection />

      {/* ---------------------------------------------- sertifikatlar */}
      <section>
        <h2 className="mb-3 flex items-center gap-2 font-display text-base font-bold">
          <Sparkles className="h-5 w-5 text-gold-500" aria-hidden />
          {t("card.certificates")}
          {myCerts.length > 0 && (
            <span className="rounded-full bg-brand-50 px-2 py-0.5 text-xs font-semibold text-brand-700">
              {myCerts.length}
            </span>
          )}
        </h2>

        {certificates.isLoading && <Skeleton className="h-32" />}

        {!certificates.isLoading && myCerts.length === 0 ? (
          <p className="surface rounded-lg p-6 text-center text-sm text-[rgb(var(--text-muted))]">
            {t("card.noCertificates")}
          </p>
        ) : (
          <ul className="grid gap-4 sm:grid-cols-2">
            {myCerts.map((item) => (
              <li key={`${item.kind}-${item.code}`} className="surface overflow-hidden rounded-lg">
                {/* Ustiga bosilsa — sertifikat sahifasi (QR va yuklab olish bilan) */}
                <Link to={`/certificates/${item.code}`} className="block bg-white">
                  <img
                    src={item.image_url}
                    alt={item.title ?? item.code}
                    loading="lazy"
                    className="h-40 w-full object-cover transition-transform duration-500 hover:scale-[1.03]"
                    onError={(event) => {
                      (event.currentTarget as HTMLImageElement).style.display = "none";
                    }}
                  />
                </Link>
                <div className="p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate font-semibold">{item.title ?? t("card.certificate")}</p>
                      <p className="mt-0.5 font-mono text-xs text-[rgb(var(--text-muted))]">
                        {item.code}
                      </p>
                    </div>
                    <span
                      className={cn(
                        "shrink-0 rounded px-2 py-0.5 text-xs font-medium",
                        item.kind === "test"
                          ? "bg-sky-50 text-sky-700"
                          : item.kind === "event"
                            ? "bg-brand-50 text-brand-700"
                            : "bg-emerald-50 text-emerald-700",
                      )}
                    >
                      {t(`card.kind.${item.kind}`)}
                    </span>
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[rgb(var(--text-muted))]">
                    {item.percent !== null && item.percent !== undefined && (
                      <span className="font-semibold text-brand-600">
                        {item.score}/{item.total} · {item.percent}%
                      </span>
                    )}
                    {item.issued_at && <span>{new Date(item.issued_at).toLocaleDateString()}</span>}
                    <Link to={`/certificates/${item.code}`} className="hover:text-brand-600">
                      {t("certificate.open")}
                    </Link>
                    <a
                      href={`${item.image_url}?download=true`}
                      download={`sertifikat_${item.code}.png`}
                      className="inline-flex items-center gap-1 hover:text-brand-600"
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden />
                      {t("certificate.download")}
                    </a>
                    <button
                      type="button"
                      onClick={() => setConfirmCode(item.code)}
                      className="inline-flex items-center gap-1 text-rose-600 hover:text-rose-700"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden />
                      {t("common.delete")}
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* O'chirishni tasdiqlash — bazadan butunlay yo'qoladi */}
      <Modal
        open={Boolean(confirmCode)}
        onClose={() => setConfirmCode(null)}
        title={t("card.deleteTitle")}
      >
        <p className="text-sm text-[rgb(var(--text-muted))]">
          {t("card.deleteWarning", { code: confirmCode ?? "" })}
        </p>
        <div className="mt-5 flex justify-end gap-2">
          <button
            type="button"
            onClick={() => setConfirmCode(null)}
            className="h-10 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium"
          >
            {t("common.cancel")}
          </button>
          <button
            type="button"
            disabled={removeCertificate.isPending}
            onClick={async () => {
              if (!confirmCode) return;
              try {
                await removeCertificate.mutateAsync(confirmCode);
              } catch (err) {
                setError(errorMessage(err));
              }
              setConfirmCode(null);
            }}
            className="inline-flex h-10 items-center gap-2 rounded-md bg-rose-600 px-4 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
          >
            <Trash2 className="h-4 w-4" aria-hidden />
            {t("common.delete")}
          </button>
        </div>
      </Modal>
      {/* To'liq ekranda ko'rish — yozuvlar aniq o'qiladi */}
      {zoom && (
        <button
          type="button"
          onClick={() => setZoom(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4"
          aria-label={t("common.close")}
        >
          <img
            src={zoom}
            alt={t("card.front")}
            className="max-h-full w-auto max-w-full rounded-lg object-contain"
          />
        </button>
      )}

    </div>
  );
}
