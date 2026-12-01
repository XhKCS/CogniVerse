import type {
  Health,
  ImageInfo,
  Job,
  ModelInfo,
  NoteDetail,
  NoteSummary,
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
};
