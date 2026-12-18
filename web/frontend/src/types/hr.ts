/** Kadrlar (HR) paneli turlari. */

export type HrLevel = "head" | "hr" | "curator" | "observer";
export type HrStatus = "ok" | "warn" | "demote" | "new";
export type HrTrack = "main" | "A" | "B";
export type HrKind = "demote" | "replace" | "restore" | "appoint";
export type HrStage = "hr_review" | "head_review" | "done" | "rejected" | "cancelled";

export interface HrAccess {
  level: HrLevel;
  role: string;
  codes: string[] | null;
  regions: { code: string; name: string }[];
  can_warn: boolean;
  can_act: boolean;
  can_request: boolean;
  can_propose: boolean;
  can_review: boolean;
  can_announce: boolean;
}

export interface HrMonth {
  month: string;
  score: number;
  has_report: boolean;
  tasks: number;
  report_score?: number;
  counted?: boolean;
}

export interface HrPerson {
  user_id: string;
  full_name: string | null;
  avatar: string | null;
  phone: string | null;
  role: string;
  track: HrTrack;
  sector: string | null;
  district: string | null;
  region_name: string | null;
  unit_id: number | null;
  unit_name: string | null;
  position: string;
  rating: number;
  average: number | null;
  status: HrStatus;
  months: HrMonth[];
  current: HrMonth | null;
  joined_at: string | null;
  last_login: string | null;
  days_since_login: number | null;
  no_login: boolean;
  warnings: number;
  warning_level: number;
  last_warning_at: string | null;
  open_request: { id: number; kind: HrKind; stage: HrStage } | null;
}

export interface HrCounts {
  total: number;
  ok: number;
  warn: number;
  demote: number;
  new: number;
  no_login: number;
  main: number;
  A: number;
  B: number;
  warned: number;
  average: number | null;
  active_pct: number;
}

export interface HrPeopleResponse {
  months: string[];
  current_month: string;
  items: HrPerson[];
  summary: {
    total: HrCounts;
    regions: (HrCounts & { code: string; name: string })[];
    trend: { month: string; average: number | null; people: number }[];
  };
}

export interface HrWarning {
  id: number;
  user_id: string;
  full_name?: string;
  level: number;
  level_label: string;
  reason: string;
  issued_by: string;
  issued_by_name: string | null;
  issuer_role: string | null;
  region_name: string | null;
  created_at: string;
  acknowledged_at: string | null;
}

export interface HrSlot {
  role: string;
  sector?: string | null;
  unit_id?: number | null;
  district?: string | null;
  position?: string | null;
}

export interface HrRequest {
  id: number;
  kind: HrKind;
  kind_label: string;
  stage: HrStage;
  target_id: string;
  target_name: string;
  target_position: string | null;
  candidate_id: string | null;
  candidate_name: string | null;
  region_code: string | null;
  region_name: string | null;
  reason: string;
  slot: HrSlot | null;
  proposed_by: string;
  proposed_by_name: string | null;
  proposer_role: string | null;
  decided_by_name: string | null;
  decision_comment: string | null;
  history: { at: string; by: string; name: string | null; role: string; action: string; comment: string | null }[];
  created_at: string;
  decided_at: string | null;
}

export interface HrCandidate {
  user_id: string;
  full_name: string | null;
  avatar: string | null;
  district: string | null;
  region_name: string | null;
  rating: number;
  was_coordinator: boolean;
  sector: string | null;
}

export interface HrFrozen {
  user_id: string;
  full_name: string | null;
  district: string | null;
  region_name: string | null;
  frozen_at: string | null;
  frozen_reason: string | null;
  rating: number;
  previous_role: string | null;
  previous_position: string | null;
}

export interface HonorItem {
  user_id: string;
  full_name: string | null;
  avatar: string | null;
  region_name: string | null;
  position: string;
  unit_name: string | null;
  scope_code: string;
  scope_name: string | null;
  rank: number;
  score: number;
  note: string | null;
}

export interface HonorBoard {
  month: string | null;
  items: HonorItem[];
}

export interface HrPersonDetail {
  user_id: string;
  full_name: string | null;
  role: string;
  position: string;
  region_name: string | null;
  phone: string | null;
  telegram: string | null;
  last_login: string | null;
  joined_at: string | null;
  is_frozen: boolean;
  months: HrMonth[];
  current: HrMonth;
  warnings: HrWarning[];
  requests: HrRequest[];
}

