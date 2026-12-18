/**
 * HR arizasi blankasi (namuna: «Ariza — Pulatova J.»).
 *
 * Tepada faqat Yoshlar Front Ofisi nomi va logotipi (gerb va agentlik nomisiz),
 * rekvizitlar saytniki. Tasdiqlanmaguncha raqam va QR o'rni bo'sh turadi;
 * tasdiqlangach raqam, tasdiq kodi va QR avtomatik chiqadi.
 */
import QRCode from "qrcode";
import { Fragment, useEffect, useState, type ReactNode } from "react";

import type { DocumentLetterhead, KadrContent } from "@/types/cabinet";

const MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"];

export function uzDate(value: string | Date | null | undefined): string {
  const date = value ? new Date(value) : new Date();
  return `${date.getFullYear()}-yil ${date.getDate()}-${MONTHS[date.getMonth()]}`;
}

/** **qalin** belgilarini <b> ga aylantirish */
function Rich({ text }: { text: string }) {
  const parts = text.split(/\*\*(.+?)\*\*/g);
  return <>{parts.map((part, i) => (i % 2 ? <b key={i}>{part}</b> : <Fragment key={i}>{part}</Fragment>))}</>;
}

function Paragraphs({ text, indent = true }: { text?: string | null; indent?: boolean }) {
  if (!text) return null;
  return (
    <>
      {text
        .split("\n")
        .filter((line) => line.trim())
        .map((line, i) => (
          <p key={i} className={indent ? "indent-12" : ""}>
            <Rich text={line} />
          </p>
        ))}
    </>
  );
}

function PeopleBlock({ title, regions, kind }: { title: string; regions: KadrContent["regions"]; kind: "demote" | "promote" }) {
  const list = regions.filter((r) => r[kind].length > 0);
  if (list.length === 0) return null;
  return (
    <div className="mt-1">
      <p className="pl-12 font-bold">{title}</p>
      {list.map((region) => (
        <div key={region.code} className="pl-12">
          <p className="font-bold">{region.name} bo&lsquo;yicha:</p>
          <ol className="list-none">
            {region[kind].map((person, i) => (
              <li key={`${person.user_id ?? person.name}-${i}`}>
                {i + 1}. {person.name}
              </li>
            ))}
          </ol>
        </div>
      ))}
    </div>
  );
}

