export type ReportStatus = "pending" | "approved" | "rejected" | "revision";
export type TaskStatus = "pending" | "in_progress" | "submitted" | "approved" | "rejected";
export type RatingLevel = "low" | "average" | "good" | "excellent";

export interface ReportRating {
  faollik: number;
  tashabbus: number;
  intizom: number;
  tasir: number;
  total: number;
  admin_comment: string | null;
  rated_date: string | null;
}

export interface Report {
  id: number;
  user_id: string;
  month_year: string;
  event_count: number;
  material_count: number;
  message_count: number;
  safety_score: number;
  description: string | null;
  challenges: string | null;
  suggestions: string | null;
  file_path: string | null;
  status: ReportStatus;
  admin_comment: string | null;
  submitted_date: string;
  reviewed_at: string | null;
  rating: ReportRating | null;
}

export interface ReportPayload {
  month_year: string;
  event_count: number;
  material_count: number;
  message_count: number;
  safety_score: number;
  description?: string | null;
  challenges?: string | null;
  suggestions?: string | null;
  file_path?: string | null;
}

export interface ReportStats {
  total: number;
  pending: number;
  approved: number;
  rejected: number;
  revision: number;
  total_events: number;
  total_materials: number;
  total_messages: number;
  average_score: number;
  /** Muddati o'tib ketgan, topshirilmagan oylar */
  missed_months: string[];
  /** Joriy oy hisoboti uchun oxirgi muddat */
  next_deadline: string | null;
}

export interface Task {
  task_id: string;
  title: string;
  description: string | null;
  assigned_by: string | null;
  assigned_by_name: string | null;
  deadline: string | null;
  points: number;
  task_type: string;
  priority: "low" | "medium" | "high" | "urgent";
  attachment: string | null;
  created_at: string;
  my_status: TaskStatus;
  my_progress: number;
  my_score: number | null;
  /** Baho mezonlari bo'yicha tafsilot */
  my_score_detail: Record<string, number> | null;
  /** Test sharti */
  quiz_id: number | null;
  quiz_title: string | null;
  quiz_min_percent: number | null;
  quiz_passed: boolean;
  quiz_best_percent: number | null;
  my_comment: string | null;
  my_file: string | null;
  reviewer_comment: string | null;
  submitted_at: string | null;
  is_overdue: boolean;
  /** Muddat tugagan — javob qabul qilinmaydi */
  is_closed?: boolean;
  /** Mavzu bo'yicha toifa */
  category?: string;
  days_left: number | null;
}

export interface TaskStats {
  total: number;
  pending: number;
  in_progress: number;
  submitted: number;
  approved: number;
  overdue: number;
  points_earned: number;
}

export interface TrendPoint {
  label: string;
  value: number;
}

export interface DashboardCounters {
  rating: number;
  rating_level: RatingLevel;
  rank: number;
  rank_total: number;
  reports_total: number;
  reports_pending: number;
  reports_approved: number;
  tasks_active: number;
  tasks_overdue: number;
  tasks_completed: number;
  unread_notifications: number;
  /** «Oy faoli» nishonlari soni */
  award_count?: number;
  /** Oxirgi e'lon qilingan oy g'olibi — toj */
  crowned?: boolean;
}

export interface ActivityItem {
  type: "report" | "task" | "rating";
  title: string;
  subtitle: string | null;
  status: string | null;
  date: string;
}

export interface DeadlineItem {
  task_id: string;
  title: string;
  deadline: string;
  days_left: number;
  priority: string;
}

export interface RepublicRegion {
  code: string;
  name: string;
  staff: number;
  avg_rating: number;
  reports_pending: number;
  reports_total: number;
  submissions_pending: number;
}

export interface RepublicScorecard {
  is_republic: boolean;
  score: number;
  level: "low" | "average" | "good" | "excellent";
  regions_avg: number;
  timeliness: number;
  review: number;
  tasks: number;
  weights: Record<string, number>;
  staff_count: number;
  reports_total: number;
  regions: RepublicRegion[];
  pending_reports: number;
  pending_submissions: number;
}

export interface Dashboard {
  counters: DashboardCounters;
  rating_trend: TrendPoint[];
  reports_trend: TrendPoint[];
  recent_activity: ActivityItem[];
  upcoming_deadlines: DeadlineItem[];
}

export interface RatingHistoryItem {
  old_rating: number;
  new_rating: number;
  change: number;
  points: number;
  source_type: string;
  reason: string | null;
  created_at: string;
  /** Ball qaysi oyga tegishli («2026-09») */
  period?: string | null;
}

export interface LeaderboardItem {
  rank: number;
  user_id: string;
  full_name: string | null;
  district: string | null;
  rating: number;
  tasks_completed: number;
  reports_submitted: number;
  is_me: boolean;
  award_count?: number;
  crowned?: boolean;
}

