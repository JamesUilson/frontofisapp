import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye,
  EyeOff,
  Ban,
  CheckCircle2,
  Copy,
  Download,
  KeyRound,
  LogIn,
  Pencil,
  ShieldCheck,
  Plus,
  Search,
  Trash2,
  Upload,
  UserMinus,
} from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useSearchParams } from "react-router-dom";

import { BulkBar } from "@/components/admin/BulkBar";
import { Column, DataTable, Pagination } from "@/components/admin/DataTable";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { MultiSelect } from "@/components/ui/MultiSelect";
import { Skeleton } from "@/components/ui/Skeleton";
import { useBulk } from "@/hooks/useBulk";
import { useRegions } from "@/hooks/useSite";
import { FileUpload } from "@/components/ui/FileUpload";
import { adminApi, errorMessage, sectorsApi } from "@/lib/api";
import { homeForRole, isSectorRole } from "@/lib/roles";
import { cn, mediaUrl } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { AdminUser, ImportResult, PasswordResult, UserPayload } from "@/types/admin";
import { ItAccessPanel } from "@/components/admin/ItAccessPanel";

/** Respublika koordinatori o'z viloyatlarida tayinlay oladigan rollar */
const REPUBLIC_ROLES = ["user", "admin", "member", "sector_chief", "sector_coord"];

/** OTM yoki tumanga biriktiriladigan sektor rollari */
function isUnitRole(role: string | null | undefined): boolean {
  return role === "sector_coord" || role === "sector_chief";
}

const EMPTY: UserPayload = {
  user_id: "",
  full_name: "",
  district: "",
  role: "user",
  phone: "",
  email: "",
  position: "",
  sort_order: 0,
  avatar: "",
};

