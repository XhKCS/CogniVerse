export type ModelStatus = 'loading' | 'ready' | 'unavailable' | 'error';

export interface ModelInfo {
  id: string;
  label: string;
  description: string;
  status: ModelStatus;
  reason: string | null;
  revision: string;
  device: string;
  busy: boolean;
}

export interface ImageInfo {
  image_id: string;
  sha256: string;
  mime: string;
  width: number;
  height: number;
  created_at: string;
}

export type PredictionStatus =
  | 'pending'
  | 'running'
  | 'ok'
  | 'invalid'
  | 'timeout'
  | 'error';

export interface Prediction {
  id: string;
  job_id: string;
  model_id: string;
  revision: string;
  status: PredictionStatus;
  raw_output: string;
  latex_pred: string;
  latency_ms: number | null;
  error_code: string | null;
  error_message: string | null;
  finish_reason: string | null;
  renderable: boolean | null;
  generated_tokens: number | null;
  updated_at: string;
}

export type JobStatus =
  | 'queued'
  | 'running'
  | 'completed'
  | 'partial_failed'
  | 'failed';

export interface Job {
  id: string;
  image_id: string;
  status: JobStatus;
  requested_models: string[];
  created_at: string;
  updated_at: string;
  error_code: string | null;
  results: Prediction[];
}

export interface NoteSummary {
  id: string;
  name: string;
  created_at: string;
  updated_at: string;
  item_count: number;
  preview?: string;
}

export interface NoteItem {
  id: string;
  note_id: string;
  prediction_id: string | null;
  source: 'model' | 'manual';
  edited_latex: string;
  sort_order: number;
  created_at: string;
  updated_at: string;
  model_id: string | null;
  revision: string | null;
  raw_output: string | null;
  prediction_status: string | null;
}

export interface NoteDetail extends NoteSummary {
  content_md: string;
  items: NoteItem[];
}

export interface Health {
  service: string;
  version: string;
  status: string;
  queue_active: number;
  models: Record<string, {status: string; busy: boolean}>;
}

export type PhotoStatus = 'pending' | 'uploaded' | 'approved' | 'rejected';

export interface PhotoFormula {
  id: string;
  seq: number;
  latex_raw: string;
  latex_target: string;
  category: string;
  tags: string[];
  notes: string;
  status: PhotoStatus;
  sample_id: string | null;
  image_id: string | null;
  writer_id: string | null;
  capture_meta: Record<string, string>;
  sample_updated_at: string | null;
}

export interface PhotoStats {
  total: number;
  pending: number;
  uploaded: number;
  approved: number;
  rejected: number;
  ready_to_export: number;
  categories: {category: string; n: number; approved: number}[];
}

export interface PhotoSample {
  id: string;
  formula_id: string;
  image_id: string;
  writer_id: string;
  status: PhotoStatus;
  notes: string;
  capture_meta: Record<string, string>;
  created_at: string;
  updated_at: string;
}

export interface ExperimentRun {
  run_id: string;
  model_id: string;
  split: string;
  purpose: string;
  norm_em?: number | null;
  raw_em?: number | null;
  ser?: number | null;
  ned?: number | null;
  failure_rate?: number | null;
  render_rate?: number | null;
  p50_ms?: number | null;
  p95_ms?: number | null;
  samples?: number | null;
  source?: string;
  updated_at?: string | null;
  [key: string]: unknown;
}

export interface TrainingRun {
  run_id: string;
  model: string;
  status: string;
  completed: boolean;
  epoch: number | null;
  step: number | null;
  max_epochs: number | null;
  progress: number | null;
  train_loss: number | null;
  val_norm_em: number | null;
  val_exp_rate: number | null;
  best_metric: number | null;
  best_epoch: number | null;
  curve: {epoch?: number; step?: number; train_loss?: number; val_norm_em?: number; val_ExpRate?: number}[];
  updated_at: string | null;
  source: string;
}

export interface PlanExperiment {
  id: string;
  title: string;
  priority: string;
  status: string;
  expected: number;
  completed: number;
  running: number;
  runs: string[];
  note?: string | null;
}

export interface ExperimentDashboard {
  generated_at: string;
  plan: Record<string, unknown> | null;
  runs: ExperimentRun[];
  training: TrainingRun[];
  plan_status: PlanExperiment[];
  counts: {runs: number; training: number};
  data: Record<string, number | null>;
}

export interface LiveEvaluation {
  run_id: string;
  model_id: string;
  split: string;
  purpose: string;
  status: string;
  done: number;
  expected: number;
  progress: number;
  errors: number;
  p50_ms: number | null;
  started_at: string | null;
  updated_at: string | null;
  source: string;
}

