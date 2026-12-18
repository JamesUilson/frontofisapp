/**
 * Sektor xodimini qo'shish / tahrirlash: rol (tanlov), lavozim (ro'yxatdan
 * yoki qo'lda), viloyat va OTM/tuman. Saqlangach yangi parol ko'rsatiladi.
 */
import { useMutation } from "@tanstack/react-query";
import { Copy } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { LEVEL_OF } from "@/components/sector/panel/shared";
import { Button } from "@/components/ui/Button";
import { Field, inputClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { useRegions } from "@/hooks/useSite";
import { errorMessage, sectorsApi } from "@/lib/api";
import type { MySector, TeamMember } from "@/types/sector";

const UNIT_ROLES = ["sector_chief", "sector_coord"];

export interface PersonDefaults {
  role?: string;
  region_code?: string | null;
  unit_id?: number | null;
}

interface Props {
  open: boolean;
  me: MySector;
  person?: TeamMember | null;
  defaults?: PersonDefaults;
  onClose: () => void;
  onSaved: () => void;
}

export function PersonModal({ open, me, person, defaults, onClose, onSaved }: Props) {
  const { t } = useTranslation();
  const { data: regions } = useRegions();
  const editing = Boolean(person);
  const [role, setRole] = useState("sector_coord");
  const [region, setRegion] = useState("");
  const [unitId, setUnitId] = useState<number | "">("");
  const [userId, setUserId] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [position, setPosition] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<{ user_id: string; password: string } | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setCreated(null);
    const initialRole = person?.role ?? defaults?.role ?? me.manage_roles[me.manage_roles.length - 1] ?? "sector_coord";
    setRole(initialRole);
    const firstRegion = me.role === "sector_head" ? (me.scope_codes[0] ?? "") : (me.region_code ?? "");
    setRegion(person?.region_code ?? defaults?.region_code ?? firstRegion);
    setUnitId(person?.unit_id ?? defaults?.unit_id ?? "");
    setUserId(person?.user_id ?? "");
    setFullName(person?.full_name ?? "");
    setPhone(person?.phone ?? "");
    setPosition(person?.position ?? "");
    // Faqat oyna ochilganda to'ldiriladi — fon yangilanishi yozilganni o'chirmasin
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, person?.user_id]);

  const regionOptions = (regions ?? []).filter((item) => me.scope_codes.includes(item.code));
  const needsUnit = UNIT_ROLES.includes(role);
  const units = useMemo(
    () => me.units.filter((unit) => unit.is_active && (!region || unit.region_code === region)),
    [me.units, region],
  );
  const presets = me.position_presets[LEVEL_OF[role] ?? "coord"] ?? [];
  const unitWord = me.sector === "A" ? t("sector.otm") : t("sector.district");

  const save = useMutation({
    mutationFn: async () => {
      const common = {
        full_name: fullName.trim(),
        role,
        phone: phone.trim() || null,
        position: position.trim(),
        unit_id: needsUnit ? Number(unitId) : null,
        region_code: needsUnit ? null : region || null,
      };
      if (editing && person) {
        await sectorsApi.updatePerson(person.user_id, common);
        return null;
      }
      return sectorsApi.addPerson({ ...common, user_id: userId.trim(), position: common.position || null });
    },
    onSuccess: (result) => {
      onSaved();
      if (result) setCreated({ user_id: result.user_id, password: result.password });
      else onClose();
    },
    onError: (err) => setError(errorMessage(err)),
  });

  if (created) {
    return (
      <Modal open={open} title={t("admin.users.passwordTitle")} onClose={onClose}>
        <div className="space-y-4 text-center">
          <p className="text-sm text-[rgb(var(--text-muted))]">
            ID: <b className="font-mono">{created.user_id}</b>
          </p>
          <div className="flex items-center justify-center gap-2">
            <code className="rounded bg-brand-50 px-4 py-2 font-mono text-lg font-bold text-brand-700">{created.password}</code>
            <button
              type="button"
              onClick={() => void navigator.clipboard?.writeText(created.password)}
              className="rounded-md border border-[rgb(var(--border))] p-2 hover:border-brand-600 hover:text-brand-600"
              title={t("admin.users.copy")}
            >
              <Copy className="h-4 w-4" aria-hidden />
            </button>
          </div>
          <p className="text-xs text-amber-700">{t("admin.users.passwordWarning")}</p>
        </div>
      </Modal>
    );
  }

  return (
    <Modal
      open={open}
      title={editing ? t("sectorPanel.editPerson") : t("sectorPanel.addPerson")}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button form="sector-person-form" type="submit" loading={save.isPending}>
            {t("common.save")}
          </Button>
        </>
      }
    >
      <form
        id="sector-person-form"
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          setError(null);
          if (!editing && userId.trim().length < 3) return setError(t("admin.users.idTooShort"));
          if (fullName.trim().length < 3) return setError(t("admin.users.nameTooShort"));
          if (needsUnit && !unitId) return setError(t("sector.chooseUnit", { unit: unitWord }));
          if (!needsUnit && !region) return setError(t("sectorPanel.chooseRegion"));
          save.mutate();
        }}
      >
        {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

        <Field label={t("sectorPanel.role")} required hint={t(`sectorPanel.roleHint.${role}`, "")}>
          <select className={inputClass} value={role} onChange={(event) => setRole(event.target.value)}>
            {me.manage_roles.map((value) => (
              <option key={value} value={value}>
                {t(`roles.${value}`)}
              </option>
            ))}
          </select>
        </Field>

        {me.role === "sector_head" && (
          <Field label={t("sectorPanel.region")} required>
            <select
              className={inputClass}
              value={region}
              onChange={(event) => {
                setRegion(event.target.value);
                setUnitId("");
              }}
            >
              <option value="">—</option>
              {regionOptions.map((item) => (
                <option key={item.code} value={item.code}>
                  {item.name}
                </option>
              ))}
            </select>
          </Field>
        )}

        {needsUnit && (
          <Field label={unitWord} required hint={units.length === 0 ? t("sectorPanel.noUnitsInRegion") : undefined}>
            <select className={inputClass} value={unitId} onChange={(event) => setUnitId(Number(event.target.value) || "")}>
              <option value="">—</option>
              {units.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {unit.name}
                  {role === "sector_chief" && unit.chief && unit.chief.user_id !== person?.user_id
                    ? ` — ${t("sectorPanel.hasChief")}`
                    : ""}
                </option>
              ))}
            </select>
          </Field>
        )}

        <Field label="ID" required hint={editing ? t("admin.users.idLocked") : t("admin.users.idHint")}>
          <input className={inputClass} value={userId} disabled={editing} onChange={(event) => setUserId(event.target.value)} />
        </Field>
        <Field label={t("profile.fullName")} required>
          <input className={inputClass} value={fullName} onChange={(event) => setFullName(event.target.value)} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("profile.phone")}>
            <input className={inputClass} value={phone} placeholder="+998" onChange={(event) => setPhone(event.target.value)} />
          </Field>
          <Field label={t("sectorPanel.position")} hint={t("sectorPanel.positionHint")}>
            <input
              className={inputClass}
              value={position}
              list="sector-position-presets"
              maxLength={120}
              placeholder={presets[0] ?? ""}
              onChange={(event) => setPosition(event.target.value)}
            />
            <datalist id="sector-position-presets">
              {presets.map((item) => (
                <option key={item} value={item} />
              ))}
            </datalist>
          </Field>
        </div>
        {presets.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {presets.map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setPosition(item)}
                className="rounded-full border border-[rgb(var(--border))] px-2.5 py-1 text-xs hover:border-brand-600 hover:text-brand-600"
              >
                {item}
              </button>
            ))}
          </div>
        )}
        {!editing && <p className="rounded-md bg-brand-50 px-4 py-3 text-xs text-brand-800">{t("sector.passwordHint")}</p>}
      </form>
    </Modal>
  );
}
