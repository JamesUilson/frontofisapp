import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Building2, CheckCircle2, Eye, EyeOff, GraduationCap, Lock, Mail, MapPin, Phone, UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { authApi, errorMessage, publicApi, sectorsApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { Lang } from "@/types/api";

/**
 * A'zolikka ariza — saytdan ochiq ro'yxatdan o'tish.
 *
 * Ariza yuborilgach hisob darhol ochiladi: foydalanuvchi kirib
 * **testlarni ishlay oladi** va sertifikat oladi. Bosh koordinator
 * tasdiqlagandan so'ng esa to'liq a'zo maqomiga o'tadi.
 */
export default function RegisterPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: "",
    phone: "+998",
    district: "",
    sector: "" as "" | "A" | "B",
    unit_id: "",
    /** Ro'yxatda yo'q bo'lsa — OTM/tuman nomi qo'lda yoziladi */
    unit_note: "",
    email: "",
    password: "",
    confirm: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<{ user_id: string; detail: string } | null>(null);

  const regions = useQuery({
    queryKey: ["regions", i18n.language],
    queryFn: () => publicApi.regions(i18n.language as Lang),
  });

  // Tanlangan hudud va yo'nalish bo'yicha OTMlar yoki tumanlar (ixtiyoriy)
  const units = useQuery({
    queryKey: ["register-units", form.district, form.sector, i18n.language],
    queryFn: () =>
      sectorsApi.publicUnits(form.district, form.sector === "A" ? "otm" : "district", i18n.language),
    enabled: Boolean(form.district && form.sector),
  });

  // Foydalanuvchi maydonni o'zgartirsa eski xato xabari yo'qoladi
  useEffect(() => {
    setError(null);
  }, [form]);

  const unitList = units.data ?? [];
  /** OTM/tuman nomini qo'lda yozish: ro'yxat bo'sh yoki «ro'yxatda yo'q» tanlangan */
  const writeUnit =
    Boolean(form.district && form.sector) && !units.isLoading && (unitList.length === 0 || form.unit_id === "other");

  const inputClass =
    "h-12 w-full rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] pl-11 pr-3 text-sm outline-none transition-colors focus:border-brand-600";

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (form.full_name.trim().split(/\s+/).length < 2) {
      setError(t("register.errName"));
      return;
    }
    if (!form.district) {
      setError(t("register.errDistrict"));
      return;
    }
    if (!form.sector) {
      setError(t("register.errSector"));
      return;
    }
    const pickedUnit = form.unit_id && form.unit_id !== "other" ? Number(form.unit_id) : null;
    const unitNote = writeUnit ? form.unit_note.trim().replace(/\s+/g, " ") : "";
    if (form.sector === "A" && pickedUnit === null && unitNote.length < 3) {
      setError(t("register.errUnit"));
      return;
    }
    if (form.password.length < 6) {
      setError(t("register.errPassword"));
      return;
    }
    if (form.password !== form.confirm) {
      setError(t("register.errConfirm"));
      return;
    }

    setLoading(true);
    try {
      const result = await authApi.register({
        full_name: form.full_name.trim(),
        phone: form.phone.trim(),
        district: form.district,
        sector: form.sector,
        unit_id: pickedUnit,
        unit_note: pickedUnit === null && unitNote ? unitNote : null,
        password: form.password,
        email: form.email.trim() || null,
      });
      setDone(result);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-brand-800">
      <div className="flex items-center justify-between p-4">
        <Link to="/" className="inline-flex items-center gap-2 text-sm text-white/80 hover:text-white">
          <ArrowLeft className="h-4 w-4" aria-hidden />
          {t("login.backHome")}
        </Link>
        <div className="text-white">
          <LanguageSwitcher />
        </div>
      </div>

      <Container className="flex flex-1 items-center justify-center py-10">
        <div className="w-full max-w-lg">
          <div className="mb-6 text-center">
            <h1 className="font-display text-2xl font-extrabold text-white">{t("register.title")}</h1>
            <p className="mt-1 text-sm text-white/70">{t("register.subtitle")}</p>
          </div>

          {done ? (
            <div className="rounded-lg bg-[rgb(var(--surface))] p-8 text-center shadow-pop">
              <CheckCircle2 className="mx-auto mb-4 h-14 w-14 text-emerald-600" aria-hidden />
              <h2 className="font-display text-lg font-bold">{t("register.doneTitle")}</h2>
              <p className="mt-2 text-sm text-[rgb(var(--text-muted))]">{done.detail}</p>
              <p className="mt-4 rounded-md bg-brand-50 px-4 py-3 text-sm">
                {t("register.yourId")}:{" "}
                <b className="font-display text-lg text-brand-700">{done.user_id}</b>
              </p>
              <Button className="mt-5 w-full" size="lg" onClick={() => navigate("/login")}>
                {t("register.goLogin")}
              </Button>
            </div>
          ) : (
            <form onSubmit={submit} className="rounded-lg bg-[rgb(var(--surface))] p-6 shadow-pop" noValidate>
              {error && (
                <p className="mb-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">
                  {error}
                </p>
              )}

              <p className="mb-5 rounded-md bg-brand-50 px-4 py-3 text-xs leading-relaxed text-brand-800">
                {t("register.hint")}
              </p>

              <label className="mb-4 block">
                <span className="mb-1.5 block text-sm font-medium">{t("register.fullName")}</span>
                <span className="relative block">
                  <UserPlus className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                  <input
                    className={inputClass}
                    value={form.full_name}
                    placeholder={t("register.fullNamePlaceholder")}
                    onChange={(event) => setForm({ ...form, full_name: event.target.value })}
                    autoFocus
                  />
                </span>
              </label>

              <div className="grid gap-4 sm:grid-cols-2">
                <label className="mb-4 block">
                  <span className="mb-1.5 block text-sm font-medium">{t("register.phone")}</span>
                  <span className="relative block">
                    <Phone className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                    <input
                      className={inputClass}
                      value={form.phone}
                      inputMode="tel"
                      onChange={(event) => setForm({ ...form, phone: event.target.value })}
                    />
                  </span>
                </label>

                <label className="mb-4 block">
                  <span className="mb-1.5 block text-sm font-medium">{t("register.district")}</span>
                  <span className="relative block">
                    <MapPin className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                    <select
                      className={inputClass}
                      value={form.district}
                      onChange={(event) => setForm({ ...form, district: event.target.value, unit_id: "" })}
                    >
                      <option value="">{t("register.districtPick")}</option>
                      {regions.data?.map((item) => (
                        <option key={item.code} value={item.code}>
                          {item.name}
                        </option>
                      ))}
                    </select>
                  </span>
                </label>
              </div>

              {/* Yo'nalish: Sektor A — OTM talabalari, Sektor B — tuman yoshlari */}
              <fieldset className="mb-4">
                <legend className="mb-1.5 block text-sm font-medium">{t("register.sector")}</legend>
                <div className="grid gap-3 sm:grid-cols-2">
                  {(
                    [
                      { key: "A" as const, icon: GraduationCap },
                      { key: "B" as const, icon: Building2 },
                    ]
                  ).map(({ key, icon: Icon }) => {
                    const selected = form.sector === key;
                    return (
                      <button
                        key={key}
                        type="button"
                        onClick={() => setForm({ ...form, sector: key, unit_id: "" })}
                        aria-pressed={selected}
                        className={cn(
                          "flex h-full flex-col gap-2 rounded-lg border p-3 text-left transition-colors",
                          selected
                            ? "border-brand-600 bg-brand-50 ring-1 ring-brand-600"
                            : "border-[rgb(var(--border))] hover:border-brand-600",
                        )}
                      >
                        <span className="flex items-center gap-2">
                          <span
                            className={cn(
                              "flex h-8 w-8 shrink-0 items-center justify-center rounded-md",
                              selected ? "bg-brand-600 text-white" : "bg-brand-50 text-brand-600",
                            )}
                          >
                            <Icon className="h-4 w-4" aria-hidden />
                          </span>
                          <span className="text-sm font-bold">{t(`register.sector${key}Title`)}</span>
                        </span>
                        <span className="text-xs leading-relaxed text-[rgb(var(--text-muted))]">
                          {t(`register.sector${key}Text`)}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </fieldset>

              {form.sector && form.district && (
                <div className="mb-4 space-y-3">
                  {(units.isLoading || unitList.length > 0) && (
                    <label className="block">
                      <span className="mb-1.5 block text-sm font-medium">
                        {form.sector === "A" ? t("register.unitOtm") : t("register.unitDistrict")}{" "}
                        {form.sector === "B" && (
                          <span className="font-normal text-[rgb(var(--text-muted))]">({t("common.optional")})</span>
                        )}
                      </span>
                      <span className="relative block">
                        {form.sector === "A" ? (
                          <GraduationCap className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                        ) : (
                          <Building2 className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                        )}
                        <select
                          className={inputClass}
                          value={form.unit_id}
                          disabled={units.isLoading}
                          onChange={(event) => setForm({ ...form, unit_id: event.target.value })}
                        >
                          <option value="">{t("register.unitPick")}</option>
                          {unitList.map((unit) => (
                            <option key={unit.id} value={unit.id}>
                              {unit.name}
                            </option>
                          ))}
                          <option value="other">{t("register.unitOther")}</option>
                        </select>
                      </span>
                    </label>
                  )}

                  {writeUnit && (
                    <label className="block">
                      <span className="mb-1.5 block text-sm font-medium">
                        {form.sector === "A" ? t("register.unitNoteOtm") : t("register.unitNoteDistrict")}{" "}
                        {form.sector === "B" && (
                          <span className="font-normal text-[rgb(var(--text-muted))]">({t("common.optional")})</span>
                        )}
                      </span>
                      <span className="relative block">
                        {form.sector === "A" ? (
                          <GraduationCap className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                        ) : (
                          <Building2 className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                        )}
                        <input
                          className={inputClass}
                          value={form.unit_note}
                          maxLength={255}
                          placeholder={form.sector === "A" ? t("register.unitNoteOtmPh") : t("register.unitNoteDistrictPh")}
                          onChange={(event) => setForm({ ...form, unit_note: event.target.value })}
                        />
                      </span>
                      {unitList.length === 0 && (
                        <span className="mt-1.5 block text-xs leading-relaxed text-[rgb(var(--text-muted))]">
                          {t("register.unitEmptyHint")}
                        </span>
                      )}
                    </label>
                  )}
                </div>
              )}

              <label className="mb-4 block">
                <span className="mb-1.5 block text-sm font-medium">
                  {t("register.email")}{" "}
                  <span className="font-normal text-[rgb(var(--text-muted))]">
                    ({t("common.optional")})
                  </span>
                </span>
                <span className="relative block">
                  <Mail className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                  <input
                    className={inputClass}
                    type="email"
                    value={form.email}
                    onChange={(event) => setForm({ ...form, email: event.target.value })}
                  />
                </span>
              </label>

              <div className="grid gap-4 sm:grid-cols-2">
                <label className="mb-4 block">
                  <span className="mb-1.5 block text-sm font-medium">{t("register.password")}</span>
                  <span className="relative block">
                    <Lock className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                    <input
                      className={inputClass}
                      type={showPassword ? "text" : "password"}
                      value={form.password}
                      autoComplete="new-password"
                      onChange={(event) => setForm({ ...form, password: event.target.value })}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((value) => !value)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-[rgb(var(--text-muted))] hover:text-brand-600"
                      aria-label={showPassword ? "Yashirish" : "Ko'rsatish"}
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" aria-hidden /> : <Eye className="h-4 w-4" aria-hidden />}
                    </button>
                  </span>
                </label>

                <label className="mb-4 block">
                  <span className="mb-1.5 block text-sm font-medium">{t("register.confirm")}</span>
                  <span className="relative block">
                    <Lock className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
                    <input
                      className={inputClass}
                      type={showPassword ? "text" : "password"}
                      value={form.confirm}
                      autoComplete="new-password"
                      onChange={(event) => setForm({ ...form, confirm: event.target.value })}
                    />
                  </span>
                </label>
              </div>

              <Button type="submit" size="lg" className="w-full" loading={loading}>
                <UserPlus className="h-4 w-4" aria-hidden />
                {t("register.submit")}
              </Button>

              <p className="mt-4 text-center text-sm text-[rgb(var(--text-muted))]">
                {t("register.haveAccount")}{" "}
                <Link to="/login" className="font-semibold text-brand-600 hover:underline">
                  {t("login.submit")}
                </Link>
              </p>
            </form>
          )}
        </div>
      </Container>
    </div>
  );
}
