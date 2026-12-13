import {useCallback, useEffect, useMemo, useState} from 'react';
import {api, ApiError} from '../api';
import FormulaPreview from './FormulaPreview';
import type {E3GroupMetric, E3ReviewCase, E3ReviewList, E3Summary} from '../types';

const ERROR_TYPES = [
  ['substitution', '符号替换'],
  ['missing', '漏写'],
  ['extra', '多写'],
  ['structure', '结构错误'],
  ['invalid_truncated', '非法/截断'],
  ['other', '其他'],
] as const;
const FLAG_OPTIONS = [
  ['not_observed', '未观察到'],
  ['candidate', '疑似'],
  ['confirmed', '确认'],
  ['unsure', '不确定'],
] as const;
const DATA_ISSUES = [
  ['', '未检查'],
  ['none', '无数据问题'],
  ['photo_mismatch', '照片/编号不符'],
  ['label_error', '标签错误'],
  ['unreadable', '不可辨认'],
  ['unsure', '不确定'],
] as const;
const SUBSETS = [
  ['', '全部'],
  ['e1_error_sample', 'E1 错误样本'],
  ['e2_error_sample', 'E2 错误样本'],
  ['e1_cross_model', 'E1 跨模型'],
  ['e2_correct_qa', 'E2 正确 QA'],
] as const;
const MODELS = [
  ['bttr', 'M1 BTTR'],
  ['qwen3vl_zero', 'M2 零样本'],
  ['qwen3vl_lora', 'M3 LoRA'],
  ['bttr_seed7', 'seed7'],
] as const;
const E1_TAG_ORDER = ['integral_sum', 'subscript', 'nested', 'superscript', 'fraction', 'root', 'plain'];
const LENGTH_ORDER = ['short(<=8)', 'medium(9-19)', 'long(>=20)'];
const WRITER_ORDER = ['member1', 'member2', 'member3', 'member4', 'member5', 'member6', 'member7'];

function errorText(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return error instanceof Error ? error.message : String(error);
}

