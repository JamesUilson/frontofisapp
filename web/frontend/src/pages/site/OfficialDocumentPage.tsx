import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Paperclip, Printer, ShieldCheck } from "lucide-react";
import QRCode from "qrcode";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { KadrSheet } from "@/components/official/KadrSheet";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { officialApi } from "@/lib/api";
import { mediaUrl } from "@/lib/utils";

/** Blankadagi QR kodning ko'rinish o'lchami (mm emas, piksel) */
const QR_SIZE = 52;

const MONTHS = [
  "yanvar",
  "fevral",
  "mart",
  "aprel",
  "may",
  "iyun",
  "iyul",
  "avgust",
  "sentabr",
  "oktabr",
  "noyabr",
  "dekabr",
];

/**
 * Rasmiy hujjat blankasi — A4 o'lchamida, ish yuritish qoidalariga mos.
 *
 * Tuzilishi: logotip va tashkilot nomi, ajratuvchi chiziq, sana va hujjat
 * raqami, murojaat etiluvchi, matn, imzo hamda tasdiq kodi bilan kichik QR.
 * Sahifani to'g'ridan-to'g'ri chop etish yoki PDF qilib saqlash mumkin.
 */
export default function OfficialDocumentPage() {
  const { t } = useTranslation();
  const { code = "" } = useParams();
  const [qrImage, setQrImage] = useState<string | null>(null);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["official", code],
    queryFn: () => officialApi.detail(code),
    enabled: Boolean(code),
    retry: false,
  });

  // QR kod — hujjatni tekshirish sahifasiga olib boradi.
  //
  // `toCanvas` canvas elementiga o'z inline `style` ini yozib qo'yadi va
  // CSS o'lchamini bosib ketadi. Shu sababli rasm sifatida chizamiz:
  // bitmap yirik (chop etishda aniq), ko'rinishi esa aniq {QR_SIZE} px.
  useEffect(() => {
    if (!data?.verify_code) {
      setQrImage(null);
      return;
    }
    const url = `${window.location.origin}/verify/${data.verify_code}`;
    let cancelled = false;

    void QRCode.toDataURL(url, {
      width: 208,
      margin: 0,
      errorCorrectionLevel: "M",
      color: { dark: "#000000", light: "#ffffff" },
    }).then((image) => {
      if (!cancelled) setQrImage(image);
    });

    return () => {
      cancelled = true;
    };
  }, [data?.verify_code]);

  if (isLoading) {
    return (
      <Container className="py-10">
        <Skeleton className="mx-auto h-[1100px] max-w-[794px]" />
      </Container>
    );
  }

  if (isError || !data) {
    return (
      <Container className="py-16">
        <EmptyState message={t("official.notFound")} />
        <div className="mt-6 text-center">
          <Link to="/verify" className="text-sm font-semibold text-brand-600 hover:underline">
            {t("official.goVerify")}
          </Link>
        </div>
      </Container>
    );
  }

  const head = data.letterhead;
  const signedAt = data.signed_at ? new Date(data.signed_at) : null;
  const dateLabel = signedAt
    ? `${signedAt.getFullYear()}-yil ${signedAt.getDate()}-${MONTHS[signedAt.getMonth()]}`
    : "";

  return (
    <Container className="py-8">
      {/* Boshqaruv tugmalari — chop etishda ko'rinmaydi */}
      <div className="mx-auto mb-5 flex max-w-[794px] flex-wrap items-center justify-between gap-3 print:hidden">
        <Link
          to="/cabinet/reports"
          className="inline-flex items-center gap-2 text-sm font-medium text-[rgb(var(--text-muted))] hover:text-brand-600"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden />
          {t("common.back")}
        </Link>
        <button
          type="button"
          onClick={() => window.print()}
          className="inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
        >
          <Printer className="h-4 w-4" aria-hidden />
          {t("official.print")}
        </button>
      </div>

      {data.kind === "kadr" && data.content ? (
        <KadrSheet
          content={data.content}
          letterhead={data.letterhead}
          docNumber={data.doc_number}
          date={data.signed_at}
          verifyCode={data.verify_code}
          approvedBy={data.signed_name}
          approvedAt={data.signed_at}
        />
      ) : (
      <>
      {/* ---------------------------------------------------------- blanka */}
      <article className="doc-sheet mx-auto max-w-[794px] bg-white px-[62px] py-[48px] text-[#0b0b0b] shadow-card print:max-w-none print:px-[18mm] print:py-[14mm] print:shadow-none">
        {/* ------------------------------------------------------ sarlavha */}
        <header className="flex items-center gap-4">
          <img
            src="/static/images/logo.png"
            alt=""
            className="h-[62px] w-[62px] shrink-0 object-contain"
            onError={(event) => {
              (event.currentTarget as HTMLImageElement).style.display = "none";
            }}
          />
          <div className="min-w-0 flex-1 text-center">
            <p className="text-[10.5px] font-semibold uppercase tracking-[0.06em] text-[#444]">
              {head.org_top}
            </p>
            <h1 className="mt-0.5 font-display text-[19px] font-extrabold uppercase leading-tight tracking-[0.04em]">
              {head.org_main}
            </h1>
            <p className="mt-1.5 text-[9.5px] leading-[1.6] text-[#555]">
              {head.address} · Tel.: {head.phone}
              <br />
              E-pochta: {head.email} · Veb-sayt: {head.website}
            </p>
          </div>
          {/* O'ng tomon logotip bilan muvozanat uchun bo'sh qoldiriladi */}
          <span className="h-[62px] w-[62px] shrink-0" aria-hidden />
        </header>

        <div className="mt-3 border-b-[2.5px] border-black" />
        <div className="mt-[2px] border-b border-black" />

        {/* ------------------------------------------- sana va hujjat raqami */}
        <div className="mt-6 flex items-end justify-between gap-6 text-[12px]">
          <span className="border-b border-black pb-0.5 font-semibold">{dateLabel}</span>
          <span className="border-b border-black pb-0.5 font-semibold">
            {data.doc_number}-son
          </span>
        </div>

        {/* ------------------------------------------------ murojaat etiluvchi */}
        {data.recipient && (
          <p className="ml-auto mt-7 max-w-[46%] text-right text-[12.5px] font-bold leading-[1.45]">
            {data.recipient}
          </p>
        )}

        {/* ------------------------------------------------------ hujjat matni */}
        <h2 className="mt-8 text-center text-[13px] font-bold leading-snug">{data.subject}</h2>

        {data.body && (
          <div className="mt-5 whitespace-pre-wrap text-justify indent-10 text-[12.5px] leading-[1.75]">
            {data.body}
          </div>
        )}

        {data.file_path && (
          <p className="mt-6 flex items-center gap-1.5 text-[11px] text-[#444]">
            <Paperclip className="h-3.5 w-3.5" aria-hidden />
            {t("official.attachment")}:{" "}
            <a
              href={mediaUrl(data.file_path) ?? "#"}
              target="_blank"
              rel="noreferrer noopener"
              className="font-semibold underline print:no-underline"
            >
              {data.file_path.split("/").pop()}
            </a>
          </p>
        )}

        {/* --------------------------------------------------- imzo va QR kod */}
        <div className="mt-12 flex items-center justify-between gap-6">
          <p className="max-w-[42%] text-[12.5px] font-bold leading-[1.45]">
            {data.signed_position}
          </p>

          {/* Tasdiq kodi — hujjat o'rtasida kichik QR */}
          <div className="flex shrink-0 flex-col items-center">
            {qrImage && (
              <img
                src={qrImage}
                alt={`QR ${data.verify_code}`}
                width={QR_SIZE}
                height={QR_SIZE}
                style={{ width: QR_SIZE, height: QR_SIZE }}
              />
            )}
            <span className="mt-1 font-mono text-[7px] tracking-wide text-[#666]">
              {data.verify_code}
            </span>
          </div>

          <p className="max-w-[38%] text-right text-[12.5px] font-bold leading-[1.45]">
            {data.signed_name}
          </p>
        </div>

        {/* ------------------------------------------------------------ ijrochi */}
        <footer className="mt-16 border-t border-[#ddd] pt-3 text-[9.5px] leading-[1.55] text-[#555]">
          {data.executor_name && <p>Ijrochi: {data.executor_name}</p>}
          {data.executor_phone && <p>Tel.: {data.executor_phone}</p>}
          <p className="mt-1.5">{t("official.verifyFooter", { code: data.verify_code })}</p>
        </footer>
      </article>
      </>
      )}

      <p className="mx-auto mt-5 flex max-w-[794px] items-center justify-center gap-2 text-center text-xs text-[rgb(var(--text-muted))] print:hidden">
        <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden />
        {t("official.verifyHint", { code: data.verify_code })}
      </p>
    </Container>
  );
}
