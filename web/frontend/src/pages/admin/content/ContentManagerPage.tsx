/** Sayt kontentining barcha bo'limlari uchun universal tahrirlagich (uz/ru/en). */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { IdCard, Languages, Pencil, Plus, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, Navigate, useParams } from "react-router-dom";

import { BulkBar } from "@/components/admin/BulkBar";
import { Column, DataTable, Pagination } from "@/components/admin/DataTable";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useMembers, useRegions } from "@/hooks/useSite";
import { adminApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

import { CONTENT_ENTITIES, type FieldConfig } from "./config";

type Row = Record<string, unknown>;
const LANGS = ["uz", "ru", "en"] as const;

export default function ContentManagerPage() {
  const { entity = "pages" } = useParams();
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const { data: regions } = useRegions();
  const { data: members } = useMembers();

  const config = CONTENT_ENTITIES[entity];
  const [page, setPage] = useState(1);
  const [form, setForm] = useState<Row | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [lang, setLang] = useState<(typeof LANGS)[number]>("uz");
  const [selected, setSelected] = useState<(string | number)[]>([]);
  const [error, setError] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["content", entity, page],
    queryFn: () => adminApi.content.list(entity, { page }),
    enabled: Boolean(config),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["content", entity] });
    void queryClient.invalidateQueries({ queryKey: ["landing"] });
  };

  const save = useMutation({
    mutationFn: (payload: Row) =>
      editingId ? adminApi.content.update(entity, editingId, payload) : adminApi.content.create(entity, payload),
    onSuccess: () => {
      refresh();
      setForm(null);
      setEditingId(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const remove = useMutation({
    mutationFn: (id: number) => adminApi.content.remove(entity, id),
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const bulk = useMutation({
    mutationFn: (action: string) => adminApi.content.bulk(entity, selected.map(Number), action),
    onSuccess: () => {
      refresh();
      setSelected([]);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const fields = useMemo(() => {
    if (!config) return [];
    return config.fields.map((field) => {
      if (field.key === "region_code") {
        return {
          ...field,
          options: [{ value: "", label: "—" }, ...(regions ?? []).map((r) => ({ value: r.code, label: r.name }))],
        };
      }
      return field;
    });
  }, [config, regions]);

  if (!config) return <Navigate to="/admin/content/pages" replace />;

  const columns: Column<Row>[] = [
    {
      key: "title",
      header: t("admin.cms.newsTitle"),
      render: (row) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{String(row[config.listTitleField] ?? "—")}</p>
          {config.listExtra && (
            <p className="truncate text-xs text-[rgb(var(--text-muted))]">{config.listExtra(row)}</p>
          )}
        </div>
      ),
    },
    {
      key: "langs",
      header: t("admin.content.languages"),
      hideOnMobile: true,
      render: (row) => {
        const base = config.fields.find((field) => field.i18n)?.key;
        if (!base) return <span className="text-xs text-[rgb(var(--text-muted))]">—</span>;
        return (
          <span className="flex gap-1">
            {LANGS.map((code) => (
              <span
                key={code}
                className={cn(
                  "rounded px-1.5 py-0.5 text-[10px] font-bold uppercase",
                  row[`${base}_${code}`]
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
                )}
              >
                {code}
              </span>
            ))}
          </span>
        );
      },
    },
    {
      key: "state",
      header: t("admin.users.status"),
      render: (row) => {
        const active = row.is_published ?? row.is_active;
        return (
          <span
            className={cn(
              "rounded-full px-2.5 py-0.5 text-xs font-semibold",
              active ? "bg-emerald-50 text-emerald-700" : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
            )}
          >
            {active ? t("admin.users.active") : t("admin.cms.published")}
          </span>
        );
      },
    },
    {
      key: "actions",
      header: "",
      className: "text-right",
      render: (row) => (
        <div className="flex justify-end gap-1">
          {config?.entity === "events" && (
            <Link
              to={`/admin/event-registrations/${row.id}`}
              onClick={(event) => event.stopPropagation()}
              className="inline-flex items-center gap-1 rounded px-2 py-1.5 text-xs font-semibold text-brand-600 hover:bg-brand-50"
              title={t("eventRegAdmin.registrationAction")}
            >
              <IdCard className="h-4 w-4" aria-hidden />
              <span className="hidden lg:inline">{t("eventRegAdmin.registrationAction")}</span>
            </Link>
          )}
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              setEditingId(Number(row.id));
              setForm({ ...row });
              setError(null);
            }}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
            title={t("common.edit")}
          >
            <Pencil className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              if (window.confirm(t("admin.cms.confirmDelete"))) remove.mutate(Number(row.id));
            }}
            className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
            title={t("common.delete")}
          >
            <Trash2 className="h-4 w-4" aria-hidden />
          </button>
        </div>
      ),
    },
  ];

  const renderField = (field: FieldConfig) => {
    if (!form) return null;
    const key = field.i18n ? `${field.key}_${lang}` : field.key;
    const value = form[key];
    const setValue = (next: unknown) => setForm({ ...form, [key]: next });
    const label = field.i18n ? `${field.label} (${lang.toUpperCase()})` : field.label;

    switch (field.type) {
      case "textarea":
        return (
          <Field key={key} label={label} required={field.required && lang === "uz"} hint={field.hint} className={field.full ? "sm:col-span-2" : undefined}>
            <textarea className={textareaClass} value={String(value ?? "")} onChange={(e) => setValue(e.target.value)} />
          </Field>
        );
      case "html":
        return (
          <Field key={key} label={label} hint={t("admin.cms.bodyHint")} className="sm:col-span-2">
            <textarea
              className={cn(textareaClass, "min-h-[200px] font-mono text-xs")}
              value={String(value ?? "")}
              onChange={(e) => setValue(e.target.value)}
            />
          </Field>
        );
      case "checkbox":
        return (
          <label key={key} className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              checked={Boolean(value)}
              onChange={(e) => setValue(e.target.checked)}
              className="h-4 w-4 accent-brand-600"
            />
            {field.label}
          </label>
        );
      case "select":
        return (
          <Field key={key} label={label} hint={field.hint}>
            <select className={inputClass} value={String(value ?? "")} onChange={(e) => setValue(e.target.value)}>
              {(field.options ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </Field>
        );
      case "member":
        return (
          <Field key={key} label={label}>
            <select
              className={inputClass}
              value={String(value ?? "")}
              onChange={(e) => setValue(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">—</option>
              {(members ?? []).map((member) => (
                <option key={member.id} value={member.id}>
                  {member.full_name}
                </option>
              ))}
            </select>
          </Field>
        );
      case "image":
      case "file":
        return (
          <Field key={key} label={label} className={field.full ? "sm:col-span-2" : undefined}>
            <FileUpload
              value={(value as string) || null}
              onChange={(path) => setValue(path)}
              accept={field.type === "image" ? ".jpg,.jpeg,.png,.webp" : undefined}
            />
          </Field>
        );
      case "images": {
        const list = Array.isArray(value) ? (value as string[]) : [];
        return (
          <Field key={key} label={label} className="sm:col-span-2">
            <div className="space-y-2">
              {list.map((image) => (
                <div key={image} className="flex items-center gap-2 rounded-md border border-[rgb(var(--border))] px-3 py-2 text-sm">
                  <span className="min-w-0 flex-1 truncate">{image}</span>
                  <button
                    type="button"
                    onClick={() => setValue(list.filter((item) => item !== image))}
                    className="text-red-600"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </button>
                </div>
              ))}
              <FileUpload
                value={null}
                onChange={(path) => path && setValue([...list, path])}
                accept=".jpg,.jpeg,.png,.webp"
              />
            </div>
          </Field>
        );
      }
      case "number":
        return (
          <Field key={key} label={label}>
            <input
              className={inputClass}
              inputMode="numeric"
              value={String(value ?? 0)}
              onChange={(e) => setValue(Number(e.target.value.replace(/\D/g, "")) || 0)}
            />
          </Field>
        );
      case "date":
        return (
          <Field key={key} label={label}>
            <input className={inputClass} type="date" value={String(value ?? "").slice(0, 10)} onChange={(e) => setValue(e.target.value)} />
          </Field>
        );
      case "datetime":
        return (
          <Field key={key} label={label} required={field.required}>
            <input
              className={inputClass}
              type="datetime-local"
              value={String(value ?? "").slice(0, 16)}
              onChange={(e) => setValue(e.target.value)}
            />
          </Field>
        );
      default:
        return (
          <Field key={key} label={label} required={field.required && (!field.i18n || lang === "uz")} hint={field.hint} className={field.full ? "sm:col-span-2" : undefined}>
            <input className={inputClass} value={String(value ?? "")} onChange={(e) => setValue(e.target.value)} />
          </Field>
        );
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t(config.titleKey)}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">
            {t(config.subtitleKey)} · {data?.total ?? 0}
          </p>
        </div>
        <Button
          size="sm"
          onClick={() => {
            setEditingId(null);
            setForm({ ...(config.defaults ?? {}) });
            setLang("uz");
            setError(null);
          }}
        >
          <Plus className="h-4 w-4" aria-hidden />
          {t("admin.content.add")}
        </Button>
      </div>

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {isLoading ? (
        <Skeleton className="h-96" />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={data?.items ?? []}
            rowKey={(row) => Number(row.id)}
            empty={t("admin.content.empty")}
            selectable
            selected={selected}
            onSelectedChange={setSelected}
          />
          <Pagination page={page} pages={data?.pages ?? 1} onChange={setPage} />

          <BulkBar
            count={selected.length}
            total={data?.items.length}
            loading={bulk.isPending}
            onClear={() => setSelected([])}
            onSelectAll={() => setSelected((data?.items ?? []).map((row) => Number(row.id)))}
            onAction={(action) => bulk.mutate(action)}
            actions={[
              { key: "publish", label: t("admin.bulk.publish") },
              { key: "unpublish", label: t("admin.bulk.unpublish") },
              {
                key: "delete",
                label: t("common.delete"),
                tone: "danger",
                confirm: t("admin.bulk.confirmDelete", { count: selected.length }),
              },
            ]}
          />
        </>
      )}

      <Modal
        open={form !== null}
        title={editingId ? t("common.edit") : t("admin.content.add")}
        onClose={() => {
          setForm(null);
          setEditingId(null);
        }}
        size="lg"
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
            <Button loading={save.isPending} onClick={() => form && save.mutate(form)}>
              {t("common.save")}
            </Button>
          </>
        }
      >
        {form && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 rounded-md bg-[rgb(var(--surface-muted))] p-2">
              <Languages className="h-4 w-4 text-brand-600" aria-hidden />
              <span className="text-xs text-[rgb(var(--text-muted))]">{t("admin.content.langHint")}</span>
              <span className="flex-1" />
              {LANGS.map((code) => (
                <button
                  key={code}
                  type="button"
                  onClick={() => setLang(code)}
                  className={cn(
                    "rounded px-3 py-1 text-xs font-bold uppercase transition-colors",
                    lang === code ? "bg-brand-600 text-white" : "text-[rgb(var(--text-muted))] hover:text-brand-600",
                  )}
                >
                  {code}
                </button>
              ))}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">{fields.map(renderField)}</div>
          </div>
        )}
      </Modal>
    </div>
  );
}
