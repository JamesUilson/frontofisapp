import { ArrowLeft, Eye, EyeOff, Lock, LogIn, ShieldCheck, User, UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { errorMessage } from "@/lib/api";
import { isTelegram } from "@/lib/telegram";
import { homeForRole } from "@/lib/roles";
import { useAuthStore } from "@/store/auth";

export default function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { login, loginWithTelegram, user } = useAuthStore();

  const [userId, setUserId] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tgLoading, setTgLoading] = useState(false);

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
      navigate(homeForRole(account.role), { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const inputClass =
    "h-12 w-full rounded-md border border-[rgb(var(--border))] bg-[rgb(var(--surface))] pl-11 pr-3 text-sm outline-none transition-colors focus:border-brand-600";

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
        <div className="w-full max-w-md">
          <div className="mb-6 text-center">
            <img
              src="/static/images/logo.png"
              alt=""
              className="mx-auto mb-4 h-16 w-16 object-contain"
              onError={(event) => {
                (event.currentTarget as HTMLImageElement).style.display = "none";
              }}
            />
            <h1 className="font-display text-2xl font-extrabold text-white">{t("login.title")}</h1>
            <p className="mt-1 text-sm text-white/70">{t("login.subtitle")}</p>
          </div>

          {/* Telegram ichida ochilgan bo'lsa — parolsiz kirish tugmasi */}
          {isTelegram() && (
            <div className="mb-4 rounded-lg bg-[rgb(var(--surface))] p-5 text-center shadow-pop">
              <p className="mb-3 text-sm text-[rgb(var(--text-muted))]">{t("login.telegramHint")}</p>
              <button
                type="button"
                disabled={tgLoading}
                onClick={async () => {
                  setTgLoading(true);
                  const user = await loginWithTelegram();
                  setTgLoading(false);
                  if (user) navigate(homeForRole(user.role), { replace: true });
                  else setError(t("login.telegramFailed"));
                }}
                className="h-11 w-full rounded-md bg-[#229ED9] px-5 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-60"
              >
                {t("login.telegramButton")}
              </button>
            </div>
          )}

          <form onSubmit={submit} className="rounded-lg bg-[rgb(var(--surface))] p-6 shadow-pop" noValidate>
            {error && (
              <p className="mb-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">
                {error}
              </p>
            )}

            <label className="mb-4 block">
              <span className="mb-1.5 block text-sm font-medium">{t("login.userId")}</span>
              <span className="relative block">
                <User className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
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
                <Lock className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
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
                  aria-label={showPassword ? "Yashirish" : "Ko'rsatish"}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" aria-hidden /> : <Eye className="h-4 w-4" aria-hidden />}
                </button>
              </span>
            </label>

            <Button type="submit" size="lg" className="w-full" loading={loading}>
              <LogIn className="h-4 w-4" aria-hidden />
              {t("login.submit")}
            </Button>

            {/* A'zolik ochiq — test ishlash uchun ham shu yerdan ro'yxatdan o'tiladi */}
            <div className="mt-5 border-t border-[rgb(var(--border))] pt-5 text-center">
              <p className="text-sm text-[rgb(var(--text-muted))]">{t("login.noAccount")}</p>
              <Link
                to="/register"
                className="mt-2 inline-flex h-10 w-full items-center justify-center gap-2 rounded-md border border-brand-600 px-4 text-sm font-semibold text-brand-600 transition-colors hover:bg-brand-50"
              >
                <UserPlus className="h-4 w-4" aria-hidden />
                {t("login.register")}
              </Link>
            </div>

            <p className="mt-4 text-center text-xs text-[rgb(var(--text-muted))]">
              <span className="font-medium">{t("login.forgot")}</span> {t("login.forgotHint")}
            </p>

            {/* Nazorat organi alohida kirish sahifasidan foydalanadi */}
            <p className="mt-3 text-center text-xs">
              <Link
                to="/nazorat/kirish"
                className="inline-flex items-center gap-1.5 font-medium text-[rgb(var(--text-muted))] transition-colors hover:text-brand-600"
              >
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
                {t("login.supervisorEntrance")}
              </Link>
            </p>
          </form>
        </div>
      </Container>
    </div>
  );
}
