export type ChartType = "bar" | "line" | "grouped_bar" | "pie" | "scatter";
export type ComplexityLevel = "low" | "medium" | "high";
export type QuestionCategory =
  | "max_min"
  | "value_extraction"
  | "comparison"
  | "aggregation"
  | "trend_interpretation";

export type EvaluationStatus =
  | "correct"
  | "incorrect"
  | "api_error"
  | "missing_response"
  | "unevaluated";

export interface SeriesData {
  name: string;
  values: number[];
}

export interface DatasetRecord {
  chart_id: string;
  batch_id: string;
  chart_type: ChartType;
  complexity: ComplexityLevel;
  seed: number;
  title: string;
  x_label: string;
  y_label: string;
  unit: string;
  x_values: (string | number)[];
  series: SeriesData[];
  records: Record<string, string | number>[];
  metadata: Record<string, unknown>;
  image_filename: string;
  image_path: string;
  created_at: string;
}

export interface QuestionItem {
  question_id: string;
  chart_id: string;
  batch_id: string;
  chart_type: ChartType;
  complexity: ComplexityLevel;
  category: QuestionCategory;
  question_text: string;
  answer_type: "number" | "text" | "label";
  spec: Record<string, unknown>;
}

export interface GroundTruthRecord {
  question_id: string;
  chart_id: string;
  category: QuestionCategory;
  question_text: string;
  answer_type: "number" | "text" | "label";
  expected_answer: string | number;
  canonical_display: string;
  unit: string;
  tolerance: number;
  relative_tolerance: number;
  acceptable_aliases: string[];
  computation_trace: string;
  relevant_data: Record<string, unknown>;
}

export interface QuestionBundleItem {
  question: QuestionItem;
  ground_truth: GroundTruthRecord;
}

export interface DatasetBatch {
  batch_id: string;
  created_at: string;
  seed: number;
  complexity: ComplexityLevel;
  num_charts: number;
  num_points: number | null;
  chart_types: ChartType[];
  datasets: DatasetRecord[];
  questions: QuestionBundleItem[];
}

export interface BatchSummary {
  batch_id: string;
  created_at: string;
  seed: number;
  complexity: ComplexityLevel;
  num_charts: number;
  num_questions: number;
  chart_types: ChartType[];
  preview_charts: string[];
}

export interface QuestionEvaluationResult {
  question_id: string;
  chart_id: string;
  chart_type: ChartType;
  complexity: ComplexityLevel;
  category: QuestionCategory;
  question_text: string;
  answer_type: "number" | "text" | "label";
  expected_answer: string;
  unit: string;
  raw_model_response: string;
  parsed_model_answer: string;
  status: EvaluationStatus;
  is_correct: boolean | null;
  latency_ms: number | null;
  error_message: string | null;
  mismatch_reason: string | null;
  failure_type: string | null;
  numeric_error: number | null;
  computation_trace: string;
  image_filename: string;
}

export interface CategoryMetrics {
  category: string;
  total: number;
  evaluated: number;
  correct: number;
  incorrect: number;
  api_errors: number;
  missing_responses: number;
  unevaluated: number;
  accuracy: number | null;
  avg_latency_ms: number | null;
}

export interface ChartTypeMetrics {
  chart_type: string;
  total: number;
  evaluated: number;
  correct: number;
  incorrect: number;
  api_errors: number;
  missing_responses: number;
  unevaluated: number;
  accuracy: number | null;
  avg_latency_ms: number | null;
}

export interface ComplexityMetrics {
  complexity: string;
  total: number;
  evaluated: number;
  correct: number;
  incorrect: number;
  accuracy: number | null;
}

export interface FailurePatternSummary {
  pattern: string;
  count: number;
  description: string;
  example_question_ids: string[];
}

export interface BenchmarkMetrics {
  total_questions: number;
  evaluated_valid: number;
  correct_count: number;
  incorrect_count: number;
  api_error_count: number;
  missing_response_count: number;
  unevaluated_count: number;
  overall_accuracy: number | null;
  avg_latency_ms: number | null;
  min_latency_ms: number | null;
  max_latency_ms: number | null;
  by_category: CategoryMetrics[];
  by_chart_type: ChartTypeMetrics[];
  by_complexity: ComplexityMetrics[];
  failure_patterns: FailurePatternSummary[];
}

export interface BenchmarkRun {
  run_id: string;
  batch_id: string;
  provider?: string;
  model_name: string;
  status: "running" | "completed" | "completed_with_errors" | "failed";
  created_at: string;
  completed_at: string | null;
  config: Record<string, unknown>;
  total_questions: number;
  completed_questions: number;
  charts_total?: number;
  charts_completed?: number;
  results: QuestionEvaluationResult[];
  metrics: BenchmarkMetrics | null;
  error_summary: string | null;
}

export interface RunSummary {
  run_id: string;
  batch_id: string;
  provider?: string;
  model_name: string;
  status: string;
  created_at: string;
  completed_at?: string | null;
  total_questions: number;
  completed_questions: number;
  overall_accuracy: number | null;
  evaluated_valid: number;
  correct_count?: number;
  incorrect_count?: number;
  api_error_count: number;
  avg_latency_ms: number | null;
}

export interface ModelOption {
  id: string;
  label: string;
  description: string;
  provider?: string;
}

export interface HealthResponse {
  status: string;
  api_key_configured: boolean;
  gemini_api_key_configured?: boolean;
  groq_api_key_configured?: boolean;
  default_model: string;
  default_groq_model?: string;
  suggested_models: ModelOption[];
  suggested_groq_models?: ModelOption[];
  supported_chart_types: ChartType[];
  supported_complexities: ComplexityLevel[];
  totals: {
    batches: number;
    charts: number;
    questions: number;
    runs: number;
  };
}

export interface AuthUser {
  id: number;
  name: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  token: string;
  user: AuthUser;
}

export interface OverviewResponse {
  api_key_configured: boolean;
  total_batches: number;
  total_charts: number;
  total_questions: number;
  total_evaluated_questions: number;
  latest_run: RunSummary | null;
  recent_runs: RunSummary[];
  sample_chart: DatasetRecord | null;
  latest_batch_id: string | null;
  latest_run_full: BenchmarkRun | null;
}
