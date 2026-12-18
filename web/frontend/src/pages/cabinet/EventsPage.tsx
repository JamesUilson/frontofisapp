import {
  Award,
  CalendarPlus,
  CheckCircle2,
  Clock,
  Lock,
  MapPin,
  QrCode,
  Send,
  Users,
  X,
} from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/ErrorState";
import { Field, inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import {
  useAttendanceEvents,
  useCertificateActions,
  useEventActions,
  useEventParticipants,
} from "@/hooks/useCabinet";
import { useAuthStore } from "@/store/auth";
import { errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

const STATUS_STYLE: Record<string, string> = {
  present: "bg-emerald-50 text-emerald-700",
  late: "bg-amber-50 text-amber-700",
  absent: "bg-rose-50 text-rose-700",
  excused: "bg-sky-50 text-sky-700",
};

export default function EventsPage() {
  const { t } = useTranslation();
  const { data: events, isLoading } = useAttendanceEvents();
  const { create, close, mark } = useEventActions();

  const [openForm, setOpenForm] = useState(false);
  const [form, setForm] = useState({ title: "", location: "", points: 2, description: "" });
  const [error, setError] = useState<string | null>(null);
  const [sheet, setSheet] = useState<string | null>(null);   // davomat oynasi uchun tadbir kodi

  const participants = useEventParticipants(sheet ?? undefined);

  const me = useAuthStore((state) => state.user);
  const isSuper = me?.role === "debugger";
  const certificate = useCertificateActions();
  const [certMessage, setCertMessage] = useState<string | null>(null);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    try {
      await create.mutateAsync({
        title: form.title.trim(),
        location: form.location.trim() || undefined,
        description: form.description.trim() || undefined,
        points: Number(form.points) || 0,
      });
      setOpenForm(false);
      setForm({ title: "", location: "", points: 2, description: "" });
    } catch (err) {
      setError(errorMessage(err));
    }
  };


  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-extrabold">{t("events.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("events.subtitle")}</p>
        </div>
        <button
          type="button"
          onClick={() => setOpenForm(true)}
          className="inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
        >
          <CalendarPlus className="h-4 w-4" aria-hidden />
          {t("events.create")}
        </button>
      </header>

      {certMessage && (
        <p className="rounded-lg bg-brand-50 p-3 text-sm text-brand-800" role="status">
          {certMessage}
        </p>
      )}

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-40" />
          ))}
        </div>
      ) : (events?.length ?? 0) === 0 ? (
        <EmptyState message={t("events.empty")} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {events?.map((event) => (
            <article key={event.id} className="surface flex flex-col gap-3 rounded-lg p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="truncate font-display text-base font-bold">{event.title}</h2>
                  <p className="mt-0.5 text-xs text-[rgb(var(--text-muted))]">
                    {new Date(event.starts_at).toLocaleString()}
                    {event.ends_at &&
                      ` — ${new Date(event.ends_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}`}
                  </p>
                </div>
                {/* Vaqt holati: boshlanmadi / davomat ochiq / vaqti tugadi */}
                <span
                  className={cn(
                    "shrink-0 rounded px-2 py-0.5 text-xs font-medium",
                    !event.is_open || event.time_state === "closed"
                      ? "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]"
                      : event.time_state === "upcoming"
                        ? "bg-amber-50 text-amber-700"
                        : "bg-emerald-50 text-emerald-700",
                  )}
                >
                  {!event.is_open || event.time_state === "closed"
                    ? t("events.closed")
                    : event.time_state === "upcoming"
                      ? t("events.upcoming")
                      : t("events.open")}
                </span>
              </div>

              {event.time_note && (
                <p className="rounded-md bg-[rgb(var(--surface-muted))] px-3 py-2 text-xs text-[rgb(var(--text-muted))]">
                  {event.time_note}
                </p>
              )}

              <dl className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-[rgb(var(--text-muted))]">
                {event.location && (
                  <span className="inline-flex items-center gap-1.5">
                    <MapPin className="h-3.5 w-3.5" aria-hidden />
                    {event.location}
                  </span>
                )}
                <span className="inline-flex items-center gap-1.5">
                  <Users className="h-3.5 w-3.5" aria-hidden />
                  {event.checked_in} / {event.total_expected || "—"}
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden />
                  {t("events.points", { count: event.points })}
                </span>
              </dl>

              <div className="mt-auto flex flex-wrap gap-2 pt-1">
                {event.is_open && event.time_state !== "closed" && (
                  <Link
                    to={`/cabinet/events/${event.code}/qr`}
                    className="inline-flex h-9 items-center gap-2 rounded-md bg-brand-600 px-3 text-xs font-semibold text-white transition-colors hover:bg-brand-700"
                  >
                    <QrCode className="h-4 w-4" aria-hidden />
                    {t("events.showQr")}
                  </Link>
                )}
                <button
                  type="button"
                  onClick={() => setSheet(event.code)}
                  className="inline-flex h-9 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 text-xs font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
                >
                  <Clock className="h-4 w-4" aria-hidden />
                  {t("events.attendance")}
                </button>
                {/* --- Sertifikat --- */}
                {isSuper ? (
                  <button
                    type="button"
                    disabled={certificate.issue.isPending}
                    onClick={async () => {
                      try {
                        const res = await certificate.issue.mutateAsync(event.code);
                        setCertMessage(res.detail);
                      } catch (err) {
                        setCertMessage(errorMessage(err));
                      }
                    }}
                    className="inline-flex h-9 items-center gap-2 rounded-md bg-gold-500 px-3 text-xs font-semibold text-brand-900 transition-opacity hover:opacity-90 disabled:opacity-60"
                  >
                    <Award className="h-4 w-4" aria-hidden />
                    {t("events.issueCertificates")}
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      disabled={certificate.request.isPending}
                      onClick={async () => {
                        try {
                          await certificate.request.mutateAsync({ code: event.code });
                          setCertMessage(t("events.requestSent"));
                        } catch (err) {
                          setCertMessage(errorMessage(err));
                        }
                      }}
                      className="inline-flex h-9 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 text-xs font-semibold transition-colors hover:border-gold-500 hover:text-gold-600"
                    >
                      <Send className="h-4 w-4" aria-hidden />
                      {t("events.requestCertificate")}
                    </button>
                    <button
                      type="button"
                      disabled={certificate.issue.isPending}
                      onClick={async () => {
                        try {
                          const res = await certificate.issue.mutateAsync(event.code);
                          setCertMessage(res.detail);
                        } catch (err) {
                          setCertMessage(errorMessage(err));
                        }
                      }}
                      className="inline-flex h-9 items-center gap-2 rounded-md bg-gold-500 px-3 text-xs font-semibold text-brand-900 transition-opacity hover:opacity-90 disabled:opacity-60"
                    >
                      <Award className="h-4 w-4" aria-hidden />
                      {t("events.issueCertificates")}
                    </button>
                  </>
                )}

                {event.is_open && (
                  <button
                    type="button"
                    onClick={() => close.mutate(event.code)}
                    className="inline-flex h-9 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 text-xs font-semibold transition-colors hover:border-rose-500 hover:text-rose-600"
                  >
                    <Lock className="h-4 w-4" aria-hidden />
                    {t("events.close")}
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Yangi tadbir */}
      <Modal open={openForm} title={t("events.create")} onClose={() => setOpenForm(false)}>
        <form onSubmit={submit} className="space-y-4">
          {error && <p className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}
          <Field label={t("events.name")}>
            <input
              className={inputClass}
              value={form.title}
              required
              minLength={3}
              onChange={(event) => setForm({ ...form, title: event.target.value })}
            />
          </Field>
          <Field label={t("events.location")}>
            <input
              className={inputClass}
              value={form.location}
              onChange={(event) => setForm({ ...form, location: event.target.value })}
            />
          </Field>
          <Field label={t("events.pointsLabel")} hint={t("events.pointsHint")}>
            <input
              className={inputClass}
              type="number"
              min={0}
              max={10}
              value={form.points}
              onChange={(event) => setForm({ ...form, points: Number(event.target.value) })}
            />
          </Field>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setOpenForm(false)}
              className="h-11 rounded-md border border-[rgb(var(--border))] px-5 text-sm font-medium"
            >
              {t("common.cancel")}
            </button>
            <button
              type="submit"
              disabled={create.isPending}
              className="h-11 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white disabled:opacity-60"
            >
              {t("common.save")}
            </button>
          </div>
        </form>
      </Modal>

      {/* Davomat jurnali */}
      <Modal open={sheet !== null} title={t("events.attendance")} onClose={() => setSheet(null)} size="lg">
        {participants.isLoading ? (
          <Skeleton className="h-64" />
        ) : (
          <div className="max-h-[60vh] space-y-2 overflow-y-auto">
            {(participants.data ?? []).length === 0 ? (
              <EmptyState message={t("team.empty")} />
            ) : (
              participants.data?.map((member) => {
                const record = member.status ? member : null;
                return (
                  <div
                    key={member.user_id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[rgb(var(--border))] p-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-medium">{member.full_name}</p>
                      <p className="text-xs text-[rgb(var(--text-muted))]">
                        {t(`roles.${member.role}`, member.role)}
                        {" · "}
                        {record?.check_in_at
                          ? new Date(record.check_in_at).toLocaleTimeString()
                          : t("attendance.notMarked")}
                        {record?.method === "qr" && ` · ${t("attendance.viaQr")}`}
                      </p>
                    </div>

                    <div className="flex items-center gap-1.5">
                      {record?.status && (
                        <span
                          className={cn(
                            "rounded px-2 py-0.5 text-xs font-medium",
                            STATUS_STYLE[record.status] ?? "",
                          )}
                        >
                          {t(`attendance.status.${record.status}`)}
                        </span>
                      )}
                      {(["present", "late", "absent"] as const).map((status) => (
                        <button
                          key={status}
                          type="button"
                          disabled={mark.isPending}
                          onClick={() =>
                            sheet && mark.mutate({ code: sheet, user_id: member.user_id, status })
                          }
                          className={cn(
                            "h-8 rounded-md border px-2.5 text-xs font-medium transition-colors disabled:opacity-50",
                            record?.status === status
                              ? "border-brand-600 bg-brand-600 text-white"
                              : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
                          )}
                        >
                          {t(`attendance.status.${status}`)}
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}
        <div className="mt-4 flex justify-end">
          <button
            type="button"
            onClick={() => setSheet(null)}
            className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium"
          >
            <X className="h-4 w-4" aria-hidden />
            {t("common.close")}
          </button>
        </div>
      </Modal>
    </div>
  );
}
