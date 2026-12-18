/**
 * Buxgalteriya — tayyorlanayotgan bo'lim (karkas).
 *
 * Shtat jadvali va rag'batlantirishga nomzodlar real ma'lumotdan ko'rsatiladi;
 * hisob-kitob, xarajat, avans va byudjet amallari hali ulanmagan — tugmalar
 * bosilmaydi, ustiga kelinganda «Tez kunda» chiqadi.
 */
import { useQuery } from "@tanstack/react-query";
import {
  Banknote,
  Calculator,
  FileSpreadsheet,
  FileSignature,
  Gift,
  Hourglass,
  Landmark,
  PieChart,
  Plus,
  Receipt,
  ScrollText,
  Truck,
  Users,
  Wallet,
} from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { Skeleton } from "@/components/ui/Skeleton";
import { SoonButton } from "@/components/ui/SoonButton";
import { hrApi } from "@/lib/api";
import { cn } from "@/lib/utils";

function Section({ icon: Icon, title, hint, actions, children }: {
  icon: typeof Users;
  title: string;
  hint?: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))]">
      <div className="flex flex-wrap items-center gap-3 border-b border-[rgb(var(--border))] px-5 py-3">
        <Icon className="h-5 w-5 text-brand-600" aria-hidden />
        <div className="min-w-0 flex-1">
          <h2 className="font-display text-base font-bold">{title}</h2>
          {hint && <p className="text-xs text-[rgb(var(--text-muted))]">{hint}</p>}
        </div>
        <div className="flex flex-wrap gap-2">{actions}</div>
      </div>
      <div className="p-5">{children}</div>
    </section>
  );
}

function Kpi({ icon: Icon, label, value, soon, tone }: { icon: typeof Users; label: string; value: string | number; soon?: boolean; tone: string }) {
  const { t } = useTranslation();
  return (
    <div className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-4">
      <span className={cn("inline-flex h-9 w-9 items-center justify-center rounded-lg", tone)}>
        <Icon className="h-5 w-5" aria-hidden />
      </span>
      <p className={cn("mt-3 font-display text-2xl font-bold", soon && "text-[rgb(var(--text-muted))]")}>{value}</p>
      <p className="text-sm text-[rgb(var(--text-muted))]">{label}</p>
      {soon && <p className="mt-1 text-[11px] font-semibold text-amber-600">⏳ {t("common.comingSoon")}</p>}
    </div>
  );
}

