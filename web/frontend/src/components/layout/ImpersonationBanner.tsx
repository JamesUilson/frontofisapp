import { Eye, LogOut } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { useAuthStore } from "@/store/auth";

/**
 * Bosh administrator boshqa foydalanuvchi nomidan kirganida butun sayt
 * tepasida ko'rinadigan ogohlantirish va «O'z hisobimga qaytish» tugmasi.
 */
export function ImpersonationBanner() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const stop = useAuthStore((state) => state.stopImpersonation);
  const [busy, setBusy] = useState(false);

  if (!user?.impersonated_by) return null;

  return (
    <div className="sticky top-0 z-[60] flex flex-wrap items-center justify-center gap-x-4 gap-y-1 bg-amber-500 px-4 py-2 text-sm font-medium text-amber-950 print:hidden">
      <span className="inline-flex items-center gap-2">
        <Eye className="h-4 w-4 shrink-0" aria-hidden />
        {t("impersonation.banner", { name: user.full_name ?? user.user_id, id: user.user_id })}
      </span>
      <button
        type="button"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          await stop();
          setBusy(false);
          navigate("/admin/users", { replace: true });
        }}
        className="inline-flex items-center gap-1.5 rounded-md bg-amber-950 px-3 py-1 text-xs font-semibold text-amber-50 transition-opacity hover:opacity-90 disabled:opacity-60"
      >
        <LogOut className="h-3.5 w-3.5" aria-hidden />
        {t("impersonation.back")}
      </button>
    </div>
  );
}
