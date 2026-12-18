/** Sektor A (OTMlar) va Sektor B (tumanlar), davriy hisobotlar. */

export type SectorLetter = "A" | "B";
export type UnitKind = "otm" | "district";

export interface UnitStat {
  id: number;
  name: string;
  short_name: string | null;
  covered: boolean;
  reports: number;
  tasks_done: number;
}

export interface SectorBlock {
  kind: UnitKind;
  total: number;
  covered: number;
  coverage: number;
  reports: number;
  tasks_done: number;
  has_lead: boolean;
  items: UnitStat[];
}

export interface RegionSectors {
  code: string;
  name: string;
  otm: SectorBlock;
  district: SectorBlock;
}

/** Tumanlar xaritasi: tuman shakli va Sektor B koordinatorlari */
export interface MapPerson {
  full_name: string;
  position: string | null;
  avatar: string | null;
  is_chief: boolean;
}

export interface MapDistrict {
  /** «u<id>» — bazadagi tuman, «s<n>» — faqat xaritadagi shakl */
  key: string;
  unit_id: number | null;
  name: string;
  /** SVG yo'li; null — tuman xaritada yo'q (faqat ro'yxatda) */
  path: string | null;
  chief: MapPerson | null;
  members: MapPerson[];
}

export interface RegionDistrictMap {
  code: string;
  name: string;
  view_box: string | null;
  districts: MapDistrict[];
}

export interface RegionSectorSummary {
  code: string;
  name: string;
  otm_total: number;
  otm_covered: number;
  district_total: number;
  district_covered: number;
}

export interface SectorOverview {
  otm_total: number;
  otm_covered: number;
  district_total: number;
  district_covered: number;
  regions: RegionSectorSummary[];
}

export interface SectorUnitRow {
  id: number;
  kind: UnitKind;
  region_code: string;
  region_name: string | null;
  name_uz: string;
  name_ru: string | null;
  name_en: string | null;
  short_name: string | null;
  sort_order: number;
  is_active: boolean;
  coordinator_id: string | null;
  coordinator_name: string | null;
  /** Biriktirilgan barcha odamlar — koordinatorlar va a'zolar */
  people?: UnitPerson[];
  coordinators_count?: number;
  members_count?: number;
}

export interface UnitPerson {
  user_id: string;
  full_name: string | null;
  role: string;
  phone: string | null;
  approval_status: string | null;
}

export interface UnlistedGroup {
  name: string;
  count: number;
  people: UnitPerson[];
}

export interface SectorUnitPayload {
  kind: UnitKind;
  region_code: string;
  name_uz: string;
  name_ru?: string | null;
  name_en?: string | null;
  short_name?: string | null;
  sort_order?: number;
  is_active?: boolean;
}

export interface TeamMember {
  user_id: string;
  full_name: string | null;
  phone: string | null;
  role: string;
  /** Rahbar kiritgan lavozim */
  position: string | null;
  /** Guvohnomadagi to'liq lavozim */
  title: string | null;
  region_code: string | null;
  region_name: string | null;
  unit_id: number | null;
  unit_name: string | null;
  rating: number;
  is_active: boolean;
  report_month: string;
  report_status: string | null;
  report_id: number | null;
  report_score: number | null;
  kpi_percent: number | null;
  tasks_done: number;
  can_manage: boolean;
}

export interface TeamUnit {
  id: number;
  name: string;
  short_name: string | null;
  region_code: string | null;
  is_active: boolean;
  coordinator: TeamMember | null;
  chief: TeamMember | null;
  coordinators: TeamMember[];
  submitted: number;
  people: number;
}

export interface TeamRegion {
  code: string;
  name: string;
  lead: TeamMember | null;
  units_total: number;
  units_covered: number;
  chiefs: number;
  people: number;
  reports_submitted: number;
  avg_kpi: number | null;
}

export interface TeamProgress {
  month: string;
  done: number;
  total: number;
  missing: { user_id: string; full_name: string | null }[];
}

