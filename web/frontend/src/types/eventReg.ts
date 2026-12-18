/** Tadbirga ro'yxatdan o'tish (volontyorlar) va bedjik. */
export type QuestionType =
  | "short"
  | "long"
  | "single"
  | "multiple"
  | "dropdown"
  | "number"
  | "date"
  | "email"
  | "phone";

export interface RegQuestion {
  id: string;
  type: QuestionType;
  label: string;
  help: string | null;
  required: boolean;
  options: string[];
}

export interface EventBrief {
  id: number;
  title: string | null;
  location: string | null;
  starts_at: string;
  ends_at: string | null;
  cover: string | null;
  /** Bedjikdagi sana: 05.11.2026 yoki 05–07.11.2026 */
  date_text: string;
}

export type ClosedReason = "closed" | "deadline" | "full" | null;

export interface RegFormPublic {
  event: EventBrief;
  exists: boolean;
  is_open: boolean;
  closed_reason: ClosedReason;
  mode: "direct" | "form";
  intro: string | null;
  deadline: string | null;
  capacity: number | null;
  spots_left: number | null;
  badge_enabled: boolean;
  questions: RegQuestion[];
}

export interface RegApplyPayload {
  /** Familiya bo'lmasa — otasining ismi majburiy */
  last_name: string | null;
  first_name: string;
  middle_name: string | null;
  phone: string;
  region_code: string;
  answers: Record<string, string | string[]>;
  consent: boolean;
}

export interface RegApplyResult {
  code: string;
  status: AppStatus;
  detail: string;
  badge_id: string | null;
}

export type AppStatus = "pending" | "approved" | "rejected";

export interface RegApplicationPublic {
  id: number;
  code: string;
  status: AppStatus;
  full_name: string;
  reject_reason: string | null;
  badge_id: string | null;
  badge_available: boolean;
  created_at: string;
  event: EventBrief;
}

/** Bedjik shabloni: buklama, yo'riqnomasiz (old+orqa bitta varaqda), ikki tomonlama */
export type BadgeLayout = "fold" | "sheet" | "duplex";

export interface RegFormSettings {
  is_open: boolean;
  mode: "direct" | "form";
  intro: string | null;
  deadline: string | null;
  capacity: number | null;
  auto_approve: boolean;
  badge_enabled: boolean;
  badge_date: string | null;
  badge_layout: BadgeLayout;
  questions: RegQuestion[];
}

export interface RegCounts {
  pending: number;
  approved: number;
  rejected: number;
  total: number;
}

export interface RegFormAdmin extends RegFormSettings {
  event: EventBrief;
  exists: boolean;
  can_edit: boolean;
  counts: RegCounts;
  effective_open: boolean;
  closed_reason: ClosedReason;
  updated_at: string | null;
}

export interface RegAnswer {
  id: string;
  label: string;
  value: string;
}

export interface RegApplicationAdmin {
  id: number;
  code: string;
  status: AppStatus;
  last_name: string | null;
  first_name: string;
  middle_name: string | null;
  /** Bedjikda yoziladigan ism */
  badge_name: string;
  phone: string;
  region_code: string | null;
  region_name: string | null;
  answers: RegAnswer[];
  reject_reason: string | null;
  badge_id: string | null;
  user_id: string | null;
  created_at: string;
  reviewed_by: string | null;
  reviewed_at: string | null;
}

export interface RegApplicationsPage {
  items: RegApplicationAdmin[];
  total: number;
  page: number;
  pages: number;
  counts: RegCounts;
}

export interface RegSummary {
  event_id: number;
  title: string | null;
  starts_at: string;
  is_published: boolean;
  has_form: boolean;
  is_open: boolean;
  effective_open: boolean;
  counts: RegCounts;
}
