/** Interaktiv kurslar (Duolingo uslubi) turlari. */

export type ExerciseType = "mcq" | "tf" | "match" | "order" | "fill" | "input" | "spot";

export interface SpotSegment {
  t: string;
  flag?: string;
}

/** Mashq: oddiy darsda to'liq (javoblar bilan), imtihonda — yashirin ko'rinishda. */
export interface Exercise {
  id: string;
  type: ExerciseType;
  prompt: string;
  explain?: string;
  // mcq
  options?: string[];
  answer?: number | boolean | string[];
  // match (to'liq) / (imtihon)
  pairs?: [string, string][];
  left?: string[];
  right?: string[];
  // order
  items?: string[];
  // fill
  text?: string;
  // input
  answers?: string[];
  patterns?: string[];
  placeholder?: string;
  hint?: string;
  // spot
  segments?: SpotSegment[];
  flags?: number;
  // imtihon kaliti
  key?: string;
}

export type ExerciseValue = number | boolean | string | string[] | number[] | [string, string][] | null;

export interface LessonSummary {
  id: number;
  title: string;
  summary: string | null;
  has_video: boolean;
  exercises: number;
  xp: number;
  stars: number;
  done: boolean;
}

export interface LearnCourse {
  id: number;
  slug: string;
  title: string;
  subtitle: string | null;
  description: string | null;
  color: string;
  icon: string;
  has_certificate: boolean;
  pass_percent: number;
  exam_size: number;
  lessons: LessonSummary[];
  done: boolean;
  cert_code: string | null;
  exam_best: number | null;
  exam: { mode: "test" | "practice"; questions: number; minutes: number; pass_percent: number };
}

export interface LearnProfile {
  xp: number;
  streak: number;
  best_streak: number;
  daily_goal: number;
  daily_xp: number;
  week_xp: number;
  lessons_done: number;
  perfect_lessons: number;
  active_today: boolean;
  certificates: number;
  /** Barcha kurslarni yakunlaganlik (umumiy) sertifikati */
  graduation_code?: string | null;
}

export interface LeaderRow {
  rank: number;
  user_id: string | null;
  me: boolean;
  name: string;
  avatar: string | null;
  region: string | null;
  xp: number;
  streak: number;
}

export interface LessonDetail {
  id: number;
  title: string;
  summary: string | null;
  video_url: string | null;
  guide: { h: string; p: string }[];
  exercises: Exercise[];
  xp: number;
  index: number;
  count: number;
  course: { id: number; title: string; color: string; icon: string };
  video_done: boolean;
  done: boolean;
  stars: number;
}

export interface GameResult {
  xp: number;
  streak: number;
  streak_extended: boolean;
  daily_xp: number;
  daily_goal: number;
  goal_reached: boolean;
  total_xp: number;
}

export interface LessonResult extends GameResult {
  stars: number;
  accuracy: number;
  seconds: number;
  perfect: boolean;
  course_done: boolean;
}

export interface ExamStart {
  exam_id: number;
  course: { id: number; title: string; color: string; icon: string };
  pass_percent: number;
  /** test — admin «Testlar» bo'limidagi 30 savollik yakuniy test; practice — darslar mashqlaridan */
  mode: "test" | "practice";
  /** daqiqa (0 — cheklanmagan) */
  time_limit: number;
  items: Exercise[];
}

/** Yo'l oxiridagi yakuniy (final) test */
export interface FinalInfo {
  title: string;
  unlocked: boolean;
  /** Matbuot xizmati / bosh administrator — tekshirish uchun har doim ochiq */
  preview: boolean;
  courses: { id: number; title: string; color: string; icon: string; done: boolean }[];
  done: number;
  total: number;
  questions: number;
  minutes: number;
  pass_percent: number;
  has_certificate: boolean;
  cert_code: string | null;
  best: number | null;
  attempts: number;
  xp: number;
  points: number;
}

export interface ExamCheck {
  correct: boolean;
  correct_text: string;
  explain: string | null;
}

export interface ExamResult extends GameResult {
  score: number;
  total: number;
  percent: number;
  passed: boolean;
  pass_percent: number;
  cert_code: string | null;
  /** Yo'l oxiridagi yakuniy (final) test natijasi */
  final?: boolean;
  image_url: string | null;
  verify_url: string | null;
}

// --- admin
export interface AdminLearnCourse {
  id: number;
  slug: string;
  title: string;
  subtitle: string | null;
  description: string | null;
  color: string;
  icon: string;
  sort_order: number;
  is_active: boolean;
  has_certificate: boolean;
  template_id: number | null;
  pass_percent: number;
  exam_size: number;
  points: number;
  lessons: number;
  exercises: number;
  videos: number;
  learners: number;
  passed: number;
}

export interface AdminLearnLesson {
  id: number;
  course_id: number;
  sort_order: number;
  title: string;
  summary: string | null;
  video_url: string | null;
  guide: { h: string; p: string }[];
  exercises: Exercise[];
  xp: number;
  is_active: boolean;
}

export interface LearnStats {
  days: number;
  course_id: number | null;
  totals: {
    learners: number;
    active_today: number;
    active_7d: number;
    active_period: number;
    new_period: number;
    lessons_completed: number;
    lesson_attempts: number;
    avg_accuracy: number;
    perfect: number;
    exams: number;
    exams_passed: number;
    pass_rate: number;
    certificates: number;
    total_xp: number;
    avg_minutes: number;
    streaking: number;
    best_streak: number;
  };
  daily: { date: string; lessons: number; learners: number; exams: number; passed: number }[];
  courses: {
    id: number;
    title: string;
    color: string;
    icon: string;
    is_active: boolean;
    learners: number;
    finished: number;
    completion: number;
    exams: number;
    exam_takers: number;
    passed: number;
    pass_rate: number;
    avg_percent: number;
    lessons: { id: number; title: string; completed: number; attempts: number; avg_accuracy: number; avg_stars: number }[];
  }[];
  hardest: { lesson_id: number; lesson: string; course: string; ex_id: string; type: ExerciseType; prompt: string; shown: number; wrong: number; rate: number }[];
  regions: { code: string | null; name: string | null; learners: number; lessons: number; certificates: number }[];
  roles: { role: string; count: number }[];
  top: { user_id: string; name: string; role: string | null; region: string | null; xp: number; streak: number; lessons: number; certificates: number; last_active: string | null }[];
  recent: { kind: "lesson" | "exam"; name: string; title: string; value: number; passed: boolean | null; first: boolean | null; at: string }[];
}
