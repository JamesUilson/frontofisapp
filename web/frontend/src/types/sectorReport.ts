/** Sektor A/B oylik hisobotlari (shablon + KPI + zanjir). */

export type SectorReportStatus = "pending" | "revision" | "approved" | "rejected";
export type SectorStage = "chief" | "lead" | "head" | "admin" | "done" | "author";

export interface ReportPhoto {
  url: string;
  caption: string | null;
}

export interface ReportItem {
  kpi_id: number | null;
  title: string;
  target: number;
  unit_label: string | null;
  fact: number;
  note: string | null;
  photos: ReportPhoto[];
  percent: number | null;
}

export interface ReportHistory {
  at: string;
  by: string;
  name: string | null;
  role: string | null;
  stage: string | null;
  action: "submit" | "resubmit" | "rate" | "approve" | "return" | "reject" | string;
  comment: string | null;
  score: number | null;
}

export interface TeamRow {
  user_id: string;
  full_name: string | null;
  position: string | null;
  report_id: number | null;
  status: SectorReportStatus | null;
  score: number | null;
  kpi_percent: number | null;
}

export interface SectorReport {
  id: number;
  user_id: string;
  full_name: string | null;
  position: string | null;
  author_role: string;
  sector: "A" | "B";
  region_code: string | null;
  region_name: string | null;
  unit_id: number | null;
  unit_name: string | null;
  month_year: string;
  month_title: string;
  items: ReportItem[];
  summary: string | null;
  challenges: string | null;
  suggestions: string | null;
  attachment: string | null;
  status: SectorReportStatus;
  stage: SectorStage;
  stage_title: string;
  chain: SectorStage[];
  history: ReportHistory[];
  faollik: number | null;
  tashabbus: number | null;
  intizom: number | null;
  tasir: number | null;
  score: number | null;
  review_comment: string | null;
  kpi_percent: number | null;
  photos_count: number;
  submitted_at: string;
  updated_at: string | null;
  finished_at: string | null;
  can_act: boolean;
  can_rate: boolean;
  can_edit: boolean;
  can_reopen: boolean;
  team: TeamRow[] | null;
}

export interface SectorReportsPage {
  items: SectorReport[];
  total: number;
  page: number;
  pages: number;
  todo: number;
}

export interface ChainStep {
  stage: SectorStage;
  title: string;
  names: string[];
  rates: boolean;
}

export interface FormKpi {
  id: number;
  title: string;
  target: number;
  unit_label: string;
  hint: string | null;
  photo_required: boolean;
  audience: string;
}

export interface SectorReportForm {
  role: string;
  sector: "A" | "B";
  position: string;
  unit_name: string | null;
  region_name: string | null;
  month: string | null;
  months: { month: string; title: string; deadline: string }[];
  deadline: string | null;
  kpis: FormKpi[];
  chain: ChainStep[];
  existing: SectorReport | null;
  missed_months: string[];
  team: {
    month: string;
    done: number;
    total: number;
    missing: { user_id: string; full_name: string | null }[];
    rows: TeamRow[];
  } | null;
}

export interface ReportItemDraft {
  kpi_id: number | null;
  title?: string | null;
  fact: number;
  note: string | null;
  photos: ReportPhoto[];
}

export interface SectorReportPayload {
  month_year: string;
  items: ReportItemDraft[];
  summary?: string | null;
  challenges?: string | null;
  suggestions?: string | null;
  attachment?: string | null;
}

export interface RatePayload {
  faollik: number;
  tashabbus: number;
  intizom: number;
  tasir: number;
  comment?: string | null;
}
