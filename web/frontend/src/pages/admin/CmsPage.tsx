import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, EyeOff, Languages, Megaphone, Newspaper, Pencil, Plus, Star, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { BulkBar } from "@/components/admin/BulkBar";
import { Column, DataTable, Pagination } from "@/components/admin/DataTable";
import { useLang } from "@/components/ui/LanguageSwitcher";
import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { FileUpload } from "@/components/ui/FileUpload";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useBulk } from "@/hooks/useBulk";
import { adminApi, errorMessage } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import type { AdminNewsItem, AnnouncementPayload, NewsPayload } from "@/types/admin";

/** Uch tilda to'ldiriladigan bo'limlar — boshqa bo'limlardagi kabi */
const LANGS = ["uz", "ru", "en"] as const;
type LangCode = (typeof LANGS)[number];

const EMPTY_NEWS: NewsPayload = {
  category: "news",
  title_uz: "",
  title_ru: "",
  title_en: "",
  excerpt_uz: "",
  excerpt_ru: "",
  excerpt_en: "",
  body_uz: "",
  body_ru: "",
  body_en: "",
  cover_image: null,
  is_published: true,
  is_featured: false,
};

const EMPTY_ANNOUNCEMENT: AnnouncementPayload = {
  title_uz: "",
  title_ru: "",
  title_en: "",
  body_uz: "",
  body_ru: "",
  body_en: "",
  type: "info",
  audience: "public",
  is_active: true,
};

/** Til tanlagich — modal ichidagi kichik chiziq */
function LangTabs({
  value,
  onChange,
  hint,
}: {
  value: LangCode;
  onChange: (lang: LangCode) => void;
  hint: string;
}) {
  return (
    <div className="flex items-center gap-2 rounded-md bg-[rgb(var(--surface-muted))] p-2">
      <Languages className="h-4 w-4 text-brand-600" aria-hidden />
      <span className="text-xs text-[rgb(var(--text-muted))]">{hint}</span>
      <span className="flex-1" />
      {LANGS.map((code) => (
        <button
          key={code}
          type="button"
          onClick={() => onChange(code)}
          className={cn(
            "rounded px-3 py-1 text-xs font-bold uppercase transition-colors",
            value === code ? "bg-brand-600 text-white" : "text-[rgb(var(--text-muted))] hover:text-brand-600",
          )}
        >
          {code}
        </button>
      ))}
    </div>
  );
}