function pct(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function draftFrom(row: E3ReviewCase) {
  return {...row.saved_review, error_types: [...row.saved_review.error_types]};
}

function GroupTable({
  rows,
  title,
  corpus,
  groupType,
  order,
}: {
  rows: E3GroupMetric[];
  title: string;
  corpus: string;
  groupType: string;
  order?: string[];
}) {
  const selected = rows.filter(
    (row) => row.corpus === corpus && row.group_type === groupType && (corpus === 'E1' ? row.split === 'merged' : true),
  );
  const groups = order ?? [...new Set(selected.map((row) => row.group))];
  const models = MODELS.filter(([model]) => selected.some((row) => row.model === model));
  return (
    <section className="e3-table-card">
      <h4>{title}</h4>
      <div className="e3-table-scroll">
        <table className="e3-table">
          <thead>
            <tr>
              <th>分组</th>
              <th>N</th>
              {models.map(([model, label]) => <th key={model}>{label}</th>)}
            </tr>
          </thead>
          <tbody>
            {groups.map((group) => {
              const first = selected.find((row) => row.group === group);
              return (
                <tr key={group}>
                  <td>{group}</td>
                  <td>{first?.n ?? '—'}</td>
                  {models.map(([model]) => {
                    const row = selected.find((item) => item.group === group && item.model === model);
                    return <td key={model}>{row ? pct(row.norm_em) : '—'}</td>;
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function ReviewCase({row}: {row: E3ReviewCase}) {
  const preds = [
    ['M1 BTTR', row.m1_pred, row.m1_raw],
    ['M2 零样本', row.m2_pred, row.m2_raw],
    ['M3 LoRA', row.m3_pred, row.m3_raw],
  ];
  return (
    <div className="e3-case">
      <div className="e3-case-image">
        <img src={api.e3ImageUrl(row.review_id)} alt={row.sample_id} />
        <div className="e3-meta">
          {row.sample_id} · {row.corpus}/{row.split} · {row.model}
          {row.writer_id ? ` · ${row.writer_id}` : ''}
          {row.category ? ` · ${row.category}` : ''}
        </div>
      </div>
      <div className="e3-case-text">
        <div className="e3-gold">
          <b>Gold</b>
          <FormulaPreview latex={row.gold} small />
          <details className="raw-output sample-raw">
            <summary>Raw</summary><pre>{row.gold_raw || row.gold || '—'}</pre>
          </details>
        </div>
        {row.pred && (
          <div className="e3-review-target">
            <b>当前复核：{row.model}</b>
            <FormulaPreview latex={row.pred} small />
            <details className="raw-output sample-raw">
              <summary>Raw</summary><pre>{row.pred_raw || row.pred || '—'}</pre>
            </details>
          </div>
        )}
        <div className="e3-pred-grid">
          {preds.map(([label, value, raw]) => (
            <div key={label}>
              <b>{label}</b>
              <FormulaPreview latex={value} small />
              <details className="raw-output sample-raw">
                <summary>Raw</summary><pre>{raw || value || '—'}</pre>
              </details>
            </div>
          ))}
        </div>
        <div className="e3-chips">
          <span>tags: {row.tags.join(', ') || '—'}</span>
          <span>auto: {row.auto_types.join(', ') || '—'}</span>
          {row.bucket && <span>bucket: {row.bucket}</span>}
        </div>
      </div>
    </div>
  );
}

export default function E3Review() {
  const [reviewer, setReviewer] = useState(() => {
    try { return localStorage.getItem('cogniverse.e3.reviewer') || 'reviewer1'; } catch { return 'reviewer1'; }
  });
  const [reviewerInput, setReviewerInput] = useState(reviewer);
  const [summary, setSummary] = useState<E3Summary | null>(null);
  const [list, setList] = useState<E3ReviewList | null>(null);
  const [subset, setSubset] = useState('');
  const [status, setStatus] = useState('');
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState<E3ReviewCase['saved_review'] | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const limit = 20;

  const loadSummary = useCallback(async (who: string) => {
    try {
      setSummary(await api.e3Summary(who));
    } catch (error) {
      setMessage(`E3 分析读取失败：${errorText(error)}`);
    }
  }, []);

  const loadList = useCallback(async (who: string, nextOffset = offset) => {
    try {
      const data = await api.e3Reviews({
        reviewer: who, subset: subset || undefined, status: status || undefined,
        q: query || undefined, offset: nextOffset, limit,
      });
      setList(data);
      if (!data.rows.some((row) => row.review_id === selectedId)) {
        setSelectedId(data.rows[0]?.review_id ?? null);
      }
    } catch (error) {
      setMessage(`E3 复核列表读取失败：${errorText(error)}`);
    }
  }, [offset, query, selectedId, status, subset]);

  useEffect(() => { void loadSummary(reviewer); void loadList(reviewer, 0); }, [reviewer]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { void loadList(reviewer, 0); }, [subset, status]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const row = list?.rows.find((item) => item.review_id === selectedId);
    setDraft(row ? draftFrom(row) : null);
  }, [list, selectedId]);

  const current = useMemo(
    () => list?.rows.find((row) => row.review_id === selectedId) ?? null,
    [list, selectedId],
  );
  const isErrorSample = Boolean(current?.subset.endsWith('error_sample'));
  const progress = summary?.summary.progress;
  const reviewComplete = Boolean(progress && progress.total > 0 && progress.reviewed === progress.total);
  const groups = summary?.analysis.groups ?? [];

  const save = async (next: boolean, reviewStatus: 'pending' | 'reviewed') => {
    if (!current || !draft || saving) return;
    setSaving(true);
    setMessage(null);
    try {
      const updated = await api.e3SaveReview(current.review_id, {
        reviewer,
        error_types: draft.error_types,
        simplification_or_correction: draft.simplification_or_correction,
        script_attachment: draft.script_attachment,
        denominator_scope: draft.denominator_scope,
        data_issue: draft.data_issue,
        notes: draft.notes,
        review_status: reviewStatus,
      });
      setList((previous) => previous ? {
        ...previous,
        rows: previous.rows.map((row) => row.review_id === updated.review_id ? updated : row),
      } : previous);
      setDraft(draftFrom(updated));
      await loadSummary(reviewer);
      setMessage(reviewStatus === 'reviewed' ? '已保存并标为已复核。' : '草稿已保存。');
      if (status === 'pending' && reviewStatus === 'reviewed') {
        // The saved row no longer matches the active filter; reload so the
        // queue and "未复核" count stay truthful.
        await loadList(reviewer, offset);
      } else if (next) {
        const index = list?.rows.findIndex((row) => row.review_id === current.review_id) ?? -1;
        const following = index >= 0 ? list?.rows[index + 1] : undefined;
        if (following) setSelectedId(following.review_id);
        else if (list && offset + limit < list.filtered) {
          const nextOffset = offset + limit;
          setOffset(nextOffset);
          await loadList(reviewer, nextOffset);
        }
      }
    } catch (error) {
      setMessage(`保存失败：${errorText(error)}`);
    } finally {
      setSaving(false);
    }
  };

  const toggleError = (value: string) => {
    if (!draft) return;
    setDraft({
      ...draft,
      error_types: draft.error_types.includes(value)
        ? draft.error_types.filter((item) => item !== value)
        : [...draft.error_types, value],
    });
  };

  return (
    <main className="e3-view">
      <section className="e3-header">
        <div>
          <span className="eyebrow">E3 · 结构/长度分组与失败复核</span>
          <h2>E3 复核工作台</h2>
          <p>{reviewComplete ? '单人复核已完成（reviewer1）；第二 reviewer/双人仲裁待补。你的保存按 reviewer 名称记录。' : '自动分组已完成；当前预填为 assistant 单人 provisional。你的保存按 reviewer 名称记录，第二 reviewer 可换名称复用同一表单。'}</p>
        </div>
        <div className="e3-reviewer-box">
          <label>复核人
            <input value={reviewerInput} onChange={(event) => setReviewerInput(event.target.value)} maxLength={64} />
          </label>
          <button type="button" onClick={() => {
            const value = reviewerInput.trim() || 'reviewer1';
            setReviewer(value);
            try { localStorage.setItem('cogniverse.e3.reviewer', value); } catch { /* noop */ }
            setOffset(0);
            setSelectedId(null);
          }}>切换</button>
          <a className="button-link" href={api.e3ExportUrl(reviewer)}>导出复核 CSV</a>
        </div>
      </section>

      <section className="e3-howto">
        <b>怎么复核（单人方案；第二 reviewer 可复用）</b>
        <ol>
          <li>先看原图和 Gold，再对照 M1/M2/M3；<code>auto</code> 标签只是候选，不是答案。</li>
          <li>勾选错误类型；再判断“擅自化简/纠正”“上下标附着”“分母/根式范围”。</li>
          <li>E2 样本额外判断数据问题（照片/编号、标签、可读性）；E1 不需要。</li>
          <li>“保存并下一例”会标为已复核；暂时拿不准用“保存草稿”。导出 CSV 可交给第二 reviewer。</li>
        </ol>
      </section>

      {message && <div className="e3-message">{message}</div>}

      {progress && (
        <section className="e3-progress">
          <div><b>{progress.reviewed}</b> / {progress.total} 已复核</div>
          <div className="e3-progress-track"><span style={{width: `${progress.total ? (progress.reviewed / progress.total) * 100 : 0}%`}} /></div>
          <div className="e3-progress-note">
            总样本 104 条 · 当前 reviewer：{reviewer} · {reviewComplete ? '单人复核完成' : '单人 provisional'} · 第二 reviewer 待补
            {summary?.summary.two_person_reviewed === false ? ' · 双人复核未完成' : ''}
          </div>
        </section>
      )}

      <section className="e3-analysis">
        <h3>分析结果</h3>
        <p className="muted">E1 为 test14/16/19 合并；E2 为 photo_test。结构是多标签，N 不能相加当总样本。</p>
        <div className="e3-table-grid">
          <GroupTable rows={groups} title="E1 结构（Norm-EM）" corpus="E1" groupType="tag" order={E1_TAG_ORDER} />
          <GroupTable rows={groups} title="E1 长度（train tertile）" corpus="E1" groupType="length_train" order={LENGTH_ORDER} />
          <GroupTable rows={groups} title="E2 结构（Norm-EM）" corpus="E2" groupType="tag" order={E1_TAG_ORDER} />
          <GroupTable rows={groups} title="E2 长度（train tertile）" corpus="E2" groupType="length_train" order={LENGTH_ORDER} />
          <GroupTable rows={groups} title="E2 writer（Norm-EM）" corpus="E2" groupType="writer" order={WRITER_ORDER} />
        </div>
        <div className="e3-figure-grid">
          {['e1_structure', 'e1_length', 'e2_structure', 'error_types', 'cross_model'].map((name) => (
            <figure key={name}>
              <img src={api.e3FigureUrl(name)} alt={name} />
              <figcaption>{name.replaceAll('_', ' ')}</figcaption>
            </figure>
          ))}
        </div>
      </section>

      <section className="e3-review">
        <div className="e3-filter-row">
          <label>子集
            <select value={subset} onChange={(event) => { setSubset(event.target.value); setOffset(0); }}>
              {SUBSETS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label>状态
            <select value={status} onChange={(event) => { setStatus(event.target.value); setOffset(0); }}>
              <option value="">全部</option>
              <option value="pending">未复核</option>
              <option value="reviewed">已复核</option>
            </select>
          </label>
          <label className="e3-search">搜索
            <input value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => {
              if (event.key === 'Enter') { setOffset(0); void loadList(reviewer, 0); }
            }} placeholder="sample_id / gold / pred" />
          </label>
          <button type="button" onClick={() => { setOffset(0); void loadList(reviewer, 0); }}>查询</button>
          <span className="muted">{list ? `${list.filtered} 条匹配 · 本页 ${list.rows.length} 条` : '加载中…'}</span>
        </div>

        <div className="e3-workbench">
          <aside className="e3-queue">
            {list?.rows.map((row) => (
              <button
                type="button"
                key={row.review_id}
                className={`e3-queue-item ${row.review_id === selectedId ? 'active' : ''} ${row.saved_review.review_status === 'reviewed' ? 'done' : ''}`}
                onClick={() => setSelectedId(row.review_id)}
              >
                <span>{row.review_id}</span>
                <small>{row.subset} · {row.sample_id}</small>
                <small>{row.saved_review.review_status === 'reviewed' ? '已复核' : '未复核'}</small>
              </button>
            ))}
            {!list?.rows.length && <div className="muted">没有匹配的复核样本。</div>}
            {list && (
              <div className="e3-pager">
                <button type="button" disabled={offset <= 0} onClick={() => { const next = Math.max(0, offset - limit); setOffset(next); void loadList(reviewer, next); }}>上一页</button>
                <span>{Math.floor(offset / limit) + 1} / {Math.max(1, Math.ceil(list.filtered / limit))}</span>
                <button type="button" disabled={offset + limit >= list.filtered} onClick={() => { const next = offset + limit; setOffset(next); void loadList(reviewer, next); }}>下一页</button>
              </div>
            )}
          </aside>

          <div className="e3-editor">
            {current && draft ? (
              <>
                <ReviewCase row={current} />
                <div className={`e3-case-hint ${current.subset}`}>
                  {current.subset === 'e1_cross_model' && (
                    <>跨模型对照案例：这条不一定是“某个模型犯错”。<b>bucket</b> 说明为何选中（both_vlm_correct / only_lora_correct / only_zero_correct / both_vlm_wrong / m1_correct_both_vlm_wrong）；请在三模型输出间比较，用备注记录差异，不需要强行填错误类型。</>
                  )}
                  {current.subset === 'e2_correct_qa' && (
                    <>正确样本数据 QA：三模型都答对，选它是为了检查照片、编号、Gold 是否一致；不需要填错误类型，只需判断数据问题。</>
                  )}
                  {isErrorSample && (
                    <>错误样本：当前复核模型是 <b>{current.model}</b>，该模型在冻结评分中为错误；其他模型可能答对。错误类型请针对当前复核模型填写。</>
                  )}
                </div>
                <div className="e3-form">
                  {isErrorSample && (
                    <>
                      <fieldset>
                        <legend>错误类型（可多选，针对当前复核模型）</legend>
                        <div className="e3-checkboxes">
                          {ERROR_TYPES.map(([value, label]) => (
                            <label key={value}>
                              <input type="checkbox" checked={draft.error_types.includes(value)} onChange={() => toggleError(value)} />
                              {label}
                            </label>
                          ))}
                        </div>
                      </fieldset>
                      <div className="e3-form-grid">
                        <label>擅自化简/纠正
                          <select value={draft.simplification_or_correction} onChange={(event) => setDraft({...draft, simplification_or_correction: event.target.value})}>
                            {FLAG_OPTIONS.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
                          </select>
                        </label>
                        <label>上下标附着
                          <select value={draft.script_attachment} onChange={(event) => setDraft({...draft, script_attachment: event.target.value})}>
                            {FLAG_OPTIONS.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
                          </select>
                        </label>
                        <label>分母/根式范围
                          <select value={draft.denominator_scope} onChange={(event) => setDraft({...draft, denominator_scope: event.target.value})}>
                            {FLAG_OPTIONS.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
                          </select>
                        </label>
                      </div>
                    </>
                  )}
                  {current.corpus === 'E2' && (
                    <div className="e3-form-grid">
                      <label>数据问题
                        <select value={draft.data_issue} onChange={(event) => setDraft({...draft, data_issue: event.target.value})}>
                          {DATA_ISSUES.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
                        </select>
                      </label>
                    </div>
                  )}
                  <label className="e3-notes">备注
                    <textarea value={draft.notes} onChange={(event) => setDraft({...draft, notes: event.target.value})} rows={4} maxLength={4000} placeholder="例如：漏掉求和上限；不是数据错误；上下标位置互换…" />
                  </label>
                  <div className="e3-actions">
                    <button type="button" className="secondary" disabled={saving} onClick={() => void save(false, 'pending')}>保存草稿</button>
                    <button type="button" disabled={saving} onClick={() => void save(true, 'reviewed')}>保存并下一例</button>
                    <button type="button" className="secondary" disabled={saving} onClick={() => void save(false, 'reviewed')}>只保存为已复核</button>
                    <span className="muted">自动标签只是提示，请按图像/公式判断。</span>
                  </div>
                </div>
              </>
            ) : (
              <div className="e3-empty">当前筛选下没有待复核样本。</div>
            )}
          </div>
        </div>
      </section>
    </main>
  );
}
