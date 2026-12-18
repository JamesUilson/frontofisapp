/**
 * Markazlashgan API qatlami.
 * — token avtomatik qo'shiladi
 * — 401 bo'lsa refresh token bilan bir marta qayta uriniladi
 * — xatolar bir xil formatda (ApiError) qaytariladi
 */
import axios, { AxiosError, type AxiosRequestConfig } from "axios";

import type {
  AdminDirection,
  AdminQuiz,
  AdminQuizQuestion,
  BotTest,
  MyQuizAttempt,
  QuizAttemptRow,
  QuizAttemptStart,
  QuizDirection,
  QuizItem,
  QuizResult,
} from "@/types/quiz";
import type { AwardTemplate } from "@/lib/awardCertificate";
import type {
  CuratorOverview,
  HonorBoard,
  HrAccess,
  HrReportDraft,
  HrReportItem,
  HrCandidate,
  HrFrozen,
  HrSlotTarget,
  HrStructure,
  HrStructureRegion,
  HrKind,
  HrPeopleResponse,
  HrPerson,
  HrPersonDetail,
  HrRequest,
  HrSlot,
  HrWarning,
} from "@/types/hr";
import type { ChatMessage, ChatRoomDetail, ChatRoomsResponse, ChatUser } from "@/types/chat";
import type {
  AdminLearnCourse,
  LearnStats,
  AdminLearnLesson,
  ExamCheck,
  ExamResult,
  ExamStart,
  FinalInfo,
  LeaderRow,
  LearnCourse,
  LearnProfile,
  LessonDetail,
  LessonResult,
} from "@/types/learn";
import type {
  RegApplicationAdmin,
  RegApplicationPublic,
  RegApplicationsPage,
  RegApplyPayload,
  RegApplyResult,
  RegFormAdmin,
  RegFormPublic,
  RegFormSettings,
  RegSummary,
  BadgeLayout,
} from "@/types/eventReg";
import type {
  CoordinatorPayload,
  KpiDraft,
  KpiSet,
  MySector,
  PersonPayload,
  PersonUpdatePayload,
  SectorRating,
  SectorSubmission,
  SectorTask,
  SectorTaskPayload,
  TeamMember as SectorMember,
  TeamUnit,
  PublicReportAdmin,
  PublicReportItem,
  PublicReportPayload,
  RegionDistrictMap,
  RegionSectors,
  SectorOverview,
  SectorUnitPayload,
  SectorUnitRow,
  UnitKind,
  UnlistedGroup,
} from "@/types/sector";
import type {
  RatePayload,
  SectorReport,
  SectorReportForm,
  SectorReportPayload,
  SectorReportsPage,
} from "@/types/sectorReport";
import type {
  AdminDashboard,
  AnalyticsOverview,
  ContactMessageRow,
  UserAnalytics,
  AdminNewsItem,
  AgencyCoordinatorRow,
  AgencyEventRow,
  AgencyMessagesSummary,
  AgencyMonthlyReport,
  TopCoordinatorsResponse,
  AnnouncedTop,
  MyMerit,
  TopAwardItem,
  AgencyOverview,
  AgencyReportDraft,
  AgencyReportRow,
  AgencyStatus,
  AdminReport,
  AdminTask,
  AdminUser as AdminUserRow,
  AnnouncementPayload,
  ImportResult,
  LogItem,
  LogStats,
  RequestLogItem,
  SystemStatus,
  CountItem as LogCountItem,
  NewsPayload,
  PasswordResult,
  ReportReviewPayload,
  Submission,
  TaskPayload,
  UserPayload,
  PendingMember,
  RotationRow,
  FrozenUser,
} from "@/types/admin";
import type {
  CertificateInfo,
  CertificateLayout,
  CertificateTemplate,
  FontOption,
  MyCertificate,
  MyMessage,
  JoinResult,
  TemplateLayout,
  AppNotification,
  BotOverview,
  BotProfile,
  CertificateRequestItem,
  EventParticipant,
  Dashboard,
  EventCertificate,
  PhotoInfo,
  RepublicScorecard,
  VerifyResult,
  LeaderboardItem,
  OfficialDocument,
  ApplicationPayload,
  RatingOverview,
  Report,
  ReportPayload,
  ReportStats,
  Task,
  TaskStats,
  UploadResult,
  HrProposal,
  HrProposalDraft,
  KadrContent,
} from "@/types/cabinet";
import type {
  ArticleItem,
  AttendanceEvent,
  AttendanceRecord,
  CoordinatorItem,
  QrPayload,
  TeamMember,
  PromoItem,
  DocumentItem,
  EventItem,
  FaqItem,
  MediaItem as MediaRow,
  MemberItem,
  RegionMapItem,
} from "@/types/api";
import type {
  Announcement,
  ApiError,
  AuthUser,
  Landing,
  Lang,
  MenuNode,
  NewsDetail,
  NewsItem,
  Office,
  Paged,
  Region,
  SessionsResponse,
  TokenResponse,
} from "@/types/api";

const BASE_URL = import.meta.env.VITE_API_BASE ?? "/api/v1";

export const TOKEN_KEY = "fo_access_token";
export const REFRESH_KEY = "fo_refresh_token";

/** Bosh administratorning o'z sessiyasi — boshqa foydalanuvchi nomidan kirganda saqlanadi */
const ADMIN_TOKEN_KEY = "fo_admin_access_token";
const ADMIN_REFRESH_KEY = "fo_admin_refresh_token";

