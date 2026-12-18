import {
  Award,
  Bot,
  Check,
  Clock,
  FileImage,
  MapPin,
  Pencil,
  Plus,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { AuthImage } from "@/components/ui/AuthImage";
import { EmptyState } from "@/components/ui/ErrorState";
import { Field, inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import {
  useBotOverview,
  useCertificateActions,
  useCertificateRequests,
  useCertificateTemplates,
} from "@/hooks/useCabinet";
import { errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { CertificateRequestItem } from "@/types/cabinet";

const STATUS_STYLE: Record<string, string> = {
  pending: "bg-amber-50 text-amber-700",
  approved: "bg-emerald-50 text-emerald-700",
  rejected: "bg-rose-50 text-rose-700",
};

type Tab = "requests" | "templates" | "bot";

/** Bosh koordinator: sertifikat so'rovlari, shablonlar kutubxonasi va botdagi ma'lumotlar. */
export default function CertificateRequestsPage() {
  const { t } = useTranslation();
  const [tab, setTab] = useState<Tab>("requests");
  const [filter, setFilter] = useState<string>("pending");

  const requests = useCertificateRequests(filter || undefined);
  const templates = useCertificateTemplates();
  const bot = useBotOverview(tab === "bot");
  const { decide, addTemplate, removeTemplate, editTemplate } = useCertificateActions();
  /** Shablon nomi va toifasini tahrirlash */
  const [editing, setEditing] = useState<{ id: number; name: string; kind: string; description: string } | null>(null);

  const [message, setMessage] = useState<string | null>(null);
  const [decision, setDecision] = useState<CertificateRequestItem | null>(null);
  const [chosen, setChosen] = useState<number | null>(null);
  const [note, setNote] = useState("");

  // yangi shablon
  const [uploadOpen, setUploadOpen] = useState(false);
  const [form, setForm] = useState({ name: "", kind: "event", description: "" });
  const fileRef = useRef<HTMLInputElement>(null);

  const approve = async () => {
    if (!decision) return;
    setMessage(null);
    try {
      await decide.mutateAsync({
        id: decision.id,
        approve: true,
        note: note || undefined,
        templateId: chosen ?? undefined,
      });
      setMessage(t("certRequests.approved"));
      setDecision(null);
      setNote("");
      setChosen(null);
    } catch (err) {
      setMessage(errorMessage(err));
    }
  };

  const reject = async (id: number) => {
    setMessage(null);
    try {
      await decide.mutateAsync({ id, approve: false, note: note || undefined });
      setMessage(t("certRequests.rejected"));
      setDecision(null);
    } catch (err) {
      setMessage(errorMessage(err));
    }
  };

  const upload = async (event: React.FormEvent) => {
    event.preventDefault();
    const file = fileRef.current?.files?.[0];
    if (!file) return;
    setMessage(null);
    try {
      await addTemplate.mutateAsync({
        file,
        name: form.name.trim() || file.name,
        kind: form.kind,
        description: form.description || undefined,
      });
      setUploadOpen(false);
      setForm({ name: "", kind: "event", description: "" });
      setMessage(t("certRequests.templateAdded"));
    } catch (err) {
      setMessage(errorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-extrabold">{t("certRequests.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("certRequests.subtitle")}</p>
        </div>
        {tab === "templates" && (
          <button
            type="button"
            onClick={() => setUploadOpen(true)}
            className="inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
          >
            <Plus className="h-4 w-4" aria-hidden />
            {t("certRequests.addTemplate")}
          </button>
        )}
      </header>

      {/* Bo'limlar */}
      <div className="flex flex-wrap gap-2 border-b border-[rgb(var(--border))] pb-3">
        {[
          { key: "requests" as const, label: t("certRequests.tabRequests"), icon: Award },
          { key: "templates" as const, label: t("certRequests.tabTemplates"), icon: FileImage },
          { key: "bot" as const, label: t("certRequests.tabBot"), icon: Bot },
        ].map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={cn(
              "inline-flex items-center gap-2 rounded-md px-4 py-2 text-sm font-medium transition-colors",
              tab === key ? "bg-brand-600 text-white" : "hover:bg-[rgb(var(--surface-muted))]",
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {label}
          </button>
        ))}
      </div>

      {message && <p className="rounded-lg bg-brand-50 p-3 text-sm text-brand-800">{message}</p>}

      {/* ------------------------------------------------------ so'rovlar */}
      {tab === "requests" && (
        <>
          <div className="flex flex-wrap gap-2">
            {[
              { key: "pending", label: t("certRequests.pending") },
              { key: "approved", label: t("certRequests.approvedTab") },
              { key: "rejected", label: t("certRequests.rejectedTab") },
              { key: "", label: t("common.all") },
            ].map((item) => (
              <button
                key={item.key}
                type="button"
                onClick={() => setFilter(item.key)}
                className={cn(
                  "rounded-full border px-4 py-1.5 text-sm font-medium transition-colors",
                  filter === item.key
                    ? "border-brand-600 bg-brand-600 text-white"
                    : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
                )}
              >
                {item.label}
              </button>
            ))}
          </div>

          {requests.isLoading ? (
            <Skeleton className="h-32" />
          ) : (requests.data?.length ?? 0) === 0 ? (
            <EmptyState message={t("certRequests.empty")} />
          ) : (
            <ul className="space-y-3">
              {requests.data?.map((row) => (
                <li key={row.id} className="surface rounded-lg p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="flex items-center gap-2 font-display text-base font-bold">
                        <Award className="h-4 w-4 text-gold-500" aria-hidden />
                        {row.event_title ?? row.event_code}
                      </p>
                      <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[rgb(var(--text-muted))]">
                        <span>{row.requester_name ?? row.requested_by}</span>
                        {row.region_name && (
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5" aria-hidden />
                            {row.region_name}
                          </span>
                        )}
                        <span className="inline-flex items-center gap-1">
                          <Users className="h-3.5 w-3.5" aria-hidden />
                          {t("certRequests.participants", { count: row.participants })}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3.5 w-3.5" aria-hidden />
                          {new Date(row.created_at).toLocaleString()}
                        </span>
                      </div>
                    </div>

                    <span
                      className={cn(
                        "shrink-0 rounded px-2 py-0.5 text-xs font-medium",
                        STATUS_STYLE[row.status] ?? "",
                      )}
                    >
                      {t(`certRequests.status.${row.status}`)}
                    </span>
                  </div>

                  {row.comment && (
                    <p className="mt-3 rounded bg-[rgb(var(--surface-muted))] p-3 text-sm">{row.comment}</p>
                  )}

                  {row.template_name && (
                    <p className="mt-3 inline-flex items-center gap-1.5 rounded bg-emerald-50 px-3 py-1.5 text-sm text-emerald-800">
                      <FileImage className="h-4 w-4" aria-hidden />
                      {t("certRequests.given")}: <strong>{row.template_name}</strong>
                    </p>
                  )}

                  {row.status === "pending" && (
                    <div className="mt-4 flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setDecision(row);
                          setChosen(templates.data?.[0]?.id ?? null);
                          setNote("");
                        }}
                        className="inline-flex h-10 items-center gap-2 rounded-md bg-emerald-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-emerald-700"
                      >
                        <Check className="h-4 w-4" aria-hidden />
                        {t("certRequests.approve")}
                      </button>
                      <button
                        type="button"
                        disabled={decide.isPending}
                        onClick={() => void reject(row.id)}
                        className="inline-flex h-10 items-center gap-2 rounded-md border border-[rgb(var(--border))] px-4 text-sm font-medium transition-colors hover:border-rose-500 hover:text-rose-600"
                      >
                        <X className="h-4 w-4" aria-hidden />
                        {t("certRequests.reject")}
                      </button>
                    </div>
                  )}

                  {row.status !== "pending" && row.decision_note && (
                    <p className="mt-3 text-sm text-[rgb(var(--text-muted))]">
                      {t("certRequests.decision")}: {row.decision_note}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      {/* ------------------------------------------------------ shablonlar */}
      {tab === "templates" && (
        <>
          {templates.isLoading ? (
            <Skeleton className="h-40" />
          ) : (templates.data?.length ?? 0) === 0 ? (
            <EmptyState message={t("certRequests.noTemplates")} />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {templates.data?.map((item) => (
                <article key={item.id} className="surface overflow-hidden rounded-lg">
                  <AuthImage
                    src={item.preview_url}
                    alt={item.name}
                    className="aspect-[1.414/1] w-full bg-[rgb(var(--surface-muted))] object-cover"
                  />
                  <div className="p-4">
                    <p className="truncate font-semibold">{item.name}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                      <span className="rounded bg-[rgb(var(--surface-muted))] px-2 py-0.5">
                        {t(`certRequests.kind.${item.kind}`)}
                      </span>
                      {item.source === "bot" && (
                        <span className="inline-flex items-center gap-1 rounded bg-sky-50 px-2 py-0.5 text-sky-700">
                          <Bot className="h-3 w-3" aria-hidden />
                          {t("certRequests.fromBot")}
                        </span>
                      )}
                      <span className="text-[rgb(var(--text-muted))]">
                        {t("certRequests.usedBy", { count: item.used_by_events })}
                      </span>
                    </div>

                    <button
                      type="button"
                      onClick={() =>
                        setEditing({ id: item.id, name: item.name, kind: item.kind, description: item.description ?? "" })
                      }
                      className="mr-4 mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-[rgb(var(--text-muted))] hover:text-brand-600"
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden />
                      {t("common.edit")}
                    </button>
                    {item.used_by_events === 0 && (
                      <button
                        type="button"
                        onClick={() => removeTemplate.mutate(item.id)}
                        className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-[rgb(var(--text-muted))] hover:text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden />
                        {t("common.delete")}
                      </button>
                    )}
                  </div>
                </article>
              ))}
            </div>
          )}
        </>
      )}

      {/* ------------------------------------------------------------ bot */}
      {tab === "bot" && (
        <>
          {bot.isLoading ? (
            <Skeleton className="h-40" />
          ) : !bot.data?.available ? (
            <EmptyState message={t("certRequests.botUnavailable")} />
          ) : (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-6">
                {[
                  { label: t("certRequests.botUsers"), value: bot.data.users },
                  { label: t("certRequests.botMembers"), value: bot.data.front_members },
                  { label: t("certRequests.botAttempts"), value: bot.data.attempts },
                  { label: t("certRequests.botCertificates"), value: bot.data.certificates },
                  { label: t("certRequests.botVolunteerCerts"), value: bot.data.volunteer_certs },
                  { label: t("certRequests.botCards"), value: bot.data.cards },
                ].map((item) => (
                  <div key={item.label} className="surface rounded-lg p-4">
                    <p className="font-display text-2xl font-extrabold">{item.value}</p>
                    <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{item.label}</p>
                  </div>
                ))}
              </div>

              <section>
                <h2 className="mb-3 font-display text-base font-bold">{t("certRequests.botTests")}</h2>
                <ul className="space-y-2">
                  {bot.data.tests.map((row) => (
                    <li key={row.id} className="surface flex flex-wrap items-center justify-between gap-3 rounded-lg p-4">
                      <span className="font-medium">{row.title}</span>
                      <span className="text-sm text-[rgb(var(--text-muted))]">
                        {t("certRequests.botAttempts")}: {row.attempts} · {t("certRequests.botCertificates")}: {row.certificates}
                      </span>
                    </li>
                  ))}
                </ul>
              </section>

              <section>
                <h2 className="mb-3 font-display text-base font-bold">{t("certRequests.botEvents")}</h2>
                {bot.data.volunteer_events.length === 0 ? (
                  <EmptyState message={t("certRequests.empty")} />
                ) : (
                  <ul className="space-y-2">
                    {bot.data.volunteer_events.map((row) => (
                      <li key={row.id} className="surface flex flex-wrap items-center justify-between gap-3 rounded-lg p-4">
                        <div className="min-w-0">
                          <p className="truncate font-medium">{row.title}</p>
                          {row.event_code && (
                            <p className="font-mono text-xs text-[rgb(var(--text-muted))]">{row.event_code}</p>
                          )}
                        </div>
                        <span className="text-sm text-[rgb(var(--text-muted))]">
                          {t("certRequests.participants", { count: row.participants })} ·{" "}
                          {t("certRequests.botCertificates")}: {row.certificates}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          )}
        </>
      )}

      {/* Tasdiqlash oynasi: qaysi sertifikat berilishini tanlash */}
      <Modal
        open={decision !== null}
        title={t("certRequests.chooseTitle")}
        onClose={() => setDecision(null)}
        size="lg"
      >
        {decision && (
          <div className="space-y-4">
            <p className="text-sm text-[rgb(var(--text-muted))]">
              {t("certRequests.chooseHint", { event: decision.event_title ?? decision.event_code })}
            </p>

            {(templates.data?.length ?? 0) === 0 ? (
              <div className="rounded-lg bg-amber-50 p-4 text-sm text-amber-800">
                <p>{t("certRequests.noTemplatesYet")}</p>
                <button
                  type="button"
                  onClick={() => {
                    setDecision(null);
                    setTab("templates");
                    setUploadOpen(true);
                  }}
                  className="mt-3 inline-flex h-10 items-center gap-2 rounded-md bg-brand-600 px-4 text-sm font-semibold text-white"
                >
                  <Plus className="h-4 w-4" aria-hidden />
                  {t("certRequests.addTemplate")}
                </button>
              </div>
            ) : (
              <div className="grid max-h-[45vh] gap-3 overflow-y-auto sm:grid-cols-3">
                {templates.data?.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setChosen(item.id)}
                    className={cn(
                      "overflow-hidden rounded-lg border-2 text-left transition-colors",
                      chosen === item.id
                        ? "border-brand-600"
                        : "border-[rgb(var(--border))] hover:border-brand-400",
                    )}
                  >
                    <AuthImage
                      src={item.preview_url}
                      alt={item.name}
                      className="aspect-[1.414/1] w-full bg-[rgb(var(--surface-muted))] object-cover"
                    />
                    <span className="block truncate p-2 text-xs font-medium">{item.name}</span>
                  </button>
                ))}
              </div>
            )}

            <Field label={t("certRequests.notePlaceholder")}>
              <input className={inputClass} value={note} onChange={(event) => setNote(event.target.value)} />
            </Field>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDecision(null)}
                className="h-11 rounded-md border border-[rgb(var(--border))] px-5 text-sm font-medium"
              >
                {t("common.cancel")}
              </button>
              <button
                type="button"
                disabled={!chosen || decide.isPending}
                onClick={() => void approve()}
                className="h-11 rounded-md bg-emerald-600 px-5 text-sm font-semibold text-white disabled:opacity-60"
              >
                {t("certRequests.approveWith")}
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Shablonni tahrirlash: nomi, toifasi (yo'nalishi), izohi */}
      <Modal open={editing !== null} title={t("certRequests.editTemplate")} onClose={() => setEditing(null)}>
        {editing && (
          <form
            className="space-y-4"
            onSubmit={async (event) => {
              event.preventDefault();
              setMessage(null);
              try {
                await editTemplate.mutateAsync({
                  id: editing.id,
                  name: editing.name.trim(),
                  kind: editing.kind,
                  description: editing.description.trim() || null,
                });
                setEditing(null);
                setMessage(t("certRequests.templateUpdated"));
              } catch (err) {
                setMessage(errorMessage(err));
              }
            }}
          >
            <Field label={t("certRequests.templateName")} required>
              <input
                className={inputClass}
                required
                minLength={2}
                value={editing.name}
                onChange={(event) => setEditing({ ...editing, name: event.target.value })}
              />
            </Field>
            <Field label={t("certRequests.templateKind")}>
              <select
                className={inputClass}
                value={editing.kind}
                onChange={(event) => setEditing({ ...editing, kind: event.target.value })}
              >
                <option value="event">{t("certRequests.kind.event")}</option>
                <option value="volunteer">{t("certRequests.kind.volunteer")}</option>
                <option value="test">{t("certRequests.kind.test")}</option>
                <option value="other">{t("certRequests.kind.other")}</option>
              </select>
            </Field>
            <Field label={t("certRequests.templateDescription")}>
              <textarea
                className={inputClass + " h-24 py-2"}
                value={editing.description}
                onChange={(event) => setEditing({ ...editing, description: event.target.value })}
              />
            </Field>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="h-11 rounded-md border border-[rgb(var(--border))] px-5 text-sm font-medium"
              >
                {t("common.cancel")}
              </button>
              <button
                type="submit"
                disabled={editTemplate.isPending}
                className="h-11 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white disabled:opacity-60"
              >
                {t("common.save")}
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Yangi shablon */}
      <Modal open={uploadOpen} title={t("certRequests.addTemplate")} onClose={() => setUploadOpen(false)}>
        <form onSubmit={upload} className="space-y-4">
          <Field label={t("certRequests.templateName")}>
            <input
              className={inputClass}
              required
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
            />
          </Field>
          <Field label={t("certRequests.templateKind")}>
            <select
              className={inputClass}
              value={form.kind}
              onChange={(event) => setForm({ ...form, kind: event.target.value })}
            >
              <option value="event">{t("certRequests.kind.event")}</option>
              <option value="volunteer">{t("certRequests.kind.volunteer")}</option>
              <option value="test">{t("certRequests.kind.test")}</option>
              <option value="other">{t("certRequests.kind.other")}</option>
            </select>
          </Field>
          <Field label={t("certRequests.templateFile")} hint={t("certRequests.templateHint")}>
            <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" required className="text-sm" />
          </Field>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setUploadOpen(false)}
              className="h-11 rounded-md border border-[rgb(var(--border))] px-5 text-sm font-medium"
            >
              {t("common.cancel")}
            </button>
            <button
              type="submit"
              disabled={addTemplate.isPending}
              className="h-11 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white disabled:opacity-60"
            >
              {t("common.save")}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
