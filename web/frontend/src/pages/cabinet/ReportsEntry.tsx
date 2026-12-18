/**
 * «Hisobotlar» — sektor xodimlari shablonli sektor hisobotini, qolganlar
 * oddiy oylik hisobotni ko'radi.
 */
import { lazy } from "react";

import { isSectorRole } from "@/lib/roles";
import { useAuthStore } from "@/store/auth";

const ReportsPage = lazy(() => import("@/pages/cabinet/ReportsPage"));
const SectorReportsPage = lazy(() => import("@/pages/cabinet/SectorReportsPage"));
const HrReportsPage = lazy(() => import("@/pages/cabinet/HrReportsPage"));

export default function ReportsEntry() {
  const role = useAuthStore((state) => state.user?.role);
  // HR — oylik kadrlar hisoboti (kim kimni almashtirgani)
  if (role === "hr_head" || role === "hr") return <HrReportsPage />;
  return isSectorRole(role) ? <SectorReportsPage /> : <ReportsPage />;
}