export interface RatingOverview {
  rating: number;
  level: RatingLevel;
  rank: number;
  rank_total: number;
  district_rank: number;
  district_total: number;
  next_level_at: number | null;
  progress_percent: number;
  history: RatingHistoryItem[];
  trend: TrendPoint[];
  leaderboard: LeaderboardItem[];
  breakdown: Record<string, number>;
  /** Hozirgi yuqori chegara — hisobot va topshiriqlar bilan ochiladi */
  cap: number;
  cap_hint: string | null;
  cap_report_bonus: number;
  cap_task_bonus: number;
}

export interface AppNotification {
  id: number;
  title: string;
  body: string | null;
  type: string;
  link: string | null;
  is_read: boolean;
  created_at: string;
}

export interface UploadResult {
  filename: string;
  url: string;
  size: number;
}

// ------------------------------------------- guvohnoma va sertifikatlar (bot)
export interface MembershipCard {
  card_id: string;
  /** Guvohnomadagi ID: hudud kodi + login */
  number?: string | null;
  serial: string | null;
  last_name: string | null;
  first_name: string | null;
  middle_name: string | null;
  full_name: string | null;
  region: string | null;
  region_code: string | null;
  position: string | null;
  phone: string | null;
  issued_date: string | null;
  expires_date: string | null;
  front_url: string;
  back_url: string;
  /** Imzolangan ochiq tekshiruv kodi */
  verify_code?: string | null;
}

export interface BotCertificate {
  kind: "test" | "volunteer";
  code: string;
  title: string | null;
  score: number | null;
  total: number | null;
  percent: number | null;
  issued_at: string | null;
}

export interface BotProfile {
  linked: boolean;
  telegram_id: number | null;
  bot_name: string | null;
  card: MembershipCard | null;
  certificates: BotCertificate[];
  attempts: number;
  front_member: Record<string, unknown> | null;
  data_available: boolean;
  /** 3×4 rasm yuklanganmi — guvohnoma rasmi shunga bog'liq */
  has_photo: boolean;
  /** Rotatsiyada tushirilgan hisob */
  frozen: boolean;
}

export interface VerifyResult {
  valid: boolean;
  kind: "card" | "test" | "volunteer" | "event" | null;
  /** Ma'lumot manbasi: sayt yoki bot */
  source: "site" | "bot" | null;
  code: string | null;
  /** Sertifikat rasmi (bo'lsa) */
  image_url: string | null;
  note: string | null;
  full_name: string | null;
  title: string | null;
  region: string | null;
  position: string | null;
  card_id: string | null;
  serial: string | null;
  issued_date: string | null;
  expires_date: string | null;
  score: number | null;
  total: number | null;
  percent: number | null;
  issued_at: string | null;
  /** Imzosiz kod bilan tekshirilgan — ma'lumot qisqartirilgan */
  limited?: boolean;
}

// ------------------------------------------------- 3×4 rasm va sertifikatlar
export interface PhotoInfo {
  url: string | null;
  sample_url: string;
  requirements: string[];
  updated_at: string | null;
  on_card: boolean;
}

export interface CertificateRequestItem {
  id: number;
  event_code: string;
  template_id: number | null;
  template_name: string | null;
  event_title: string | null;
  requested_by: string;
  requester_name: string | null;
  region_code: string | null;
  region_name: string | null;
  comment: string | null;
  status: "pending" | "approved" | "rejected";
  decided_by: string | null;
  decision_note: string | null;
  decided_at: string | null;
  created_at: string;
  participants: number;
}

export interface EventCertificate {
  code: string;
  event_title: string;
  issued_at: string | null;
  image_url: string;
}

export interface CertificateTemplate {
  id: number;
  name: string;
  kind: "event" | "volunteer" | "test" | "other";
  source: "site" | "bot";
  description: string | null;
  created_by: string | null;
  created_at: string;
  preview_url: string;
  used_by_events: number;
}

export interface BotOverview {
  available: boolean;
  users: number;
  front_members: number;
  attempts: number;
  certificates: number;
  cards: number;
  volunteer_certs: number;
  volunteer_events: Array<{
    id: number;
    title: string;
    event_code: string | null;
    created_at: string | null;
    participants: number;
    certificates: number;
  }>;
  tests: Array<{
    id: number;
    title: string;
    is_active: number;
    attempts: number;
    certificates: number;
  }>;
}

export interface EventParticipant {
  user_id: string;
  full_name: string | null;
  role: string;
  district: string | null;
  status: "present" | "late" | "absent" | "excused" | null;
  method: string | null;
  check_in_at: string | null;
  cert_code: string | null;
}


// ---------------------------------------------- sertifikatlar (sayt + bot)
export interface CertificateInfo {
  code: string;
  kind: "event" | "test" | "volunteer";
  source: "site" | "bot";
  full_name: string | null;
  title: string | null;
  date_text: string | null;
  issued_at: string | null;
  score: number | null;
  total: number | null;
  percent: number | null;
  image_url: string;
  verify_url: string;
}