export interface HrChange {
  id: number;
  date: string;
  kind: HrKind;
  kind_label: string;
  target_id: string;
  target_name: string;
  position: string;
  candidate_id: string | null;
  candidate_name: string | null;
  region_name: string | null;
  reason: string;
  decided_by: string | null;
}

export interface HrReportStats {
  replaced: number;
  demoted: number;
  restored: number;
  appointed: number;
  requests_created: number;
  requests_rejected: number;
  requests_open: number;
  warnings: number;
  warnings_by_level: Record<string, number>;
  warned_people: number;
  staff_total: number;
  staff_ok: number;
  staff_warn: number;
  staff_demote: number;
  staff_new: number;
}

export interface HrReportItem {
  id: number;
  user_id: string;
  author_name: string;
  author_role: string;
  scope_code: string;
  scope_name: string | null;
  month: string;
  summary: string | null;
  challenges: string | null;
  suggestions: string | null;
  attachment: string | null;
  changes: HrChange[];
  stats: HrReportStats;
  status: "submitted" | "accepted" | "returned";
  status_label: string;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  review_comment: string | null;
  created_at: string;
  updated_at: string;
}

export interface HrReportDraft {
  month: string;
  months: string[];
  scope_code: string;
  scope_name: string | null;
  changes: HrChange[];
  stats: HrReportStats;
  existing: HrReportItem | null;
}

export interface CuratorUnit {
  id: number;
  kind: "otm" | "district";
  code: string;
  name: string;
  staff: number;
  ok: number;
  warn: number;
  demote: number;
  new: number;
  active_pct: number | null;
  average: number | null;
  due: number;
  submitted: number;
  report_pct: number | null;
  current_submitted: number;
  members: number;
  chief: string | null;
  chief_id: string | null;
}

export interface CuratorOverview {
  units: CuratorUnit[];
  months: string[];
  current_month: string;
  last_month: string;
  regions: { code: string; name: string }[];
  summary: HrPeopleResponse["summary"];
  ranking: (HrPerson & { rank: number })[];
  compliance: {
    code: string;
    name: string;
    people: number;
    due: number;
    submitted: number;
    pct: number | null;
    current_submitted: number;
    current_tasks: number;
  }[];
  missing_reports: { user_id: string; full_name: string | null; position: string; region_name: string | null; track: HrTrack }[];
  events: {
    total: number;
    by_month: Record<string, number>;
    attendees: number;
    items: {
      id: number;
      title: string;
      region_name: string | null;
      starts_at: string;
      location: string | null;
      event_type: string;
      attendees: number;
      created_by: string;
    }[];
  };
  coverage: {
    code: string;
    name: string;
    members: number;
    new_members: number;
    otm_total: number;
    otm_staffed: number;
    district_total: number;
    district_staffed: number;
  }[];
  empty_units: { id: number; name: string; kind: string; region_name: string | null }[];
  mine: { warnings: number; proposals: number; proposals_done: number; proposals_open: number };
}

/* ------------------------------------------------------------------ tuzilma */
export interface HrSlotPerson {
  user_id: string;
  name: string;
  avatar: string | null;
  phone: string | null;
  position: string | null;
  average: number | null;
  current: number | null;
  status: HrStatus;
}

export interface HrSlotTarget {
  role: string;
  sector: "A" | "B" | null;
  unit_id: number | null;
  district: string;
  position: string | null;
}

export interface HrStructureSlot {
  key: string;
  title: string;
  multi: boolean;
  people: HrSlotPerson[];
  slot: HrSlotTarget;
}

export interface HrStructureUnit {
  id: number;
  name: string;
  short_name: string | null;
  slots: HrStructureSlot[];
  filled: number;
  total: number;
  people: number;
}

export interface HrStructureSector {
  sector: "A" | "B";
  title: string;
  lead: HrStructureSlot;
  units: HrStructureUnit[];
}

export interface HrStructure {
  region: { code: string; name: string };
  can_assign: boolean;
  direct: boolean;
  head: HrStructureSlot;
  apparatus: HrStructureSlot[];
  sectors: HrStructureSector[];
  stats: { slots: number; filled: number; people: number };
}

export interface HrStructureRegion {
  code: string;
  name: string;
  people: number;
  has_head: boolean;
  leads: number;
  coordinators: number;
}