export const impersonationStore = {
  active: () => Boolean(localStorage.getItem(ADMIN_TOKEN_KEY)),
  /** Joriy (administrator) sessiyasini zaxiraga oladi */
  backup: () => {
    const access = localStorage.getItem(TOKEN_KEY);
    const refresh = localStorage.getItem(REFRESH_KEY);
    if (access) localStorage.setItem(ADMIN_TOKEN_KEY, access);
    if (refresh) localStorage.setItem(ADMIN_REFRESH_KEY, refresh);
  },
  /** Administrator sessiyasini qaytaradi; zaxira bo'lmasa — false */
  restore: (): boolean => {
    const access = localStorage.getItem(ADMIN_TOKEN_KEY);
    const refresh = localStorage.getItem(ADMIN_REFRESH_KEY);
    localStorage.removeItem(ADMIN_TOKEN_KEY);
    localStorage.removeItem(ADMIN_REFRESH_KEY);
    if (!access) return false;
    localStorage.setItem(TOKEN_KEY, access);
    localStorage.setItem(REFRESH_KEY, refresh ?? "");
    return true;
  },
};

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  getRefresh: () => localStorage.getItem(REFRESH_KEY),
  set: (access: string, refresh: string) => {
    localStorage.setItem(TOKEN_KEY, access);
    localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear: () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

export const http = axios.create({ baseURL: BASE_URL, timeout: 20000 });

http.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let refreshing: Promise<string | null> | null = null;

/**
 * Access tokenni yangilash.
 *
 * Refresh token bir martalik: server har safar yangisini beradi, eskisini
 * qabul qilmaydi. Shu sababli bir nechta ochiq oyna (tab) bir vaqtda
 * yangilamasligi kerak — brauzerning Web Locks API orqali navbat qilinadi.
 * Navbat kelganda token boshqa oyna tomonidan allaqachon yangilangan bo'lsa,
 * so'rov yuborilmaydi — tayyor token olinadi.
 */
async function refreshAccessToken(): Promise<string | null> {
  const used = tokenStore.getRefresh();
  if (!used) return null;

  const run = async (): Promise<string | null> => {
    const current = tokenStore.getRefresh();
    if (!current) return null;
    if (current !== used) return tokenStore.get();
    try {
      const { data } = await axios.post<TokenResponse>(`${BASE_URL}/auth/refresh`, {
        refresh_token: current,
      });
      tokenStore.set(data.access_token, data.refresh_token);
      return data.access_token;
    } catch (error) {
      // Faqat server rad etsa chiqariladi; internet uzilishida sessiya saqlanadi
      const status = axios.isAxiosError(error) ? error.response?.status : undefined;
      if (status === 401 || status === 403) tokenStore.clear();
      return null;
    }
  };

  const locks = (navigator as Navigator & { locks?: LockManager }).locks;
  return locks?.request ? locks.request("fo-token-refresh", run) : run();
}

http.interceptors.response.use(
  (response) => response,
  async (error: AxiosError<ApiError>) => {
    const original = error.config as AxiosRequestConfig & { _retried?: boolean };

    if (error.response?.status === 401 && original && !original._retried && tokenStore.getRefresh()) {
      original._retried = true;
      refreshing = refreshing ?? refreshAccessToken();
      const token = await refreshing;
      refreshing = null;
      if (token) {
        original.headers = { ...original.headers, Authorization: `Bearer ${token}` };
        return http(original);
      }
      window.dispatchEvent(new CustomEvent("auth:expired"));
    }
    return Promise.reject(error);
  },
);

/** Axios xatosidan foydalanuvchiga ko'rsatiladigan matnni ajratib olish. */
export function errorMessage(error: unknown, fallback = "Xatolik yuz berdi"): string {
  if (axios.isAxiosError<ApiError>(error)) {
    const data = error.response?.data;
    if (data?.errors?.length) return data.errors.map((e) => e.message).join(", ");
    if (typeof data?.detail === "string") return data.detail;
    if (error.code === "ECONNABORTED") return "So'rov vaqti tugadi. Qayta urinib ko'ring";
    if (!error.response) return "Serverga ulanib bo'lmadi";
  }
  return fallback;
}

// ---------------------------------------------------------------- public API
export const publicApi = {
  landing: (lang: Lang) => http.get<Landing>("/landing", { params: { lang } }).then((r) => r.data),
  menu: (lang: Lang, location = "header") =>
    http.get<MenuNode[]>("/menu", { params: { lang, location } }).then((r) => r.data),
  news: (params: { lang: Lang; category?: string; q?: string; page?: number; per_page?: number }) =>
    http.get<Paged<NewsItem>>("/news", { params }).then((r) => r.data),
  newsDetail: (slug: string, lang: Lang) =>
    http.get<NewsDetail>(`/news/${slug}`, { params: { lang } }).then((r) => r.data),
  announcements: (lang: Lang, limit = 20) =>
    http.get<Announcement[]>("/announcements", { params: { lang, limit } }).then((r) => r.data),
  offices: (lang: Lang, region_code?: string) =>
    http.get<Office[]>("/offices", { params: { lang, region_code } }).then((r) => r.data),
  regions: (lang: Lang) => http.get<Region[]>("/regions", { params: { lang } }).then((r) => r.data),
  page: (slug: string, lang: Lang) =>
    http.get(`/pages/${slug}`, { params: { lang } }).then((r) => r.data),
  documents: (lang: Lang, doc_type?: string) =>
    http.get<DocumentItem[]>("/documents", { params: { lang, doc_type } }).then((r) => r.data),
  media: (lang: Lang, kind: "photo" | "video", page = 1) =>
    http.get<Paged<MediaRow>>("/media", { params: { lang, kind, page } }).then((r) => r.data),
  mediaDetail: (id: number, lang: Lang) =>
    http.get<MediaRow>(`/media/${id}`, { params: { lang } }).then((r) => r.data),
  faq: (lang: Lang) => http.get<FaqItem[]>("/faq", { params: { lang } }).then((r) => r.data),
  members: (lang: Lang, params: Record<string, unknown> = {}) =>
    http.get<MemberItem[]>("/members", { params: { lang, ...params } }).then((r) => r.data),
  member: (id: number, lang: Lang) =>
    http.get<MemberItem>(`/members/${id}`, { params: { lang } }).then((r) => r.data),
  regionMap: (lang: Lang) =>
    http.get<RegionMapItem[]>("/regions/map", { params: { lang } }).then((r) => r.data),
  events: (lang: Lang, params: Record<string, unknown> = {}) =>
    http.get<EventItem[]>("/events", { params: { lang, ...params } }).then((r) => r.data),
  promo: (lang: Lang) => http.get<PromoItem | null>("/promo", { params: { lang } }).then((r) => r.data),
  articles: (lang: Lang, page = 1, member_id?: number) =>
    http
      .get<Paged<ArticleItem>>("/articles", { params: { lang, page, member_id } })
      .then((r) => r.data),
  coordinators: (lang: Lang, region_code?: string, limit = 150) =>
    http
      .get<CoordinatorItem[]>("/coordinators", { params: { lang, region_code, limit } })
      .then((r) => r.data),

  submitReception: (payload: {
    full_name: string;
    phone?: string;
    email?: string;
    region_code?: string;
    member_id?: number;
    subject: string;
    message: string;
  }) => http.post<{ ticket: string; detail: string }>("/reception", payload).then((r) => r.data),
  trackReception: (ticket: string) => http.get(`/reception/${ticket}`).then((r) => r.data),
  verify: (code: string) => http.get<VerifyResult>(`/verify/${encodeURIComponent(code)}`).then((r) => r.data),
  certificate: (code: string) =>
    http.get<CertificateInfo>(`/certificates/${encodeURIComponent(code)}`).then((r) => r.data),
};

// ------------------------------------------------------------------ auth API
export const authApi = {
  /** A'zolikka ariza — saytdan ochiq ro'yxatdan o'tish */
  register: (payload: {
    full_name: string;
    phone: string;
    district: string;
    password: string;
    email?: string | null;
    /** «A» — OTM talabalari, «B» — tuman yoshlari */
    sector: "A" | "B";
    unit_id?: number | null;
    /** OTM/tuman ro'yxatda bo'lmasa — nomi */
    unit_note?: string | null;
  }) =>
    http
      .post<{ user_id: string; detail: string }>("/auth/register", payload)
      .then((r) => r.data),
  login: (user_id: string, password: string) =>
    http.post<TokenResponse>("/auth/login", { user_id, password }).then((r) => r.data),
  me: () => http.get<AuthUser>("/auth/me").then((r) => r.data),
  logout: () => http.post("/auth/logout").then((r) => r.data),
  /** Faol seanslar (qurilmalar) */
  sessions: () => http.get<SessionsResponse>("/auth/sessions").then((r) => r.data),
  endSession: (id: number) => http.delete<{ detail: string }>(`/auth/sessions/${id}`).then((r) => r.data),
  endOtherSessions: () =>
    http.post<{ detail: string }>("/auth/sessions/revoke-others").then((r) => r.data),
  telegram: (init_data: string) =>
    http.post<TokenResponse>("/auth/telegram", { init_data }).then((r) => r.data),
  linkTelegramWebApp: (init_data: string) =>
    http.post<{ detail: string }>("/auth/telegram/link", { init_data }).then((r) => r.data),
  changePassword: (current_password: string, new_password: string) =>
    http.post("/auth/change-password", { current_password, new_password }).then((r) => r.data),
};

// --------------------------------------------------------------- kabinet API
/** Yo'nalishlar bo'yicha testlar. */
export const quizApi = {
  directions: () => http.get<QuizDirection[]>("/directions").then((r) => r.data),
  list: (params: Record<string, unknown> = {}) =>
    http.get<QuizItem[]>("/quizzes", { params }).then((r) => r.data),
  detail: (id: number) => http.get<QuizItem>(`/quizzes/${id}`).then((r) => r.data),
  start: (id: number) =>
    http.post<QuizAttemptStart>(`/quizzes/${id}/start`).then((r) => r.data),
  finish: (attemptId: number, answers: Record<string, string>) =>
    http.post<QuizResult>(`/attempts/${attemptId}/finish`, { answers }).then((r) => r.data),
  myAttempts: () => http.get<MyQuizAttempt[]>("/me/quiz-attempts").then((r) => r.data),
};

/** Nazorat organi paneli — faqat ko'rish. */
export const agencyApi = {
  overview: (months = 6) =>
    http.get<AgencyOverview>("/agency/overview", { params: { months } }).then((r) => r.data),
  months: () => http.get<string[]>("/agency/months").then((r) => r.data),
  reports: (params: { month?: string; region_code?: string } = {}) =>
    http.get<AgencyReportRow[]>("/agency/reports", { params }).then((r) => r.data),
  status: (month?: string) =>
    http.get<AgencyStatus>("/agency/status", { params: { month } }).then((r) => r.data),

  /** Saytning to'liq analitikasi — admin paneldagi bilan bir xil */
  analytics: (months = 6) =>
    http.get<AnalyticsOverview>("/agency/analytics", { params: { months } }).then((r) => r.data),
  coordinators: (params: { region_code?: string; order?: string } = {}) =>
    http.get<AgencyCoordinatorRow[]>("/agency/coordinators", { params }).then((r) => r.data),
  messages: () => http.get<AgencyMessagesSummary>("/agency/messages").then((r) => r.data),
  events: (months = 6) =>
    http.get<AgencyEventRow[]>("/agency/events", { params: { months } }).then((r) => r.data),

  // --- bosh administratordan kelgan oylik hisobotlar ---
  monthlyReports: () =>
    http.get<AgencyMonthlyReport[]>("/agency/monthly-reports").then((r) => r.data),
  decideMonthly: (id: number, accept: boolean, note?: string | null) =>
    http
      .post<AgencyMonthlyReport>(`/agency/monthly-reports/${id}/decide`, { accept, note })
      .then((r) => r.data),

  /** Excel yoki PDF yuklab olish */
  download: (path: string, filename: string, params: Record<string, unknown> = {}) =>
    http.get(`/agency/export/${path}`, { params, responseType: "blob" }).then((response) => {
      const url = URL.createObjectURL(response.data as Blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      URL.revokeObjectURL(url);
    }),
};

/** Bosh administrator — nazorat organiga hisobot topshirish. */
export const agencyAdminApi = {
  list: () => http.get<AgencyMonthlyReport[]>("/admin/agency-reports").then((r) => r.data),
  draft: (month?: string) =>
    http.get<AgencyReportDraft>("/admin/agency-reports/draft", { params: { month } }).then((r) => r.data),
  send: (payload: { month: string; title: string; summary?: string | null; file_path?: string | null }) =>
    http.post<AgencyMonthlyReport>("/admin/agency-reports", payload).then((r) => r.data),
  /** Faqat yuborilgan maydonlar o'zgaradi; `file_path: null` — faylni olib tashlash */
  update: (id: number, payload: { title?: string; summary?: string | null; file_path?: string | null }) =>
    http.patch<AgencyMonthlyReport>(`/admin/agency-reports/${id}`, payload).then((r) => r.data),
  withdraw: (id: number) => http.delete(`/admin/agency-reports/${id}`).then((r) => r.data),
};

/** Matbuot xizmati — «Oyning eng faol koordinatorlari» e'loni. */
export const topCoordinatorsApi = {
  get: (month?: string) =>
    http
      .get<TopCoordinatorsResponse>("/admin/top-coordinators", { params: { month } })
      .then((r) => r.data),
  remindPhoto: (userIds: string[]) =>
    http
      .post<{ sent: number }>("/admin/top-coordinators/remind-photo", { user_ids: userIds })
      .then((r) => r.data),
  /** E'lon holati: shu oy uchun sertifikat berilganmi */
  announced: (month: string) =>
    http.get<AnnouncedTop>("/admin/top-coordinators/announced", { params: { month } }).then((r) => r.data),
  /** E'lonni tasdiqlash — ro'yxatdagilarga sertifikat beriladi */
  announce: (month: string, userIds: string[], image?: string | null) =>
    http
      .post<AnnouncedTop>("/admin/top-coordinators/announce", { month, user_ids: userIds, image: image ?? null })
      .then((r) => r.data),
  cancelAnnouncement: (month: string) =>
    http.delete("/admin/top-coordinators/announce", { params: { month } }).then((r) => r.data),
  /** Sertifikat matnlari (shablon) */
  template: () => http.get<AwardTemplate>("/admin/top-coordinators/template").then((r) => r.data),
  saveTemplate: (payload: AwardTemplate) =>
    http.put<AwardTemplate>("/admin/top-coordinators/template", payload).then((r) => r.data),
};

/** Kabinet: «oyning eng faol koordinatori» sertifikatlari. */
export const awardsApi = {
  mine: () => http.get<TopAwardItem[]>("/my/awards").then((r) => r.data),
  seen: (id: number) => http.post(`/my/awards/${id}/seen`).then((r) => r.data),
  merit: () => http.get<MyMerit>("/my/awards/merit").then((r) => r.data),
};

/** Arizalar va rasmiy hujjatlar. */
export const officialApi = {
  mine: () => http.get<OfficialDocument[]>("/my/applications").then((r) => r.data),
  create: (payload: ApplicationPayload) =>
    http.post<OfficialDocument>("/my/applications", payload).then((r) => r.data),
  withdraw: (id: number) => http.delete(`/my/applications/${id}`).then((r) => r.data),
  /** Tasdiq kodi bo'yicha ochiq blanka */
  detail: (code: string) =>
    http.get<OfficialDocument>(`/official/${code}`).then((r) => r.data),

  // --- bosh koordinator ---
  list: (status?: string) =>
    http.get<OfficialDocument[]>("/admin/applications", { params: { status } }).then((r) => r.data),
  decide: (id: number, approve: boolean, note?: string | null) =>
    http
      .post<OfficialDocument>(`/admin/applications/${id}/decide`, { approve, note })
      .then((r) => r.data),
};

export const cabinetApi = {
  /** Menga kelgan murojaatlar */
  reception: {
    list: (status?: string) =>
      http
        .get<Paged<MyMessage>>("/me/reception", { params: { status } })
        .then((r) => r.data),
    count: () => http.get<{ count: number }>("/me/reception/count").then((r) => r.data.count),
    answer: (id: number, answer: string) =>
      http
        .post<MyMessage>(`/me/reception/${id}/answer`, { answer, status: "answered" })
        .then((r) => r.data),
  },

  dashboard: () => http.get<Dashboard>("/dashboard").then((r) => r.data),
  scorecard: () => http.get<RepublicScorecard>("/republic/scorecard").then((r) => r.data),
  botProfile: () => http.get<BotProfile>("/me/bot-profile").then((r) => r.data),
  photo: () => http.get<PhotoInfo>("/me/photo").then((r) => r.data),
  uploadPhoto: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return http
      .post<PhotoInfo>("/me/photo", form, { headers: { "Content-Type": "multipart/form-data" } })
      .then((r) => r.data);
  },
  deletePhoto: () => http.delete("/me/photo").then((r) => r.data),
  eventCertificates: () =>
    http.get<EventCertificate[]>("/me/event-certificates").then((r) => r.data),
  /** Guvohnoma rasmi — avtorizatsiya kaliti bilan olinadi (img tegi uni yubormaydi). */
  /** `u` — foydalanuvchi: manzil har bir hisob uchun alohida, brauzer eski keshdagi rasmni bermaydi */
  cardImage: (side: "front" | "back", userId?: string) =>
    http
      .get<Blob>(`/me/card/${side}.png`, { responseType: "blob", params: { u: userId, v: 2 } })
      .then((r) => r.data),
  linkTelegram: (phone: string) =>
    http.post<{ detail: string }>("/me/link-telegram", { phone }).then((r) => r.data),

  reports: (params: { status?: string; year?: number; page?: number; per_page?: number } = {}) =>
    http.get<Paged<Report>>("/reports", { params }).then((r) => r.data),
  reportStats: () => http.get<ReportStats>("/reports/stats").then((r) => r.data),
  availableMonths: () => http.get<string[]>("/reports/available-months").then((r) => r.data),
  report: (id: number) => http.get<Report>(`/reports/${id}`).then((r) => r.data),
  createReport: (payload: ReportPayload) => http.post<Report>("/reports", payload).then((r) => r.data),
  updateReport: (id: number, payload: ReportPayload) =>
    http.put<Report>(`/reports/${id}`, payload).then((r) => r.data),
  deleteReport: (id: number) => http.delete(`/reports/${id}`).then((r) => r.data),

  tasks: (params: { status?: string; priority?: string; q?: string } = {}) =>
    http.get<Task[]>("/tasks", { params }).then((r) => r.data),
  taskStats: () => http.get<TaskStats>("/tasks/stats").then((r) => r.data),
  task: (taskId: string) => http.get<Task>(`/tasks/${taskId}`).then((r) => r.data),
  startTask: (taskId: string) => http.post<Task>(`/tasks/${taskId}/start`).then((r) => r.data),
  updateTaskProgress: (taskId: string, progress: number) =>
    http.put<Task>(`/tasks/${taskId}/progress`, { progress }).then((r) => r.data),
  submitTask: (taskId: string, payload: { comment?: string; file_path?: string }) =>
    http.post<Task>(`/tasks/${taskId}/submit`, payload).then((r) => r.data),
  cancelTask: (taskId: string) => http.post(`/tasks/${taskId}/cancel`).then((r) => r.data),

  rating: (months = 6) => http.get<RatingOverview>("/rating", { params: { months } }).then((r) => r.data),
  leaderboard: (scope: "all" | "district" = "all", limit = 20) =>
    http.get<LeaderboardItem[]>("/rating/leaderboard", { params: { scope, limit } }).then((r) => r.data),

  notifications: () => http.get<AppNotification[]>("/notifications").then((r) => r.data),
  markRead: (id: number) => http.post(`/notifications/${id}/read`).then((r) => r.data),
  markAllRead: () => http.post("/notifications/read-all").then((r) => r.data),

  updateProfile: (payload: Record<string, unknown>) =>
    http.put<AuthUser>("/profile", payload).then((r) => r.data),

  upload: (file: File, onProgress?: (percent: number) => void) => {
    const form = new FormData();
    form.append("file", file);
    return http
      .post<UploadResult>("/files/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (event) => {
          if (onProgress && event.total) onProgress(Math.round((event.loaded / event.total) * 100));
        },
      })
      .then((r) => r.data);
  },
};