export interface MyCertificate {
  code: string;
  kind: "event" | "test" | "volunteer";
  title: string | null;
  issued_at: string | null;
  score: number | null;
  total: number | null;
  percent: number | null;
  image_url: string;
  verify_url: string;
}

/** Sertifikat shablonidagi bitta maydon */
export interface LayoutField {
  enabled?: boolean;
  x?: number;
  y?: number;
  size?: number;
  width?: number;
  color?: string;
  font?: "bold" | "regular";
  align?: "left" | "center" | "right";
  prefix?: string;
  suffix?: string;
  font_file?: string;
  shadow?: boolean;
  uppercase?: boolean;
  caption?: string;
  caption_size?: number;
  caption_color?: string;
  /** Doimiy yozuv matni (note / hint maydonlari) */
  text?: string;
  /** Ko'p rangli gradient (masalan oltin ism) */
  gradient?: string[];
  /** Yumshoq soya (0 — oddiy soya) */
  shadow_blur?: number;
  shadow_offset?: number;
  shadow_opacity?: number;
  /** Asosiy shriftda yo'q harflar (kirill) uchun */
  fallback_font_file?: string;
}

export interface FontOption {
  file: string;
  label: string;
  cyrillic: boolean;
  url: string;
}

export interface TemplateLayout {
  template_id: number;
  name: string;
  kind: string;
  source: string;
  image_url: string;
  width: number;
  height: number;
  layout: CertificateLayout;
  default: CertificateLayout;
  custom: boolean;
  fonts: FontOption[];
}

export interface CertificateLayout {
  name: LayoutField;
  title: LayoutField;
  date: LayoutField;
  code: LayoutField;
  qr: LayoutField;
  [key: string]: LayoutField;
}


/** Kabinetdagi murojaat (koordinatorga yuborilgan) */
export interface MyMessage {
  id: number;
  ticket: string;
  full_name: string;
  phone: string | null;
  email: string | null;
  subject: string;
  message: string;
  status: string;
  answer: string | null;
  answered_at: string | null;
  answered_by: string | null;
  created_at: string;
  due_at: string | null;
  days_left: number | null;
  is_overdue: boolean;
}

/** Tadbir kodi bilan qatnashish natijasi */
export interface JoinResult {
  ok: boolean;
  detail: string;
  event_title: string | null;
  cert_code: string | null;
  image_url: string | null;
  source: "site" | "bot" | null;
}

/** Blanka sarlavhasidagi rekvizitlar. */
export interface DocumentLetterhead {
  org_top: string;
  org_main: string;
  address: string;
  phone: string;
  email: string;
  website: string;
}

/** Rasmiy hujjat (ariza yoki hisobot blankasi). */
export interface OfficialDocument {
  letterhead: DocumentLetterhead;
  /** HR arizasi (kind=kadr) — tuzilgan mazmun */
  content?: KadrContent | null;
  id: number;
  kind: string;
  subject: string;
  body: string | null;
  recipient: string | null;
  file_path: string | null;
  report_id: number | null;
  status: "pending" | "approved" | "rejected" | string;
  decision_note: string | null;
  doc_number: string | null;
  verify_code: string | null;
  signed_name: string | null;
  signed_position: string | null;
  signed_phone: string | null;
  signed_at: string | null;
  created_at: string;
  author_id: string;
  author_name: string | null;
  author_position: string | null;
  author_region: string | null;
  author_phone: string | null;
  executor_name: string | null;
  executor_phone: string | null;
}

/** Yangi ariza uchun forma. */
export interface ApplicationPayload {
  kind?: string;
  subject: string;
  body?: string | null;
  recipient?: string | null;
  file_path?: string | null;
  report_id?: number | null;
}

/** HR arizasi (kadr taklifi) — blanka mazmuni */
export interface KadrPerson {
  user_id?: string | null;
  name: string;
}
export interface KadrRegion {
  code: string;
  name: string;
  demote: KadrPerson[];
  promote: KadrPerson[];
  note?: string | null;
}
export interface KadrContent {
  recipient: string;
  intro: string;
  promote_intro?: string | null;
  closing?: string | null;
  attachment?: string | null;
  signer_position: string;
  signer_name: string;
  regions: KadrRegion[];
}
export interface HrProposal {
  id: number;
  user_id: string;
  author_name: string;
  author_role: string;
  month: string;
  scope_codes: string[];
  content: KadrContent;
  status: "pending" | "approved" | "returned";
  status_label: string;
  reviewer_role: string;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  review_comment: string | null;
  doc_number: string | null;
  verify_code: string | null;
  created_at: string;
  updated_at: string;
}
export interface HrProposalDraft {
  month: string;
  letterhead: DocumentLetterhead;
  content: KadrContent;
  people: Record<
    string,
    {
      coordinators: { user_id: string; name: string; position: string; average: number | null; current: number | null; status: string }[];
      members: { user_id: string; name: string; rating: number; was_coordinator: boolean }[];
    }
  >;
  reviewer_role: string;
  reviewer_name: string | null;
}
