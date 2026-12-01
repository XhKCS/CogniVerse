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
