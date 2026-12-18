import { KeyRound, Save, UserRound } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { ActiveSessions } from "@/components/cabinet/ActiveSessions";
import { PhotoUpload } from "@/components/cabinet/PhotoUpload";
import { Button } from "@/components/ui/Button";
import { Field, inputClass } from "@/components/ui/Field";
import { MeritChip, useMyMerit } from "@/components/ui/Merit";
import { authApi, cabinetApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";

export default function ProfilePage() {
  const { t } = useTranslation();
  const merit = useMyMerit();
  const { user } = useAuthStore();

  const [form, setForm] = useState({
    full_name: user?.full_name ?? "",
    phone: user?.phone ?? "",
    email: user?.email ?? "",
    age: user?.age ?? "",
    position: user?.position ?? "",
    organization: user?.organization ?? "",
    telegram: user?.telegram ?? "",
  });
  const [saving, setSaving] = useState(false);
  const [profileMessage, setProfileMessage] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const [passwords, setPasswords] = useState({ current: "", next: "", repeat: "" });
  const [changing, setChanging] = useState(false);
  const [passwordMessage, setPasswordMessage] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const set = (key: keyof typeof form) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setForm((prev) => ({ ...prev, [key]: event.target.value }));

  const saveProfile = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setProfileMessage(null);
    try {
      const updated = await cabinetApi.updateProfile({
        ...form,
        age: form.age === "" ? undefined : Number(form.age),
      });
      useAuthStore.setState({ user: updated });
      setProfileMessage({ type: "ok", text: t("profile.saved") });
    } catch (error) {
      setProfileMessage({ type: "err", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  };

  const changePassword = async (event: React.FormEvent) => {
    event.preventDefault();
    setPasswordMessage(null);

    if (passwords.next.length < 6) {
      setPasswordMessage({ type: "err", text: t("profile.passwordTooShort") });
      return;
    }
    if (passwords.next !== passwords.repeat) {
      setPasswordMessage({ type: "err", text: t("profile.passwordMismatch") });
      return;
    }

    setChanging(true);
    try {
      await authApi.changePassword(passwords.current, passwords.next);
      setPasswords({ current: "", next: "", repeat: "" });
      setPasswordMessage({ type: "ok", text: t("profile.passwordChanged") });
    } catch (error) {
      setPasswordMessage({ type: "err", text: errorMessage(error) });
    } finally {
      setChanging(false);
    }
  };

  const messageClass = (type: "ok" | "err") =>
    type === "ok"
      ? "rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-700"
      : "rounded-md bg-red-50 px-4 py-3 text-sm text-red-700";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex flex-wrap items-center gap-2 font-display text-xl font-extrabold sm:text-2xl">
          {t("profile.title")}
          <MeritChip count={merit.data?.count ?? 0} crowned={merit.data?.crowned} />
        </h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("profile.subtitle")}</p>
      </div>

      {/* 3×4 rasm — guvohnomada ham shu rasm ishlatiladi */}
      <PhotoUpload />

      <div className="grid gap-6 lg:grid-cols-3">
        <form onSubmit={saveProfile} className="surface rounded-lg p-5 lg:col-span-2">
          <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
            <UserRound className="h-4 w-4 text-brand-600" aria-hidden />
            {t("profile.personalData")}
          </h2>

          {profileMessage && <p className={`mb-4 ${messageClass(profileMessage.type)}`}>{profileMessage.text}</p>}

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("profile.fullName")} className="sm:col-span-2">
              <input className={inputClass} value={form.full_name} onChange={set("full_name")} />
            </Field>
            <Field label={t("profile.phone")}>
              <input className={inputClass} value={form.phone} onChange={set("phone")} placeholder="+998 __ ___ __ __" />
            </Field>
            <Field label={t("profile.email")}>
              <input className={inputClass} type="email" value={form.email} onChange={set("email")} />
            </Field>
            <Field label={t("profile.age")}>
              <input className={inputClass} inputMode="numeric" value={form.age} onChange={set("age")} />
            </Field>
            <Field label={t("profile.telegram")}>
              <input className={inputClass} value={form.telegram} onChange={set("telegram")} placeholder="@username" />
            </Field>
            {/* Lavozimni bosh koordinator belgilaydi — bu yerda faqat ko'rinadi */}
            <Field label={t("profile.position")} hint={t("profile.positionLocked")}>
              <input
                className={cn(inputClass, "cursor-not-allowed bg-[rgb(var(--surface-muted))]")}
                value={form.position}
                readOnly
                disabled
              />
            </Field>
            <Field label={t("profile.organization")}>
              <input className={inputClass} value={form.organization} onChange={set("organization")} />
            </Field>
          </div>

          <Button type="submit" className="mt-5" loading={saving}>
            <Save className="h-4 w-4" aria-hidden />
            {t("common.save")}
          </Button>
        </form>

        <div className="space-y-6">
          <div className="surface rounded-lg p-5">
            <h2 className="mb-3 font-display text-base font-bold">{t("profile.account")}</h2>
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-[rgb(var(--text-muted))]">ID</dt>
                <dd className="font-mono font-semibold">{user?.user_id}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-[rgb(var(--text-muted))]">{t("profile.role")}</dt>
                <dd className="font-semibold">{t(`roles.${user?.role}`, user?.role ?? "")}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-[rgb(var(--text-muted))]">{t("profile.district")}</dt>
                <dd className="font-semibold">{user?.district ?? "—"}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-[rgb(var(--text-muted))]">{t("profile.rating")}</dt>
                <dd className="font-semibold text-brand-600">{(user?.rating ?? 0).toFixed(2)}</dd>
              </div>
            </dl>
          </div>

          <form onSubmit={changePassword} className="surface rounded-lg p-5">
            <h2 className="mb-4 flex items-center gap-2 font-display text-base font-bold">
              <KeyRound className="h-4 w-4 text-brand-600" aria-hidden />
              {t("profile.changePassword")}
            </h2>

            {passwordMessage && (
              <p className={`mb-4 ${messageClass(passwordMessage.type)}`}>{passwordMessage.text}</p>
            )}

            <div className="space-y-4">
              <Field label={t("profile.currentPassword")} required>
                <input
                  className={inputClass}
                  type="password"
                  autoComplete="current-password"
                  value={passwords.current}
                  onChange={(event) => setPasswords((prev) => ({ ...prev, current: event.target.value }))}
                />
              </Field>
              <Field label={t("profile.newPassword")} required hint={t("profile.passwordHint")}>
                <input
                  className={inputClass}
                  type="password"
                  autoComplete="new-password"
                  value={passwords.next}
                  onChange={(event) => setPasswords((prev) => ({ ...prev, next: event.target.value }))}
                />
              </Field>
              <Field label={t("profile.repeatPassword")} required>
                <input
                  className={inputClass}
                  type="password"
                  autoComplete="new-password"
                  value={passwords.repeat}
                  onChange={(event) => setPasswords((prev) => ({ ...prev, repeat: event.target.value }))}
                />
              </Field>
            </div>

            <Button type="submit" variant="outline" className="mt-5 w-full" loading={changing}>
              {t("profile.changePassword")}
            </Button>
          </form>
        </div>
      </div>

      {/* Faol seanslar — hisobga kirilgan qurilmalar */}
      <ActiveSessions />
    </div>
  );
}
