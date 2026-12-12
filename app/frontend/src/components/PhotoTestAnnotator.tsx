import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {api, ApiError} from '../api';
import FormulaPreview from './FormulaPreview';
import type {PhotoFormula, PhotoStats} from '../types';

type Filter = 'all' | 'pending' | 'uploaded' | 'approved' | 'rejected';

const FILTERS: {value: Filter; label: string}[] = [
  {value: 'all', label: '全部'},
  {value: 'pending', label: '待上传'},
  {value: 'uploaded', label: '已上传'},
  {value: 'approved', label: '已通过'},
  {value: 'rejected', label: '需重拍'},
];

const CAPTURE_DEFAULTS = {
  lighting: '均匀',
  angle: '正面',
  background: '白纸',
  pen: '黑色',
};

function errorText(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return error instanceof Error ? error.message : String(error);
}

function statusLabel(status: string): string {
  return ({pending: '待上传', uploaded: '已上传', approved: '已通过', rejected: '需重拍'} as Record<string, string>)[status] ?? status;
}

function tone(status: string): string {
  if (status === 'approved') return 'good';
  if (status === 'rejected') return 'bad';
  if (status === 'uploaded') return 'info';
  return 'warn';
}

export default function PhotoTestAnnotator() {
  const [formulas, setFormulas] = useState<PhotoFormula[]>([]);
  const [stats, setStats] = useState<PhotoStats | null>(null);
  const [filter, setFilter] = useState<Filter>('pending');
  const [query, setQuery] = useState('');
  const [selectedId, setSelectedId] = useState('');
  const [writerId, setWriterId] = useState(() => localStorage.getItem('cogniverse-writer') || 'writer-01');
  const [notes, setNotes] = useState('');
  const [capture, setCapture] = useState<Record<string, string>>(CAPTURE_DEFAULTS);
  const [uploading, setUploading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  const refresh = useCallback(async () => {
    try {
      const data = await api.photoFormulas(filter === 'all' ? '' : filter, query);
      setFormulas(data.formulas);
      setStats(data.stats);
      setError('');
      setSelectedId((previous) => {
        if (previous && data.formulas.some((row) => row.id === previous)) return previous;
        return data.formulas[0]?.id ?? '';
      });
    } catch (reason) {
      setError(errorText(reason));
    }
  }, [filter, query]);

  useEffect(() => {
    const timer = setTimeout(() => void refresh(), 220);
    return () => clearTimeout(timer);
  }, [refresh]);

  useEffect(() => {
    localStorage.setItem('cogniverse-writer', writerId);
  }, [writerId]);

  const selected = useMemo(
    () => formulas.find((row) => row.id === selectedId) ?? null,
    [formulas, selectedId],
  );

  useEffect(() => {
    if (!selected) return;
    setNotes(selected.notes || '');
    setCapture({...CAPTURE_DEFAULTS, ...(selected.capture_meta || {})});
  }, [selected]);

  const upload = async (file: File) => {
    if (!selected) return;
    if (!writerId.trim()) {
      setError('请先填写 writer_id（匿名编号即可）');
      return;
    }
    setUploading(true);
    setError('');
    setMessage('');
    try {
      await api.uploadPhoto(selected.id, file, writerId.trim(), notes, capture);
      setMessage(`${selected.id} 已上传；可继续下一条。`);
      await refresh();
    } catch (reason) {
      setError(`上传失败：${errorText(reason)}`);
    } finally {
      setUploading(false);
    }
  };

  const onFile = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (file) void upload(file);
  };

  const mark = async (status: 'approved' | 'uploaded' | 'rejected') => {
    if (!selected?.sample_id) return;
    setBusy(true);
    setError('');
    try {
      await api.patchPhotoSample(selected.sample_id, {status, notes, capture_meta: capture});
      setMessage(`${selected.id} 已标记为“${statusLabel(status)}”。`);
      await refresh();
    } catch (reason) {
      setError(`更新失败：${errorText(reason)}`);
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!selected?.sample_id || !window.confirm(`删除 ${selected.id} 的照片？`)) return;
    setBusy(true);
    try {
      await api.deletePhotoSample(selected.sample_id);
      setMessage(`${selected.id} 的照片已删除。`);
      await refresh();
    } catch (reason) {
      setError(`删除失败：${errorText(reason)}`);
    } finally {
      setBusy(false);
    }
  };

  const exportManifest = async () => {
    setBusy(true);
    setError('');
    try {
      const result = await api.exportPhotoTest(false);
      setMessage(`已导出 ${result.count} 条 photo_test；SHA ${result.manifest_sha256.slice(0, 12)}…`);
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 409) {
        if (window.confirm('photo_test 清单已存在，是否覆盖并重新冻结？')) {
          try {
            const result = await api.exportPhotoTest(true);
            setMessage(`已覆盖导出 ${result.count} 条 photo_test。`);
          } catch (second) {
            setError(`导出失败：${errorText(second)}`);
          }
        }
      } else {
        setError(`导出失败：${errorText(reason)}`);
      }
    } finally {
      setBusy(false);
    }
  };

  const nextPending = () => {
    if (!formulas.length) return;
    const index = formulas.findIndex((row) => row.id === selectedId);
    const ordered = [...formulas.slice(index + 1), ...formulas.slice(0, index + 1)];
    const next = ordered.find((row) => row.status === 'pending');
    if (next) setSelectedId(next.id);
    else setMessage('当前筛选下没有待上传公式。');
  };

  return (
    <section className="annotation-page" aria-label="photo_test 标注平台">
      <div className="experiment-head">
        <div>
          <h2>photo_test 实拍标注</h2>
          <p className="muted">
            120 条公式，每条拍一张独立照片。建议白纸黑字、正面拍摄、光线均匀；writer_id 用匿名编号。
          </p>
        </div>
        <div className="actions">
          <label className="writer-field">
            writer_id
            <input value={writerId} onChange={(event) => setWriterId(event.target.value)} maxLength={64} />
          </label>
          <button type="button" className="button tiny primary" onClick={() => void exportManifest()} disabled={busy}>
            导出 photo_test
          </button>
          <a className="button tiny ghost" href={api.photoManifestUrl()} target="_blank" rel="noreferrer">
            下载清单
          </a>
        </div>
      </div>

      {error && <p className="inline-error">{error}</p>}
      {message && <p className="notice-ok">{message}</p>}

      <div className="stat-grid">
        <article className="stat-card"><span>总公式</span><strong>{stats?.total ?? '—'}</strong><small>120 条预置</small></article>
        <article className="stat-card"><span>待上传</span><strong>{stats?.pending ?? '—'}</strong><small>剩余</small></article>
        <article className="stat-card"><span>已上传 / 已通过</span><strong>{stats ? `${stats.uploaded} / ${stats.approved}` : '—'}</strong><small>需通过才导出</small></article>
        <article className="stat-card">
          <span>进度</span>
          <strong>{stats && stats.total ? `${Math.round(((stats.total - stats.pending) / stats.total) * 100)}%` : '—'}</strong>
          <small>至少 80 条，目标 120 条</small>
        </article>
      </div>

      <div className="annotation-layout">
        <aside className="panel annotation-list-panel">
          <div className="panel-title">
            <h2>公式列表</h2>
            <span className="step-note">{formulas.length} 条</span>
          </div>
          <input
            className="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索公式 / 类别 / 编号"
            aria-label="搜索公式"
          />
          <div className="filter-row">
            {FILTERS.map((item) => (
              <button
                type="button"
                key={item.value}
                className={`filter-chip ${filter === item.value ? 'active' : ''}`}
                onClick={() => setFilter(item.value)}
              >
                {item.label}
              </button>
            ))}
          </div>
          <ul className="formula-list">
            {formulas.map((row) => (
              <li key={row.id}>
                <button
                  type="button"
                  className={`formula-row ${selectedId === row.id ? 'active' : ''}`}
                  onClick={() => setSelectedId(row.id)}
                >
                  <span className="formula-row-head">
                    <strong>{row.id}</strong>
                    <span className={`badge ${tone(row.status)}`}>{statusLabel(row.status)}</span>
                  </span>
                  <span className="formula-row-latex">{row.latex_target}</span>
                  <small>{row.category} · {row.tags.join(' · ') || 'plain'}</small>
                </button>
              </li>
            ))}
            {!formulas.length && <li className="chart-empty">没有匹配的公式。</li>}
          </ul>
        </aside>

        <section className="panel annotation-detail-panel">
          {selected ? (
            <>
              <div className="annotation-detail-head">
                <div>
                  <h2>{selected.id} <span className={`badge ${tone(selected.status)}`}>{statusLabel(selected.status)}</span></h2>
                  <p className="muted">{selected.category} · {selected.tags.join(' · ') || 'plain'}</p>
                </div>
                <span className="step-note">第 {selected.seq} / {stats?.total ?? 120} 条</span>
              </div>

              <div className="annotation-formula">
                <FormulaPreview latex={selected.latex_raw} />
                <code>{selected.latex_raw}</code>
              </div>

              <div className="annotation-grid">
                <div>
                  <label className="field-label">拍摄条件</label>
                  <div className="capture-grid">
                    {Object.entries(CAPTURE_DEFAULTS).map(([key, defaultValue]) => (
                      <label key={key}>
                        {key}
                        <select
                          value={capture[key] ?? defaultValue}
                          onChange={(event) => setCapture((previous) => ({...previous, [key]: event.target.value}))}
                        >
                          {key === 'lighting' && ['均匀', '偏暗', '阴影', '反光'].map((value) => <option key={value}>{value}</option>)}
                          {key === 'angle' && ['正面', '轻微倾斜', '较大倾斜'].map((value) => <option key={value}>{value}</option>)}
                          {key === 'background' && ['白纸', '方格纸', '横线纸', '其他'].map((value) => <option key={value}>{value}</option>)}
                          {key === 'pen' && ['黑色', '蓝色', '铅笔'].map((value) => <option key={value}>{value}</option>)}
                        </select>
                      </label>
                    ))}
                  </div>
                  <label className="field-label" htmlFor="annotation-notes">备注</label>
                  <textarea
                    id="annotation-notes"
                    className="latex-editor"
                    rows={3}
                    value={notes}
                    onChange={(event) => setNotes(event.target.value)}
                    placeholder="例如：同一公式写了两次，取左边；或照片方向需旋转。"
                  />
                </div>
                <div>
                  <label className="field-label">照片</label>
                  {selected.image_id ? (
                    <figure className="annotation-photo">
                      <img src={`/api/v1/images/${selected.image_id}`} alt={`${selected.id} 手写照片`} />
                      <figcaption>
                        {selected.writer_id} · {selected.sample_updated_at ? new Date(selected.sample_updated_at).toLocaleString('zh-CN') : ''}
                      </figcaption>
                    </figure>
                  ) : (
                    <div className="annotation-empty">还没有照片。上传后请检查公式是否完整、方向是否正确。</div>
                  )}
                  <input
                    ref={fileRef}
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={onFile}
                    hidden
                  />
                  <div className="actions">
                    <button
                      type="button"
                      className="button primary"
                      disabled={uploading}
                      onClick={() => fileRef.current?.click()}
                    >
                      {uploading ? '上传中…' : selected.image_id ? '替换照片' : '上传照片'}
                    </button>
                    {selected.sample_id && (
                      <>
                        <button type="button" className="button tiny ghost" onClick={() => void mark('approved')} disabled={busy}>
                          标记通过
                        </button>
                        <button type="button" className="button tiny ghost" onClick={() => void mark('rejected')} disabled={busy}>
                          需重拍
                        </button>
                        <button type="button" className="button tiny danger" onClick={() => void remove()} disabled={busy}>
                          删除
                        </button>
                      </>
                    )}
                    <button type="button" className="button tiny ghost" onClick={nextPending} disabled={uploading}>
                      下一条待上传
                    </button>
                  </div>
                  <p className="fine-print">
                    支持 PNG / JPEG / WebP，≤10 MB。导出只包含“已通过”的照片；建议先上传，检查方向与完整性，再点“标记通过”。
                  </p>
                </div>
              </div>
            </>
          ) : (
            <div className="empty-state">请选择左侧一条公式。</div>
          )}
        </section>
      </div>
    </section>
  );
}
