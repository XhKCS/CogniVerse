import type {
  ExperimentDashboard,
  ExperimentLive,
  E3ReviewCase,
  E3ReviewList,
  E3Summary,
  ExperimentRunDetail,
  Health,
  ImageInfo,
  Job,
  ModelInfo,
  NoteDetail,
  NoteSummary,
  PhotoFormula,
  PhotoSample,
  PhotoStats,
} from './types';

const BASE = '/api/v1';

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const isForm = options.body instanceof FormData;
  const response = await fetch(`${BASE}${path}`, {
    ...options,
    headers: {
      Accept: 'application/json',
      ...(options.body && !isForm ? {'Content-Type': 'application/json'} : {}),
      ...(options.headers ?? {}),
    },
  });
  const text = await response.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }
  if (!response.ok) {
    const detail =
      body && typeof body === 'object' && 'detail' in body
        ? String((body as {detail: unknown}).detail)
        : `请求失败（HTTP ${response.status}）`;
    throw new ApiError(response.status, detail);
  }
  return body as T;
}

export const api = {
  health: () => request<Health>('/health'),
  models: () => request<{models: ModelInfo[]}>('/models'),
  upload: async (file: File): Promise<ImageInfo> => {
    const form = new FormData();
    form.append('file', file);
    return request<ImageInfo>('/images', {method: 'POST', body: form, headers: {}});
  },
  recognize: (imageId: string, models: string[]) =>
    request<Job>('/recognitions', {
      method: 'POST',
      body: JSON.stringify({image_id: imageId, models}),
    }),
  job: (jobId: string) => request<Job>(`/recognitions/${jobId}`),
  notes: (query = '') =>
    request<{notes: NoteSummary[]}>(`/notes${query ? `?q=${encodeURIComponent(query)}` : ''}`),
  note: (noteId: string) => request<NoteDetail>(`/notes/${noteId}`),
  createNote: (name: string, contentMd = '') =>
    request<NoteDetail>('/notes', {
      method: 'POST',
      body: JSON.stringify({name, content_md: contentMd}),
    }),
  updateNote: (
    noteId: string,
    payload: {name?: string; content_md?: string},
  ) =>
    request<NoteDetail>(`/notes/${noteId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteNote: (noteId: string) =>
    request<{deleted: string}>(`/notes/${noteId}`, {method: 'DELETE'}),
  addItem: (
    noteId: string,
    payload: {job_id?: string; model_id?: string; edited_latex: string; source?: string},
  ) =>
    request<NoteDetail>(`/notes/${noteId}/items`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  patchItem: (
    noteId: string,
    itemId: string,
    payload: {edited_latex?: string; sort_order?: number},
  ) =>
    request<NoteDetail>(`/notes/${noteId}/items/${itemId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteItem: (noteId: string, itemId: string) =>
    request<{deleted: string}>(`/notes/${noteId}/items/${itemId}`, {method: 'DELETE'}),
  exportUrl: (noteId: string, format: 'md' | 'tex') =>
    `${BASE}/notes/${noteId}/export?format=${format}`,
  photoFormulas: (status = '', query = '') =>
    request<{formulas: PhotoFormula[]; stats: PhotoStats}>(
      `/photo-test/formulas${
        status || query
          ? `?${new URLSearchParams({
              ...(status ? {status} : {}),
              ...(query ? {q: query} : {}),
            }).toString()}`
          : ''
      }`,
    ),
  uploadPhoto: async (
    formulaId: string,
    file: File,
    writerId: string,
    notes = '',
    captureMeta: Record<string, string> = {},
  ): Promise<{formula_id: string; sample: PhotoSample; stats: PhotoStats}> => {
    const form = new FormData();
    form.append('file', file);
    form.append('writer_id', writerId);
    form.append('notes', notes);
    form.append('capture_meta', JSON.stringify(captureMeta));
    return request(`/photo-test/formulas/${formulaId}/photo`, {
      method: 'POST',
      body: form,
      headers: {},
    });
  },
  patchPhotoSample: (
    sampleId: string,
    payload: {writer_id?: string; status?: string; notes?: string; capture_meta?: Record<string, string>},
  ) =>
    request<{sample: PhotoSample; stats: PhotoStats}>(`/photo-test/samples/${sampleId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deletePhotoSample: (sampleId: string) =>
    request<{deleted: string; stats: PhotoStats}>(`/photo-test/samples/${sampleId}`, {
      method: 'DELETE',
    }),
  exportPhotoTest: (overwrite = false) =>
    request<{count: number; manifest: string; manifest_sha256: string}>('/photo-test/export', {
      method: 'POST',
      body: JSON.stringify({overwrite}),
    }),
  e3Summary: (reviewer = 'reviewer1') =>
    request<E3Summary>(`/e3/summary?reviewer=${encodeURIComponent(reviewer)}`),
  e3Reviews: (
    params: {reviewer?: string; subset?: string; status?: string; q?: string; offset?: number; limit?: number} = {},
  ) => {
    const query = new URLSearchParams();
    query.set('reviewer', params.reviewer ?? 'reviewer1');
    if (params.subset) query.set('subset', params.subset);
    if (params.status) query.set('status', params.status);
    if (params.q) query.set('q', params.q);
    if (params.offset) query.set('offset', String(params.offset));
    if (params.limit) query.set('limit', String(params.limit));
    return request<E3ReviewList>(`/e3/reviews?${query.toString()}`);
  },
  e3SaveReview: (
    reviewId: string,
    payload: {
      reviewer: string;
      error_types: string[];
      simplification_or_correction: string;
      script_attachment: string;
      denominator_scope: string;
      data_issue: string;
      notes: string;
      review_status: string;
    },
  ) => request<E3ReviewCase>(`/e3/reviews/${encodeURIComponent(reviewId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  }),
  e3ImageUrl: (reviewId: string) => `${BASE}/e3/reviews/${encodeURIComponent(reviewId)}/image`,
  e3FigureUrl: (name: string) => `${BASE}/e3/figure/${encodeURIComponent(name)}`,
  e3ExportUrl: (reviewer = 'reviewer1') => `${BASE}/e3/export?reviewer=${encodeURIComponent(reviewer)}`,
  experimentsDashboard: () => request<ExperimentDashboard>('/experiments/dashboard'),
  experimentsLive: () => request<ExperimentLive>('/experiments/live'),
  experimentRun: (
    runId: string,
    params: {errorsOnly?: boolean; tag?: string; writer?: string; q?: string; offset?: number; limit?: number} = {},
  ) => {
    const query = new URLSearchParams();
    if (params.errorsOnly) query.set('errors_only', 'true');
    if (params.tag) query.set('tag', params.tag);
    if (params.writer) query.set('writer', params.writer);
    if (params.q) query.set('q', params.q);
    if (params.offset) query.set('offset', String(params.offset));
    if (params.limit) query.set('limit', String(params.limit));
    const suffix = query.toString();
    return request<ExperimentRunDetail>(`/experiments/runs/${encodeURIComponent(runId)}${suffix ? `?${suffix}` : ''}`);
  },
  photoManifestUrl: () => `${BASE}/photo-test/manifest`,
};