export interface GpuInfo {
  index: number;
  name: string;
  total_mib: number;
  used_mib: number;
  free_mib: number;
  util_pct: number;
}

export interface ExperimentLive {
  generated_at: string;
  gpu: GpuInfo[];
  evaluations: LiveEvaluation[];
  training: TrainingRun[];
  queue_active: number;
  active_evaluations: number;
  active_training: number;
}

export interface ExperimentSample {
  sample_id: string;
  image_url: string;
  gold: string;
  latex_raw: string;
  tags: string[];
  token_count: number | null;
  writer_id: string | null;
  width: number | null;
  height: number | null;
  status: string;
  raw_output: string;
  latex_pred: string;
  error_code: string | null;
  norm_match: boolean;
  raw_match: boolean;
  symbol_edits: number | null;
  target_tokens: number | null;
  renderable: boolean | null;
}

export interface ExperimentTagStat {
  tag: string;
  n: number;
  correct: number;
  errors: number;
  norm_em: number;
  failure: number;
}

export interface ExperimentWriterStat {
  writer_id: string;
  n: number;
  correct: number;
  errors: number;
  norm_em: number;
}

export interface ExperimentAvailableRun {
  run_id: string;
  model_id: string;
  split: string;
  purpose: string;
  norm_em: number | null;
}

export interface ExperimentRunDetail {
  run: {
    run_id: string;
    model_id: string;
    split: string;
    purpose: string;
    model_revision: string | null;
    metrics: Record<string, unknown>;
    official?: {
      official_exp_rate: number;
      structure_rate: number;
      official_correct: number;
      official_total: number;
      gold_coverage: number;
      pred_symlg_coverage: number;
      n_pred_conversion_failed: number;
      n_invalid_predictions: number;
    } | null;
    source: string;
    updated_at: string | null;
  };
  summary: {
    samples: number;
    correct: number;
    errors: number;
    failure: number;
    failure_rate: number;
    status_counts: Record<string, number>;
    tag_stats: ExperimentTagStat[];
    writer_stats: ExperimentWriterStat[];
    analysis: {
      error_rate: number;
      top_tags: ExperimentTagStat[];
      top_writers: ExperimentWriterStat[];
    };
  };
  bad_cases: ExperimentSample[];
  bad_case_count: number;
  samples: ExperimentSample[];
  available_runs: ExperimentAvailableRun[];
  pagination: {
    total: number;
    filtered: number;
    offset: number;
    limit: number;
    errors_only: boolean;
    tag: string | null;
    writer: string | null;
    q: string | null;
  };
}

export interface E3GroupMetric {
  corpus: string;
  split: string;
  model: string;
  group_type: string;
  group: string;
  n: number;
  norm_em: number;
  raw_em: number;
  ser: number;
  ned: number;
  render_rate: number;
  failure_rate: number;
}

export interface E3SavedReview {
  reviewer: string;
  error_types: string[];
  simplification_or_correction: string;
  script_attachment: string;
  denominator_scope: string;
  data_issue: string;
  notes: string;
  review_status: string;
  updated_at?: string | null;
}

export interface E3ReviewCase {
  review_id: string;
  subset: string;
  model: string;
  corpus: string;
  split: string;
  sample_id: string;
  writer_id: string;
  category: string;
  tags: string[];
  target_tokens: number;
  gold: string;
  gold_raw: string;
  pred: string;
  pred_raw: string;
  m1_pred: string;
  m1_raw: string;
  m2_pred: string;
  m2_raw: string;
  m3_pred: string;
  m3_raw: string;
  bucket: string;
  auto_types: string[];
  image_url: string;
  saved_review: E3SavedReview;
}

export interface E3ReviewList {
  reviewer: string;
  total_all: number;
  filtered: number;
  reviewed_in_filter: number;
  offset: number;
  limit: number;
  subset: string | null;
  status: string | null;
  query: string | null;
  rows: E3ReviewCase[];
  subsets: Record<string, number>;
}

export interface E3Summary {
  summary: {
    review_mode: string;
    human_reviewed: boolean;
    two_person_reviewed?: boolean;
    reviewer2?: string;
    n: number;
    counts: Record<string, number>;
    reviewer: string;
    progress: {total: number; reviewed: number; pending: number};
    subsets: Record<string, number>;
    saved_reviews: number;
    figures: Record<string, string>;
    data_issue_counts?: Record<string, number>;
  };
  analysis: {
    seed: number;
    train_length_thresholds: {n: number; t1: number; t2: number};
    groups: E3GroupMetric[];
    error_cases: number;
    review_sample: number;
    review_counts: Record<string, number>;
    review_mode: string;
  };
}
