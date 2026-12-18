import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/Button";
import { Field, inputClass, textareaClass } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/Skeleton";
import { adminApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

const FIELDS: { key: string; labelKey: string; multiline?: boolean }[] = [
  { key: "site_name_uz", labelKey: "siteNameUz" },
  { key: "site_name_ru", labelKey: "siteNameRu" },
  { key: "site_name_en", labelKey: "siteNameEn" },
  { key: "site_tagline_uz", labelKey: "taglineUz", multiline: true },
  { key: "site_tagline_ru", labelKey: "taglineRu", multiline: true },
  { key: "site_tagline_en", labelKey: "taglineEn", multiline: true },
  { key: "address_uz", labelKey: "addressUz" },
  { key: "address_ru", labelKey: "addressRu" },
  { key: "phone", labelKey: "phone" },
  { key: "hotline", labelKey: "hotline" },
  { key: "email", labelKey: "email" },
  { key: "work_hours_uz", labelKey: "workHours" },
  { key: "telegram", labelKey: "telegram" },
  { key: "facebook", labelKey: "facebook" },
  { key: "instagram", labelKey: "instagram" },
  { key: "youtube", labelKey: "youtube" },
  { key: "developer_name", labelKey: "developerName" },
  { key: "developer_url", labelKey: "developerUrl" },
];

export default function SettingsPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [values, setValues] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const settings = useQuery({ queryKey: ["site-settings"], queryFn: adminApi.settings });

  useEffect(() => {
    if (settings.data) {
      setValues(Object.fromEntries(Object.entries(settings.data).map(([key, value]) => [key, value ?? ""])));
    }
  }, [settings.data]);

  const save = useMutation({
    mutationFn: () => adminApi.updateSettings(values),
    onSuccess: () => {
      setMessage(t("admin.settings.saved"));
      void queryClient.invalidateQueries({ queryKey: ["landing"] });
    },
    onError: (err) => setError(errorMessage(err)),
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display text-xl font-extrabold sm:text-2xl">{t("admin.settings.title")}</h1>
        <p className="mt-1 text-sm text-[rgb(var(--text-muted))]">{t("admin.settings.subtitle")}</p>
      </div>

      {message && <p className="rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{message}</p>}
      {error && <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      {settings.isLoading ? (
        <Skeleton className="h-96" />
      ) : (
        <div className="surface rounded-lg p-5">
          <div className="grid gap-4 sm:grid-cols-2">
            {FIELDS.map((field) => (
              <Field
                key={field.key}
                label={t(`admin.settings.fields.${field.labelKey}`)}
                className={field.multiline ? "sm:col-span-2" : undefined}
              >
                {field.multiline ? (
                  <textarea
                    className={cn(textareaClass, "min-h-[80px]")}
                    value={values[field.key] ?? ""}
                    onChange={(event) => setValues({ ...values, [field.key]: event.target.value })}
                  />
                ) : (
                  <input
                    className={inputClass}
                    value={values[field.key] ?? ""}
                    onChange={(event) => setValues({ ...values, [field.key]: event.target.value })}
                  />
                )}
              </Field>
            ))}
          </div>

          <Button
            className="mt-5"
            loading={save.isPending}
            onClick={() => {
              setMessage(null);
              setError(null);
              save.mutate();
            }}
          >
            <Save className="h-4 w-4" aria-hidden />
            {t("common.save")}
          </Button>
        </div>
      )}

    </div>
  );
}
