/** Sayt kontenti bo'limlarining maydon tavsiflari — bitta universal tahrirlagich uchun. */
export type FieldType =
  | "text"
  | "textarea"
  | "html"
  | "number"
  | "date"
  | "datetime"
  | "checkbox"
  | "select"
  | "image"
  | "file"
  | "images"
  | "member";

export interface FieldConfig {
  key: string;
  label: string;
  type: FieldType;
  /** Uch tilda to'ldiriladigan maydon — key ga _uz/_ru/_en qo'shiladi. */
  i18n?: boolean;
  required?: boolean;
  options?: { value: string; label: string }[];
  hint?: string;
  full?: boolean;
}

export interface EntityConfig {
  entity: string;
  titleKey: string;
  subtitleKey: string;
  listTitleField: string;
  listExtra?: (row: Record<string, unknown>) => string;
  fields: FieldConfig[];
  defaults?: Record<string, unknown>;
}

export const CONTENT_ENTITIES: Record<string, EntityConfig> = {
  slides: {
    entity: "slides",
    titleKey: "admin.content.slides",
    subtitleKey: "admin.content.slidesHint",
    listTitleField: "title_uz",
    listExtra: (row) => String(row.link ?? ""),
    fields: [
      { key: "image", label: "Slayd rasmi", type: "image", full: true, hint: "Tavsiya: 1600×800 px" },
      { key: "title", label: "Sarlavha", type: "text", i18n: true, required: true, full: true },
      { key: "subtitle", label: "Qisqacha matn", type: "textarea", i18n: true, full: true },
      { key: "button_text", label: "Tugma matni", type: "text", i18n: true },
      { key: "link", label: "Havola", type: "text", hint: "masalan: /news yoki /reception" },
      { key: "sort_order", label: "Tartib raqami", type: "number" },
      { key: "is_active", label: "Faol", type: "checkbox" },
    ],
    defaults: { is_active: true, sort_order: 0 },
  },

  promo: {
    entity: "promo",
    titleKey: "admin.content.promo",
    subtitleKey: "admin.content.promoHint",
    listTitleField: "title_uz",
    listExtra: (row) => String(row.button_url ?? ""),
    fields: [
      { key: "image", label: "Rasm", type: "image", full: true, hint: "Tavsiya: 800×400 px" },
      { key: "title", label: "Sarlavha", type: "text", i18n: true, required: true, full: true },
      { key: "body", label: "Matn", type: "textarea", i18n: true, full: true },
      { key: "button_text", label: "Tugma matni", type: "text", i18n: true },
      { key: "button_url", label: "Tugma havolasi", type: "text", hint: "masalan: https://t.me/kanal" },
      { key: "frequency_days", label: "Necha kunda bir marta", type: "number", hint: "0 — har safar ko'rsatiladi" },
      { key: "delay_seconds", label: "Kechikish (soniya)", type: "number" },
      { key: "starts_at", label: "Boshlanish sanasi", type: "datetime" },
      { key: "ends_at", label: "Tugash sanasi", type: "datetime" },
      { key: "is_active", label: "Faol", type: "checkbox" },
    ],
    defaults: { is_active: true, frequency_days: 7, delay_seconds: 2, sort_order: 0 },
  },

  links: {
    entity: "links",
    titleKey: "admin.content.links",
    subtitleKey: "admin.content.linksHint",
    listTitleField: "title",
    listExtra: (row) => String(row.url ?? ""),
    fields: [
      { key: "image", label: "Logotip", type: "image", hint: "PNG yoki SVG, shaffof fon" },
      { key: "title", label: "Nomi", type: "text", required: true, full: true },
      { key: "url", label: "Havola", type: "text", required: true, full: true },
      { key: "sort_order", label: "Tartib raqami", type: "number" },
      { key: "is_active", label: "Faol", type: "checkbox" },
    ],
    defaults: { is_active: true, sort_order: 0 },
  },

  pages: {
    entity: "pages",
    titleKey: "admin.content.pages",
    subtitleKey: "admin.content.pagesHint",
    listTitleField: "title_uz",
    listExtra: (row) => `/${String(row.slug ?? "")}`,
    fields: [
      { key: "slug", label: "Manzil (slug)", type: "text", required: true, hint: "masalan: about/mission" },
      { key: "title", label: "Sarlavha", type: "text", i18n: true, required: true },
      { key: "body", label: "Matn", type: "html", i18n: true, full: true },
      { key: "cover_image", label: "Muqova rasmi", type: "image" },
      { key: "is_published", label: "Chop etilgan", type: "checkbox" },
    ],
    defaults: { is_published: true },
  },

  documents: {
    entity: "documents",
    titleKey: "admin.content.documents",
    subtitleKey: "admin.content.documentsHint",
    listTitleField: "title_uz",
    listExtra: (row) => [row.doc_type, row.number, row.adopted_date].filter(Boolean).join(" · "),
    fields: [
      {
        key: "doc_type",
        label: "Turi",
        type: "select",
        options: [
          { value: "qonun", label: "Qonun" },
          { value: "farmon", label: "Farmon" },
          { value: "qaror", label: "Qaror" },
          { value: "nizom", label: "Nizom" },
        ],
      },
      { key: "number", label: "Hujjat raqami", type: "text" },
      { key: "adopted_date", label: "Qabul qilingan sana", type: "date" },
      { key: "title", label: "Nomi", type: "text", i18n: true, required: true },
      { key: "description", label: "Izoh", type: "textarea", i18n: true, full: true },
      { key: "file_path", label: "Fayl", type: "file" },
      { key: "cover_image", label: "Muqova rasmi", type: "image" },
      { key: "external_url", label: "Tashqi havola (lex.uz)", type: "text" },
      { key: "sort_order", label: "Tartib raqami", type: "number" },
      { key: "is_published", label: "Chop etilgan", type: "checkbox" },
    ],
    defaults: { doc_type: "qaror", is_published: true, sort_order: 0 },
  },

  materials: {
    entity: "materials",
    titleKey: "admin.content.materials",
    subtitleKey: "admin.content.materialsHint",
    listTitleField: "title_uz",
    listExtra: (row) => [row.number, row.adopted_date].filter(Boolean).join(" · "),
    fields: [
      { key: "title", label: "Nomi", type: "text", i18n: true, required: true, full: true },
      { key: "description", label: "Izoh", type: "textarea", i18n: true, full: true },
      {
        key: "cover_image",
        label: "Muqova rasmi (flayer ko'rinishi)",
        type: "image",
        full: true,
        hint: "Saytdagi kartada shu rasm ko'rinadi. Bo'sh qolsa va fayl rasm bo'lsa — faylning o'zi ko'rsatiladi",
      },
      { key: "file_path", label: "Fayl (PDF, rasm, arxiv)", type: "file", full: true },
      { key: "external_url", label: "Tashqi havola", type: "text", full: true },
      { key: "number", label: "Belgisi yoki raqami", type: "text" },
      { key: "adopted_date", label: "Sana", type: "date" },
      { key: "sort_order", label: "Tartib raqami", type: "number" },
      { key: "is_published", label: "Chop etilgan", type: "checkbox" },
    ],
    defaults: { doc_type: "material", is_published: true, sort_order: 0 },
  },

  media: {
    entity: "media",
    titleKey: "admin.content.media",
    subtitleKey: "admin.content.mediaHint",
    listTitleField: "title_uz",
    listExtra: (row) => String(row.kind ?? ""),
    fields: [
      {
        key: "kind",
        label: "Turi",
        type: "select",
        options: [
          { value: "photo", label: "Foto" },
          { value: "video", label: "Video" },
        ],
      },
      { key: "title", label: "Sarlavha", type: "text", i18n: true, required: true },
      { key: "cover", label: "Muqova", type: "image" },
      { key: "images", label: "Rasmlar (albom)", type: "images", full: true },
      {
        key: "video_url",
        label: "Video havolasi (YouTube)",
        type: "text",
        hint: "Oddiy havolani qo'ying: youtube.com/watch?v=… , youtu.be/… yoki shorts/… — sayt o'zi ko'rsatadigan ko'rinishga aylantiradi",
      },
      { key: "is_published", label: "Chop etilgan", type: "checkbox" },
    ],
    defaults: { kind: "photo", is_published: true, images: [] },
  },

  faq: {
    entity: "faq",
    titleKey: "admin.content.faq",
    subtitleKey: "admin.content.faqHint",
    listTitleField: "question_uz",
    fields: [
      { key: "question", label: "Savol", type: "text", i18n: true, required: true },
      { key: "answer", label: "Javob", type: "textarea", i18n: true, full: true },
      { key: "sort_order", label: "Tartib raqami", type: "number" },
      { key: "is_published", label: "Chop etilgan", type: "checkbox" },
    ],
    defaults: { is_published: true, sort_order: 0, category: "general" },
  },

  members: {
    entity: "members",
    titleKey: "admin.content.members",
    subtitleKey: "admin.content.membersHint",
    listTitleField: "full_name",
    listExtra: (row) =>
      [row.position_uz, row.phone].filter(Boolean).map(String).join(" · "),
    fields: [
      { key: "full_name", label: "F.I.Sh.", type: "text", required: true },
      { key: "photo", label: "Surat", type: "image" },
      { key: "position", label: "Lavozim", type: "text", i18n: true },
      {
        key: "group_type",
        label: "Guruh",
        type: "select",
        options: [
          { value: "leadership", label: "Rahbariyat" },
          { value: "member", label: "A'zo" },
          { value: "staff", label: "Koordinator" },
        ],
      },
      { key: "region_code", label: "Hudud", type: "select", options: [] },
      { key: "committee", label: "Qo'mita", type: "text" },
      { key: "faction", label: "Fraksiya", type: "text" },
      {
        key: "phone",
        label: "Telefon raqami (faqat mas'ul koordinatorlarga ko'rinadi)",
        type: "text",
      },
      {
        key: "phone_public",
        label: "Telefonni saytda hammaga ko'rsatish (rahbariyat uchun)",
        type: "checkbox",
      },
      { key: "email", label: "Elektron pochta", type: "text" },
      { key: "telegram", label: "Telegram", type: "text" },
      { key: "reception_hours_uz", label: "Qabul kunlari", type: "text" },
      { key: "bio", label: "Biografiya", type: "html", i18n: true, full: true },
      { key: "sort_order", label: "Tartib raqami", type: "number" },
      { key: "is_active", label: "Faol", type: "checkbox" },
    ],
    defaults: { group_type: "member", is_active: true, sort_order: 0 },
  },

  events: {
    entity: "events",
    titleKey: "admin.content.events",
    subtitleKey: "admin.content.eventsHint",
    listTitleField: "title_uz",
    listExtra: (row) => String(row.starts_at ?? "").slice(0, 16).replace("T", " "),
    fields: [
      { key: "title", label: "Nomi", type: "text", i18n: true, required: true },
      { key: "starts_at", label: "Boshlanish vaqti", type: "datetime", required: true },
      { key: "ends_at", label: "Tugash vaqti", type: "datetime" },
      { key: "location", label: "Manzil", type: "text", i18n: true },
      { key: "region_code", label: "Hudud", type: "select", options: [] },
      { key: "cover", label: "Muqova rasmi", type: "image" },
      { key: "description", label: "Tavsif", type: "html", i18n: true, full: true },
      { key: "is_published", label: "Chop etilgan", type: "checkbox" },
    ],
    defaults: { is_published: true, event_type: "event" },
  },

  articles: {
    entity: "articles",
    titleKey: "admin.content.articles",
    subtitleKey: "admin.content.articlesHint",
    listTitleField: "title_uz",
    fields: [
      { key: "title", label: "Sarlavha", type: "text", i18n: true, required: true },
      { key: "author_member_id", label: "Muallif (a'zo)", type: "member" },
      { key: "cover_image", label: "Muqova rasmi", type: "image" },
      {
        key: "file_path",
        label: "Maqola fayli (PDF/DOCX)",
        type: "file",
        full: true,
        hint: "PDF bo'lsa saytda to'g'ridan-to'g'ri o'qish mumkin bo'ladi",
      },
      { key: "file_name", label: "Fayl nomi (ko'rinadigan)", type: "text" },
      { key: "excerpt", label: "Qisqacha mazmun", type: "textarea", i18n: true, full: true },
      { key: "body", label: "To'liq matn", type: "html", i18n: true, full: true },
      { key: "is_published", label: "Chop etilgan", type: "checkbox" },
    ],
    defaults: { is_published: true },
  },
};