export default function AccountingPage() {
  const { t } = useTranslation();
  const people = useQuery({ queryKey: ["hr", "people"], queryFn: hrApi.people, staleTime: 60_000 });
  const leaders = useQuery({ queryKey: ["hr", "leaderboard", "acc"], queryFn: () => hrApi.leaderboard(null, 10) });
  const total = people.data?.summary.total;

  const expenseCategories = ["events", "materials", "transport", "communication", "office", "awards"];
  const quarters = ["Q1", "Q2", "Q3", "Q4"];

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 font-display text-2xl font-bold">
            <Landmark className="h-6 w-6 text-brand-600" aria-hidden />
            {t("accounting.title")}
          </h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("accounting.subtitle")}</p>
        </div>
        <span className="inline-flex items-center gap-2 rounded-full bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 ring-1 ring-amber-200">
          <Hourglass className="h-4 w-4" aria-hidden />
          {t("accounting.beta")}
        </span>
      </header>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi icon={Users} label={t("accounting.kpi.staff")} value={total?.total ?? "…"} tone="bg-brand-50 text-brand-700" />
        <Kpi icon={Gift} label={t("accounting.kpi.bonusCandidates")} value={leaders.data?.items.length ?? "…"} tone="bg-gold-500/15 text-gold-600" />
        <Kpi icon={Wallet} label={t("accounting.kpi.budget")} value="— so'm" soon tone="bg-emerald-50 text-emerald-700" />
        <Kpi icon={Receipt} label={t("accounting.kpi.spent")} value="— so'm" soon tone="bg-red-50 text-red-700" />
      </div>

      <Section
        icon={Users}
        title={t("accounting.staffTable")}
        hint={t("accounting.staffHint")}
        actions={
          <>
            <SoonButton><FileSpreadsheet className="h-4 w-4" />{t("accounting.exportExcel")}</SoonButton>
            <SoonButton variant="primary"><FileSignature className="h-4 w-4" />{t("accounting.approveStaff")}</SoonButton>
          </>
        }
      >
        {people.isLoading ? (
          <Skeleton className="h-48 w-full" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[620px] text-sm">
              <thead className="bg-[rgb(var(--surface-muted))] text-xs uppercase text-[rgb(var(--text-muted))]">
                <tr>
                  <th className="px-3 py-2 text-left">{t("hr.region")}</th>
                  <th className="px-2 py-2 text-right">{t("hr.track.main")}</th>
                  <th className="px-2 py-2 text-right">{t("hr.track.A")}</th>
                  <th className="px-2 py-2 text-right">{t("hr.track.B")}</th>
                  <th className="px-2 py-2 text-right">{t("accounting.totalUnits")}</th>
                  <th className="px-3 py-2 text-right">{t("accounting.payrollFund")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgb(var(--border))]">
                {people.data?.summary.regions.map((row) => (
                  <tr key={row.code}>
                    <td className="px-3 py-2 font-medium">{row.name}</td>
                    <td className="px-2 py-2 text-right">{row.main}</td>
                    <td className="px-2 py-2 text-right">{row.A}</td>
                    <td className="px-2 py-2 text-right">{row.B}</td>
                    <td className="px-2 py-2 text-right font-semibold">{row.total}</td>
                    <td className="px-3 py-2 text-right text-[rgb(var(--text-muted))]">—</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <div className="grid gap-5 xl:grid-cols-2">
        <Section
          icon={Gift}
          title={t("accounting.bonuses")}
          hint={t("accounting.bonusesHint")}
          actions={
            <>
              <SoonButton><Calculator className="h-4 w-4" />{t("accounting.calcBonus")}</SoonButton>
              <SoonButton><ScrollText className="h-4 w-4" />{t("accounting.orderDraft")}</SoonButton>
            </>
          }
        >
          <ol className="divide-y divide-[rgb(var(--border))]">
            {(leaders.data?.items ?? []).map((row, index) => (
              <li key={row.user_id} className="flex items-center gap-3 py-2">
                <span className="w-6 text-center font-display font-bold text-[rgb(var(--text-muted))]">{index + 1}</span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold">{row.full_name}</span>
                  <span className="block truncate text-xs text-[rgb(var(--text-muted))]">{row.region_name} · {row.position}</span>
                </span>
                <span className="text-sm font-bold text-emerald-700">{row.average}</span>
                <span className="w-20 text-right text-xs text-[rgb(var(--text-muted))]">— so'm</span>
              </li>
            ))}
            {leaders.data?.items.length === 0 && <li className="py-6 text-center text-sm text-[rgb(var(--text-muted))]">{t("hr.honorEmpty")}</li>}
          </ol>
        </Section>

        <Section
          icon={Receipt}
          title={t("accounting.expenses")}
          hint={t("accounting.expensesHint")}
          actions={<SoonButton variant="primary"><Plus className="h-4 w-4" />{t("accounting.addExpense")}</SoonButton>}
        >
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {expenseCategories.map((key) => (
              <div key={key} className="rounded-lg border border-dashed border-[rgb(var(--border))] px-3 py-3">
                <p className="text-sm font-semibold">{t(`accounting.cat.${key}`)}</p>
                <p className="mt-1 font-display text-lg font-bold text-[rgb(var(--text-muted))]">0 so'm</p>
              </div>
            ))}
          </div>
        </Section>
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Section icon={Banknote} title={t("accounting.advances")} hint={t("accounting.advancesHint")}
                 actions={<SoonButton><Plus className="h-4 w-4" />{t("accounting.newAdvance")}</SoonButton>}>
          <p className="text-sm text-[rgb(var(--text-muted))]">{t("accounting.advancesEmpty")}</p>
        </Section>
        <Section icon={FileSignature} title={t("accounting.contracts")} hint={t("accounting.contractsHint")}
                 actions={<SoonButton><Plus className="h-4 w-4" />{t("accounting.newContract")}</SoonButton>}>
          <p className="text-sm text-[rgb(var(--text-muted))]">{t("accounting.contractsEmpty")}</p>
        </Section>
        <Section icon={Truck} title={t("accounting.inventory")} hint={t("accounting.inventoryHint")}
                 actions={<SoonButton><Plus className="h-4 w-4" />{t("accounting.addItem")}</SoonButton>}>
          <p className="text-sm text-[rgb(var(--text-muted))]">{t("accounting.inventoryEmpty")}</p>
        </Section>
      </div>

      <Section icon={PieChart} title={t("accounting.budgetPlan")} hint={t("accounting.budgetHint")}
               actions={<SoonButton><FileSpreadsheet className="h-4 w-4" />{t("accounting.importBudget")}</SoonButton>}>
        <div className="grid gap-4 sm:grid-cols-4">
          {quarters.map((q) => (
            <div key={q}>
              <div className="flex justify-between text-sm">
                <span className="font-semibold">{q}</span>
                <span className="text-[rgb(var(--text-muted))]">0%</span>
              </div>
              <div className="mt-1 h-2 rounded-full bg-slate-100" />
              <p className="mt-1 text-xs text-[rgb(var(--text-muted))]">{t("accounting.planFact")}</p>
            </div>
          ))}
        </div>
      </Section>
    </div>
  );
}
