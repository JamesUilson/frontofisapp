export type Lang = "uz" | "ru" | "en";

export interface MenuNode {
  id: number;
  title: string | null;
  url: string;
  icon: string | null;
  open_in_new_tab: boolean;
  children: MenuNode[];
}

export interface NewsItem {
  id: number;
  slug: string;
  category: string;
  title: string | null;
  excerpt: string | null;
  cover_image: string | null;
  published_at: string;
  views: number;
  likes: number;
  is_featured: boolean;
  has_file: boolean;
}

export interface NewsDetail extends NewsItem {
  body: string | null;
  gallery: string[];
  video_url: string | null;
  tags: string[];
  file_path: string | null;
  file_name: string | null;
}

export interface Slide {
  id: number;
  title: string | null;
  subtitle: string | null;
  image: string | null;
  link: string | null;
  button_text: string | null;
}

export interface Announcement {
  id: number;
  title: string | null;
  body: string | null;
  type: "info" | "warning" | "urgent" | string;
  file_path: string | null;
  created_at: string;
}

export interface SiteStat {
  key: string;
  label: string | null;
  value: string;
  suffix: string | null;
  icon: string | null;
}

export interface UsefulLink {
  id: number;
  title: string;
  url: string;
  image: string | null;
}

export interface Office {
  id: number;
  name: string | null;
  region_code: string;
  region_name: string | null;
  district: string | null;
  address: string | null;
  phone: string | null;
  email: string | null;
  head_name: string | null;
  lat: number | null;
  lng: number | null;
}

export interface Landing {
  settings: Record<string, string | null>;
  menu: MenuNode[];
  slides: Slide[];
  featured_news: NewsItem[];
  latest_news: NewsItem[];
  events: NewsItem[];
  announcements: Announcement[];
  stats: SiteStat[];
  links: UsefulLink[];
  offices_count: number;
  members_count: number;
  leadership: {
    id: number;
    full_name: string;
    photo: string | null;
    position: string | null;
    region_code: string | null;
  }[];
  articles: {
    id: number;
    slug: string;
    title: string | null;
    excerpt: string | null;
    cover_image: string | null;
    published_at: string | null;
    author_name: string | null;
    author_photo: string | null;
  }[];
  upcoming_events: {
    id: number;
    title: string | null;
    description: string | null;
    location: string | null;
    starts_at: string | null;
    event_type: string;
  }[];
  region_map: { code: string; name: string; members: number; employees: number; offices: number }[];
}