export default function UsersPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const me = useAuthStore((state) => state.user);
  const impersonate = useAuthStore((state) => state.impersonate);
  const navigate = useNavigate();
  const isSuper = me?.role === "debugger";
  /** HR (kadrlar) — foydalanuvchilarni to'liq ko'radi, lekin o'zgartirmaydi */
  /** Raqamli tizimlar mas'uli: ko'radi, faqat kirish muammolarini hal qiladi */
  const isIt = me?.role === "it";
  const readOnly = me?.role === "hr_head" || me?.role === "hr" || isIt;
  /** Respublika koordinatori o'z viloyatlarida koordinator va viloyat bosh koordinatorini tayinlaydi */
  const isRepublic = me?.role === "republic";
  const { data: regions } = useRegions();
  const fileRef = useRef<HTMLInputElement>(null);

  const [query, setQuery] = useState(() => new URLSearchParams(window.location.search).get("q") ?? "");
  // Havola orqali kelganda (masalan, /admin/users?district=03) filtr oldindan qo'yiladi
  const [searchParams] = useSearchParams();
  const fromUrl = (key: string) => (searchParams.get(key) ?? "").split(",").map((v) => v.trim()).filter(Boolean);
  const [district, setDistrict] = useState<string[]>(() => fromUrl("district"));
  const [roleFilter, setRoleFilter] = useState<string[]>(() => fromUrl("role"));
  const [sectorFilter, setSectorFilter] = useState<string[]>(() => fromUrl("sector"));
  const [sort, setSort] = useState<"region" | "rating" | "name" | "last_login">("region");
  const [page, setPage] = useState(1);

  /**
   * Administrator ko'ra oladigan hududlar.
   *  • bosh administrator — barchasi
   *  • respublika koordinatori — o'ziga biriktirilganlari
   *  • hudud administratori — o'z hududi
   */
  const scopedRegions = useMemo(() => {
    const all = regions ?? [];
    if (isSuper || me?.role === "hr_head") return all;
    if (me?.role === "republic") {
      const codes = (me.supervised_regions ?? "")
        .split(",")
        .map((code) => code.trim())
        .filter(Boolean);
      return all.filter((region) => codes.includes(region.code));
    }
    return all.filter((region) => region.code === me?.district);
  }, [regions, isSuper, me?.role, me?.supervised_regions, me?.district]);

  const [form, setForm] = useState<UserPayload | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  /** Tahrirlash boshlanganidagi rol — a'zoga tushirishni aniqlash uchun */
  const [originalRole, setOriginalRole] = useState<string | null>(null);
  /** Ommaviy a'zoga tushirish oynasi */
  const [demoteOpen, setDemoteOpen] = useState(false);
  const [demoteReason, setDemoteReason] = useState("");
  /** Parolni qo'lda belgilash (tahrirlash oynasida) */
  const [newPassword, setNewPassword] = useState("");
  const [mustChange, setMustChange] = useState(false);
  const [passwordNote, setPasswordNote] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [password, setPassword] = useState<PasswordResult | null>(null);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  /** Amal natijasi (masalan, o'chirildi — hisobotlari saqlandi) */
  const [notice, setNotice] = useState<string | null>(null);

  // Sektor koordinatori uchun tanlanadigan OTM/tumanlar
  const unitKind = form?.sector === "B" ? "district" : "otm";
  const sectorUnits = useQuery({
    queryKey: ["sector-units", unitKind, form?.district],
    queryFn: () => sectorsApi.units({ kind: unitKind, region: form?.district ?? undefined }),
    enabled: isUnitRole(form?.role) && Boolean(form?.district) && form?.district !== "00",
  });

  const { data, isLoading } = useQuery({
    queryKey: ["admin-users", { query, district, roleFilter, sectorFilter, sort, page }],
    queryFn: () =>
      adminApi.users({
        q: query || undefined,
        district: district.length ? district.join(",") : undefined,
        role: roleFilter.length ? roleFilter.join(",") : undefined,
        sector: sectorFilter.length ? sectorFilter.join(",") : undefined,
        sort,
        page,
        per_page: 50,
      }),
  });

  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["admin-users"] });
  const bulk = useBulk("users", ["admin-users"]);

  const save = useMutation<AdminUser | PasswordResult, unknown, UserPayload>({
    mutationFn: (payload) =>
      editingId ? adminApi.updateUser(editingId, payload) : adminApi.createUser(payload),
    onSuccess: (result) => {
      refresh();
      // Yangi foydalanuvchi yaratilganda server parolni qaytaradi — uni ko'rsatamiz
      if (!editingId && "password" in result) setPassword(result);
      setForm(null);
      setEditingId(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const savePassword = useMutation({
    mutationFn: ({ id, password, must }: { id: string; password: string; must: boolean }) =>
      adminApi.setPassword(id, password, must),
    onSuccess: (result) => {
      setPasswordNote({ tone: "ok", text: result.detail });
      setNewPassword("");
    },
    onError: (err) => setPasswordNote({ tone: "error", text: errorMessage(err) }),
  });

  /** Bosh administrator foydalanuvchi nomidan kiradi — parol o'zgarmaydi */
  const loginAs = useMutation({
    mutationFn: (id: string) => impersonate(id),
    onSuccess: (user) => navigate(homeForRole(user.role), { replace: true }),
    onError: (err) => setError(errorMessage(err)),
  });

  const canLoginAs = (row: { user_id: string; role: string; is_active: boolean }) =>
    isSuper && row.role !== "debugger" && row.user_id !== me?.user_id && row.is_active;

  const reset = useMutation({
    mutationFn: adminApi.resetPassword,
    onSuccess: (result) => setPassword(result),
    onError: (err) => setError(errorMessage(err)),
  });

  const toggle = useMutation({
    mutationFn: adminApi.toggleActive,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const hide = useMutation({
    mutationFn: adminApi.toggleHidden,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const remove = useMutation({
    mutationFn: adminApi.deleteUser,
    onSuccess: (result: { detail?: string }) => {
      setNotice(result?.detail ?? null);
      refresh();
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const importUsers = useMutation({
    mutationFn: adminApi.importUsers,
    onSuccess: (result) => {
      setImportResult(result);
      refresh();
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const columns: Column<AdminUser>[] = [
    {
      key: "user",
      header: t("admin.users.user"),
      render: (row) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{row.full_name}</p>
          <p className="truncate font-mono text-xs text-[rgb(var(--text-muted))]">
            {row.user_id}
            {row.is_hidden && (
              <span className="ml-1.5 inline-flex items-center gap-0.5 rounded bg-slate-200 px-1.5 py-px font-sans text-[10px] font-semibold text-slate-700 dark:bg-slate-700 dark:text-slate-200">
                <EyeOff className="h-3 w-3" aria-hidden />
                {t("admin.users.hiddenBadge")}
              </span>
            )}
          </p>
        </div>
      ),
    },
    {
      key: "sort_order",
      header: t("admin.users.sortOrder"),
      hideOnMobile: true,
      render: (row) => (
        <span className="tabular-nums text-sm text-[rgb(var(--text-muted))]">
          {row.sort_order || "—"}
        </span>
      ),
    },
    {
      key: "district",
      header: t("admin.users.district"),
      hideOnMobile: true,
      render: (row) => <span className="text-sm">{row.district_name ?? "—"}</span>,
    },
    {
      key: "role",
      header: t("admin.users.role"),
      hideOnMobile: true,
      render: (row) => (
        <span
          className={cn(
            "rounded px-2 py-0.5 text-xs font-semibold",
            row.role === "user" ? "bg-[rgb(var(--surface-muted))]" : "bg-gold-500/20 text-gold-600",
          )}
        >
          {t(`roles.${row.role}`, row.role)}
          {row.sector &&
            (row.role === "republic"
              ? ` · ${t(row.sector_level === "deputy" ? `admin.users.deputyShort${row.sector}` : "admin.users.directionShort", { sector: row.sector })}`
              : ` · ${row.sector}`)}
          {row.unit_name && (
            <span className="mt-0.5 block text-[11px] font-normal text-[rgb(var(--text-muted))]">{row.unit_name}</span>
          )}
          {!row.unit_name && row.unit_note && (
            <span className="mt-0.5 block text-[11px] font-normal text-amber-700" title={t("sectorUnits.notListed")}>
              {row.unit_note} ({t("sectorUnits.notListed")})
            </span>
          )}
        </span>
      ),
    },
    {
      key: "rating",
      header: t("admin.users.rating"),
      render: (row) => (
        <span className="font-display font-bold text-brand-600">{row.rating.toFixed(2)}</span>
      ),
    },
    {
      key: "activity",
      header: t("admin.users.activity"),
      hideOnMobile: true,
      render: (row) => (
        <span className="text-xs text-[rgb(var(--text-muted))]">
          {row.reports_count} {t("rating.reportsShort")} · {row.tasks_completed} {t("rating.tasksShort")}
        </span>
      ),
    },
    {
      key: "status",
      header: t("admin.users.status"),
      render: (row) =>
        row.is_active ? (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden />
            {t("admin.users.active")}
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-red-600">
            <Ban className="h-3.5 w-3.5" aria-hidden />
            {t("admin.users.blocked")}
          </span>
        ),
    },
    {
      key: "actions",
      header: "",
      className: "text-right",
      render: (row) => readOnly ? (
        <div className="flex justify-end">
          <button
            type="button"
            title={t("admin.users.view")}
            aria-label={t("admin.users.view")}
            onClick={() => {
              setEditingId(row.user_id);
              setOriginalRole(row.role);
              setForm({
                user_id: row.user_id,
                full_name: row.full_name ?? "",
                district: row.district ?? "",
                role: row.role,
                supervised_regions: row.supervised_regions ?? "",
                phone: row.phone ?? "",
                email: row.email ?? "",
                position: row.position ?? "",
                sort_order: row.sort_order ?? 0,
                avatar: row.avatar ?? "",
                sector: row.sector ?? null,
                sector_level: row.sector_level ?? null,
                unit_id: row.unit_id ?? null,
              });
            }}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
          >
            <Eye className="h-4 w-4" aria-hidden />
          </button>
        </div>
      ) : (
        <div className="flex justify-end gap-1">
          {canLoginAs(row) && (
            <button
              type="button"
              title={t("impersonation.action")}
              aria-label={t("impersonation.action")}
              onClick={() => {
                if (window.confirm(t("impersonation.confirm", { name: row.full_name ?? row.user_id }))) {
                  loginAs.mutate(row.user_id);
                }
              }}
              className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-emerald-50 hover:text-emerald-600"
            >
              <LogIn className="h-4 w-4" aria-hidden />
            </button>
          )}
          <button
            type="button"
            title={t("common.edit")}
            onClick={() => {
              setNewPassword("");
              setMustChange(false);
              setPasswordNote(null);
              setEditingId(row.user_id);
              setOriginalRole(row.role);
              setForm({
                user_id: row.user_id,
                full_name: row.full_name ?? "",
                district: row.district ?? "",
                role: row.role,
                supervised_regions: row.supervised_regions ?? "",
                phone: row.phone ?? "",
                email: row.email ?? "",
                position: row.position ?? "",
                sort_order: row.sort_order ?? 0,
                avatar: row.avatar ?? "",
                sector: row.sector ?? null,
                sector_level: row.sector_level ?? null,
                unit_id: row.unit_id ?? null,
              });
            }}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
          >
            <Pencil className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            title={t("admin.users.resetPassword")}
            onClick={() => reset.mutate(row.user_id)}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-amber-50 hover:text-amber-600"
          >
            <KeyRound className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            title={row.is_active ? t("admin.users.block") : t("admin.users.unblock")}
            onClick={() => toggle.mutate(row.user_id)}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-slate-100"
          >
            <Ban className="h-4 w-4" aria-hidden />
          </button>
          {/* Saytda yashirish — bloklash emas: hisob ishlayveradi */}
          <button
            type="button"
            title={row.is_hidden ? t("admin.users.show") : t("admin.users.hide")}
            aria-label={row.is_hidden ? t("admin.users.show") : t("admin.users.hide")}
            onClick={() => hide.mutate(row.user_id)}
            className={cn(
              "rounded p-1.5 hover:bg-slate-100",
              row.is_hidden ? "text-slate-700" : "text-[rgb(var(--text-muted))]",
            )}
          >
            {row.is_hidden ? <Eye className="h-4 w-4" aria-hidden /> : <EyeOff className="h-4 w-4" aria-hidden />}
          </button>
          <button
            type="button"
            title={t("common.delete")}
            onClick={() => {
              if (window.confirm(t("admin.users.confirmDelete", { name: row.full_name }))) {
                remove.mutate(row.user_id);
              }
            }}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
          >
            <Trash2 className="h-4 w-4" aria-hidden />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.users.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
            {t("admin.users.subtitle")} · {data?.total ?? 0}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {!readOnly && (
          <Button variant="outline" size="sm" onClick={() => fileRef.current?.click()} loading={importUsers.isPending}>
            <Upload className="h-4 w-4" aria-hidden />
            {t("admin.users.import")}
          </Button>
          )}
          <Button
            variant="outline"
            size="sm"
            onClick={() => void adminApi.download("/admin/users/export/excel", "foydalanuvchilar.xlsx")}
          >
            <Download className="h-4 w-4" aria-hidden />
            Excel
          </Button>
          {!readOnly && (
          <Button
            size="sm"
            onClick={() => {
              setEditingId(null);
              setOriginalRole(null);
              // Respublika koordinatori — o'z viloyatlarida koordinator, viloyat bosh
              // koordinatori va sektor xodimlarini; hudud administratori — faqat sektor xodimlarini
              setForm(
                isSuper
                  ? { ...EMPTY, district: "" }
                  : isRepublic
                    ? { ...EMPTY, role: "user", district: scopedRegions[0]?.code ?? "" }
                    : { ...EMPTY, role: "sector_coord", sector: "A", district: me?.district ?? "" },
              );
            }}
          >
            <Plus className="h-4 w-4" aria-hidden />
            {t("admin.users.new")}
          </Button>
          )}
        </div>
      </div>

      <input
        ref={fileRef}
        type="file"
        accept=".xlsx,.xlsm"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) importUsers.mutate(file);
          event.target.value = "";
        }}
      />

      {notice && (
        <p className="flex items-center justify-between rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {notice}
          <button type="button" onClick={() => setNotice(null)} className="font-bold">
            ×
          </button>
        </p>
      )}
      {error && (
        <p className="flex items-center justify-between rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
          <button type="button" onClick={() => setError(null)} className="font-bold">
            ×
          </button>
        </p>
      )}

      <div className="flex flex-col gap-3 sm:flex-row">
        <label className="relative flex-1">
          <span className="sr-only">{t("common.search")}</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[rgb(var(--text-muted))]" aria-hidden />
          <input
            className={cn(inputClass, "pl-9")}
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setPage(1);
            }}
            placeholder={t("admin.users.searchPlaceholder")}
          />
        </label>

        {/* Rol bo'yicha filtr — bir nechtasini tanlash mumkin (masalan, koordinator + a'zo) */}
        <MultiSelect
          className="sm:w-60"
          placeholder={t("admin.users.allRoles")}
          value={roleFilter}
          onChange={(next) => {
            setRoleFilter(next);
            setPage(1);
          }}
          options={[
            ...["user", "member", "admin"].map((value) => ({ value, label: t(`roles.${value}`), group: t("admin.users.groupMain") })),
            ...["sector_lead", "sector_chief", "sector_coord"].map((value) => ({ value, label: t(`roles.${value}`), group: t("sector.group") })),
            ...["republic", "content", "debugger", "agency"].map((value) => ({ value, label: t(`roles.${value}`), group: t("admin.users.groupRepublic") })),
            ...["hr_head", "hr", "curator"].map((value) => ({ value, label: t(`roles.${value}`), group: t("admin.users.hrGroup") })),
            { value: "it", label: t("roles.it"), group: t("admin.users.hrGroup") },
          ]}
        />

        {/* Hudud bo'yicha filtr — o'z doirasidagi hududlar, bir nechtasi bilan */}
        {scopedRegions.length > 0 && (
          <MultiSelect
            className="sm:w-60"
            placeholder={t("admin.users.allDistricts")}
            value={district}
            onChange={(next) => {
              setDistrict(next);
              setPage(1);
            }}
            options={[
              ...(isSuper ? [{ value: "00", label: t("admin.users.republicTeam") }] : []),
              ...scopedRegions.map((region) => ({ value: region.code, label: region.name })),
            ]}
          />
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {/* Tezkor tanlovlar */}
        {[
          { key: "coordMember", roles: ["user", "member"] },
          { key: "coordinators", roles: ["user", "admin", "sector_lead", "sector_chief", "sector_coord"] },
          { key: "members", roles: ["member"] },
        ].map((preset) => {
          const active = preset.roles.length === roleFilter.length && preset.roles.every((r) => roleFilter.includes(r));
          return (
            <button
              key={preset.key}
              type="button"
              onClick={() => {
                setRoleFilter(active ? [] : preset.roles);
                setPage(1);
              }}
              className={cn(
                "rounded-full px-3 py-1 text-xs font-semibold ring-1 transition",
                active ? "bg-brand-600 text-white ring-brand-600" : "ring-[rgb(var(--border))] hover:bg-[rgb(var(--surface-muted))]",
              )}
            >
              {t(`admin.users.preset.${preset.key}`)}
            </button>
          );
        })}
        <span className="mx-1 h-4 w-px bg-[rgb(var(--border))]" aria-hidden />
        {(["A", "B"] as const).map((letter) => {
          const active = sectorFilter.includes(letter);
          return (
            <button
              key={letter}
              type="button"
              onClick={() => {
                setSectorFilter(active ? sectorFilter.filter((x) => x !== letter) : [...sectorFilter, letter]);
                setPage(1);
              }}
              className={cn(
                "rounded-full px-3 py-1 text-xs font-semibold ring-1 transition",
                active ? "bg-violet-600 text-white ring-violet-600" : "ring-[rgb(var(--border))] hover:bg-[rgb(var(--surface-muted))]",
              )}
            >
              {t(`sector.title${letter}`)}
            </button>
          );
        })}
        {(roleFilter.length > 0 || district.length > 0 || sectorFilter.length > 0) && (
          <button
            type="button"
            onClick={() => {
              setRoleFilter([]);
              setDistrict([]);
              setSectorFilter([]);
              setPage(1);
            }}
            className="text-xs font-semibold text-red-600 hover:underline"
          >
            {t("admin.users.resetFilters")}
          </button>
        )}
        <label className="ml-auto flex items-center gap-2 text-xs text-[rgb(var(--text-muted))]">
          {t("admin.users.sortBy")}
          <select
            className={cn(inputClass, "h-8 w-auto py-0 text-xs")}
            value={sort}
            onChange={(event) => {
              setSort(event.target.value as typeof sort);
              setPage(1);
            }}
          >
            {(["region", "rating", "name", "last_login"] as const).map((value) => (
              <option key={value} value={value}>{t(`admin.users.sort.${value}`)}</option>
            ))}
          </select>
        </label>
        {data && <span className="text-xs text-[rgb(var(--text-muted))]">{t("admin.users.found", { count: data.total })}</span>}
      </div>

      {(bulk.message || bulk.error) && (
        <p
          className={cn(
            "flex items-center justify-between rounded-md px-4 py-3 text-sm",
            bulk.error ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-800",
          )}
          role="status"
        >
          {bulk.error ?? bulk.message}
          <button type="button" onClick={bulk.dismiss} className="font-bold" aria-label={t("common.close")}>
            ×
          </button>
        </p>
      )}

      {isLoading ? (
        <Skeleton className="h-96" />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={data?.items ?? []}
            rowKey={(row) => row.user_id}
            groupBy={sort === "region" ? (row) => row.district_name ?? "—" : undefined}
            empty={t("admin.users.empty")}
            selectable={!readOnly}
            selected={bulk.selected}
            onSelectedChange={bulk.setSelected}
          />
          <Pagination page={page} pages={data?.pages ?? 1} onChange={setPage} />

          {!readOnly && <BulkBar
            count={bulk.selected.length}
            total={data?.items.length}
            loading={bulk.isPending}
            onClear={bulk.clear}
            onSelectAll={() => bulk.setSelected((data?.items ?? []).map((row) => row.user_id))}
            onAction={(key) => {
              // A'zoga tushirishda sabab so'raladi — alohida oyna
              if (key === "demote") {
                setDemoteReason("");
                setDemoteOpen(true);
                return;
              }
              bulk.run(key);
            }}
            actions={[
              ...(isSuper ? [{ key: "demote", label: t("admin.users.demote"), tone: "danger" as const }] : []),
              { key: "block", label: t("admin.users.block") },
              { key: "unblock", label: t("admin.users.unblock") },
              {
                key: "delete",
                label: t("common.delete"),
                tone: "danger",
                confirm: t("admin.bulk.confirmDelete", { count: bulk.selected.length }),
              },
            ]}
          />}
        </>
      )}

      {/* Yaratish / tahrirlash */}
      <Modal
        open={form !== null}
        title={readOnly ? t("admin.users.viewTitle") : editingId ? t("admin.users.editTitle") : t("admin.users.newTitle")}
        onClose={() => {
          setForm(null);
          setEditingId(null);
        }}
        footer={
          <>
            <Button
              variant="ghost"
              onClick={() => {
                setForm(null);
                setEditingId(null);
              }}
            >
              {t("common.cancel")}
            </Button>
            {!readOnly && (
              <Button form="user-form" type="submit" loading={save.isPending}>
                {t("common.save")}
              </Button>
            )}
          </>
        }
      >
        {form && (
          <form
            id="user-form"
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError(null);
              // Serverga bormasdan oldin eng ko'p uchraydigan xatolarni ushlaymiz
              const login = form.user_id.trim();
              const name = form.full_name.trim();
              if (!editingId && login.length < 3) {
                setError(t("admin.users.idTooShort"));
                return;
              }
              if (name.length < 3) {
                setError(t("admin.users.nameTooShort"));
                return;
              }
              if (isUnitRole(form.role) && !form.unit_id) {
                setError(t("sector.chooseUnit", { unit: form.sector === "B" ? t("sector.district") : t("sector.otm") }));
                return;
              }
              save.mutate({
                ...form,
                user_id: login,
                full_name: name,
                sector: isSectorRole(form.role)
                  ? (form.sector ?? "A")
                  : form.role === "republic"
                    ? (form.sector ?? "")
                    : undefined,
                sector_level: form.role === "republic" && form.sector ? (form.sector_level ?? "") : form.role === "republic" ? "" : undefined,
                unit_id: isUnitRole(form.role) ? form.unit_id : undefined,
              });
            }}
          >
            <fieldset disabled={readOnly} className="contents">
            {/* Xato oynaning ichida ko'rinadi — foydalanuvchi darrov tuzatadi */}
            {error && (
              <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="ID" required hint={editingId ? t("admin.users.idLocked") : t("admin.users.idHint")}>
                <input
                  className={inputClass}
                  value={form.user_id}
                  disabled={Boolean(editingId)}
                  onChange={(event) => setForm({ ...form, user_id: event.target.value })}
                />
              </Field>
              <Field label={t("profile.fullName")} required>
                <input
                  className={inputClass}
                  value={form.full_name}
                  onChange={(event) => setForm({ ...form, full_name: event.target.value })}
                />
              </Field>
              <Field label={t("admin.users.district")}>
                <select
                  className={inputClass}
                  value={form.district ?? ""}
                  disabled={!isSuper && !isRepublic}
                  onChange={(event) => setForm({ ...form, district: event.target.value, unit_id: null })}
                >
                  <option value="">—</option>
                  {isSuper && <option value="00">{t("admin.users.republicTeam")}</option>}
                  {(isSuper ? regions : isRepublic ? scopedRegions : regions)?.map((region) => (
                    <option key={region.code} value={region.code}>
                      {region.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field
                label={t("admin.users.role")}
                hint={!isSuper && !isRepublic ? t("admin.users.roleLocked") : isRepublic ? t("admin.users.republicRolesHint") : undefined}
              >
                <select
                  className={inputClass}
                  value={form.role}
                  disabled={!isSuper && (isRepublic ? !REPUBLIC_ROLES.includes(originalRole ?? form.role ?? "") : Boolean(editingId))}
                  onChange={(event) => {
                    const role = event.target.value;
                    setForm({
                      ...form,
                      role,
                      sector: isSectorRole(role) ? (form.sector ?? "A") : null,
                      unit_id: isUnitRole(role) ? form.unit_id : null,
                      district: role === "sector_head" || role === "hr_head" || role === "it" ? "00" : form.district,
                    });
                  }}
                >
                  {isRepublic && (!editingId || REPUBLIC_ROLES.includes(originalRole ?? "")) ? (
                    <>
                      <option value="user">{t("roles.user")}</option>
                      <option value="admin">{t("roles.admin")}</option>
                      <optgroup label={t("sector.group")}>
                        <option value="sector_chief">{t("roles.sector_chief")}</option>
                        <option value="sector_coord">{t("roles.sector_coord")}</option>
                      </optgroup>
                      {editingId && <option value="member">{t("roles.member")}</option>}
                    </>
                  ) : isSuper || editingId ? (
                    <>
                      <option value="user">{t("roles.user")}</option>
                      <option value="member">{t("roles.member")}</option>
                      <option value="admin">{t("roles.admin")}</option>
                      <option value="republic">{t("roles.republic")}</option>
                      <option value="content">{t("roles.content")}</option>
                      <option value="agency">{t("roles.agency")}</option>
                      <option value="debugger">{t("roles.debugger")}</option>
                      <optgroup label={t("sector.group")}>
                        <option value="sector_lead">{t("roles.sector_lead")}</option>
                        <option value="sector_chief">{t("roles.sector_chief")}</option>
                        <option value="sector_coord">{t("roles.sector_coord")}</option>
                      </optgroup>
                      {(isSuper || ["hr_head", "hr", "curator"].includes(originalRole ?? "")) && (
                        <optgroup label={t("admin.users.hrGroup")}>
                          <option value="hr_head">{t("roles.hr_head")}</option>
                          <option value="hr">{t("roles.hr")}</option>
                          <option value="curator">{t("roles.curator")}</option>
                        </optgroup>
                      )}
                      {(isSuper || originalRole === "it") && (
                        <optgroup label={t("admin.system.title")}>
                          <option value="it">{t("roles.it")}</option>
                        </optgroup>
                      )}
                    </>
                  ) : (
                    <>
                      <option value="sector_chief">{t("roles.sector_chief")}</option>
                      <option value="sector_coord">{t("roles.sector_coord")}</option>
                    </>
                  )}
                </select>
              </Field>

              {/* Sektor xodimi: sektor va (koordinator uchun) OTM yoki tuman */}
              {isSectorRole(form.role) && (
                <>
                  <Field label={t("sector.sector")} required>
                    <select
                      className={inputClass}
                      value={form.sector ?? "A"}
                      disabled={!isSuper && Boolean(editingId)}
                      onChange={(event) => setForm({ ...form, sector: event.target.value, unit_id: null })}
                    >
                      <option value="A">{t("sector.titleA")}</option>
                      <option value="B">{t("sector.titleB")}</option>
                    </select>
                  </Field>
                  {isUnitRole(form.role) && (
                    <Field
                      label={form.sector === "B" ? t("sector.district") : t("sector.otm")}
                      required
                      hint={
                        !form.district || form.district === "00"
                          ? t("sector.chooseRegionFirst")
                          : sectorUnits.data?.length === 0
                            ? t("sector.noUnitsHint")
                            : undefined
                      }
                    >
                      <select
                        className={inputClass}
                        value={form.unit_id ?? ""}
                        onChange={(event) =>
                          setForm({ ...form, unit_id: event.target.value ? Number(event.target.value) : null })
                        }
                      >
                        <option value="">—</option>
                        {sectorUnits.data?.map((unit) => (
                          <option key={unit.id} value={unit.id}>
                            {unit.name_uz}
                            {unit.coordinators_count ? ` (${unit.coordinators_count})` : ""}
                          </option>
                        ))}
                      </select>
                    </Field>
                  )}
                </>
              )}

              {/* A'zoga tushirish: oqibatlari va foydalanuvchiga yuboriladigan sabab */}
              {editingId && form.role === "member" && originalRole !== "member" && (
                <div className="space-y-2 rounded-md border border-amber-200 bg-amber-50 p-3 sm:col-span-2">
                  <p className="flex items-start gap-2 text-sm text-amber-900">
                    <UserMinus className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                    {t("admin.users.demoteWarning")}
                  </p>
                  <textarea
                    className={textareaClass}
                    rows={2}
                    maxLength={1000}
                    placeholder={t("admin.users.demoteReason")}
                    value={form.reason ?? ""}
                    onChange={(event) => setForm({ ...form, reason: event.target.value })}
                  />
                </div>
              )}

              {/* Respublika koordinatori va sektor bosh muvofiqlashtiruvchisiga hududlar biriktiriladi */}
              {/* Respublika koordinatoriga yo'nalish: sektor bosh muvofiqlashtiruvchisi */}
              {form.role === "republic" && (
                <Field label={t("admin.users.direction")} hint={t("admin.users.directionHint")} className="sm:col-span-2">
                  <select
                    className={inputClass}
                    value={form.sector ? `${form.sector}${form.sector_level === "deputy" ? ":deputy" : ""}` : ""}
                    disabled={!isSuper}
                    onChange={(event) => {
                      const [letter, level] = event.target.value.split(":");
                      setForm({ ...form, sector: letter || null, sector_level: level || null });
                    }}
                  >
                    <option value="">{t("admin.users.directionNone")}</option>
                    <optgroup label={t("admin.users.directionHeads")}>
                      <option value="A">{t("admin.users.directionA")}</option>
                      <option value="B">{t("admin.users.directionB")}</option>
                    </optgroup>
                    <optgroup label={t("admin.users.directionDeputies")}>
                      <option value="A:deputy">{t("admin.users.deputyA")}</option>
                      <option value="B:deputy">{t("admin.users.deputyB")}</option>
                    </optgroup>
                  </select>
                </Field>
              )}
              {(form.role === "republic" || form.role === "curator") && (
                <Field
                  label={t("admin.users.supervisedRegions")}
                  hint={form.role === "curator" ? t("admin.users.curatorRegionsHint") : form.sector ? t("admin.users.headRegionsHint") : t("admin.users.supervisedHint")}
                  className="sm:col-span-2"
                >
                  <div className="flex flex-wrap gap-1.5">
                    {regions?.map((region) => {
                      const selected = (form.supervised_regions ?? "")
                        .split(",")
                        .map((code) => code.trim())
                        .filter(Boolean);
                      const active = selected.includes(region.code);
                      return (
                        <button
                          key={region.code}
                          type="button"
                          disabled={!isSuper}
                          onClick={() =>
                            setForm({
                              ...form,
                              supervised_regions: (active
                                ? selected.filter((code) => code !== region.code)
                                : [...selected, region.code]
                              ).join(","),
                            })
                          }
                          className={cn(
                            "rounded-full border px-3 py-1 text-xs font-medium transition-colors disabled:opacity-60",
                            active
                              ? "border-brand-600 bg-brand-600 text-white"
                              : "border-[rgb(var(--border))] hover:border-brand-600 hover:text-brand-600",
                          )}
                        >
                          {region.name}
                        </button>
                      );
                    })}
                  </div>
                </Field>
              )}
              <Field label={t("profile.phone")}>
                <input
                  className={inputClass}
                  value={form.phone ?? ""}
                  onChange={(event) => setForm({ ...form, phone: event.target.value })}
                />
              </Field>
              <Field label={t("profile.email")}>
                <input
                  className={inputClass}
                  type="email"
                  value={form.email ?? ""}
                  onChange={(event) => setForm({ ...form, email: event.target.value })}
                />
              </Field>
              <Field
                label={t("profile.position")}
                hint={isSectorRole(form.role) && !isSuper ? t("admin.users.sectorPositionLocked") : undefined}
              >
                <input
                  className={inputClass}
                  value={form.position ?? ""}
                  disabled={isSectorRole(form.role) && !isSuper}
                  onChange={(event) => setForm({ ...form, position: event.target.value })}
                />
              </Field>
              <Field label={t("admin.users.sortOrder")} hint={t("admin.users.sortOrderHint")}>
                <input
                  className={inputClass}
                  type="number"
                  min={0}
                  value={form.sort_order ?? 0}
                  onChange={(event) =>
                    setForm({ ...form, sort_order: Number(event.target.value) || 0 })
                  }
                />
              </Field>

              {/* Hisobga kirish: parol ko'rsatilmaydi (shifrlangan), lekin
                  bosh administrator foydalanuvchi nomidan kira oladi */}
              {editingId && !readOnly && (
                <div className="space-y-3 rounded-md border border-[rgb(var(--border))] p-4 sm:col-span-2">
                  <p className="flex items-center gap-2 text-sm font-semibold">
                    <ShieldCheck className="h-4 w-4 text-brand-600" aria-hidden />
                    {t("impersonation.sectionTitle")}
                  </p>
                  <p className="text-xs leading-relaxed text-[rgb(var(--text-muted))]">
                    {t("impersonation.passwordHidden")}
                  </p>

                  {isSuper && originalRole !== "debugger" && editingId !== me?.user_id && (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      loading={loginAs.isPending}
                      onClick={() => {
                        if (window.confirm(t("impersonation.confirm", { name: form.full_name || editingId }))) {
                          loginAs.mutate(editingId);
                        }
                      }}
                    >
                      <LogIn className="h-4 w-4" aria-hidden />
                      {t("impersonation.action")}
                    </Button>
                  )}

                  <div className="border-t border-[rgb(var(--border))] pt-3">
                    <p className="mb-2 text-xs font-medium">{t("impersonation.setPassword")}</p>
                    <div className="flex flex-col gap-2 sm:flex-row">
                      <input
                        className={cn(inputClass, "sm:flex-1")}
                        type="text"
                        autoComplete="new-password"
                        value={newPassword}
                        minLength={6}
                        placeholder={t("impersonation.passwordPlaceholder")}
                        onChange={(event) => setNewPassword(event.target.value)}
                      />
                      <Button
                        type="button"
                        size="sm"
                        loading={savePassword.isPending}
                        disabled={newPassword.trim().length < 6}
                        onClick={() =>
                          savePassword.mutate({ id: editingId, password: newPassword.trim(), must: mustChange })
                        }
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
                    {passwordNote && (
                      <p
                        className={cn(
                          "mt-2 rounded-md px-3 py-2 text-xs",
                          passwordNote.tone === "ok" ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700",
                        )}
                      >
                        {passwordNote.text}
                      </p>
                    )}
                  </div>
                </div>
              )}

              {/* Saytdagi kartochkaga tushadigan surat */}
              <Field label={t("admin.users.photo")} hint={t("admin.users.photoHint")} className="sm:col-span-2">
                <div className="flex items-start gap-4">
                  {form.avatar ? (
                    <img
                      src={mediaUrl(form.avatar) ?? undefined}
                      alt=""
                      className="h-20 w-20 shrink-0 rounded-full object-cover"
                    />
                  ) : (
                    <span className="flex h-20 w-20 shrink-0 items-center justify-center rounded-full bg-brand-50 text-xs text-brand-600">
                      3×4
                    </span>
                  )}
                  <div className="min-w-0 flex-1">
                    <FileUpload
                      value={form.avatar ?? null}
                      onChange={(path) => setForm({ ...form, avatar: path ?? "" })}
                      accept=".jpg,.jpeg,.png,.webp"
                    />
                  </div>
                </div>
              </Field>
            </div>
            </fieldset>
            {isIt && editingId && <ItAccessPanel userId={editingId} role={originalRole} />}
          </form>
        )}
      </Modal>

      {/* Ommaviy a'zoga tushirish */}
      <Modal
        open={demoteOpen}
        title={t("admin.users.demoteTitle", { count: bulk.selected.length })}
        onClose={() => setDemoteOpen(false)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDemoteOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button
              loading={bulk.isPending}
              className="bg-red-600 hover:bg-red-700"
              onClick={() => {
                bulk.run("demote", demoteReason.trim() || null);
                setDemoteOpen(false);
              }}
            >
              <UserMinus className="h-4 w-4" aria-hidden />
              {t("admin.users.demote")}
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <p className="rounded-md bg-amber-50 px-4 py-3 text-sm text-amber-900">
            {t("admin.users.demoteWarning")}
          </p>
          <Field label={t("admin.users.demoteReason")}>
            <textarea
              className={textareaClass}
              rows={3}
              maxLength={1000}
              value={demoteReason}
              onChange={(event) => setDemoteReason(event.target.value)}
            />
          </Field>
        </div>
      </Modal>

      {/* Parol natijasi */}
      <Modal open={password !== null} title={t("admin.users.passwordTitle")} onClose={() => setPassword(null)}>
        {password && (
          <div className="space-y-4 text-center">
            <p className="text-sm text-[rgb(var(--text-muted))]">{password.detail}</p>
            <div className="flex items-center justify-center gap-2">
              <code className="rounded bg-brand-50 px-4 py-2 font-mono text-lg font-bold text-brand-700">
                {password.password}
              </code>
              <button
                type="button"
                onClick={() => void navigator.clipboard?.writeText(password.password)}
                className="rounded-md border border-[rgb(var(--border))] p-2 hover:border-brand-600 hover:text-brand-600"
                title={t("admin.users.copy")}
              >
                <Copy className="h-4 w-4" aria-hidden />
              </button>
            </div>
            <p className="text-xs text-amber-700">{t("admin.users.passwordWarning")}</p>
          </div>
        )}
      </Modal>

      {/* Import natijasi */}
      <Modal open={importResult !== null} title={t("admin.users.importResult")} onClose={() => setImportResult(null)} size="lg">
        {importResult && (
          <div className="space-y-4">
            <p className="rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{importResult.detail}</p>

            {importResult.created.length > 0 && (
              <div>
                <h3 className="mb-2 text-sm font-bold">{t("admin.users.createdList")}</h3>
                <div className="overflow-x-auto rounded-md border border-[rgb(var(--border))]">
                  <table className="w-full text-sm">
                    <tbody className="divide-y divide-[rgb(var(--border))]">
                      {importResult.created.map((item) => (
                        <tr key={item.user_id}>
                          <td className="px-3 py-2 font-mono text-xs">{item.user_id}</td>
                          <td className="px-3 py-2">{item.full_name}</td>
                          <td className="px-3 py-2 font-mono font-bold text-brand-600">{item.password}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-2 text-xs text-amber-700">{t("admin.users.passwordWarning")}</p>
              </div>
            )}

            {importResult.skipped.length > 0 && (
              <div>
                <h3 className="mb-2 text-sm font-bold">{t("admin.users.skippedList")}</h3>
                <ul className="space-y-1 text-sm text-[rgb(var(--text-muted))]">
                  {importResult.skipped.map((item) => (
                    <li key={item.row}>
                      {t("admin.users.row")} {item.row}: {item.reason}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
