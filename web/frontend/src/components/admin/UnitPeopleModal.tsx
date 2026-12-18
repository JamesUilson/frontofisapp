/**
 * OTM yoki tumanga odam biriktirish oynasi.
 *
 * • biriktirilganlar ro'yxati (koordinatorlar va a'zolar) — soni cheklanmaydi
 * • mavjud a'zo/koordinatorni qidirib biriktirish
 * • yangi OTM/tuman koordinatori hisobini ochish
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, KeyRound, Search, UserMinus, UserPlus, Users } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { adminApi, errorMessage, sectorsApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { SectorUnitRow } from "@/types/sector";

interface Props {
  unit: SectorUnitRow | null;
  onClose: () => void;
}

type Tab = "list" | "attach" | "create";

export function UnitPeopleModal({ unit, onClose }: Props) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [current, setCurrent] = useState<SectorUnitRow | null>(unit);
  const [tab, setTab] = useState<Tab>("list");
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [created, setCreated] = useState<{ user_id: string; password: string } | null>(null);
  const [form, setForm] = useState({ user_id: "", full_name: "", phone: "", password: "" });

  useEffect(() => {
    setCurrent(unit);
    setTab("list");
    setQuery("");
    setError(null);
    setNote(null);
    setCreated(null);
    setForm({ user_id: "", full_name: "", phone: "", password: "" });
  }, [unit]);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [query]);

  const sector = current?.kind === "district" ? "B" : "A";
  const people = current?.people ?? [];
  const attachedIds = useMemo(() => new Set(people.map((person) => person.user_id)), [people]);

  // Shu hududdagi a'zolar va sektor koordinatorlari
  const candidates = useQuery({
    queryKey: ["unit-candidates", current?.region_code, debounced],
    queryFn: async () => {
      const params = { q: debounced || undefined, district: current?.region_code, per_page: 30, sort: "name" };
      const [members, coords] = await Promise.all([
        adminApi.users({ ...params, role: "member" }),
        adminApi.users({ ...params, role: "sector_coord" }),
      ]);
      return [...coords.items, ...members.items];
    },
    enabled: Boolean(current) && tab === "attach",
  });

  const refreshList = (row: SectorUnitRow) => {
    setCurrent(row);
    void queryClient.invalidateQueries({ queryKey: ["sector-units"] });
    void queryClient.invalidateQueries({ queryKey: ["sector-unlisted"] });
  };

  const attach = useMutation({
    mutationFn: (userId: string) => sectorsApi.attachPerson(current!.id, userId),
    onSuccess: (row) => {
      refreshList(row);
      setNote(t("unitPeople.attached"));
      setError(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const detach = useMutation({
    mutationFn: (userId: string) => sectorsApi.detachPerson(current!.id, userId),
    onSuccess: (row) => {
      refreshList(row);
      setError(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const create = useMutation({
    mutationFn: () =>
      adminApi.createUser({
        user_id: form.user_id.trim(),
        full_name: form.full_name.trim(),
        phone: form.phone.trim() || null,
        password: form.password.trim() || null,
        role: "sector_coord",
        sector,
        district: current!.region_code,
        unit_id: current!.id,
      }),
    onSuccess: async (result) => {
      setCreated({ user_id: result.user_id, password: result.password });
      setForm({ user_id: "", full_name: "", phone: "", password: "" });
      setError(null);
      const rows = await sectorsApi.units({ kind: current!.kind, region: current!.region_code });
      const fresh = rows.find((row) => row.id === current!.id);
      if (fresh) refreshList(fresh);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  if (!current) return null;

  const tabs: { key: Tab; label: string }[] = [
    { key: "list", label: `${t("unitPeople.tabList")} (${people.length})` },
    { key: "attach", label: t("unitPeople.tabAttach") },
    { key: "create", label: t("unitPeople.tabCreate") },
  ];

  return (
    <Modal open={unit !== null} onClose={onClose} title={current.name_uz} size="lg">
      <div className="space-y-4">
        <p className="text-sm text-[rgb(var(--text-muted))]">
          {current.region_name} · {t("unitPeople.summary", {
            coordinators: current.coordinators_count ?? 0,
            members: current.members_count ?? 0,
          })}
        </p>

        <div className="inline-flex flex-wrap gap-1 rounded-md border border-[rgb(var(--border))] p-1">
          {tabs.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => {
                setTab(item.key);
                setError(null);
                setNote(null);
              }}
              aria-pressed={tab === item.key}
              className={cn(
                "rounded px-3 py-1.5 text-sm font-medium transition-colors",
                tab === item.key ? "bg-brand-600 text-white" : "hover:text-brand-600",
              )}
            >
              {item.label}
            </button>
          ))}
        </div>

        {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
        {note && <p className="rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{note}</p>}

        {/* ---------------------------------------------- ro'yxat */}
        {tab === "list" &&
          (people.length === 0 ? (
            <div className="rounded-lg border border-dashed border-[rgb(var(--border))] px-4 py-8 text-center">
              <Users className="mx-auto mb-2 h-8 w-8 text-[rgb(var(--text-muted))]" aria-hidden />
              <p className="text-sm text-[rgb(var(--text-muted))]">{t("unitPeople.empty")}</p>
              <div className="mt-3 flex justify-center gap-2">
                <Button size="sm" variant="ghost" onClick={() => setTab("attach")}>
                  {t("unitPeople.tabAttach")}
                </Button>
                <Button size="sm" onClick={() => setTab("create")}>
                  {t("unitPeople.tabCreate")}
                </Button>
              </div>
            </div>
          ) : (
            <ul className="divide-y divide-[rgb(var(--border))] rounded-lg border border-[rgb(var(--border))]">
              {people.map((person) => (
                <li key={person.user_id} className="flex items-center gap-3 px-4 py-2.5">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{person.full_name ?? person.user_id}</p>
                    <p className="text-xs text-[rgb(var(--text-muted))]">
                      ID: {person.user_id}
                      {person.phone ? ` · ${person.phone}` : ""}
                      {person.approval_status === "pending" ? ` · ${t("unitPeople.pending")}` : ""}
                    </p>
                  </div>
                  <span
                    className={cn(
                      "shrink-0 rounded px-2 py-0.5 text-xs font-semibold",
                      person.role === "sector_chief"
                        ? "bg-amber-50 text-amber-800"
                        : person.role === "sector_coord"
                          ? "bg-brand-50 text-brand-700"
                          : "bg-emerald-50 text-emerald-700",
                    )}
                  >
                    {t(`roles.${person.role}`, person.role)}
                  </span>
                  {person.role !== "sector_coord" && person.role !== "sector_chief" && (
                    <button
                      type="button"
                      onClick={() => {
                        if (window.confirm(t("unitPeople.confirmDetach", { name: person.full_name ?? person.user_id }))) {
                          detach.mutate(person.user_id);
                        }
                      }}
                      className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                      title={t("unitPeople.detach")}
                      aria-label={t("unitPeople.detach")}
                    >
                      <UserMinus className="h-4 w-4" aria-hidden />
                    </button>
                  )}
                </li>
              ))}
            </ul>
          ))}

        {/* ---------------------------------- mavjud odamni biriktirish */}
        {tab === "attach" && (
          <div className="space-y-3">
            <label className="relative block">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
              <input
                className={cn(inputClass, "pl-9")}
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={t("unitPeople.searchPh")}
                autoFocus
              />
            </label>
            <p className="text-xs text-[rgb(var(--text-muted))]">{t("unitPeople.attachHint")}</p>
            <ul className="max-h-80 divide-y divide-[rgb(var(--border))] overflow-y-auto rounded-lg border border-[rgb(var(--border))]">
              {candidates.isLoading && <li className="px-4 py-3 text-sm text-[rgb(var(--text-muted))]">…</li>}
              {!candidates.isLoading && (candidates.data ?? []).length === 0 && (
                <li className="px-4 py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("unitPeople.noCandidates")}</li>
              )}
              {(candidates.data ?? []).map((person) => {
                const already = attachedIds.has(person.user_id);
                return (
                  <li key={person.user_id} className="flex items-center gap-3 px-4 py-2.5">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{person.full_name}</p>
                      <p className="truncate text-xs text-[rgb(var(--text-muted))]">
                        ID: {person.user_id} · {t(`roles.${person.role}`, person.role)}
                        {person.unit_name ? ` · ${person.unit_name}` : ""}
                        {!person.unit_name && person.unit_note ? ` · ${person.unit_note} (${t("sectorUnits.notListed")})` : ""}
                      </p>
                    </div>
                    <Button
                      size="sm"
                      variant={already ? "ghost" : "primary"}
                      disabled={already || attach.isPending}
                      onClick={() => attach.mutate(person.user_id)}
                    >
                      {already ? t("unitPeople.alreadyHere") : t("unitPeople.attach")}
                    </Button>
                  </li>
                );
              })}
            </ul>
          </div>
        )}

        {/* ---------------------------------- yangi koordinator */}
        {tab === "create" && (
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError(null);
              if (form.user_id.trim().length < 3 || form.full_name.trim().split(/\s+/).length < 2) {
                setError(t("unitPeople.createRequired"));
                return;
              }
              create.mutate();
            }}
          >
            {created && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
                <p className="font-semibold">{t("unitPeople.createdTitle")}</p>
                <p className="mt-1 flex flex-wrap items-center gap-2">
                  <span>
                    ID: <b className="font-mono">{created.user_id}</b> · {t("unitPeople.password")}:{" "}
                    <b className="font-mono">{created.password}</b>
                  </span>
                  <button
                    type="button"
                    onClick={() => void navigator.clipboard?.writeText(`ID: ${created.user_id}\nParol: ${created.password}`)}
                    className="inline-flex items-center gap-1 rounded bg-white px-2 py-0.5 text-xs font-medium text-emerald-800 ring-1 ring-emerald-200"
                  >
                    <Copy className="h-3.5 w-3.5" aria-hidden />
                    {t("unitPeople.copy")}
                  </button>
                </p>
                <p className="mt-1 text-xs">{t("unitPeople.createdHint")}</p>
              </div>
            )}
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("unitPeople.loginId")} required hint={t("unitPeople.loginHint")}>
                <input
                  className={inputClass}
                  value={form.user_id}
                  maxLength={64}
                  onChange={(event) => setForm({ ...form, user_id: event.target.value })}
                />
              </Field>
              <Field label={t("unitPeople.fullName")} required>
                <input
                  className={inputClass}
                  value={form.full_name}
                  maxLength={255}
                  onChange={(event) => setForm({ ...form, full_name: event.target.value })}
                />
              </Field>
              <Field label={t("unitPeople.phone")}>
                <input
                  className={inputClass}
                  value={form.phone}
                  placeholder="+998"
                  onChange={(event) => setForm({ ...form, phone: event.target.value })}
                />
              </Field>
              <Field label={t("unitPeople.password")} hint={t("unitPeople.passwordHint")}>
                <span className="relative block">
                  <KeyRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                  <input
                    className={cn(inputClass, "pl-9")}
                    value={form.password}
                    onChange={(event) => setForm({ ...form, password: event.target.value })}
                  />
                </span>
              </Field>
            </div>
            <div className="flex justify-end">
              <Button type="submit" loading={create.isPending}>
                <UserPlus className="h-4 w-4" aria-hidden />
                {t("unitPeople.createButton")}
              </Button>
            </div>
          </form>
        )}
      </div>
    </Modal>
  );
}