export interface Paged<T> {
  items: T[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
}

export interface Region {
  code: string;
  name: string;
}

export interface AuthUser {
  user_id: string;
  full_name: string | null;
  district: string | null;
  region_code: string | null;
  role: "user" | "admin" | "debugger" | string;
  rating: number;
  phone: string | null;
  email: string | null;
  position: string | null;
  organization: string | null;
  telegram: string | null;
  avatar: string | null;
  age: number | null;
  is_active: boolean;
  must_change_password: boolean;
  joined_date: string | null;
  last_login: string | null;
  /** pending — a'zolik arizasi ko'rib chiqilmoqda */
  approval_status?: "pending" | "approved" | "rejected" | string;
  /** Respublika koordinatoriga biriktirilgan hudud kodlari: «03,05,11» */
  supervised_regions?: string | null;
  /** Sektor (A/B); respublika koordinatorida — yo'nalish */
  sector?: string | null;
  /** Bosh administrator shu foydalanuvchi nomidan kirgan bo'lsa — uning ID si */
  impersonated_by?: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: AuthUser;
}

export interface ApiError {
  detail: string;
  errors?: { field: string; message: string }[];
}

// ---------------------------------------------------------------- sayt kontenti
export interface DocumentItem {
  id: number;
  doc_type: string;
  number: string | null;
  adopted_date: string | null;
  title: string | null;
  description: string | null;
  file_path: string | null;
  external_url: string | null;
  /** Flayer muqovasi — kartada ko'rsatiladi */
  cover_image: string | null;
}

export interface MediaItem {
  id: number;
  kind: "photo" | "video";
  title: string | null;
  cover: string | null;
  images: string[];
  video_url: string | null;
  published_at: string;
  views: number;
}

export interface FaqItem {
  id: number;
  category: string;
  question: string | null;
  answer: string | null;
}

export interface MemberItem {
  id: number;
  full_name: string;
  photo: string | null;
  position: string | null;
  bio: string | null;
  region_code: string | null;
  region_name: string | null;
  committee: string | null;
  faction: string | null;
  group_type: string;
  email: string | null;
  phone: string | null;
  telegram: string | null;
  reception_hours: string | null;
  phone_visible: boolean;
  phone_public: boolean;
  articles_count: number;
  /** Respublika koordinatori mas'ul bo'lgan hududlar */
  supervised?: string[];
}

export interface CoordinatorItem {
  rank: number;
  user_id: string;
  full_name: string;
  position: string | null;
  avatar: string | null;
  region_code: string | null;
  region_name: string | null;
  rating: number;
  level: "low" | "average" | "good" | "excellent";
  reports_count: number;
  tasks_completed: number;
  award_count?: number;
  crowned?: boolean;
}

export interface EventItem {
  id: number;
  title: string | null;
  description: string | null;
  location: string | null;
  starts_at: string;
  ends_at: string | null;
  cover: string | null;
  region_code: string | null;
  event_type: string;
  /** Volontyor sifatida ro'yxatdan o'tish ochiqmi */
  registration_open?: boolean;
}

export interface ArticleItem {
  id: number;
  slug: string;
  title: string | null;
  excerpt: string | null;
  cover_image: string | null;
  published_at: string;
  views: number;
  likes: number;
  has_file: boolean;
  author_name: string | null;
  author_photo: string | null;
  author_position: string | null;
}

export interface RegionMapItem {
  code: string;
  name: string;
  members: number;
  offices: number;
  employees: number;
}


export interface PromoItem {
  id: number;
  title: string | null;
  body: string | null;
  image: string | null;
  button_text: string | null;
  button_url: string | null;
  frequency_days: number;
  delay_seconds: number;
}

// ----------------------------------------------------- tadbir davomati (QR)
export interface AttendanceEvent {
  id: number;
  code: string;
  title: string;
  description: string | null;
  location: string | null;
  region_code: string | null;
  region_name: string | null;
  created_by: string;
  created_by_name: string | null;
  starts_at: string;
  ends_at: string | null;
  points: number;
  is_open: boolean;
  event_type: string;
  checked_in: number;
  total_expected: number;
  my_status: string | null;
  /** upcoming — hali boshlanmadi, open — davomat ochiq, closed — vaqti tugagan */
  time_state: "upcoming" | "open" | "closed";
  time_note: string | null;
}

export interface QrPayload {
  code: string;
  token: string;
  payload: string;
  expires_in: number;
  checked_in: number;
}

export interface AttendanceRecord {
  id: number;
  user_id: string;
  full_name: string | null;
  check_in_at: string | null;
  check_out_at: string | null;
  method: string;
  status: "present" | "late" | "absent" | "excused";
  points_awarded: number;
  note: string | null;
}

export interface TeamMember {
  user_id: string;
  full_name: string | null;
  phone: string | null;
  email: string | null;
  age: number | null;
  position: string | null;
  district: string | null;
  district_name: string | null;
  mentor_id: string | null;
  mentor_name: string | null;
  rating: number;
  is_active: boolean;
  last_login: string | null;
  events_attended: number;
  joined_date: string | null;
}

/** «Faol seanslar» — bitta kirish (qurilma) */
export interface SessionItem {
  id: number;
  current: boolean;
  browser: string | null;
  os: string | null;
  model: string | null;
  kind: "desktop" | "mobile" | "tablet" | "unknown";
  method: "password" | "telegram" | null;
  ip: string | null;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
}

export interface SessionsResponse {
  items: SessionItem[];
  /** Joriy token seansga bog'langanmi (eski token bo'lsa — false) */
  current_known: boolean;
}
