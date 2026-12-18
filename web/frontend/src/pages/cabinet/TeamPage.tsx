import { Ban, Copy, KeyRound, Phone, Search, UserPlus, Users } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { EmptyState } from "@/components/ui/ErrorState";
import { Field, inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useTeam, useTeamActions } from "@/hooks/useCabinet";
import { errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { PasswordResult } from "@/types/admin";

const EMPTY = { full_name: "", phone: "", age: "", email: "", position: "" };

export default function TeamPage() {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const { data, isLoading } = useTeam({ q: query || undefined });
  const { create, resetPassword, block } = useTeamActions();

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [credentials, setCredentials] = useState<PasswordResult | null>(null);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    try {
      const res = await create.mutateAsync({
        full_name: form.full_name.trim(),
        phone: form.phone.trim() || undefined,
        email: form.email.trim() || undefined,
        position: form.position.trim() || undefined,
        age: form.age ? Number(form.age) : undefined,
      });
      setOpen(false);
      setForm(EMPTY);
      setCredentials(res);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-extrabold">{t("team.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("team.subtitle")}</p>
        </div>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="inline-flex h-11 items-center gap-2 rounded-md bg-brand-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-brand-700"
        >
          <UserPlus className="h-4 w-4" aria-hidden />
          {t("team.add")}
        </button>
      </header>

      <label className="relative block max-w-md">
        <span className="sr-only">{t("common.search")}</span>
        <Search
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]"
          aria-hidden
        />
        <input
          className={cn(inputClass, "pl-9")}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t("team.searchPlaceholder")}
        />
      </label>

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 5 }).map((_, index) => (
            <Skeleton key={index} className="h-16" />
          ))}
        </div>
      ) : (data?.length ?? 0) === 0 ? (
        <EmptyState message={t("team.empty")} />
      ) : (
        <>
          <div className="flex flex-wrap gap-4 text-sm text-[rgb(var(--text-muted))]">
            <span className="inline-flex items-center gap-1.5">
              <Users className="h-4 w-4" aria-hidden />
              {t("team.count", { count: data?.length ?? 0 })}
            </span>
          </div>

          <ul className="space-y-2">
            {data?.map((member) => (
              <li
                key={member.user_id}
                className={cn(
                  "surface flex flex-wrap items-center gap-3 rounded-lg p-3",
                  !member.is_active && "opacity-60",
                )}
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{member.full_name}</p>
                  <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[rgb(var(--text-muted))]">
                    <code className="rounded bg-[rgb(var(--surface-muted))] px-1.5 py-0.5">{member.user_id}</code>
                    {member.phone && (
                      <a href={`tel:${member.phone}`} className="inline-flex items-center gap-1 hover:text-brand-600">
                        <Phone className="h-3.5 w-3.5" aria-hidden />
                        {member.phone}
                      </a>
                    )}
                    <span>{t("team.attended", { count: member.events_attended })}</span>
                    {!member.is_active && <span className="text-rose-600">{t("team.blocked")}</span>}
                  </div>
                </div>

                <div className="shrink-0 text-right">
                  <p className="font-display text-lg font-extrabold leading-none">{member.rating}</p>
                  <p className="text-[11px] text-[rgb(var(--text-muted))]">{t("cabinet.stats.rating")}</p>
                </div>

                <div className="flex shrink-0 gap-1.5">
                  <button
                    type="button"
                    title={t("team.resetPassword")}
                    onClick={async () => setCredentials(await resetPassword.mutateAsync(member.user_id))}
                    className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[rgb(var(--border))] transition-colors hover:border-brand-600 hover:text-brand-600"
                  >
                    <KeyRound className="h-4 w-4" aria-hidden />
                  </button>
                  {member.is_active && (
                    <button
                      type="button"
                      title={t("team.block")}
                      onClick={() => block.mutate(member.user_id)}
                      className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[rgb(var(--border))] transition-colors hover:border-rose-500 hover:text-rose-600"
                    >
                      <Ban className="h-4 w-4" aria-hidden />
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      {/* Yangi a'zo */}
      <Modal open={open} title={t("team.add")} onClose={() => setOpen(false)}>
        <form onSubmit={submit} className="space-y-4">
          {error && <p className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}
          <Field label={t("team.fullName")}>
            <input
              className={inputClass}
              required
              minLength={3}
              value={form.full_name}
              onChange={(event) => setForm({ ...form, full_name: event.target.value })}
            />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("profile.phone")}>
              <input
                className={inputClass}
                value={form.phone}
                placeholder="+998 90 123 45 67"
                onChange={(event) => setForm({ ...form, phone: event.target.value })}
              />
            </Field>
            <Field label={t("team.age")}>
              <input
                className={inputClass}
                type="number"
                min={14}
                max={100}
                value={form.age}
                onChange={(event) => setForm({ ...form, age: event.target.value })}
              />
            </Field>
          </div>
          <Field label={t("profile.email")}>
            <input
              className={inputClass}
              type="email"
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
            />
          </Field>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setOpen(false)}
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

      {/* Login va parol */}
      <Modal open={credentials !== null} title={t("team.credentials")} onClose={() => setCredentials(null)}>
        {credentials && (
          <div className="space-y-4 text-center">
            <p className="text-sm text-[rgb(var(--text-muted))]">{credentials.detail}</p>
            <div className="space-y-2">
              {[
                { label: t("team.login"), value: credentials.user_id },
                { label: t("team.password"), value: credentials.password },
              ].map((row) => (
                <div key={row.label} className="flex items-center justify-center gap-2">
                  <span className="text-sm text-[rgb(var(--text-muted))]">{row.label}:</span>
                  <code className="rounded bg-brand-50 px-3 py-1.5 font-mono text-base font-bold text-brand-700">
                    {row.value}
                  </code>
                  <button
                    type="button"
                    title={t("common.copy")}
                    onClick={() => void navigator.clipboard?.writeText(row.value)}
                    className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600"
                  >
                    <Copy className="h-4 w-4" aria-hidden />
                  </button>
                </div>
              ))}
            </div>
            <p className="text-xs text-amber-700">{t("team.credentialsWarning")}</p>
          </div>
        )}
      </Modal>
    </div>
  );
}
