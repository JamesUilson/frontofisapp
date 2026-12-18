import { ArrowLeft, Eye, EyeOff, Lock, LogIn, ShieldAlert, User } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { errorMessage } from "@/lib/api";
import { homeForRole, isSupervisor } from "@/lib/roles";
import { useAuthStore } from "@/store/auth";

/**
 * Nazorat organi uchun alohida kirish sahifasi — `/nazorat/kirish`.
 *
 * Oddiy kirishdan ajralib turadi va faqat nazorat organi hisobini qabul
 * qiladi: boshqa rol kirsa, u o'z paneliga yo'naltiriladi va bu yerda
 * qolib ketmaydi.
 */
export default function AgencyLoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { login, user } = useAuthStore();

  const [userId, setUserId] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user) navigate(homeForRole(user.role), { replace: true });
  }, [user, navigate]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    if (!userId.trim() || !password) {
      setError(t("common.required"));
      return;
    }

    setLoading(true);
    try {
      const account = await login(userId.trim(), password);
      if (!isSupervisor(account.role)) {
        // Boshqa rol — o'z paneliga yuboramiz, ogohlantirish bilan
        setError(t("agencyLogin.wrongRole"));
        setTimeout(() => navigate(homeForRole(account.role), { replace: true }), 1200);
        return;
      }
      navigate("/nazorat", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const inputClass =
    "h-12 w-full rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] pl-11 pr-3 text-sm outline-none transition-colors focus:border-brand-600";

  return (
    <div className="flex min-h-screen flex-col bg-gradient-to-br from-slate-900 via-brand-900 to-brand-800">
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
        <div className="w-full max-w-md">
          <div className="mb-6 text-center">
            <span className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-white/10 ring-1 ring-white/20">
              <ShieldAlert className="h-8 w-8 text-white" aria-hidden />
            </span>
            <h1 className="font-display text-xl font-extrabold text-white sm:text-2xl">
              {t("agencyLogin.title")}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-white/70">
              {t("agencyLogin.subtitle")}
            </p>
          </div>

          <form onSubmit={submit} className="rounded-lg bg-[rgb(var(--surface))] p-6 shadow-pop" noValidate>
            {error && (
              <p className="mb-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">
                {error}
              </p>
            )}

            <label className="mb-4 block">
              <span className="mb-1.5 block text-sm font-medium">{t("login.userId")}</span>
              <span className="relative block">
                <User
                  className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]"
                  aria-hidden
                />
                <input
                  className={inputClass}
                  value={userId}
                  onChange={(event) => setUserId(event.target.value)}
                  autoComplete="username"
                  autoFocus
                />
              </span>
            </label>

            <label className="mb-6 block">
              <span className="mb-1.5 block text-sm font-medium">{t("login.password")}</span>
              <span className="relative block">
                <Lock
                  className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]"
                  aria-hidden
                />
                <input
                  className={inputClass}
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete="current-password"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((value) => !value)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-[rgb(var(--text-muted))] hover:text-brand-600"
                  aria-label={showPassword ? t("common.hide") : t("common.show")}
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" aria-hidden />
                  ) : (
                    <Eye className="h-4 w-4" aria-hidden />
                  )}
                </button>
              </span>
            </label>

            <Button type="submit" size="lg" className="w-full" loading={loading}>
              <LogIn className="h-4 w-4" aria-hidden />
              {t("agencyLogin.submit")}
            </Button>

            <p className="mt-4 text-center text-xs leading-relaxed text-[rgb(var(--text-muted))]">
              {t("agencyLogin.hint")}
            </p>
          </form>

          <p className="mt-5 text-center text-xs text-white/60">
            <Link to="/login" className="underline hover:text-white">
              {t("agencyLogin.staffLogin")}
            </Link>
          </p>
        </div>
      </Container>
    </div>
  );
}