export default function CmsPage() {
  const { t } = useTranslation();
  const lang = useLang();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"news" | "announcements">("news");
  const [page, setPage] = useState(1);
  const [newsForm, setNewsForm] = useState<NewsPayload | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [announcementForm, setAnnouncementForm] = useState<AnnouncementPayload | null>(null);
  const [newsLang, setNewsLang] = useState<LangCode>("uz");
  const [announcementLang, setAnnouncementLang] = useState<LangCode>("uz");
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const news = useQuery({
    queryKey: ["admin-news", page],
    queryFn: () => adminApi.news({ page }),
    enabled: tab === "news",
  });

  const announcements = useQuery({
    queryKey: ["admin-announcements"],
    queryFn: adminApi.announcements,
    enabled: tab === "announcements",
  });

  const newsBulk = useBulk("news", ["admin-news"]);
  const announcementBulk = useBulk("announcements", ["admin-announcements"]);

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-news"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-announcements"] });
    void queryClient.invalidateQueries({ queryKey: ["landing"] });
  };

  const saveNews = useMutation({
    mutationFn: (payload: NewsPayload) =>
      editingId ? adminApi.updateNews(editingId, payload) : adminApi.createNews(payload),
    onSuccess: () => {
      refresh();
      setNewsForm(null);
      setEditingId(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const deleteNews = useMutation({
    mutationFn: adminApi.deleteNews,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const saveAnnouncement = useMutation({
    mutationFn: (payload: AnnouncementPayload) =>
      payload.id
        ? adminApi.updateAnnouncement(payload.id, payload)
        : adminApi.createAnnouncement(payload),
    onSuccess: () => {
      refresh();
      setAnnouncementForm(null);
    },
    onError: (err) => setError(errorMessage(err)),
  });

  const deleteAnnouncement = useMutation({
    mutationFn: adminApi.deleteAnnouncement,
    onSuccess: refresh,
    onError: (err) => setError(errorMessage(err)),
  });

  const newsColumns: Column<AdminNewsItem>[] = [
    {
      key: "title",
      header: t("admin.cms.newsTitle"),
      render: (row) => (
        <div className="min-w-0">
          <p className="truncate font-medium">{row.title_uz}</p>
          <p className="truncate text-xs text-[rgb(var(--text-muted))]">/{row.slug}</p>
        </div>
      ),
    },
    {
      key: "category",
      header: t("admin.cms.category"),
      hideOnMobile: true,
      render: (row) => (
        <span className="rounded bg-[rgb(var(--surface-muted))] px-2 py-0.5 text-xs">
          {t(`news.categories.${row.category}`, row.category)}
        </span>
      ),
    },
    {
      key: "state",
      header: t("admin.users.status"),
      render: (row) => (
        <span className="flex items-center gap-2">
          {row.is_published ? (
            <Eye className="h-4 w-4 text-emerald-600" aria-hidden />
          ) : (
            <EyeOff className="h-4 w-4 text-[rgb(var(--text-muted))]" aria-hidden />
          )}
          {row.is_featured && <Star className="h-4 w-4 text-gold-500" aria-hidden />}
        </span>
      ),
    },
    { key: "views", header: t("admin.cms.views"), hideOnMobile: true, render: (row) => <span className="text-sm">{row.views}</span> },
    {
      key: "date",
      header: t("admin.reports.date"),
      hideOnMobile: true,
      render: (row) => <span className="text-xs">{formatDate(row.published_at, lang)}</span>,
    },
    {
      key: "actions",
      header: "",
      className: "text-right",
      render: (row) => (
        <div className="flex justify-end gap-1">
          <button
            type="button"
            onClick={async (event) => {
              event.stopPropagation();
              setError(null);
              setEditingId(row.id);
              setNewsLang("uz");
              // Ro'yxatda faqat qisqa ma'lumot bor — to'liq matnlarni yuklab olamiz,
              // aks holda tahrirlashda ru/en matnlar yo'qolib ketadi
              setNewsForm({ ...EMPTY_NEWS, category: row.category, title_uz: row.title_uz });
              setLoadingDetail(true);
              try {
                const full = await adminApi.newsDetail(row.id);
                setNewsForm({
                  category: full.category ?? "news",
                  slug: full.slug ?? null,
                  title_uz: full.title_uz ?? "",
                  title_ru: full.title_ru ?? "",
                  title_en: full.title_en ?? "",
                  excerpt_uz: full.excerpt_uz ?? "",
                  excerpt_ru: full.excerpt_ru ?? "",
                  excerpt_en: full.excerpt_en ?? "",
                  body_uz: full.body_uz ?? "",
                  body_ru: full.body_ru ?? "",
                  body_en: full.body_en ?? "",
                  cover_image: full.cover_image ?? null,
                  is_published: full.is_published ?? true,
                  is_featured: full.is_featured ?? false,
                });
              } catch (err) {
                setError(errorMessage(err));
              } finally {
                setLoadingDetail(false);
              }
            }}
            className="rounded px-2 py-1 text-xs font-medium text-brand-600 hover:bg-brand-50"
          >
            {t("common.edit")}
          </button>
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              if (window.confirm(t("admin.cms.confirmDelete"))) deleteNews.mutate(row.id);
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
          <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.cms.title")}</h1>
          <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("admin.cms.subtitle")}</p>
        </div>
        <Button
          size="sm"
          onClick={() => {
            setError(null);
            if (tab === "news") {
              setEditingId(null);
              setNewsForm({ ...EMPTY_NEWS });
            } else {
              setAnnouncementForm({ ...EMPTY_ANNOUNCEMENT });
            }
          }}
        >
          <Plus className="h-4 w-4" aria-hidden />
          {tab === "news" ? t("admin.cms.newNews") : t("admin.cms.newAnnouncement")}
        </Button>
      </div>

      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      <div className="flex gap-2 border-b border-[rgb(var(--border))]">
        {(["news", "announcements"] as const).map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => {
              setTab(item);
              setPage(1);
            }}
            className={cn(
              "-mb-px inline-flex items-center gap-1.5 border-b-2 px-4 py-2.5 text-sm font-medium transition-colors",
              tab === item
                ? "border-brand-600 text-brand-600"
                : "border-transparent text-[rgb(var(--text-muted))] hover:text-brand-600",
            )}
          >
            {item === "news" ? <Newspaper className="h-4 w-4" aria-hidden /> : <Megaphone className="h-4 w-4" aria-hidden />}
            {item === "news" ? t("admin.cms.tabNews") : t("admin.cms.tabAnnouncements")}
          </button>
        ))}
      </div>

      {tab === "news" ? (
        news.isLoading ? (
          <Skeleton className="h-96" />
        ) : (
          <>
            <DataTable
              columns={newsColumns}
              rows={news.data?.items ?? []}
              rowKey={(row) => row.id}
              empty={t("news.empty")}
              selectable
              selected={newsBulk.selected}
              onSelectedChange={newsBulk.setSelected}
            />
            <Pagination page={page} pages={news.data?.pages ?? 1} onChange={setPage} />

            <BulkBar
              count={newsBulk.selected.length}
              total={news.data?.items.length}
              loading={newsBulk.isPending}
              onClear={newsBulk.clear}
              onSelectAll={() => newsBulk.setSelected((news.data?.items ?? []).map((row) => row.id))}
              onAction={newsBulk.run}
              actions={[
                { key: "publish", label: t("admin.bulk.publish") },
                { key: "unpublish", label: t("admin.bulk.unpublish") },
                { key: "feature", label: t("admin.cms.featured") },
                {
                  key: "delete",
                  label: t("common.delete"),
                  tone: "danger",
                  confirm: t("admin.bulk.confirmDelete", { count: newsBulk.selected.length }),
                },
              ]}
            />
          </>
        )
      ) : announcements.isLoading ? (
        <Skeleton className="h-64" />
      ) : (
        <ul className="space-y-3">
          {(announcements.data ?? []).map((item) => {
            const row = item as Record<string, unknown>;
            const id = Number(row.id);
            const checked = announcementBulk.selected.includes(id);
            return (
              <li
                key={String(row.id)}
                className={cn(
                  "surface flex items-start justify-between gap-3 rounded-lg p-4",
                  checked && "border-brand-600 bg-brand-50",
                )}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() =>
                    announcementBulk.setSelected(
                      checked
                        ? announcementBulk.selected.filter((value) => value !== id)
                        : [...announcementBulk.selected, id],
                    )
                  }
                  className="mt-1 h-4 w-4 shrink-0 cursor-pointer accent-brand-600"
                  aria-label={t("admin.bulk.select")}
                />
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{String(row.title_uz ?? "")}</p>
                  <p className="mt-1 line-clamp-2 text-sm text-[rgb(var(--text-muted))]">
                    {String(row.body_uz ?? "")}
                  </p>
                  <p className="mt-1 flex flex-wrap items-center gap-2 text-xs text-[rgb(var(--text-muted))]">
                    <span>
                      {String(row.type ?? "")} · {String(row.audience ?? "")}
                    </span>
                    {/* Qaysi tillarda to'ldirilgani — bir qarashda ko'rinsin */}
                    <span className="flex gap-1">
                      {LANGS.map((code) => (
                        <span
                          key={code}
                          className={cn(
                            "rounded px-1.5 py-0.5 text-[10px] font-bold uppercase",
                            row[`title_${code}`]
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
                          )}
                        >
                          {code}
                        </span>
                      ))}
                    </span>
                  </p>
                </div>
                <div className="flex shrink-0 gap-1">
                  <button
                    type="button"
                    onClick={() => {
                      setError(null);
                      setAnnouncementLang("uz");
                      setAnnouncementForm({
                        id: Number(row.id),
                        title_uz: String(row.title_uz ?? ""),
                        title_ru: String(row.title_ru ?? ""),
                        title_en: String(row.title_en ?? ""),
                        body_uz: String(row.body_uz ?? ""),
                        body_ru: String(row.body_ru ?? ""),
                        body_en: String(row.body_en ?? ""),
                        type: String(row.type ?? "info"),
                        audience: String(row.audience ?? "public"),
                        is_active: row.is_active !== false,
                      });
                    }}
                    className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-brand-50 hover:text-brand-600"
                    aria-label={t("common.edit")}
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      if (window.confirm(t("admin.cms.confirmDelete"))) deleteAnnouncement.mutate(Number(row.id));
                    }}
                    className="rounded p-1.5 text-[rgb(var(--text-muted))] hover:bg-red-50 hover:text-red-600"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {tab === "announcements" && (
        <BulkBar
          count={announcementBulk.selected.length}
          total={(announcements.data ?? []).length}
          loading={announcementBulk.isPending}
          onClear={announcementBulk.clear}
          onSelectAll={() =>
            announcementBulk.setSelected((announcements.data ?? []).map((item) => Number((item as Record<string, unknown>).id)))
          }
          onAction={announcementBulk.run}
          actions={[
            { key: "activate", label: t("admin.bulk.activate") },
            { key: "deactivate", label: t("admin.bulk.deactivate") },
            {
              key: "delete",
              label: t("common.delete"),
              tone: "danger",
              confirm: t("admin.bulk.confirmDelete", { count: announcementBulk.selected.length }),
            },
          ]}
        />
      )}

      {/* Yangilik formasi */}
      <Modal
        open={newsForm !== null}
        title={editingId ? t("admin.cms.editNews") : t("admin.cms.newNews")}
        onClose={() => {
          setNewsForm(null);
          setEditingId(null);
        }}
        size="lg"
        footer={
          <>
            <Button
              variant="ghost"
              onClick={() => {
                setNewsForm(null);
                setEditingId(null);
              }}
            >
              {t("common.cancel")}
            </Button>
            <Button form="news-form" type="submit" loading={saveNews.isPending}>
              {t("common.save")}
            </Button>
          </>
        }
      >
        {newsForm && loadingDetail ? (
          <div className="space-y-3">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-40 w-full" />
          </div>
        ) : newsForm ? (
          <form
            id="news-form"
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError(null);
              saveNews.mutate(newsForm);
            }}
          >
            <Field label={t("admin.cms.category")}>
              <select
                className={inputClass}
                value={newsForm.category}
                onChange={(event) => setNewsForm({ ...newsForm, category: event.target.value })}
              >
                {["news", "events", "press", "interview", "photo", "video"].map((item) => (
                  <option key={item} value={item}>
                    {t(`news.categories.${item}`, item)}
                  </option>
                ))}
              </select>
            </Field>

            {/* Uchala til — boshqa bo'limlardagi kabi tanlagich orqali */}
            <LangTabs value={newsLang} onChange={setNewsLang} hint={t("admin.content.langHint")} />

            <Field
              label={`${t("admin.cms.newsTitle")} (${newsLang.toUpperCase()})`}
              required={newsLang === "uz"}
            >
              <input
                className={inputClass}
                value={newsForm[`title_${newsLang}`] ?? ""}
                onChange={(event) =>
                  setNewsForm({ ...newsForm, [`title_${newsLang}`]: event.target.value })
                }
              />
            </Field>

            <Field label={`${t("admin.cms.excerpt")} (${newsLang.toUpperCase()})`}>
              <textarea
                className={textareaClass}
                value={newsForm[`excerpt_${newsLang}`] ?? ""}
                onChange={(event) =>
                  setNewsForm({ ...newsForm, [`excerpt_${newsLang}`]: event.target.value })
                }
              />
            </Field>

            <Field
              label={`${t("admin.cms.body")} (${newsLang.toUpperCase()})`}
              hint={t("admin.cms.bodyHint")}
            >
              <textarea
                className={cn(textareaClass, "min-h-[180px]")}
                value={newsForm[`body_${newsLang}`] ?? ""}
                onChange={(event) =>
                  setNewsForm({ ...newsForm, [`body_${newsLang}`]: event.target.value })
                }
              />
            </Field>

            <Field label={t("admin.cms.cover")}>
              <FileUpload
                value={newsForm.cover_image ?? null}
                onChange={(path) => setNewsForm({ ...newsForm, cover_image: path })}
                accept=".jpg,.jpeg,.png,.webp"
              />
            </Field>

            <div className="flex gap-6">
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={newsForm.is_published}
                  onChange={(event) => setNewsForm({ ...newsForm, is_published: event.target.checked })}
                  className="h-4 w-4 accent-brand-600"
                />
                {t("admin.cms.published")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={newsForm.is_featured}
                  onChange={(event) => setNewsForm({ ...newsForm, is_featured: event.target.checked })}
                  className="h-4 w-4 accent-brand-600"
                />
                {t("admin.cms.featured")}
              </label>
            </div>
          </form>
        ) : null}
      </Modal>

      {/* E'lon formasi */}
      <Modal
        open={announcementForm !== null}
        title={announcementForm?.id ? t("admin.cms.editAnnouncement") : t("admin.cms.newAnnouncement")}
        onClose={() => setAnnouncementForm(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setAnnouncementForm(null)}>
              {t("common.cancel")}
            </Button>
            <Button form="announcement-form" type="submit" loading={saveAnnouncement.isPending}>
              {t("common.save")}
            </Button>
          </>
        }
      >
        {announcementForm && (
          <form
            id="announcement-form"
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError(null);
              saveAnnouncement.mutate(announcementForm);
            }}
          >
            {/* E'lon ham uchala tilda yoziladi */}
            <LangTabs
              value={announcementLang}
              onChange={setAnnouncementLang}
              hint={t("admin.content.langHint")}
            />

            <Field
              label={`${t("admin.cms.newsTitle")} (${announcementLang.toUpperCase()})`}
              required={announcementLang === "uz"}
            >
              <input
                className={inputClass}
                value={announcementForm[`title_${announcementLang}`] ?? ""}
                onChange={(event) =>
                  setAnnouncementForm({
                    ...announcementForm,
                    [`title_${announcementLang}`]: event.target.value,
                  })
                }
              />
            </Field>
            <Field label={`${t("admin.cms.body")} (${announcementLang.toUpperCase()})`}>
              <textarea
                className={cn(textareaClass, "min-h-[120px]")}
                value={announcementForm[`body_${announcementLang}`] ?? ""}
                onChange={(event) =>
                  setAnnouncementForm({
                    ...announcementForm,
                    [`body_${announcementLang}`]: event.target.value,
                  })
                }
              />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("admin.cms.type")}>
                <select
                  className={inputClass}
                  value={announcementForm.type}
                  onChange={(event) => setAnnouncementForm({ ...announcementForm, type: event.target.value })}
                >
                  <option value="info">{t("admin.cms.typeInfo")}</option>
                  <option value="warning">{t("admin.cms.typeWarning")}</option>
                  <option value="urgent">{t("admin.cms.typeUrgent")}</option>
                </select>
              </Field>
              <Field label={t("admin.cms.audience")}>
                <select
                  className={inputClass}
                  value={announcementForm.audience}
                  onChange={(event) => setAnnouncementForm({ ...announcementForm, audience: event.target.value })}
                >
                  <option value="public">{t("admin.cms.audiencePublic")}</option>
                  <option value="users">{t("admin.cms.audienceUsers")}</option>
                  <option value="admins">{t("admin.cms.audienceAdmins")}</option>
                </select>
              </Field>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
