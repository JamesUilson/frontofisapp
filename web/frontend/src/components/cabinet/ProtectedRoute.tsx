import { Navigate, Outlet, useLocation } from "react-router-dom";

import { homeForRole } from "@/lib/roles";
import { useAuthStore } from "@/store/auth";

/** Faqat tizimga kirgan foydalanuvchi uchun. Rollar berilsa — rol ham tekshiriladi. */
export function ProtectedRoute({ roles }: { roles?: string[] }) {
  const { user, status } = useAuthStore();
  const location = useLocation();

  if (status === "idle" || status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (roles && !roles.includes(user.role)) {
    // Har bir rol o'z asosiy sahifasiga qaytariladi
    return <Navigate to={homeForRole(user.role)} replace />;
  }

  return <Outlet />;
}