// ---------------------------------------------------------------- admin API
export const adminApi = {
  dashboard: () => http.get<AdminDashboard>("/admin/dashboard").then((r) => r.data),

  users: (params: Record<string, unknown> = {}) =>
    http.get<Paged<AdminUserRow>>("/admin/users", { params }).then((r) => r.data),
  user: (id: string) => http.get<AdminUserRow>(`/admin/users/${id}`).then((r) => r.data),
  createUser: (payload: UserPayload) =>
    http.post<PasswordResult>("/admin/users", payload).then((r) => r.data),
  updateUser: (id: string, payload: Partial<UserPayload> & { is_active?: boolean }) =>
    http.put<AdminUserRow>(`/admin/users/${id}`, payload).then((r) => r.data),
  resetPassword: (id: string) =>
    http.post<PasswordResult>(`/admin/users/${id}/reset-password`).then((r) => r.data),
  /** Parolni administrator o'zi belgilaydi */
  setPassword: (id: string, password: string, mustChange = false) =>
    http
      .post<{ detail: string }>(`/admin/users/${id}/set-password`, { password, must_change: mustChange })
      .then((r) => r.data),
  /** Ko'p xato urinishdan keyingi vaqtinchalik blokni olib tashlash */
  unlockUser: (id: string) => http.post<{ detail: string }>(`/admin/users/${id}/unlock`).then((r) => r.data),
  /** Barcha qurilmalardagi seanslarni yopish */
  revokeSessions: (id: string) =>
    http.post<{ detail: string }>(`/admin/users/${id}/revoke-sessions`).then((r) => r.data),
  /** Bosh administrator foydalanuvchi nomidan kiradi (parol o'zgarmaydi) */
  impersonate: (id: string) =>
    http.post<TokenResponse>(`/admin/users/${id}/impersonate`).then((r) => r.data),
  toggleActive: (id: string) =>
    http.post<AdminUserRow>(`/admin/users/${id}/toggle-active`).then((r) => r.data),
  /** Saytda yashirish / ko'rsatish (bloklash emas) */
  toggleHidden: (id: string) =>
    http.post<AdminUserRow>(`/admin/users/${id}/toggle-hidden`).then((r) => r.data),
  deleteUser: (id: string) => http.delete(`/admin/users/${id}`).then((r) => r.data),
  importUsers: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return http
      .post<ImportResult>("/admin/users/import/excel", form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },

  reports: (params: Record<string, unknown> = {}) =>
    http.get<Paged<AdminReport>>("/admin/reports", { params }).then((r) => r.data),
  reviewReport: (id: number, payload: ReportReviewPayload) =>
    http.post<AdminReport>(`/admin/reports/${id}/review`, payload).then((r) => r.data),
  decideReport: (id: number, status: string, comment?: string) =>
    http.post<AdminReport>(`/admin/reports/${id}/decision`, { status, comment }).then((r) => r.data),

  tasks: (params: Record<string, unknown> = {}) =>
    http.get<Paged<AdminTask>>("/admin/tasks", { params }).then((r) => r.data),
  createTask: (payload: TaskPayload) =>
    http.post<AdminTask>("/admin/tasks", payload).then((r) => r.data),
  updateTask: (id: string, payload: Partial<TaskPayload>) =>
    http.put<AdminTask>(`/admin/tasks/${id}`, payload).then((r) => r.data),
  deleteTask: (id: string) => http.delete(`/admin/tasks/${id}`).then((r) => r.data),
  // --- yo'nalishlar va testlar ---
  quizDirections: () =>
    http.get<AdminDirection[]>("/admin/quizzes/directions").then((r) => r.data),
  createDirection: (payload: Partial<AdminDirection>) =>
    http.post<AdminDirection>("/admin/quizzes/directions", payload).then((r) => r.data),
  updateDirection: (id: number, payload: Partial<AdminDirection>) =>
    http.put<AdminDirection>(`/admin/quizzes/directions/${id}`, payload).then((r) => r.data),
  deleteDirection: (id: number) =>
    http.delete(`/admin/quizzes/directions/${id}`).then((r) => r.data),

  quizzes: (params: Record<string, unknown> = {}) =>
    http.get<AdminQuiz[]>("/admin/quizzes", { params }).then((r) => r.data),
  createQuiz: (payload: Partial<AdminQuiz>) =>
    http.post<AdminQuiz>("/admin/quizzes", payload).then((r) => r.data),
  updateQuiz: (id: number, payload: Partial<AdminQuiz>) =>
    http.put<AdminQuiz>(`/admin/quizzes/${id}`, payload).then((r) => r.data),
  deleteQuiz: (id: number) => http.delete(`/admin/quizzes/${id}`).then((r) => r.data),

  quizQuestions: (quizId: number) =>
    http.get<AdminQuizQuestion[]>(`/admin/quizzes/${quizId}/questions`).then((r) => r.data),
  createQuizQuestion: (quizId: number, payload: Partial<AdminQuizQuestion>) =>
    http.post<AdminQuizQuestion>(`/admin/quizzes/${quizId}/questions`, payload).then((r) => r.data),
  updateQuizQuestion: (id: number, payload: Partial<AdminQuizQuestion>) =>
    http.put<AdminQuizQuestion>(`/admin/quizzes/questions/${id}`, payload).then((r) => r.data),
  deleteQuizQuestion: (id: number) =>
    http.delete(`/admin/quizzes/questions/${id}`).then((r) => r.data),
  uploadQuizExcel: (quizId: number, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return http
      .post<{ added: number; skipped: number; detail: string }>(
        `/admin/quizzes/${quizId}/questions/excel`,
        form,
      )
      .then((r) => r.data);
  },

  botTests: () => http.get<BotTest[]>("/admin/quizzes/bot-tests").then((r) => r.data),
  importBotTest: (botTestId: number, directionId?: number) =>
    http
      .post<AdminQuiz>(`/admin/quizzes/import-bot/${botTestId}`, null, {
        params: directionId ? { direction_id: directionId } : undefined,
      })
      .then((r) => r.data),
  quizAttempts: (params: Record<string, unknown> = {}) =>
    http.get<Paged<QuizAttemptRow>>("/admin/quizzes/attempts", { params }).then((r) => r.data),

  submissions: (params: Record<string, unknown> = {}) =>
    http.get<Paged<Submission>>("/admin/tasks/submissions", { params }).then((r) => r.data),
  reviewSubmission: (
    id: number,
    payload: {
      faollik: number;
      tashabbus: number;
      intizom: number;
      tasir: number;
      comment?: string;
      approved: boolean;
    },
  ) =>
    http.post(`/admin/tasks/submissions/${id}/review`, payload).then((r) => r.data),

  logs: (params: Record<string, unknown> = {}) =>
    http.get<Paged<LogItem>>("/admin/logs", { params }).then((r) => r.data),
  logActions: () => http.get<LogCountItem[]>("/admin/logs/actions").then((r) => r.data),
  requestLogs: (params: Record<string, unknown> = {}) =>
    http.get<Paged<RequestLogItem>>("/admin/logs/requests", { params }).then((r) => r.data),
  logStats: (hours = 24) => http.get<LogStats>("/admin/logs/stats", { params: { hours } }).then((r) => r.data),
  system: () => http.get<SystemStatus>("/admin/system").then((r) => r.data),

  news: (params: Record<string, unknown> = {}) =>
    http.get<Paged<AdminNewsItem>>("/admin/cms/news", { params }).then((r) => r.data),
  /** Tahrirlash uchun to'liq yozuv (uz/ru/en matnlari bilan) */
  newsDetail: (id: number) =>
    http.get<NewsPayload & { id: number }>(`/admin/cms/news/${id}`).then((r) => r.data),
  createNews: (payload: NewsPayload) => http.post("/admin/cms/news", payload).then((r) => r.data),
  updateNews: (id: number, payload: Partial<NewsPayload>) =>
    http.put(`/admin/cms/news/${id}`, payload).then((r) => r.data),
  deleteNews: (id: number) => http.delete(`/admin/cms/news/${id}`).then((r) => r.data),

  announcements: () => http.get<Record<string, unknown>[]>("/admin/cms/announcements").then((r) => r.data),
  createAnnouncement: (payload: AnnouncementPayload) =>
    http.post("/admin/cms/announcements", payload).then((r) => r.data),
  updateAnnouncement: (id: number, payload: AnnouncementPayload) =>
    http.put(`/admin/cms/announcements/${id}`, payload).then((r) => r.data),
  deleteAnnouncement: (id: number) => http.delete(`/admin/cms/announcements/${id}`).then((r) => r.data),

  /** Koordinator nomidan hisobot kiritish («E'tibor talab qiladi» bo'limidan) */
  reportOnBehalf: (payload: {
    user_id: string;
    month_year: string;
    event_count: number;
    material_count: number;
    message_count: number;
    safety_score: number;
    description?: string | null;
    file_path?: string | null;
  }) => http.post("/admin/reports/on-behalf", payload).then((r) => r.data),

  analytics: (months = 6) =>
    http.get<AnalyticsOverview>("/admin/analytics/overview", { params: { months } }).then((r) => r.data),
  userAnalytics: (userId: string) =>
    http.get<UserAnalytics>(`/admin/analytics/users/${userId}`).then((r) => r.data),

  reception: (params: Record<string, unknown> = {}) =>
    http.get<Paged<ContactMessageRow>>("/admin/reception", { params }).then((r) => r.data),
  receptionStats: () => http.get<Record<string, number>>("/admin/reception/stats").then((r) => r.data),
  answerMessage: (id: number, answer: string, status = "answered") =>
    http.post<ContactMessageRow>(`/admin/reception/${id}/answer`, { answer, status }).then((r) => r.data),
  deleteMessage: (id: number) => http.delete(`/admin/reception/${id}`).then((r) => r.data),

  traffic: (days = 30) =>
    http.get<Record<string, unknown>>("/admin/traffic", { params: { days } }).then((r) => r.data),

  receptionOverview: () => http.get<Record<string, unknown>[]>("/admin/reception/overview").then((r) => r.data),
  receptionCount: () => http.get<Record<string, number>>("/admin/reception/count").then((r) => r.data),
  remindReception: () => http.post<{ detail: string }>("/admin/reception/remind").then((r) => r.data),
  assignMessage: (id: number, payload: { region_code?: string; assigned_to?: string }) =>
    http.post(`/admin/reception/${id}/assign`, payload).then((r) => r.data),

  broadcast: (payload: { title: string; body?: string; type?: string; audience: string; link?: string }) =>
    http.post("/admin/broadcast", payload).then((r) => r.data),
  sendDeadlineReminders: () => http.post("/admin/broadcast/deadline-reminders").then((r) => r.data),

  slides: () => http.get<Record<string, unknown>[]>("/admin/cms/slides").then((r) => r.data),
  createSlide: (payload: Record<string, unknown>) => http.post("/admin/cms/slides", payload).then((r) => r.data),
  deleteSlide: (id: number) => http.delete(`/admin/cms/slides/${id}`).then((r) => r.data),
  settings: () => http.get<Record<string, string | null>>("/admin/cms/settings").then((r) => r.data),
  updateSettings: (payload: Record<string, string | null>) =>
    http.put("/admin/cms/settings", payload).then((r) => r.data),

  /** Sayt kontenti bo'limlari uchun universal CRUD. */
  content: {
    list: (entity: string, params: Record<string, unknown> = {}) =>
      http.get<Paged<Record<string, unknown>>>(`/admin/content/${entity}`, { params }).then((r) => r.data),
    create: (entity: string, payload: Record<string, unknown>) =>
      http.post<Record<string, unknown>>(`/admin/content/${entity}`, payload).then((r) => r.data),
    update: (entity: string, id: number, payload: Record<string, unknown>) =>
      http.put<Record<string, unknown>>(`/admin/content/${entity}/${id}`, payload).then((r) => r.data),
    remove: (entity: string, id: number) => http.delete(`/admin/content/${entity}/${id}`).then((r) => r.data),
    bulk: (entity: string, ids: number[], action = "delete") =>
      http.post(`/admin/content/${entity}/bulk`, { ids, action }).then((r) => r.data),
  },

  /** Ommaviy amal: bir vaqtda ko'p yozuvni o'chirish/holatini o'zgartirish. */
  bulk: (
    entity: "users" | "reports" | "tasks" | "reception" | "news" | "announcements",
    ids: (string | number)[],
    action = "delete",
    reason?: string | null,
  ) =>
    http
      .post<{ affected: number; skipped: number; detail: string }>(`/admin/bulk/${entity}`, {
        ids,
        action,
        ...(reason ? { reason } : {}),
      })
      .then((r) => r.data),

  /** Excel yuklab olish — token bilan, brauzerda saqlash. */
  download: async (path: string, filename: string) => {
    const response = await http.get(path, { responseType: "blob" });
    const url = URL.createObjectURL(response.data as Blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  },
};

// ------------------------------------------- tadbirga ro'yxatdan o'tish (volontyor)
/** Blob javobdagi xato matnini o'qish (PDF so'raganda server JSON qaytarsa) */
export async function blobErrorMessage(error: unknown, fallback = "Xatolik yuz berdi"): Promise<string> {
  if (axios.isAxiosError(error) && error.response?.data instanceof Blob) {
    try {
      const data = JSON.parse(await error.response.data.text()) as { detail?: string };
      if (typeof data.detail === "string") return data.detail;
    } catch {
      /* JSON emas */
    }
  }
  return errorMessage(error, fallback);
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

/** Brauzer PDF ko'ruvchisi aniq tanishi uchun turini majburan `application/pdf` qilamiz */
function pdfBlob(blob: Blob): Blob {
  return blob.type === "application/pdf" ? blob : new Blob([blob], { type: "application/pdf" });
}

export function downloadBlob(blob: Blob, filename: string) {
  saveBlob(blob, filename);
}

export const eventRegApi = {
  form: (eventId: number, lang: Lang) =>
    http.get<RegFormPublic>(`/events/${eventId}/registration`, { params: { lang } }).then((r) => r.data),
  apply: (eventId: number, payload: RegApplyPayload) =>
    http.post<RegApplyResult>(`/events/${eventId}/register`, payload).then((r) => r.data),
  lookup: (code: string, phone: string, lang: Lang) =>
    http
      .post<RegApplicationPublic>("/events/applications/lookup", { code, phone }, { params: { lang } })
      .then((r) => r.data),
  publicBadge: async (code: string, phone: string, filename: string) => {
    const response = await http.post("/events/applications/badge", { code, phone }, { responseType: "blob" });
    saveBlob(response.data as Blob, filename);
  },
  mine: (lang: Lang) =>
    http.get<RegApplicationPublic[]>("/my/event-applications", { params: { lang } }).then((r) => r.data),
  myBadge: async (id: number, filename: string) => {
    const response = await http.get(`/my/event-applications/${id}/badge`, { responseType: "blob" });
    saveBlob(response.data as Blob, filename);
  },

  // --- panel
  overview: () => http.get<RegSummary[]>("/admin/event-registrations").then((r) => r.data),
  adminForm: (eventId: number) =>
    http.get<RegFormAdmin>(`/admin/events/${eventId}/registration`).then((r) => r.data),
  saveForm: (eventId: number, payload: RegFormSettings) =>
    http.put<RegFormAdmin>(`/admin/events/${eventId}/registration`, payload).then((r) => r.data),
  applications: (eventId: number, params: Record<string, unknown>) =>
    http.get<RegApplicationsPage>(`/admin/events/${eventId}/applications`, { params }).then((r) => r.data),
  decide: (eventId: number, ids: number[], approve: boolean, reason?: string | null) =>
    http
      .post<{ affected: number; skipped: number }>(`/admin/events/${eventId}/applications/decide`, {
        ids,
        approve,
        reason: reason || null,
      })
      .then((r) => r.data),
  edit: (id: number, payload: Partial<Pick<RegApplicationAdmin, "last_name" | "first_name" | "middle_name" | "phone" | "region_code">>) =>
    http.patch<RegApplicationAdmin>(`/admin/event-applications/${id}`, payload).then((r) => r.data),
  remove: (id: number) => http.delete(`/admin/event-applications/${id}`).then((r) => r.data),
  /** Bitta bedjik PDF'i (ko'rish/chop etish uchun) */
  adminBadgeBlob: async (id: number, layout?: BadgeLayout) => {
    const response = await http.get(`/admin/event-applications/${id}/badge`, {
      responseType: "blob",
      params: layout ? { layout } : {},
    });
    return pdfBlob(response.data as Blob);
  },
  adminBadge: async (id: number, filename: string, layout?: BadgeLayout) => {
    saveBlob(await eventRegApi.adminBadgeBlob(id, layout), filename);
  },
  /** Bir nechta (yoki barcha tasdiqlangan) bedjik — bitta PDF */
  badgesBlob: async (eventId: number, ids?: number[], layout?: BadgeLayout) => {
    const response = await http.get(`/admin/events/${eventId}/badges`, {
      responseType: "blob",
      params: { ...(ids?.length ? { ids: ids.join(",") } : {}), ...(layout ? { layout } : {}) },
    });
    return pdfBlob(response.data as Blob);
  },
  badges: async (eventId: number, filename: string, ids?: number[], layout?: BadgeLayout) => {
    saveBlob(await eventRegApi.badgesBlob(eventId, ids, layout), filename);
  },
  exportXlsx: async (eventId: number, filename: string) => {
    const response = await http.get(`/admin/events/${eventId}/applications/export`, { responseType: "blob" });
    saveBlob(response.data as Blob, filename);
  },
};

// ------------------------------------------------------- davomat va a'zolar
export const attendanceApi = {
  events: (only_open = false) =>
    http.get<AttendanceEvent[]>("/attendance/events", { params: { only_open } }).then((r) => r.data),
  event: (code: string) =>
    http.get<AttendanceEvent>(`/attendance/events/${code}`).then((r) => r.data),
  createEvent: (payload: {
    title: string;
    description?: string;
    location?: string;
    points?: number;
    event_type?: string;
  }) => http.post<AttendanceEvent>("/attendance/events", payload).then((r) => r.data),
  qr: (code: string) => http.get<QrPayload>(`/attendance/events/${code}/qr`).then((r) => r.data),
  close: (code: string) => http.post(`/attendance/events/${code}/close`).then((r) => r.data),
  records: (code: string) =>
    http.get<AttendanceRecord[]>(`/attendance/events/${code}/records`).then((r) => r.data),
  mark: (code: string, payload: { user_id: string; status: string; note?: string }) =>
    http.post(`/attendance/events/${code}/mark`, payload).then((r) => r.data),
  requestCertificate: (code: string, comment?: string) =>
    http
      .post<CertificateRequestItem>(`/attendance/events/${code}/certificate-request`, { comment })
      .then((r) => r.data),
  uploadTemplate: (code: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return http
      .post<{ detail: string }>(`/attendance/events/${code}/certificate-template`, form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  issueCertificates: (code: string) =>
    http
      .post<{ issued: number; skipped: number; detail: string }>(
        `/attendance/events/${code}/issue-certificates`,
      )
      .then((r) => r.data),
  participants: (code: string) =>
    http.get<EventParticipant[]>(`/attendance/events/${code}/participants`).then((r) => r.data),
  templates: () =>
    http.get<CertificateTemplate[]>("/admin/certificate-templates").then((r) => r.data),
  addTemplate: (payload: { file: File; name: string; kind: string; description?: string }) => {
    const form = new FormData();
    form.append("file", payload.file);
    form.append("name", payload.name);
    form.append("kind", payload.kind);
    if (payload.description) form.append("description", payload.description);
    return http
      .post<CertificateTemplate>("/admin/certificate-templates", form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  deleteTemplate: (id: number) =>
    http.delete(`/admin/certificate-templates/${id}`).then((r) => r.data),
  /** Shablon nomi, toifasi va izohini tahrirlash */
  updateTemplate: (id: number, payload: { name?: string; kind?: string; description?: string | null }) =>
    http.patch<CertificateTemplate>(`/admin/certificate-templates/${id}`, payload).then((r) => r.data),
  botOverview: () => http.get<BotOverview>("/admin/bot-overview").then((r) => r.data),
  certificateRequests: (status?: string) =>
    http
      .get<CertificateRequestItem[]>("/admin/certificate-requests", { params: { status } })
      .then((r) => r.data),
  decideRequest: (id: number, approve: boolean, note?: string, template_id?: number) =>
    http
      .post<CertificateRequestItem>(`/admin/certificate-requests/${id}/decide`, {
        approve,
        note,
        template_id,
      })
      .then((r) => r.data),
  /** Tadbir kodi bilan qatnashish (sayt yoki bot tadbiri) */
  join: (code: string) =>
    http.post<JoinResult>("/attendance/join", { code }).then((r) => r.data),
  scan: (code: string, token: string) =>
    http.post<{ detail: string }>("/attendance/scan", { code, token }).then((r) => r.data),
  my: () => http.get<AttendanceRecord[]>("/attendance/my").then((r) => r.data),
};

export const teamApi = {
  list: (params: { q?: string; is_active?: boolean } = {}) =>
    http.get<TeamMember[]>("/my/members", { params }).then((r) => r.data),
  create: (payload: {
    full_name: string;
    user_id?: string;
    phone?: string;
    age?: number;
    email?: string;
    position?: string;
  }) => http.post<PasswordResult>("/my/members", payload).then((r) => r.data),
  update: (userId: string, payload: Record<string, unknown>) =>
    http.put<TeamMember>(`/my/members/${userId}`, payload).then((r) => r.data),
  resetPassword: (userId: string) =>
    http.post<PasswordResult>(`/my/members/${userId}/reset-password`).then((r) => r.data),
  block: (userId: string) => http.delete(`/my/members/${userId}`).then((r) => r.data),
};

/** A'zolikni tasdiqlash va rotatsiya — bosh koordinator. */
export const membershipApi = {
  pending: () => http.get<PendingMember[]>("/admin/membership/pending").then((r) => r.data),
  pendingCount: () =>
    http.get<{ count: number }>("/admin/membership/pending/count").then((r) => r.data.count),
  decide: (
    userId: string,
    payload: { approve: boolean; district?: string; mentor_id?: string; comment?: string },
  ) =>
    http
      .post<{ detail: string }>(`/admin/membership/${userId}/decide`, payload)
      .then((r) => r.data),

  /** Belgilangan arizalarni birdaniga tasdiqlash yoki rad etish */
  bulkDecide: (userIds: string[], approve: boolean, comment?: string) =>
    http
      .post<{ affected: number; skipped: number; detail: string }>("/admin/membership/bulk-decide", {
        user_ids: userIds,
        approve,
        comment,
      })
      .then((r) => r.data),

  rotation: (regionCode?: string) =>
    http
      .get<RotationRow[]>("/admin/rotation", { params: { region_code: regionCode } })
      .then((r) => r.data),
  frozen: () => http.get<FrozenUser[]>("/admin/rotation/frozen").then((r) => r.data),
  rotate: (userId: string, payload: { candidate_id?: string; reason?: string }) =>
    http.post<Record<string, unknown>>(`/admin/rotation/${userId}/rotate`, payload).then((r) => r.data),
  restore: (userId: string) =>
    http.post<Record<string, unknown>>(`/admin/rotation/${userId}/restore`).then((r) => r.data),
};


/** Sertifikatlar: mening ro'yxatim va shablon ko'rinishi. */
export const certificateApi = {
  mine: () => http.get<MyCertificate[]>("/me/certificates").then((r) => r.data),
  /** Sertifikatni butunlay o'chirish (bazadan ham) */
  remove: (code: string) =>
    http
      .delete<{ detail: string }>(`/me/certificates/${encodeURIComponent(code)}`)
      .then((r) => r.data),
  info: (code: string) =>
    http.get<CertificateInfo>(`/certificates/${encodeURIComponent(code)}`).then((r) => r.data),

  layout: () =>
    http
      .get<{ layout: CertificateLayout; default: CertificateLayout }>("/admin/certificate-layout")
      .then((r) => r.data),
  saveLayout: (layout: CertificateLayout) =>
    http
      .put<{ layout: CertificateLayout; detail: string }>("/admin/certificate-layout", { layout })
      .then((r) => r.data),
  resetLayout: () =>
    http
      .post<{ layout: CertificateLayout; detail: string }>("/admin/certificate-layout/reset")
      .then((r) => r.data),
  /** Shablonlar ro'yxati (tahrirchi uchun) */
  templates: () => http.get<CertificateTemplate[]>("/admin/certificate-templates").then((r) => r.data),
  fonts: () => http.get<FontOption[]>("/admin/fonts").then((r) => r.data),

  /** Bitta shablonning ko'rinishi */
  templateLayout: (id: number) =>
    http.get<TemplateLayout>(`/admin/certificate-templates/${id}/layout`).then((r) => r.data),
  saveTemplateLayout: (id: number, layout: CertificateLayout) =>
    http
      .put<{ layout: CertificateLayout; detail: string }>(
        `/admin/certificate-templates/${id}/layout`,
        { layout },
      )
      .then((r) => r.data),
  resetTemplateLayout: (id: number) =>
    http
      .post<{ layout: CertificateLayout; detail: string }>(
        `/admin/certificate-templates/${id}/layout/reset`,
      )
      .then((r) => r.data),

  /** Tahrirchidagi jonli natija — har o'zgarishdan keyin chaqiriladi */
  render: async (id: number, layout: CertificateLayout) => {
    const response = await http.post(
      `/admin/certificate-templates/${id}/render.png`,
      { layout },
      { responseType: "blob" },
    );
    return URL.createObjectURL(response.data as Blob);
  },

  /** Saqlamasdan namunani ko'rish — blob URL qaytaradi */
  preview: async (layout: CertificateLayout, templateId?: number) => {
    const response = await http.post(
      "/admin/certificate-layout/preview.png",
      { layout },
      { responseType: "blob", params: { template_id: templateId } },
    );
    return URL.createObjectURL(response.data as Blob);
  },
};

/** Sektor A (OTMlar) va Sektor B (tumanlar). */
export const sectorsApi = {
  overview: (lang: string) =>
    http.get<SectorOverview>("/sectors/overview", { params: { lang } }).then((r) => r.data),
  region: (code: string, lang: string) =>
    http.get<RegionSectors>(`/sectors/regions/${code}`, { params: { lang } }).then((r) => r.data),
  districtMap: (code: string, lang: string) =>
    http.get<RegionDistrictMap>(`/sectors/regions/${code}/districts`, { params: { lang } }).then((r) => r.data),

  units: (params: { region?: string; kind?: UnitKind; include_inactive?: boolean } = {}) =>
    http.get<SectorUnitRow[]>("/admin/sector-units", { params }).then((r) => r.data),
  createUnit: (payload: SectorUnitPayload) =>
    http.post<SectorUnitRow>("/admin/sector-units", payload).then((r) => r.data),
  updateUnit: (id: number, payload: SectorUnitPayload) =>
    http.put<SectorUnitRow>(`/admin/sector-units/${id}`, payload).then((r) => r.data),
  deleteUnit: (id: number) => http.delete(`/admin/sector-units/${id}`).then((r) => r.data),
  /** Mavjud a'zo yoki koordinatorni birlikka biriktirish (soni cheklanmaydi) */
  attachPerson: (unitId: number, userId: string) =>
    http.post<SectorUnitRow>(`/admin/sector-units/${unitId}/people`, { user_id: userId }).then((r) => r.data),
  detachPerson: (unitId: number, userId: string) =>
    http.delete<SectorUnitRow>(`/admin/sector-units/${unitId}/people/${encodeURIComponent(userId)}`).then((r) => r.data),
  /** Ro'yxatdan o'tishda qo'lda yozilgan (ro'yxatda yo'q) nomlar */
  unlisted: (region: string, kind: UnitKind) =>
    http.get<UnlistedGroup[]>("/admin/sector-units/unlisted", { params: { region, kind } }).then((r) => r.data),
  fromNote: (payload: { region_code: string; kind: UnitKind; note: string; name_uz: string; short_name?: string | null }) =>
    http.post<SectorUnitRow>("/admin/sector-units/from-note", payload).then((r) => r.data),

  /** Ro'yxatdan o'tish formasi uchun: hududdagi OTMlar yoki tumanlar */
  publicUnits: (region: string, kind: UnitKind, lang: string) =>
    http
      .get<{ id: number; name: string; short_name: string | null }[]>("/sectors/units", {
        params: { region, kind, lang },
      })
      .then((r) => r.data),
  mine: () => http.get<MySector>("/my/sector").then((r) => r.data),
  addCoordinator: (payload: CoordinatorPayload) =>
    http
      .post<{ user_id: string; password: string; detail: string }>("/my/sector/coordinators", payload)
      .then((r) => r.data),
  updateCoordinator: (userId: string, payload: Partial<Omit<CoordinatorPayload, "user_id">>) =>
    http.put(`/my/sector/coordinators/${userId}`, payload).then((r) => r.data),

  // --- sektor paneli: xodimlar
  people: (params: { region?: string; unit_id?: number; role?: string; q?: string; month?: string } = {}) =>
    http.get<SectorMember[]>("/my/sector/people", { params }).then((r) => r.data),
  addPerson: (payload: PersonPayload) =>
    http
      .post<{ user_id: string; password: string; detail: string }>("/my/sector/people", payload)
      .then((r) => r.data),
  updatePerson: (userId: string, payload: PersonUpdatePayload) =>
    http.put(`/my/sector/people/${encodeURIComponent(userId)}`, payload).then((r) => r.data),
  resetPassword: (userId: string) =>
    http
      .post<{ user_id: string; password: string }>(`/my/sector/people/${encodeURIComponent(userId)}/password`)
      .then((r) => r.data),
  demote: (userId: string, reason?: string | null) =>
    http.post(`/my/sector/people/${encodeURIComponent(userId)}/demote`, { reason: reason || null }).then((r) => r.data),
  addMyUnit: (payload: { name_uz: string; short_name?: string | null; region_code?: string | null }) =>
    http.post<TeamUnit>("/my/sector/units", payload).then((r) => r.data),
  updateMyUnit: (id: number, payload: { name_uz: string; short_name?: string | null; is_active?: boolean }) =>
    http.put<TeamUnit>(`/my/sector/units/${id}`, payload).then((r) => r.data),

  // --- KPI
  kpis: (params: { month?: string; sector?: string } = {}) =>
    http.get<KpiSet>("/my/sector/kpis", { params }).then((r) => r.data),
  saveKpis: (payload: { month: string; sector?: string | null; items: KpiDraft[] }) =>
    http.put<KpiSet>("/my/sector/kpis", payload).then((r) => r.data),

  // --- topshiriqlar
  tasks: () => http.get<SectorTask[]>("/my/sector/tasks").then((r) => r.data),
  createTask: (payload: SectorTaskPayload) => http.post<SectorTask>("/my/sector/tasks", payload).then((r) => r.data),
  deleteTask: (taskId: string) =>
    http.delete<{ detail: string }>(`/my/sector/tasks/${encodeURIComponent(taskId)}`).then((r) => r.data),
  submissions: (params: { task_id?: string; status?: string } = {}) =>
    http.get<SectorSubmission[]>("/my/sector/tasks/submissions", { params }).then((r) => r.data),
  reviewSubmission: (
    id: number,
    payload: { faollik: number; tashabbus: number; intizom: number; tasir: number; comment?: string | null; approved: boolean },
  ) => http.post(`/my/sector/tasks/submissions/${id}/review`, payload).then((r) => r.data),

  // --- reyting
  rating: (month?: string) =>
    http.get<SectorRating>("/my/sector/rating", { params: month ? { month } : {} }).then((r) => r.data),
};

/** Sektor oylik hisobotlari: shablon, zanjir, Word. */
export const sectorReportsApi = {
  form: (month?: string) =>
    http.get<SectorReportForm>("/my/sector-reports/form", { params: month ? { month } : {} }).then((r) => r.data),
  mine: () => http.get<SectorReport[]>("/my/sector-reports").then((r) => r.data),
  submit: (payload: SectorReportPayload) =>
    http.post<SectorReport>("/my/sector-reports", payload).then((r) => r.data),
  update: (id: number, payload: SectorReportPayload) =>
    http.put<SectorReport>(`/my/sector-reports/${id}`, payload).then((r) => r.data),
  remove: (id: number) => http.delete(`/my/sector-reports/${id}`).then((r) => r.data),
  uploadPhoto: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return http
      .post<{ url: string; width: number; height: number }>("/my/sector-reports/photo", form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },

  list: (params: {
    box?: "all" | "todo";
    sector?: string;
    month?: string;
    status?: string;
    region?: string;
    role?: string;
    unit_id?: number;
    q?: string;
    page?: number;
    per_page?: number;
  }) => http.get<SectorReportsPage>("/sector-reports", { params }).then((r) => r.data),
  detail: (id: number) => http.get<SectorReport>(`/sector-reports/${id}`).then((r) => r.data),
  docx: async (id: number, filename: string) => {
    const response = await http.get(`/sector-reports/${id}/docx`, { responseType: "blob" });
    saveBlob(response.data as Blob, filename);
  },
  rate: (id: number, payload: RatePayload) =>
    http.post<SectorReport>(`/sector-reports/${id}/rate`, payload).then((r) => r.data),
  approve: (id: number, comment?: string | null) =>
    http.post<SectorReport>(`/sector-reports/${id}/approve`, { comment: comment || null }).then((r) => r.data),
  sendBack: (id: number, comment: string) =>
    http.post<SectorReport>(`/sector-reports/${id}/return`, { comment }).then((r) => r.data),
  reject: (id: number, comment: string) =>
    http.post<SectorReport>(`/sector-reports/${id}/reject`, { comment }).then((r) => r.data),
};

/** Saytdagi «Hisobotlar» bo'limi — davriy hisobotlar. */
export const publicReportsApi = {
  list: (lang: string) =>
    http.get<PublicReportItem[]>("/public-reports", { params: { lang } }).then((r) => r.data),
  adminList: () => http.get<PublicReportAdmin[]>("/admin/public-reports").then((r) => r.data),
  create: (payload: PublicReportPayload) =>
    http.post<PublicReportAdmin>("/admin/public-reports", payload).then((r) => r.data),
  update: (id: number, payload: PublicReportPayload) =>
    http.put<PublicReportAdmin>(`/admin/public-reports/${id}`, payload).then((r) => r.data),
  remove: (id: number) => http.delete(`/admin/public-reports/${id}`).then((r) => r.data),
};


// ---------------------------------------------------------------- kadrlar (HR)
export const hrApi = {
  proposalDraft: () => http.get<HrProposalDraft>("/hr/proposals/draft").then((r) => r.data),
  submitProposal: (payload: { month: string; content: KadrContent }, id?: number | null) =>
    (id ? http.put<HrProposal>(`/hr/proposals/${id}`, payload) : http.post<HrProposal>("/hr/proposals", payload)).then((r) => r.data),
  myProposals: () => http.get<HrProposal[]>("/hr/proposals/mine").then((r) => r.data),
  proposalInbox: () => http.get<HrProposal[]>("/hr/proposals/inbox").then((r) => r.data),
  reviewProposal: (id: number, action: "approve" | "return", comment?: string) =>
    http.post<HrProposal>(`/hr/proposals/${id}/review`, { action, comment }).then((r) => r.data),
  me: () => http.get<HrAccess>("/hr/me").then((r) => r.data),
  people: () => http.get<HrPeopleResponse>("/hr/people").then((r) => r.data),
  person: (userId: string) =>
    http.get<HrPersonDetail>(`/hr/people/${encodeURIComponent(userId)}`).then((r) => r.data),
  warn: (payload: { user_ids: string[]; level: number; reason: string }) =>
    http.post<{ sent: number; skipped: string[] }>("/hr/warnings", payload).then((r) => r.data),
  warnings: () => http.get<HrWarning[]>("/hr/warnings").then((r) => r.data),
  requests: (scope: "open" | "closed" | "all") =>
    http.get<HrRequest[]>("/hr/requests", { params: { scope } }).then((r) => r.data),
  requestsCount: () => http.get<{ count: number }>("/hr/requests/count").then((r) => r.data),
  createRequest: (payload: {
    kind: HrKind;
    target_id: string;
    candidate_id?: string | null;
    reason: string;
    slot?: HrSlot | null;
  }) => http.post<HrRequest>("/hr/requests", payload).then((r) => r.data),
  decide: (id: number, payload: { action: "approve" | "forward" | "reject" | "cancel"; comment?: string }) =>
    http.post<HrRequest>(`/hr/requests/${id}/decide`, payload).then((r) => r.data),
  candidates: (region?: string | null, q?: string) =>
    http
      .get<HrCandidate[]>("/hr/candidates", { params: { region: region || undefined, q: q || undefined } })
      .then((r) => r.data),
  frozen: () => http.get<HrFrozen[]>("/hr/frozen").then((r) => r.data),
  structureRegions: () => http.get<HrStructureRegion[]>("/hr/structure").then((r) => r.data),
  structure: (code: string) => http.get<HrStructure>(`/hr/structure/${code}`).then((r) => r.data),
  structureAssign: (payload: HrSlotTarget & { user_id: string; reason?: string }) =>
    http
      .post<{ mode: "request" | "moved"; done: boolean; request_id?: number }>("/hr/structure/assign", payload)
      .then((r) => r.data),
  leaderboard: (region?: string | null, limit = 10) =>
    http
      .get<{ months: string[]; items: HrPerson[] }>("/hr/leaderboard", {
        params: { region: region || undefined, limit },
      })
      .then((r) => r.data),
  announce: (payload: {
    month: string;
    scope_code: string;
    entries: { user_id: string; score?: number | null; note?: string | null }[];
  }) => http.post<{ announced: number }>("/hr/honors", payload).then((r) => r.data),
  honors: (scopeCode?: string) =>
    http.get<HonorBoard>("/hr/honors", { params: { scope_code: scopeCode || undefined } }).then((r) => r.data),
  honorBoard: (scopeCode?: string) =>
    http.get<HonorBoard>("/honor-board", { params: { scope_code: scopeCode || undefined } }).then((r) => r.data),
  myWarnings: () => http.get<HrWarning[]>("/me/warnings").then((r) => r.data),
  myWarningsCount: () => http.get<{ count: number }>("/me/warnings/count").then((r) => r.data),
  ackWarning: (id: number) => http.post(`/me/warnings/${id}/ack`).then((r) => r.data),
  // Kadrlar hisoboti
  reportDraft: (month: string) =>
    http.get<HrReportDraft>("/hr/reports/draft", { params: { month } }).then((r) => r.data),
  submitReport: (payload: { month: string; summary: string; challenges?: string; suggestions?: string; attachment?: string | null }) =>
    http.post<HrReportItem>("/hr/reports", payload).then((r) => r.data),
  myReports: () => http.get<HrReportItem[]>("/hr/reports/mine").then((r) => r.data),
  reportInbox: () => http.get<HrReportItem[]>("/hr/reports/inbox").then((r) => r.data),
  reviewReport: (id: number, payload: { action: "accept" | "return"; comment?: string }) =>
    http.post<HrReportItem>(`/hr/reports/${id}/review`, payload).then((r) => r.data),
  curatorOverview: () => http.get<CuratorOverview>("/curator/overview").then((r) => r.data),
};

// ---------------------------------------------------------------- chat
export const chatApi = {
  rooms: () => http.get<ChatRoomsResponse>("/chat/rooms").then((r) => r.data),
  unread: () => http.get<{ count: number }>("/chat/unread").then((r) => r.data),
  contacts: (q?: string) =>
    http.get<ChatUser[]>("/chat/contacts", { params: { q: q || undefined } }).then((r) => r.data),
  openDirect: (userId: string) => http.post<{ id: number }>("/chat/direct", { user_id: userId }).then((r) => r.data),
  createGroup: (payload: { title: string; description?: string; member_ids: string[]; admins_only?: boolean }) =>
    http.post<{ id: number; added: string[] }>("/chat/groups", payload).then((r) => r.data),
  room: (id: number) => http.get<ChatRoomDetail>(`/chat/rooms/${id}`).then((r) => r.data),
  updateRoom: (id: number, payload: { title?: string; description?: string; admins_only?: boolean }) =>
    http.patch<ChatRoomDetail>(`/chat/rooms/${id}`, payload).then((r) => r.data),
  addMembers: (id: number, userIds: string[]) =>
    http.post<{ added: string[] }>(`/chat/rooms/${id}/members`, { user_ids: userIds }).then((r) => r.data),
  setMemberRole: (id: number, userId: string, role: "admin" | "member") =>
    http.patch(`/chat/rooms/${id}/members/${encodeURIComponent(userId)}`, { role }).then((r) => r.data),
  removeMember: (id: number, userId: string) =>
    http.delete(`/chat/rooms/${id}/members/${encodeURIComponent(userId)}`).then((r) => r.data),
  archive: (id: number) => http.delete(`/chat/rooms/${id}`).then((r) => r.data),
  mute: (id: number, muted: boolean) => http.post(`/chat/rooms/${id}/mute`, { muted }).then((r) => r.data),
  messages: (id: number, params: { before_id?: number; after_id?: number; limit?: number }) =>
    http
      .get<{ items: ChatMessage[]; has_more: boolean }>(`/chat/rooms/${id}/messages`, { params })
      .then((r) => r.data),
  send: (id: number, payload: { body?: string; reply_to_id?: number | null; file?: File | null }) => {
    const form = new FormData();
    if (payload.body) form.append("body", payload.body);
    if (payload.reply_to_id) form.append("reply_to_id", String(payload.reply_to_id));
    if (payload.file) form.append("file", payload.file);
    return http.post<ChatMessage>(`/chat/rooms/${id}/messages`, form, { timeout: 120000 }).then((r) => r.data);
  },
  edit: (messageId: number, body: string) =>
    http.patch<ChatMessage>(`/chat/messages/${messageId}`, { body }).then((r) => r.data),
  remove: (messageId: number) => http.delete(`/chat/messages/${messageId}`).then((r) => r.data),
  read: (id: number, lastId: number) =>
    http.post<{ last_read_id: number }>(`/chat/rooms/${id}/read`, { last_id: lastId }).then((r) => r.data),
  file: (url: string) =>
    http.get<Blob>(url.replace(/^\/api\/v1/, ""), { responseType: "blob" }).then((r) => r.data),
  /** WebSocket manzili (joriy kirish kaliti bilan) */
  socketUrl: () => {
    const base = BASE_URL.startsWith("http")
      ? BASE_URL.replace(/^http/, "ws")
      : `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}${BASE_URL}`;
    return `${base}/chat/ws?token=${encodeURIComponent(tokenStore.get() ?? "")}`;
  },
};

// ---------------------------------------------------------------- interaktiv kurslar
export const learnApi = {
  courses: () => http.get<LearnCourse[]>("/learn/courses").then((r) => r.data),
  me: () => http.get<LearnProfile>("/learn/me").then((r) => r.data),
  leaderboard: (scope: "week" | "all") =>
    http.get<LeaderRow[]>("/learn/leaderboard", { params: { scope } }).then((r) => r.data),
  lesson: (id: number) => http.get<LessonDetail>(`/learn/lessons/${id}`).then((r) => r.data),
  videoDone: (id: number) => http.post(`/learn/lessons/${id}/video`).then((r) => r.data),
  complete: (id: number, payload: { answers: Record<string, unknown>; mistakes: string[]; seconds: number }) =>
    http.post<LessonResult>(`/learn/lessons/${id}/complete`, payload).then((r) => r.data),
  startExam: (courseId: number) => http.post<ExamStart>(`/learn/courses/${courseId}/exam`).then((r) => r.data),
  final: () => http.get<FinalInfo>("/learn/final").then((r) => r.data),
  startFinal: () => http.post<ExamStart>("/learn/final/exam").then((r) => r.data),
  checkExam: (examId: number, key: string, value: unknown) =>
    http.post<ExamCheck>(`/learn/exams/${examId}/check`, { key, value }).then((r) => r.data),
  finishExam: (examId: number, answers?: Record<string, number>) =>
    http.post<ExamResult>(`/learn/exams/${examId}/finish`, { answers: answers ?? {} }).then((r) => r.data),
};

export const learnAdminApi = {
  courses: () => http.get<AdminLearnCourse[]>("/admin/learn/courses").then((r) => r.data),
  saveCourse: (id: number | null, payload: Partial<AdminLearnCourse>) =>
    (id
      ? http.put<AdminLearnCourse>(`/admin/learn/courses/${id}`, payload)
      : http.post<AdminLearnCourse>("/admin/learn/courses", payload)
    ).then((r) => r.data),
  deleteCourse: (id: number) =>
    http.delete<{ deleted: boolean; hidden: boolean }>(`/admin/learn/courses/${id}`).then((r) => r.data),
  lessons: (courseId: number) =>
    http.get<AdminLearnLesson[]>(`/admin/learn/courses/${courseId}/lessons`).then((r) => r.data),
  saveLesson: (courseId: number, id: number | null, payload: Partial<AdminLearnLesson>) =>
    (id
      ? http.put<AdminLearnLesson>(`/admin/learn/lessons/${id}`, payload)
      : http.post<AdminLearnLesson>(`/admin/learn/courses/${courseId}/lessons`, payload)
    ).then((r) => r.data),
  deleteLesson: (id: number) =>
    http.delete<{ deleted: boolean; hidden: boolean }>(`/admin/learn/lessons/${id}`).then((r) => r.data),
  reorder: (courseId: number, ids: number[]) =>
    http.post(`/admin/learn/courses/${courseId}/reorder`, { ids }).then((r) => r.data),
  validate: (exercises: unknown[]) =>
    http.post<{ ok: boolean; errors: string[] }>("/admin/learn/validate", { exercises }).then((r) => r.data),
  stats: (days: number, courseId?: number | null) =>
    http
      .get<LearnStats>("/admin/learn/stats", { params: { days, ...(courseId ? { course_id: courseId } : {}) } })
      .then((r) => r.data),
  exportStats: async (days: number, courseId?: number | null) => {
    const response = await http.get("/admin/learn/stats/export", {
      params: { days, ...(courseId ? { course_id: courseId } : {}) },
      responseType: "blob",
    });
    const url = URL.createObjectURL(response.data as Blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `interaktiv-kurslar-${new Date().toISOString().slice(0, 10)}.xlsx`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
  uploadVideo: (file: File, onProgress?: (percent: number) => void) => {
    const form = new FormData();
    form.append("file", file);
    return http
      .post<{ url: string; size: number; filename: string }>("/admin/learn/video", form, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 0,
        onUploadProgress: (event) => {
          if (onProgress && event.total) onProgress(Math.round((event.loaded / event.total) * 100));
        },
      })
      .then((r) => r.data);
  },
};
