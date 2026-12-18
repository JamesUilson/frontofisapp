export interface AdminUser {
  user_id: string;
  full_name: string | null;
  district: string | null;
  district_name: string | null;
  role: string;
  rating: number;
  phone: string | null;
  email: string | null;
  position: string | null;
  age: number | null;
  is_active: boolean;
  last_login: string | null;
  joined_date: string | null;
  reports_count: number;
  tasks_completed: number;
  supervised_regions: string | null;
  supervised_names: string[];
  /** Saytdagi ro'yxatda ko'rinish tartibi */
  sort_order: number;
  /** Profil surati */
  avatar: string | null;
  /** Sektor xodimi: «A» / «B», biriktirilgan OTM yoki tuman */
  sector?: string | null;
  /** Respublika yo'nalishi darajasi: «deputy» — loyiha rahbari o'rinbosari */
  sector_level?: string | null;
  unit_id?: number | null;
  unit_name?: string | null;
  /** Ro'yxatda bo'lmagani uchun qo'lda yozilgan OTM/tuman */
  unit_note?: string | null;
  is_frozen?: boolean;
  /** Saytda yashirilgan — ochiq ro'yxatlarda ko'rinmaydi, hisob ishlaydi */
  is_hidden?: boolean;
}

export interface UserPayload {
  supervised_regions?: string | null;
  sector?: string | null;
  sector_level?: string | null;
  unit_id?: number | null;
  user_id: string;
  full_name: string;
  district?: string | null;
  role?: string;
  password?: string | null;
  phone?: string | null;
  email?: string | null;
  age?: number | null;
  position?: string | null;
  organization?: string | null;
  sort_order?: number;
  avatar?: string;
  /** A'zoga tushirish sababi (foydalanuvchiga xabarda yuboriladi) */
  reason?: string | null;
}

export interface PasswordResult {
  user_id: string;
  password: string;
  detail: string;
}

export interface AdminReport {
  id: number;
  user_id: string;
  full_name: string | null;
  district: string | null;
  month_year: string;
  event_count: number;
  material_count: number;
  message_count: number;
  safety_score: number;
  description: string | null;
  challenges: string | null;
  suggestions: string | null;
  file_path: string | null;
  status: string;
  admin_comment: string | null;
  submitted_date: string;
  reviewed_at: string | null;
  rating_total: number | null;
  rating_detail: Record<string, number> | null;
}

export interface ReportReviewPayload {
  faollik: number;
  tashabbus: number;
  intizom: number;
  tasir: number;
  comment?: string | null;
}

export interface AdminTask {
  task_id: string;
  title: string;
  description: string | null;
  assigned_to: string | null;
  assigned_to_label: string | null;
  assigned_by: string | null;
  deadline: string | null;
  points: number;
  priority: string;
  status: string;
  attachment: string | null;
  task_type?: string | null;
  category?: string | null;
  is_closed?: boolean;
  quiz_id?: number | null;
  quiz_min_percent?: number | null;
  created_at: string;
  submissions_total: number;
  submissions_pending: number;
  submissions_approved: number;
  target_count: number;
}

export interface TaskPayload {
  title: string;
  description?: string | null;
  assigned_to: string;
  deadline?: string | null;
  points: number;
  priority: string;
  /** regular — oddiy topshiriq, report — oylik hisobot */
  task_type?: string;
  /** Topshirishdan oldin o'tilishi shart bo'lgan test */
  quiz_id?: number | null;
  quiz_min_percent?: number | null;
  attachment?: string | null;
  /** Mavzu bo'yicha toifa */
  category?: string;
}

export interface Submission {
  id: number;
  task_id: string;
  task_title: string | null;
  user_id: string;
  full_name: string | null;
  district: string | null;
  comment: string | null;
  file_path: string | null;
  status: string;
  score: number | null;
  /** Baho mezonlari (hisobotdagi kabi) */
  faollik: number;
  tashabbus: number;
  intizom: number;
  tasir: number;
  reviewer_comment: string | null;
  created_at: string;
}

export interface AdminCounters {
  users_total: number;
  users_active: number;
  reports_total: number;
  reports_pending: number;
  tasks_total: number;
  submissions_pending: number;
  average_rating: number;
  messages_new: number;
}

