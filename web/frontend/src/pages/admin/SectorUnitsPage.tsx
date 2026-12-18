import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, CircleAlert, Landmark, Pencil, Plus, Search, Trash2, Users } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { UnitPeopleModal } from "@/components/admin/UnitPeopleModal";
import { Button } from "@/components/ui/Button";
import { Field, inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useRegions } from "@/hooks/useSite";
import { errorMessage, sectorsApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { SectorUnitPayload, SectorUnitRow, UnitKind, UnlistedGroup } from "@/types/sector";

/**
 * Sektorlar: OTMlar (Sektor A) va tumanlar (Sektor B) ro'yxati.
 *
 * Bosh administrator — barcha hududlar; hudud administratori va respublika
 * koordinatori — o'z doirasidagi hududlar. Har bir qatorda biriktirilgan
 * koordinator ko'rinadi (faqat panelda — saytda ism chiqmaydi).
 */
export default function SectorUnitsPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const me = useAuthStore((state) => state.user);
  const isSuper = me?.role === "debugger";
  const { data: regions } = useRegions();

  const scoped = useMemo(() => {
    const all = regions ?? [];
    if (isSuper) return all;
    if (me?.role === "republic") {
      const codes = (me.supervised_regions ?? "").split(",").map((code) => code.trim());
      return all.filter((region) => codes.includes(region.code));
    }
    return all.filter((region) => region.code === me?.district);
  }, [regions, isSuper, me]);

  const [kind, setKind] = useState<UnitKind>("otm");
  const [region, setRegion] = useState("");
  const [query, setQuery] = useState("");
  const [form, setForm] = useState<(SectorUnitPayload & { id?: number }) | null>(null);
  const [error, setError] = useState<string | null>(null);
  /** Odamlar oynasi ochilgan birlik */
  const [peopleUnit, setPeopleUnit] = useState<SectorUnitRow | null>(null);
  /** «Ro'yxatda yo'q» nomni ro'yxatga qo'shish */
  const [fromNote, setFromNote] = useState<{ group: UnlistedGroup; name: string; short: string } | null>(null);

  const activeRegion = region || (isSuper ? "" : (scoped[0]?.code ?? ""));

  const units = useQuery({
    queryKey: ["sector-units", kind, activeRegion],
    queryFn: () => sectorsApi.units({ kind, region: activeRegion || undefined }),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["sector-units"] });
    void queryClient.invalidateQueries({ queryKey: ["sector-unlisted"] });
  };

  // Ro'yxatdan o'tishda qo'lda yozilgan (ro'yxatda yo'q) OTM/tumanlar
  const unlisted = useQuery({
    queryKey: ["sector-unlisted", kind, activeRegion],
    queryFn: () => sectorsApi.unlisted(activeRegion, kind),
    enabled: Boolean(activeRegion),
  });

  const addFromNote = useMutation({
    mutationFn: () =>
      sectorsApi.fromNote({
        region_code: activeRegion,
        kind,
        note: fromNote!.group.name,
        name_uz: fromNote!.name.trim(),
        short_name: fromNote!.short.trim() || null,
      }),
    onSuccess: () => {
      refresh();
      setFromNote(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const save = useMutation({
    mutationFn: (payload: SectorUnitPayload & { id?: number }) => {
      const { id, ...body } = payload;
      return id ? sectorsApi.updateUnit(id, body) : sectorsApi.createUnit(body);
    },
    onSuccess: () => {
      refresh();
      setForm(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const remove = useMutation({
    mutationFn: sectorsApi.deleteUnit,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const rows = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return (units.data ?? []).filter(
      (row) =>
        !needle ||
        row.name_uz.toLowerCase().includes(needle) ||
        (row.short_name ?? "").toLowerCase().includes(needle) ||
        (row.coordinator_name ?? "").toLowerCase().includes(needle),
    );
  }, [units.data, query]);

  const covered = rows.filter((row) => (row.coordinators_count ?? (row.coordinator_id ? 1 : 0)) > 0).length;

  const openNew = () => {
    setError(null);
    setForm({
      kind,
      region_code: activeRegion || scoped[0]?.code || "",
      name_uz: "",
      name_ru: "",
      name_en: "",
      short_name: "",
      sort_order: 0,
      is_active: true,
    });
  };

  const openEdit = (row: SectorUnitRow) => {
    setError(null);
    setForm({
      id: row.id,
      kind: row.kind,
      region_code: row.region_code,
      name_uz: row.name_uz,
      name_ru: row.name_ru ?? "",
      name_en: row.name_en ?? "",
      short_name: row.short_name ?? "",
      sort_order: row.sort_order,
      is_active: row.is_active,
    });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("sectorUnits.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("sectorUnits.subtitle")}</p>
        </div>
        <Button size="sm" onClick={openNew} disabled={scoped.length === 0}>
          <Plus className="h-4 w-4" aria-hidden />
          {kind === "otm" ? t("sectorUnits.addOtm") : t("sectorUnits.addDistrict")}
        </Button>
      </div>

      {error && (
        <p className="flex items-center justify-between rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
          <button type="button" onClick={() => setError(null)} className="font-bold" aria-label={t("common.close")}>
            ×
          </button>
        </p>
      )}

      {/* Sektor tanlash */}
      <div className="inline-flex rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-1">
        {(
          [
            { key: "otm" as const, icon: Landmark, label: t("sectorUnits.tabOtm") },
            { key: "district" as const, icon: Building2, label: t("sectorUnits.tabDistrict") },
          ]
        ).map(({ key, icon: Icon, label }) => (
          <button
            key={key}
            type="button"
            onClick={() => setKind(key)}
            aria-pressed={kind === key}
            className={cn(
              "inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-sm font-medium transition-colors",
              kind === key ? "bg-brand-600 text-white" : "hover:text-brand-600",
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {label}
          </button>
        ))}
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <label className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
          <input
            className={cn(inputClass, "pl-9")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("common.search")}
          />
        </label>
        <select
          className={cn(inputClass, "sm:w-64")}
          value={activeRegion}
          onChange={(event) => setRegion(event.target.value)}
        >
          {isSuper && <option value="">{t("admin.users.allDistricts")}</option>}
          {scoped.map((item) => (
            <option key={item.code} value={item.code}>
              {item.name}
            </option>
          ))}
        </select>
      </div>

      {(unlisted.data?.length ?? 0) > 0 && (
        <section className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <h2 className="flex items-center gap-2 text-sm font-bold text-amber-900">
            <CircleAlert className="h-4 w-4" aria-hidden />
            {kind === "otm" ? t("sectorUnits.unlistedOtm") : t("sectorUnits.unlistedDistrict")}
          </h2>
          <p className="mt-1 text-xs text-amber-800">{t("sectorUnits.unlistedHint")}</p>
          <ul className="mt-3 space-y-2">
            {unlisted.data?.map((group) => (
              <li key={group.name} className="flex flex-wrap items-center gap-3 rounded-md bg-white px-3 py-2 ring-1 ring-amber-200">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold">{group.name}</p>
                  <p className="truncate text-xs text-[rgb(var(--text-muted))]">
                    {t("sectorUnits.unlistedPeople", { count: group.count })}:{" "}
                    {group.people.map((person) => person.full_name ?? person.user_id).join(", ")}
                  </p>
                </div>
                <Button size="sm" onClick={() => setFromNote({ group, name: group.name, short: "" })}>
                  <Plus className="h-4 w-4" aria-hidden />
                  {t("sectorUnits.addToList")}
                </Button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {units.isLoading ? (
        <Skeleton className="h-80" />
      ) : (
        <section className="surface overflow-hidden rounded-lg">
          <p className="border-b border-[rgb(var(--border))] px-4 py-2.5 text-xs text-[rgb(var(--text-muted))]">
            {t("sectorUnits.summary", { total: rows.length, covered })}
          </p>
          {rows.length === 0 ? (
            <p className="px-4 py-10 text-center text-sm text-[rgb(var(--text-muted))]">
              {kind === "otm" ? t("sectorUnits.emptyOtm") : t("sectorUnits.emptyDistrict")}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-sm">
                <thead className="bg-[rgb(var(--surface-muted))] text-left text-xs text-[rgb(var(--text-muted))]">
                  <tr>
                    <th className="px-4 py-2 font-medium">{t("sectorUnits.name")}</th>
                    {isSuper && !activeRegion && <th className="px-4 py-2 font-medium">{t("sector.region")}</th>}
                    <th className="px-4 py-2 font-medium">{t("sector.coordinator")}</th>
                    <th className="px-4 py-2" />
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.id} className="border-t border-[rgb(var(--border))]">
                      <td className="px-4 py-2.5">
                        <p className="font-medium">{row.name_uz}</p>
                        {row.short_name && (
                          <p className="text-xs text-[rgb(var(--text-muted))]">{row.short_name}</p>
                        )}
                      </td>
                      {isSuper && !activeRegion && (
                        <td className="px-4 py-2.5 text-[rgb(var(--text-muted))]">{row.region_name}</td>
                      )}
                      <td className="px-4 py-2.5">
                        {(row.people?.length ?? 0) > 0 ? (
                          <button
                            type="button"
                            onClick={() => setPeopleUnit(row)}
                            className="text-left hover:text-brand-600"
                          >
                            <span className="block">
                              {(row.people ?? [])
                                .filter((person) => person.role === "sector_coord" || person.role === "sector_chief")
                                .slice(0, 2)
                                .map((person) => person.full_name ?? person.user_id)
                                .join(", ") || "—"}
                              {(row.coordinators_count ?? 0) > 2 && ` +${(row.coordinators_count ?? 0) - 2}`}
                            </span>
                            <span className="block text-xs text-[rgb(var(--text-muted))]">
                              {t("sectorUnits.peopleCount", {
                                coordinators: row.coordinators_count ?? 0,
                                members: row.members_count ?? 0,
                              })}
                            </span>
                          </button>
                        ) : (
                          <span className="text-xs font-semibold text-red-600">{t("sector.vacant")}</span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        <div className="flex justify-end gap-1">
                          <button
                            type="button"
                            onClick={() => setPeopleUnit(row)}
                            className="inline-flex items-center gap-1 rounded px-2 py-1.5 text-xs font-semibold text-brand-600 hover:bg-brand-50"
                            title={t("sectorUnits.people")}
                          >
                            <Users className="h-4 w-4" aria-hidden />
                            <span className="hidden sm:inline">{t("sectorUnits.addPeople")}</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => openEdit(row)}
                            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                            title={t("common.edit")}
                            aria-label={t("common.edit")}
                          >
                            <Pencil className="h-4 w-4" aria-hidden />
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              if (window.confirm(t("sectorUnits.confirmDelete", { name: row.name_uz }))) {
                                remove.mutate(row.id);
                              }
                            }}
                            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                            title={t("common.delete")}
                            aria-label={t("common.delete")}
                          >
                            <Trash2 className="h-4 w-4" aria-hidden />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      <Modal
        open={form !== null}
        title={form?.id ? t("sectorUnits.editTitle") : form?.kind === "otm" ? t("sectorUnits.addOtm") : t("sectorUnits.addDistrict")}
        onClose={() => setForm(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setForm(null)}>
              {t("common.cancel")}
            </Button>
            <Button form="unit-form" type="submit" loading={save.isPending}>
              {t("common.save")}
            </Button>
          </>
        }
      >
        {form && (
          <form
            id="unit-form"
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError(null);
              if (form.name_uz.trim().length < 2) {
                setError(t("sectorUnits.nameRequired"));
                return;
              }
              save.mutate({
                ...form,
                name_uz: form.name_uz.trim(),
                name_ru: form.name_ru?.trim() || null,
                name_en: form.name_en?.trim() || null,
                short_name: form.short_name?.trim() || null,
              });
            }}
          >
            {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("sectorUnits.kind")}>
                <select
                  className={inputClass}
                  value={form.kind}
                  onChange={(event) => setForm({ ...form, kind: event.target.value as UnitKind })}
                >
                  <option value="otm">{t("sectorUnits.tabOtm")}</option>
                  <option value="district">{t("sectorUnits.tabDistrict")}</option>
                </select>
              </Field>
              <Field label={t("sector.region")} required>
                <select
                  className={inputClass}
                  value={form.region_code}
                  onChange={(event) => setForm({ ...form, region_code: event.target.value })}
                >
                  {scoped.map((item) => (
                    <option key={item.code} value={item.code}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
            <Field label={t("sectorUnits.nameUz")} required>
              <input
                className={inputClass}
                value={form.name_uz}
                maxLength={255}
                onChange={(event) => setForm({ ...form, name_uz: event.target.value })}
              />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("sectorUnits.nameRu")}>
                <input
                  className={inputClass}
                  value={form.name_ru ?? ""}
                  onChange={(event) => setForm({ ...form, name_ru: event.target.value })}
                />
              </Field>
              <Field label={t("sectorUnits.nameEn")}>
                <input
                  className={inputClass}
                  value={form.name_en ?? ""}
                  onChange={(event) => setForm({ ...form, name_en: event.target.value })}
                />
              </Field>
              <Field label={t("sectorUnits.shortName")} hint={t("sectorUnits.shortHint")}>
                <input
                  className={inputClass}
                  value={form.short_name ?? ""}
                  maxLength={64}
                  onChange={(event) => setForm({ ...form, short_name: event.target.value })}
                />
              </Field>
              <Field label={t("admin.users.sortOrder")}>
                <input
                  className={inputClass}
                  type="number"
                  min={0}
                  value={form.sort_order ?? 0}
                  onChange={(event) => setForm({ ...form, sort_order: Number(event.target.value) || 0 })}
                />
              </Field>
            </div>
          </form>
        )}
      </Modal>

      <UnitPeopleModal unit={peopleUnit} onClose={() => setPeopleUnit(null)} />

      <Modal
        open={fromNote !== null}
        title={t("sectorUnits.addToList")}
        onClose={() => setFromNote(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setFromNote(null)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={addFromNote.isPending}
              disabled={(fromNote?.name.trim().length ?? 0) < 2}
              onClick={() => addFromNote.mutate()}
            >
              {t("common.save")}
            </Button>
          </>
        }
      >
        {fromNote && (
          <div className="space-y-4">
            <p className="text-sm text-[rgb(var(--text-muted))]">
              {t("sectorUnits.fromNoteHint", { count: fromNote.group.count, name: fromNote.group.name })}
            </p>
            <Field label={t("sectorUnits.nameUz")} required hint={t("sectorUnits.fromNoteNameHint")}>
              <input
                className={inputClass}
                value={fromNote.name}
                maxLength={255}
                onChange={(event) => setFromNote({ ...fromNote, name: event.target.value })}
              />
            </Field>
            <Field label={t("sectorUnits.shortName")} hint={t("sectorUnits.shortHint")}>
              <input
                className={inputClass}
                value={fromNote.short}
                maxLength={64}
                onChange={(event) => setFromNote({ ...fromNote, short: event.target.value })}
              />
            </Field>
          </div>
        )}
      </Modal>
    </div>
  );
}
