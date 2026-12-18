/** Yo'nalishlar bo'yicha testlar (sayt). */

export interface QuizDirection {
  id: number;
  slug: string;
  title: string;
  description: string | null;
  color: string | null;
  icon: string | null;
  quiz_count: number;
}

export interface QuizItem {
  id: number;
  direction_id: number | null;
  direction_title: string | null;
  title: string;
  description: string | null;
  time_limit: number;
  question_count: number;
  pass_percent: number;
  max_attempts: number;
  has_certificate: boolean;
  points: number;
  questions_total: number;
  my_best_percent: number | null;
  my_passed: boolean;
  my_attempts: number;
  my_cert_code: string | null;
}

export interface QuizQuestion {
  id: number;
  question_text: string;
  option_a: string;
  option_b: string;
  option_c: string;
  option_d: string;
  topic: string | null;
}

export interface QuizAttemptStart {
  attempt_id: number;
  quiz_id: number;
  title: string;
  time_limit: number;
  pass_percent: number;
  started_at: string;
  seconds_left: number;
  questions: QuizQuestion[];
}

export interface QuizResult {
  attempt_id: number;
  score: number;
  total: number;
  percent: number;
  passed: boolean;
  pass_percent: number;
  cert_code: string | null;
  image_url: string | null;
  verify_url: string | null;
  detail: string;
}

export interface MyQuizAttempt {
  attempt_id: number;
  quiz_id: number;
  title: string | null;
  score: number;
  total: number;
  percent: number;
  passed: boolean;
  finished_at: string;
  cert_code: string | null;
}

// ---------------------------------------------------------------- admin
export interface AdminDirection extends QuizDirection {
  sort_order: number;
  is_active: boolean;
}

export interface AdminQuiz {
  id: number;
  direction_id: number | null;
  direction_title: string | null;
  title: string;
  description: string | null;
  time_limit: number;
  question_count: number;
  pass_percent: number;
  max_attempts: number;
  has_certificate: boolean;
  template_id: number | null;
  points: number;
  is_active: boolean;
  questions_total: number;
  attempts_total: number;
  passed_total: number;
  bot_test_id: number | null;
  created_at: string;
}

export interface AdminQuizQuestion {
  id: number;
  question_text: string;
  option_a: string;
  option_b: string;
  option_c: string;
  option_d: string;
  correct_answer: string;
  topic: string | null;
}

export interface BotTest {
  id: number;
  title: string;
  description: string | null;
  time_limit: number | null;
  question_count: number | null;
  questions_total: number;
  imported_quiz_id: number | null;
}

export interface QuizAttemptRow {
  id: number;
  user_id: string;
  full_name: string | null;
  quiz_title: string | null;
  score: number;
  total: number;
  percent: number;
  passed: boolean;
  cert_code: string | null;
  finished_at: string | null;
}
