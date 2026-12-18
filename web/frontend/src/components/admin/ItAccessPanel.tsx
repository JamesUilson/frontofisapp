import { useMutation } from "@tanstack/react-query";
import { KeyRound, LogOut, ScrollText, ShieldCheck, Unlock } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { inputClass } from "@/components/ui/Field";
import { adminApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * Raqamli tizimlar mas'uli uchun: foydalanuvchining kirish muammolarini hal qilish.
 * Parolni tiklash yoki yangisini qo'yish, blokdan chiqarish, seanslarni yopish
 * va uning jurnalini ko'rish. Bosh administrator va IT xodimlariga tegmaydi.
 */
export function ItAccessPanel({ userId, role }: { userId: string; role: string | null }) {
  const { t } = useTranslation();
  const [note, setNote] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [generated, setGenerated] = useState<string | null>(null);
  const [password, setPassword] = useState("");
  const [mustChange, setMustChange] = useState(true);

  const fail = (err: unknown) => setNote({ tone: "error", text: errorMessage(err) });
  const done = (result: { detail: string }) => setNote({ tone: "ok", text: result.detail });

  const reset = useMutation({
    mutationFn: () => adminApi.resetPassword(userId),
    onSuccess: (result) => {
      setGenerated(result.password);
      setNote({ tone: "ok", text: t("admin.itAccess.resetDone") });
    },
    onError: fail,
  });
  const setOwn = useMutation({
    mutationFn: () => adminApi.setPassword(userId, password.trim(), mustChange),
    onSuccess: (result) => {
      setPassword("");
      done(result);
    },
    onError: fail,
  });
  const unlock = useMutation({ mutationFn: () => adminApi.unlockUser(userId), onSuccess: done, onError: fail });
  const revoke = useMutation({ mutationFn: () => adminApi.revokeSessions(userId), onSuccess: done, onError: fail });

  const protectedAccount = role === "debugger" || role === "it";

  return (
    <div className="mt-4 space-y-3 rounded-md border border-[rgb(var(--border))] p-4">
      <p className="flex items-center gap-2 text-sm font-semibold">
        <ShieldCheck className="h-4 w-4 text-brand-600" aria-hidden />
        {t("admin.itAccess.title")}
      </p>
      <Link
        to={`/admin/logs?user=${encodeURIComponent(userId)}`}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-600 hover:underline"
      >
        <ScrollText className="h-4 w-4" aria-hidden />
        {t("admin.itAccess.logs")}
      </Link>

      {protectedAccount ? (
        <p className="rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900">{t("admin.itAccess.protected")}</p>
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" variant="outline" loading={unlock.isPending} onClick={() => unlock.mutate()}>
              <Unlock className="h-4 w-4" aria-hidden />
              {t("admin.itAccess.unlock")}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              loading={revoke.isPending}
              onClick={() => window.confirm(t("admin.itAccess.revokeConfirm")) && revoke.mutate()}
            >
              <LogOut className="h-4 w-4" aria-hidden />
              {t("admin.itAccess.revoke")}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              loading={reset.isPending}
              onClick={() => window.confirm(t("admin.itAccess.resetConfirm")) && reset.mutate()}
            >
              <KeyRound className="h-4 w-4" aria-hidden />
              {t("admin.itAccess.reset")}
            </Button>
          </div>

          {generated && (
            <p className="rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
              {t("admin.itAccess.newPassword")}: <b className="select-all font-mono">{generated}</b>
            </p>
          )}

          <div className="border-t border-[rgb(var(--border))] pt-3">
            <p className="mb-2 text-xs font-medium">{t("impersonation.setPassword")}</p>
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                className={cn(inputClass, "sm:flex-1")}
                type="text"
                autoComplete="new-password"
                value={password}
                minLength={6}
                placeholder={t("impersonation.passwordPlaceholder")}
                onChange={(event) => setPassword(event.target.value)}
              />
              <Button
                type="button"
                size="sm"
                loading={setOwn.isPending}
                disabled={password.trim().length < 6}
                onClick={() => setOwn.mutate()}
              >
                <KeyRound className="h-4 w-4" aria-hidden />
                {t("impersonation.savePassword")}
              </Button>
            </div>
            <label className="mt-2 inline-flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={mustChange}
                onChange={(event) => setMustChange(event.target.checked)}
                className="h-4 w-4 accent-brand-600"
              />
              {t("impersonation.mustChange")}
            </label>
          </div>
        </>
      )}

      {note && (
        <p
          className={cn(
            "rounded-md px-3 py-2 text-xs",
            note.tone === "ok" ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700",
          )}
        >
          {note.text}
        </p>
      )}
    </div>
  );
}