export function KadrSheet({
  content,
  letterhead,
  docNumber,
  date,
  verifyCode,
  approvedBy,
  approvedAt,
  footer,
}: {
  content: KadrContent;
  letterhead: DocumentLetterhead;
  docNumber?: string | null;
  date?: string | null;
  verifyCode?: string | null;
  approvedBy?: string | null;
  approvedAt?: string | null;
  footer?: ReactNode;
}) {
  const [qr, setQr] = useState<string | null>(null);
  useEffect(() => {
    if (!verifyCode) {
      setQr(null);
      return;
    }
    let alive = true;
    void QRCode.toDataURL(`${window.location.origin}/verify/${verifyCode}`, { width: 220, margin: 0, errorCorrectionLevel: "M" }).then(
      (image) => alive && setQr(image),
    );
    return () => {
      alive = false;
    };
  }, [verifyCode]);

  const quiet = content.regions.filter((r) => r.demote.length === 0 && r.promote.length === 0 && (r.note ?? "").trim());
  const hasPromote = content.regions.some((r) => r.promote.length > 0);

  return (
    <article
      className="doc-sheet mx-auto w-full max-w-[794px] bg-white px-[56px] py-[44px] text-[13.5px] leading-[1.5] text-[#0b0b0b] shadow-card print:max-w-none print:px-[18mm] print:py-[12mm] print:shadow-none"
      style={{ fontFamily: '"Times New Roman", Times, serif' }}
    >
      {/* ------------------------------------------------ sarlavha: faqat Front Ofisi */}
      <header className="flex items-center gap-5" style={{ fontFamily: "Arial, Helvetica, sans-serif" }}>
        <img src="/static/images/logo.png" alt="" className="h-[74px] w-[74px] shrink-0 object-contain" />
        <div className="min-w-0 flex-1">
          <p className="text-[19px] font-extrabold uppercase leading-tight tracking-[0.02em] text-[#0b1a3f]">Yoshlar Front Ofisi</p>
          <p className="text-[11px] font-bold uppercase tracking-[0.05em] text-[#333]">Youth Front Office</p>
          <p className="mt-1 text-[9.5px] leading-[1.5] text-[#444]">
            {letterhead.address}, Tel.: {letterhead.phone}
          </p>
          <p className="text-[9.5px] leading-[1.5] text-[#444]">
            e-mail: {letterhead.email} · web-site: {letterhead.website}
          </p>
        </div>
      </header>
      <div className="mt-3 border-b-[3px] border-black" />

      {/* ---------------------------------------------------- sana va raqam */}
      <div className="mt-5 flex items-end justify-between gap-6 text-[13px] font-bold" style={{ fontFamily: "Arial, Helvetica, sans-serif" }}>
        <span className="border-b border-black pb-0.5">{uzDate(date ?? null)}</span>
        <span className="border-b border-black pb-0.5">{docNumber ? `${docNumber}-son` : "_______-son"}</span>
      </div>

      {/* ------------------------------------------------------- kimga */}
      <p
        className="ml-auto mt-6 max-w-[55%] whitespace-pre-line text-right text-[13.5px] font-bold leading-[1.35]"
        style={{ fontFamily: "Arial, Helvetica, sans-serif" }}
      >
        {content.recipient}
      </p>

      <h2 className="mt-5 text-center text-[14px] font-bold">ARIZA</h2>

      <div className="mt-2 space-y-0 text-justify">
        <Paragraphs text={content.intro} />
        <PeopleBlock title="A’zolik maqomiga tushirilishi taklif etilayotgan koordinatorlar:" regions={content.regions} kind="demote" />
        {hasPromote && <Paragraphs text={content.promote_intro} />}
        <PeopleBlock title="Koordinatorlikka ko‘tarilishi taklif etilayotgan a’zolar:" regions={content.regions} kind="promote" />
        {quiet.map((region) => (
          <div key={region.code}>
            <p className="font-bold">{region.name} bo&lsquo;yicha:</p>
            <Paragraphs text={region.note} indent={false} />
          </div>
        ))}
        <Paragraphs text={content.closing} />
        {content.attachment && (
          <p className="indent-12">
            <b>Ilova:</b> {content.attachment}
          </p>
        )}
      </div>

      {/* -------------------------------------------------- imzo va QR */}
      <div className="mt-10 flex items-end justify-between gap-4">
        <p className="max-w-[42%] whitespace-pre-line pl-12 font-bold leading-[1.35]">{content.signer_position}</p>
        <div className="flex shrink-0 flex-col items-center">
          {qr ? (
            <>
              <img src={qr} alt={`QR ${verifyCode}`} className="h-[64px] w-[64px]" />
              <span className="mt-1 font-mono text-[7.5px] tracking-wide text-[#555]">{verifyCode}</span>
            </>
          ) : (
            <span className="flex h-[64px] w-[64px] items-center justify-center border border-dashed border-[#aaa] text-center text-[8px] leading-tight text-[#888] print:hidden">
              QR — tasdiqlangach
            </span>
          )}
        </div>
        <p className="max-w-[34%] text-right font-bold">{content.signer_name}</p>
      </div>
      {approvedBy && (
        <p className="mt-4 text-center text-[10px] text-[#444]" style={{ fontFamily: "Arial, Helvetica, sans-serif" }}>
          Tasdiqladi: <b>{approvedBy}</b>
          {approvedAt ? ` · ${uzDate(approvedAt)}` : ""} · Hujjatni tekshirish: {letterhead.website}/verify
          {verifyCode ? `/${verifyCode}` : ""}
        </p>
      )}
      {footer}
    </article>
  );
}