export interface MySector {
  role: string;
  /** Loyiha rahbarining o'rinbosari — bosh muvofiqlashtiruvchini nazorat qiladi */
  deputy?: boolean;
  deputy_title?: string | null;
  sector: SectorLetter;
  sector_title: string;
  region_code: string | null;
  region_name: string | null;
  report_month: string;
  scope_codes: string[];
  manage_roles: string[];
  can_manage_units: boolean;
  can_edit_kpis: boolean;
  todo_reports: number;
  position_presets: Record<string, string[]>;
  units: TeamUnit[];
  regions: TeamRegion[];
  team: TeamProgress | null;
  totals: {
    units?: number;
    covered?: number;
    coverage?: number;
    people?: number;
    chiefs?: number;
    reports_submitted?: number;
    reports_expected?: number;
    avg_kpi?: number;
  };
}

export interface PersonPayload {
  user_id: string;
  full_name: string;
  role: string;
  unit_id?: number | null;
  region_code?: string | null;
  phone?: string | null;
  position?: string | null;
  password?: string | null;
}

export type PersonUpdatePayload = Partial<Omit<PersonPayload, "user_id" | "password">>;

export interface CoordinatorPayload {
  user_id: string;
  full_name: string;
  unit_id: number;
  phone?: string | null;
  password?: string | null;
}

export interface SectorKpi {
  id: number;
  sector: SectorLetter;
  month_year: string;
  audience: "all" | "coord" | "chief" | "lead";
  title: string;
  target: number;
  unit_label: string;
  hint: string | null;
  photo_required: boolean;
  sort_order: number;
}

export interface KpiSet {
  sector: SectorLetter;
  month: string;
  month_title: string;
  editable: boolean;
  items: SectorKpi[];
}

export interface KpiDraft {
  id?: number | null;
  title: string;
  target: number;
  unit_label: string;
  hint: string | null;
  audience: SectorKpi["audience"];
  photo_required: boolean;
}

export interface SectorTask {
  task_id: string;
  title: string;
  description: string | null;
  assigned_to: string | null;
  assigned_to_label: string | null;
  deadline: string | null;
  points: number;
  priority: string;
  category: string | null;
  status: string;
  created_at: string;
  target_count: number;
  submissions_total: number;
  submissions_pending: number;
  submissions_approved: number;
}

export interface SectorTaskPayload {
  title: string;
  description?: string | null;
  deadline?: string | null;
  points: number;
  priority: string;
  category?: string;
  level?: "lead" | "chief" | "coord" | null;
  region_code?: string | null;
  unit_id?: number | null;
  user_id?: string | null;
}

export interface SectorSubmission {
  id: number;
  task_id: string;
  task_title: string | null;
  user_id: string;
  full_name: string | null;
  unit_name: string | null;
  comment: string | null;
  file_path: string | null;
  status: string;
  score: number | null;
  reviewer_comment: string | null;
  created_at: string;
}

export interface RatingUnit {
  id: number;
  name: string;
  region_name: string | null;
  people: number;
  submitted: number;
  avg_score: number | null;
  avg_kpi: number | null;
  avg_rating: number;
  index: number;
}

export interface SectorRating {
  month: string;
  month_title: string;
  units: RatingUnit[];
  people: TeamMember[];
  regions: TeamRegion[];
}

export interface PublicReportItem {
  id: number;
  title: string;
  period: string | null;
  summary: string | null;
  file_path: string | null;
  stats: Record<string, number> | null;
  source: "manual" | "agency" | string;
  published_at: string | null;
}

export interface PublicReportAdmin {
  id: number;
  title_uz: string;
  title_ru: string | null;
  title_en: string | null;
  period: string | null;
  summary_uz: string | null;
  summary_ru: string | null;
  summary_en: string | null;
  file_path: string | null;
  stats: Record<string, number> | null;
  source: string;
  agency_report_id: number | null;
  is_published: boolean;
  published_at: string | null;
  created_at: string;
}

export interface PublicReportPayload {
  title_uz: string;
  title_ru?: string | null;
  title_en?: string | null;
  period?: string | null;
  summary_uz?: string | null;
  summary_ru?: string | null;
  summary_en?: string | null;
  file_path?: string | null;
  is_published: boolean;
}