export interface NamedValue {
  label: string;
  value: number;
}

export interface AdminDashboard {
  counters: AdminCounters;
  reports_by_month: NamedValue[];
  users_by_district: NamedValue[];
  rating_distribution: NamedValue[];
  top_users: { user_id: string; full_name: string; district: string; rating: number }[];
  recent_logs: { user_id: string; action: string; details: string; timestamp: string }[];
}

export interface LogItem {
  id: number;
  user_id: string | null;
  full_name: string | null;
  role?: string | null;
  action: string | null;
  details: string | null;
  ip_address: string | null;
  timestamp: string;
  /** info | warning | danger */
  level: "info" | "warning" | "danger";
  device?: string | null;
  user_agent?: string | null;
  country?: string | null;
  city?: string | null;
  /** Qaysi API orqali: «POST /api/v1/auth/login» */
  endpoint?: string | null;
}

/** API so'rovi jurnali */
export interface RequestLogItem {
  id: number;
  timestamp: string;
  method: string;
  path: string;
  query: string | null;
  status: number;
  duration_ms: number;
  user_id: string | null;
  full_name: string | null;
  role: string | null;
  ip_address: string | null;
  device: string | null;
  user_agent: string | null;
  country: string | null;
  city: string | null;
  error: string | null;
}

export interface CountItem {
  label: string;
  value: number;
  extra?: string | null;
}

export interface LogStats {
  hours: number;
  requests: number;
  ok: number;
  client_errors: number;
  server_errors: number;
  rate_limited: number;
  unauthorized: number;
  forbidden: number;
  not_found: number;
  failed_logins: number;
  logins: number;
  slow: number;
  avg_ms: number;
  top_errors: CountItem[];
  suspicious_ips: CountItem[];
  hourly: { hour: string; ok: number; client: number; server: number }[];
}

export interface SystemStatus {
  server: {
    python: string;
    platform: string;
    workers: string | null;
    pid: number;
    uptime_seconds: number;
    time_utc: string;
    disk: { free_gb: number; total_gb: number } | null;
  };
  database: {
    dialect: string;
    version: string | null;
    size: string | null;
    connections: number | null;
    tables: { name: string; rows: number | null }[];
  };
  users: {
    total: number;
    active: number;
    locked: number;
    active_sessions: number | null;
    by_role: { role: string; count: number }[];
  };
  config: Record<string, unknown>;
  secrets: Record<string, boolean>;
  warnings: string[];
  site_settings: { key: string; group: string; value: string; updated_at: string | null }[];
}

export interface ImportResult {
  created_count: number;
  skipped_count: number;
  created: { user_id: string; full_name: string; password: string }[];
  skipped: { row: number; reason: string }[];
  detail: string;
}

export interface AdminNewsItem {
  id: number;
  slug: string;
  category: string;
  title_uz: string;
  title_ru: string | null;
  title_en: string | null;
  cover_image: string | null;
  is_published: boolean;
  is_featured: boolean;
  views: number;
  published_at: string;
}

export interface NewsPayload {
  slug?: string | null;
  category: string;
  title_uz: string;
  title_ru?: string | null;
  title_en?: string | null;
  excerpt_uz?: string | null;
  excerpt_ru?: string | null;
  excerpt_en?: string | null;
  body_uz?: string | null;
  body_ru?: string | null;
  body_en?: string | null;
  cover_image?: string | null;
  is_published: boolean;
  is_featured: boolean;
}

export interface AnnouncementPayload {
  id?: number;
  title_uz: string;
  title_ru?: string | null;
  title_en?: string | null;
  body_uz?: string | null;
  body_ru?: string | null;
  body_en?: string | null;
  type: string;
  audience: string;
  is_active: boolean;
}

// ------------------------------------------------------------------ analitika
export interface Kpi {
  key: string;
  label: string;
  value: number;
  previous: number;
  change_percent: number;
  unit: string | null;
  trend: number[];
}

export interface AnalyticsPoint {
  label: string;
  value: number;
}

export interface SeriesPoint {
  label: string;
  reports: number;
  submissions: number;
  logins: number;
  new_users: number;
}

export interface HeatCell {
  day: number;
  hour: number;
  value: number;
}

export interface PerformerRow {
  user_id: string;
  full_name: string | null;
  district: string | null;
  rating: number;
  reports: number;
  tasks: number;
  overdue: number;
  last_login: string | null;
  reason: string | null;
  /** Topshirilmagan oylar — admin ular uchun hisobot kiritishi mumkin */
  missed_months: string[];
}

export interface DistrictRow {
  code: string;
  name: string;
  users: number;
  active_users: number;
  avg_rating: number;
  reports_total: number;
  reports_approved: number;
  approval_rate: number;
  tasks_completed: number;
  submissions_pending: number;
  activity_index: number;
  rank: number;
}

export interface RadarAxis {
  label: string;
  current: number;
  previous: number;
}

export interface ActivityEvent {
  action: string;
  details: string | null;
  user: string | null;
  timestamp: string;
}

export interface AnalyticsOverview {
  scope: "global" | "district";
  scope_label: string;
  kpis: Kpi[];
  series: SeriesPoint[];
  report_status: AnalyticsPoint[];
  task_status: AnalyticsPoint[];
  rating_distribution: AnalyticsPoint[];
  funnel: AnalyticsPoint[];
  heatmap: HeatCell[];
  top_performers: PerformerRow[];
  needs_attention: PerformerRow[];
  districts: DistrictRow[];
  composite_index: number;
  composite_change: number;
  radar: RadarAxis[];
  activity: ActivityEvent[];
}

export interface UserAnalytics {
  user_id: string;
  full_name: string | null;
  district: string | null;
  rating: number;
  rank: number;
  rank_total: number;
  reports_total: number;
  reports_approved: number;
  average_score: number;
  tasks_total: number;
  tasks_approved: number;
  overdue: number;
  on_time_rate: number;
  last_login: string | null;
  rating_trend: AnalyticsPoint[];
  activity_trend: AnalyticsPoint[];
  score_breakdown: AnalyticsPoint[];
  recent: { type: string; title: string; status: string; date: string }[];
}

export interface ContactMessageRow {
  id: number;
  ticket: string;
  member_id: number | null;
  member_name: string | null;
  assigned_to: string | null;
  /** Murojaat biriktirilgan koordinatorning ismi */
  assigned_name: string | null;
  answered_by: string | null;
  /** Javob yozgan xodimning ismi */
  answered_name: string | null;
  due_at: string | null;
  days_left: number | null;
  is_overdue: boolean;
  answered_at: string | null;
  full_name: string;
  phone: string | null;
  email: string | null;
  region_code: string | null;
  subject: string;
  message: string;
  status: string;
  answer: string | null;
  created_at: string;
}

/** Tasdiqlanishi kutilayotgan a'zo (Telegram orqali ro'yxatdan o'tgan). */
export interface PendingMember {
  user_id: string;
  full_name: string | null;
  district: string | null;
  region_name: string | null;
  phone: string | null;
  telegram_id: number | null;
  joined_date: string | null;
  mentor_id: string | null;
  /** Ro'yxatdan o'tishda tanlangan yo'nalish va OTM/tuman */
  sector?: string | null;
  unit_name?: string | null;
  /** Ro'yxatda bo'lmagani uchun qo'lda yozilgan OTM/tuman */
  unit_note?: string | null;
}

/** Rotatsiya jadvalidagi bir oy. */
export interface RotationMonth {
  month: string;
  has_report: boolean;
  report_score: number;
  tasks: number;
  task_score: number;
  score: number;
}

/** Koordinatorning 2 oylik natijasi va tavsiya. */
export interface RotationRow {
  user_id: string;
  full_name: string | null;
  district: string | null;
  rating: number;
  average: number;
  months: RotationMonth[];
  status: "ok" | "warn" | "demote";
  candidate: { user_id: string; full_name: string | null; rating: number } | null;
}

/** Muzlatilgan (rotatsiyada tushirilgan) hisob. */
export interface FrozenUser {
  user_id: string;
  full_name: string | null;
  district: string | null;
  frozen_at: string | null;
  frozen_reason: string | null;
  rating: number;
}

// --------------------------------------------------- nazorat organi paneli
export interface AgencyKpi {
  key: string;
  label: string;
  value: number;
  unit: string | null;
  hint: string | null;
}

export interface AgencyRegionRow {
  code: string;
  name: string;
  coordinators: number;
  members: number;
  reports: number;
  events: number;
  participants: number;
  messages: number;
  certificates: number;
  avg_rating: number;
}

export interface AgencyDirectionRow {
  slug: string;
  title: string;
  color: string | null;
  quizzes: number;
  attempts: number;
  passed: number;
  certificates: number;
  pass_rate: number;
}

export interface AgencyMonthRow {
  month: string;
  reports: number;
  events: number;
  participants: number;
  materials: number;
  messages: number;
}

export interface AgencyOverview {
  generated_at: string;
  kpis: AgencyKpi[];
  regions: AgencyRegionRow[];
  directions: AgencyDirectionRow[];
  months: AgencyMonthRow[];
}

export interface AgencyReportRow {
  id: number;
  user_id: string;
  full_name: string | null;
  region: string | null;
  month_year: string;
  event_count: number;
  material_count: number;
  message_count: number;
  safety_score: number;
  status: string;
  description: string | null;
  file_path: string | null;
  submitted_date: string | null;
  rating_total: number | null;
}

export interface AgencyStatus {
  month: string;
  regions: { code: string; name: string; total: number; submitted: number; percent: number }[];
  total: number;
  submitted: number;
  approved: number;
}

export interface AgencyCoordinatorRow {
  user_id: string;
  full_name: string | null;
  region: string | null;
  role: string;
  rating: number;
  reports: number;
  tasks_done: number;
  certificates: number;
  last_login: string | null;
  missed_months: number;
}

export interface AgencyMessagesSummary {
  total: number;
  answered: number;
  overdue: number;
  answer_rate: number;
  by_status: { label: string; value: number }[];
  by_region: { code: string; name: string; value: number }[];
}

export interface AgencyEventRow {
  code: string;
  title: string;
  region: string | null;
  event_type: string;
  starts_at: string;
  participants: number;
  certificates: number;
}

/** Bosh administrator nazorat organiga topshirgan oylik hisobot. */
export interface AgencyMonthlyReport {
  id: number;
  month: string;
  title: string;
  summary: string | null;
  file_path: string | null;
  status: "sent" | "accepted" | "returned" | string;
  agency_note: string | null;
  sent_by: string;
  sent_by_name: string | null;
  sent_at: string;
  reviewed_at: string | null;
  snapshot: Record<string, unknown> | null;
}

/** Hisobot yuborishdan oldin ko'rsatiladigan tayyor raqamlar. */
export interface AgencyReportDraft {
  month: string;
  reports: number;
  reports_expected: number;
  reports_percent: number;
  events: number;
  participants: number;
  materials: number;
  quiz_attempts: number;
  certificates: number;
  messages: number;
  answered: number;
  regions: { code: string; name: string; total: number; submitted: number; percent: number }[];
}

/** «Oyning eng faol koordinatorlari» shabloni uchun reyting qatori. */
export interface TopCoordinator {
  user_id: string;
  full_name: string;
  region_code: string | null;
  region: string | null;
  photo_url: string | null;
  month_points: number;
  report_score: number | null;
  report_done: boolean;
  rating: number;
  rank: number;
}

/** «Oyning eng faol koordinatori» sertifikati */
export interface TopAwardItem {
  id: number;
  month: string;
  month_label: string;
  user_id: string;
  rank: number;
  code: string;
  full_name: string | null;
  region: string | null;
  created_at: string;
  seen: boolean;
  /** E'lon paytidagi sertifikat matnlari */
  template?: import("@/lib/awardCertificate").AwardTemplate | null;
}

/** «Oy faoli» nishoni (kabinet) */
export interface MyMerit {
  count: number;
  crowned: boolean;
  latest_month: string | null;
  latest_month_label: string | null;
  months: { month: string; label: string }[];
}

export interface AnnouncedTop {
  month: string;
  announced_at: string | null;
  items: TopAwardItem[];
}

export interface TopCoordinatorsResponse {
  month: string;
  month_label: string;
  items: TopCoordinator[];
  candidates: TopCoordinator[];
  missing_photos: number;
}
