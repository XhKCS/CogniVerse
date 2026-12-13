import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {api, ApiError} from '../api';
import type {
  ExperimentDashboard as DashboardData,
  ExperimentLive,
  ExperimentRun,
  ExperimentRunDetail,
  ExperimentSample,
  TrainingRun,
} from '../types';
import FormulaPreview from './FormulaPreview';

const REFRESH_MS = 3000;

function errorText(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return error instanceof Error ? error.message : String(error);
}

function percent(value: number | null | undefined): string {
  return value === null || value === undefined ? '—' : `${(value * 100).toFixed(2)}%`;
}

function number(value: number | null | undefined, digits = 1): string {
  return value === null || value === undefined ? '—' : value.toFixed(digits);
}

function dateTime(value: string | null | undefined): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function statusTone(status: string): string {
  const value = status.toUpperCase();
  if (['COMPLETED', 'READY', 'PASS', 'RUNNING'].includes(value)) return 'good';
  if (['BLOCKED', 'FAILED', 'STALLED', 'ERROR'].includes(value)) return 'bad';
  if (['PLANNED', 'SCORED_PENDING', 'STARTING', 'PARTIAL'].includes(value)) return 'warn';
  return 'info';
}

function LineChart({
  points,
  label,
  color,
  format = (value: number) => value.toFixed(3),
}: {
  points: {x: number; y: number}[];
  label: string;
  color: string;
  format?: (value: number) => string;
}) {
  const width = 640;
  const height = 210;
  const pad = {left: 54, right: 18, top: 22, bottom: 34};
  if (!points.length) {
    return <div className="chart-empty">尚无数据</div>;
  }
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const spanX = maxX - minX || 1;
  const spanY = maxY - minY || 1;
  const sx = (value: number) => pad.left + ((value - minX) / spanX) * (width - pad.left - pad.right);
  const sy = (value: number) => height - pad.bottom - ((value - minY) / spanY) * (height - pad.top - pad.bottom);
  const path = points.map((point, index) => `${index ? 'L' : 'M'}${sx(point.x).toFixed(1)},${sy(point.y).toFixed(1)}`).join(' ');
  const grid = [0, 0.25, 0.5, 0.75, 1].map((fraction) => {
    const y = pad.top + fraction * (height - pad.top - pad.bottom);
    return {y, value: maxY - fraction * spanY};
  });
  return (
    <div className="chart-card">
      <div className="chart-title">
        <strong>{label}</strong>
        <span className="muted">n={points.length}</span>
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} className="line-chart" role="img" aria-label={label}>
        {grid.map((line) => (
          <g key={line.y}>
            <line x1={pad.left} x2={width - pad.right} y1={line.y} y2={line.y} className="chart-grid" />
            <text x={pad.left - 8} y={line.y + 4} textAnchor="end" className="chart-axis-label">
              {format(line.value)}
            </text>
          </g>
        ))}
        <path d={path} fill="none" stroke={color} strokeWidth={2.2} strokeLinejoin="round" strokeLinecap="round" />
        {points.map((point, index) => (
          <circle key={`${point.x}-${index}`} cx={sx(point.x)} cy={sy(point.y)} r={2.6} fill={color}>
            <title>{`x=${point.x}, ${format(point.y)}`}</title>
          </circle>
        ))}
        <text x={(pad.left + width - pad.right) / 2} y={height - 8} textAnchor="middle" className="chart-axis-label">
          epoch
        </text>
      </svg>
    </div>
  );
}

function BarChart({runs}: {runs: ExperimentRun[]}) {
  const shown = runs.filter((run) => typeof run.norm_em === 'number').slice(0, 12);
  if (!shown.length) return <div className="chart-empty">尚无主结果</div>;
  const max = Math.max(0.0001, ...shown.map((run) => run.norm_em as number));
  return (
    <div className="bar-chart">
      {shown.map((run) => (
        <div className="bar-row" key={`${run.run_id}-${run.source}`}>
          <span className="bar-label" title={run.run_id}>
            {run.model_id} · {run.split}
          </span>
          <div className="bar-track">
            <span style={{width: `${Math.max(1, ((run.norm_em as number) / max) * 100)}%`}} />
          </div>
          <strong>{percent(run.norm_em)}</strong>
        </div>
      ))}
    </div>
  );
}

function RunRow({run, onOpen}: {run: ExperimentRun; onOpen: (runId: string) => void}) {
  return (
    <tr>
      <td><code>{run.run_id}</code></td>
      <td>{run.model_id}</td>
      <td>{run.split}</td>
      <td>{run.purpose}</td>
      <td className="numeric">{percent(run.norm_em)}</td>
      <td className="numeric">{percent(run.raw_em)}</td>
      <td className="numeric">{percent(run.ser)}</td>
      <td className="numeric">{percent(run.ned)}</td>
      <td className="numeric">{number(run.p50_ms)} ms</td>
      <td className="numeric">{run.samples ?? '—'}</td>
      <td className="muted">{dateTime(run.updated_at)}</td>
      <td><button type="button" className="button tiny ghost" onClick={() => onOpen(run.run_id)}>详情</button></td>
    </tr>
  );
}

export default function ExperimentDashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [live, setLive] = useState<ExperimentLive | null>(null);
  const [error, setError] = useState('');
  const [selectedTraining, setSelectedTraining] = useState('');
  const [selectedRun, setSelectedRun] = useState(() => new URLSearchParams(window.location.search).get('run') ?? '');
  const refreshing = useRef(false);

  const refresh = useCallback(async () => {
    if (refreshing.current) return;
    refreshing.current = true;
    try {
      const [dashboard, snapshot] = await Promise.all([
        api.experimentsDashboard(),
        api.experimentsLive(),
      ]);
      setData(dashboard);
      setLive(snapshot);
      setError('');
      setSelectedTraining((previous) => {
        if (previous && dashboard.training.some((run) => run.run_id === previous)) return previous;
        return dashboard.training[0]?.run_id ?? '';
      });
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      refreshing.current = false;
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = setInterval(() => void refresh(), REFRESH_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    const url = new URL(window.location.href);
    if (selectedRun) url.searchParams.set('run', selectedRun);
    else url.searchParams.delete('run');
    window.history.replaceState({}, '', url);
  }, [selectedRun]);

  const training = useMemo(
    () => data?.training.find((run) => run.run_id === selectedTraining) ?? data?.training[0],
    [data, selectedTraining],
  );

  const latestRun = data?.runs[0];
  const plan = data?.plan as {status?: string; official_test_started?: boolean} | null | undefined;

  return (
    <section className="experiment-page" aria-label="实验看板">
      <div className="experiment-head">
        <div>
          <h2>实验看板</h2>
          <p className="muted">
            结果来自 <code>results/runs/*/scored/metrics.json</code> 与训练日志；每 3 秒刷新实时进度。
          </p>
        </div>
        <div className="actions">
          <span className={`badge ${plan?.official_test_started ? 'good' : 'warn'}`}>
            {plan?.official_test_started ? '官方 test 已启动' : '官方 test 等待确认'}
          </span>
          <button type="button" className="button tiny ghost" onClick={() => void refresh()}>
            刷新
          </button>
        </div>
      </div>
      {error && <p className="inline-error">看板读取失败：{error}</p>}

      <div className="stat-grid">
        <article className="stat-card">
          <span>实验计划</span>
          <strong>{data?.plan ? String(plan?.status ?? '已加载') : '未生成'}</strong>
          <small>{data?.plan ? 'results/experiment_plan.json' : '先运行 build_experiment_plan.py'}</small>
        </article>
        <article className="stat-card">
          <span>已完成评测</span>
          <strong>{data?.counts.runs ?? 0}</strong>
          <small>最近：{latestRun ? latestRun.run_id : '—'}</small>
        </article>
        <article className="stat-card">
          <span>活跃评测 / 训练</span>
          <strong>{live ? `${live.active_evaluations} / ${live.active_training}` : '—'}</strong>
          <small>队列 {live?.queue_active ?? 0}</small>
        </article>
        <article className="stat-card">
          <span>photo_test</span>
          <strong>{data?.data.photo_test ?? 0}</strong>
          <small>冻结清单样本数</small>
        </article>
      </div>

      <section className="panel dashboard-panel">
        <div className="panel-title">
          <h2>指标说明</h2>
          <span className="step-note">先把这些看懂，再看数字</span>
        </div>
        <div className="metric-definitions">
          <article><strong>Norm-EM</strong><p>规范化精确匹配：去掉 <code>$</code>、空白、<code>\dfrac</code> 等格式差异后，预测 LaTeX token 与真值完全一致的比例。<b>主指标，越高越好。</b></p></article>
          <article><strong>Raw EM</strong><p>原始精确匹配：模型原始字符串与真值逐字符完全相同。<b>对空格、<code>$...$</code> 很敏感</b>，主要看格式合规，不作为主准确率。</p></article>
          <article><strong>SER</strong><p>符号错误率：预测与真值的 LaTeX token 编辑距离总和 ÷ 真值 token 总数。<b>越低越好</b>，是部分正确诊断；长公式权重大。</p></article>
          <article><strong>NED</strong><p>归一化编辑距离：逐样本编辑距离 ÷ 较长序列长度，再平均。<b>越低越好，0 为完美</b>；每个样本等权。</p></article>
          <article><strong>Render / Failure</strong><p>Render：KaTeX 能渲染的非空预测比例；Failure：状态非 ok（invalid/timeout/error/TRUNCATED）的比例。<b>都不是准确率</b>，失败仍计入分母。</p></article>
          <article><strong>p50 / p95</strong><p>单样本推理时延的中位数 / 95 分位，单位 ms；口径是单卡、batch=1，不含 Web 网络和页面渲染。</p></article>
        </div>
      </section>

      <div className="dashboard-grid">
        <section className="panel dashboard-panel">
          <div className="panel-title">
            <h2>实验计划状态</h2>
            <span className="step-note">P0 → P1 → P2</span>
          </div>
          <div className="plan-grid">
            {(data?.plan_status ?? []).map((item) => (
              <article className={`plan-card ${statusTone(item.status)}`} key={item.id}>
                <header>
                  <strong>{item.id}</strong>
                  <span className={`badge ${statusTone(item.status)}`}>{item.status}</span>
                </header>
                <p>{item.title}</p>
                <small>
                  {item.completed}/{item.expected} 完成 · {item.running} 运行中 · {item.priority}
                </small>
                {item.note && <small className="muted">{item.note}</small>}
              </article>
            ))}
            {!data?.plan_status.length && <div className="chart-empty">尚无实验计划</div>}
          </div>
        </section>

        <section className="panel dashboard-panel">
          <div className="panel-title">
            <h2>实时监控</h2>
            <span className="step-note">GPU · 队列 · 进度</span>
          </div>
          <div className="gpu-grid">
            {(live?.gpu ?? []).map((gpu) => (
              <article className="gpu-card" key={gpu.index}>
                <header>
                  <strong>GPU {gpu.index}</strong>
                  <span className="badge info">{gpu.util_pct}%</span>
                </header>
                <p>{gpu.name}</p>
                <div className="meter">
                  <span style={{width: `${Math.min(100, (gpu.used_mib / Math.max(1, gpu.total_mib)) * 100)}%`}} />
                </div>
                <small>
                  {gpu.used_mib} / {gpu.total_mib} MiB · 空闲 {gpu.free_mib} MiB
                </small>
              </article>
            ))}
            {!live?.gpu.length && <div className="chart-empty">无法读取 nvidia-smi</div>}
          </div>
          <div className="live-list">
            {(live?.evaluations ?? []).slice(0, 8).map((run) => (
              <article className="live-row" key={`${run.run_id}-${run.source}`}>
                <div>
                  <strong>{run.run_id}</strong>
                  <small>
                    {run.model_id} · {run.split} · {run.done}/{run.expected} · 错误 {run.errors}
                  </small>
                </div>
                <div className="live-progress">
                  <div className="meter">
                    <span style={{width: `${Math.min(100, run.progress * 100)}%`}} />
                  </div>
                  <small>{Math.round(run.progress * 100)}%</small>
                </div>
                <span className={`badge ${statusTone(run.status)}`}>{run.status}</span>
              </article>
            ))}
            {!live?.evaluations.length && <div className="chart-empty">暂无评测 run</div>}
            {(live?.training ?? []).filter((run) => run.status === 'running').map((run) => (
              <article className="live-row" key={`training-${run.run_id}`}>
                <div>
                  <strong>训练 · {run.run_id}</strong>
                  <small>epoch {run.epoch ?? '—'} / {run.max_epochs ?? '—'} · loss {number(run.train_loss, 4)}</small>
                </div>
                <div className="live-progress">
                  <div className="meter">
                    <span style={{width: `${Math.min(100, (run.progress ?? 0) * 100)}%`}} />
                  </div>
                  <small>{Math.round((run.progress ?? 0) * 100)}%</small>
                </div>
                <span className={`badge ${statusTone(run.status)}`}>{run.status}</span>
              </article>
            ))}
          </div>
        </section>
      </div>

      <section className="panel dashboard-panel">
        <div className="panel-title">
          <h2>主结果对比</h2>
          <span className="step-note">Norm-EM，按 run 展示</span>
        </div>
        <BarChart runs={data?.runs ?? []} />
      </section>

      <section className="panel dashboard-panel">
        <div className="panel-title">
          <h2>已完成评测结果</h2>
          <span className="step-note">raw predictions → metrics.json</span>
        </div>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>run</th><th>model</th><th>split</th><th>purpose</th>
                <th title="规范化精确匹配，越高越好">Norm-EM</th><th title="原始字符串精确匹配，主要看格式">Raw EM</th><th title="符号错误率，越低越好">SER</th><th title="归一化编辑距离，越低越好">NED</th>
                <th title="单卡 batch=1 中位时延">p50</th><th>n</th><th>更新</th><th>详情</th>
              </tr>
            </thead>
            <tbody>
              {(data?.runs ?? []).map((run) => <RunRow key={`${run.run_id}-${run.source}`} run={run} onOpen={setSelectedRun} />)}
            </tbody>
          </table>
          {!data?.runs.length && <div className="chart-empty">尚无已评分 run</div>}
        </div>
      </section>

      {selectedRun && (
        <RunDetailPanel
          runId={selectedRun}
          onSelectRun={setSelectedRun}
          onClose={() => setSelectedRun('')}
        />
      )}

      <section className="panel dashboard-panel">
        <div className="panel-title">
          <h2>训练曲线</h2>
          <select value={selectedTraining} onChange={(event) => setSelectedTraining(event.target.value)}>
            {(data?.training ?? []).map((run) => (
              <option value={run.run_id} key={run.run_id}>{run.run_id}</option>
            ))}
          </select>
        </div>
        {training ? <TrainingView run={training} /> : <div className="chart-empty">暂无训练记录</div>}
      </section>
    </section>
  );
}

function TrainingView({run}: {run: TrainingRun}) {
  const lossPoints = run.curve
    .filter((row) => typeof row.train_loss === 'number' && typeof row.epoch === 'number')
    .map((row) => ({x: row.epoch as number, y: row.train_loss as number}));
  const valPoints = run.curve
    .map((row) => ({
      x: row.epoch,
      y: row.val_norm_em ?? row.val_ExpRate,
    }))
    .filter((row): row is {x: number; y: number} => typeof row.x === 'number' && typeof row.y === 'number');
  return (
    <div>
      <div className="training-meta">
        <span className={`badge ${statusTone(run.status)}`}>{run.status}</span>
        <span>epoch {run.epoch ?? '—'} / {run.max_epochs ?? '—'}</span>
        <span>step {run.step ?? '—'}</span>
        <span>best {run.best_metric === null ? '—' : run.best_metric.toFixed(4)}</span>
        <span className="muted">更新 {dateTime(run.updated_at)}</span>
      </div>
      <div className="chart-grid">
        <LineChart points={lossPoints} label="train loss" color="var(--blue)" />
        <LineChart points={valPoints} label="validation metric" color="var(--green)" format={(value) => value.toFixed(3)} />
      </div>
    </div>
  );
}

function RunDetailPanel({
  runId,
  onSelectRun,
  onClose,
}: {
  runId: string;
  onSelectRun: (runId: string) => void;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<ExperimentRunDetail | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorsOnly, setErrorsOnly] = useState(false);
  const [tag, setTag] = useState('');
  const [writer, setWriter] = useState('');
  const [queryDraft, setQueryDraft] = useState('');
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const limit = 25;
  const requestSeq = useRef(0);

  useEffect(() => {
    setTag('');
    setWriter('');
    setQuery('');
    setQueryDraft('');
    setOffset(0);
    setErrorsOnly(false);
  }, [runId]);

  const load = useCallback(async () => {
    const seq = ++requestSeq.current;
    setLoading(true);
    try {
      const next = await api.experimentRun(runId, {
        errorsOnly,
        tag: tag || undefined,
        writer: writer || undefined,
        q: query || undefined,
        offset,
        limit,
      });
      if (seq === requestSeq.current) {
        setDetail(next);
        setError('');
      }
    } catch (reason) {
      if (seq === requestSeq.current) {
        setError(errorText(reason));
        setDetail(null);
      }
    } finally {
      if (seq === requestSeq.current) setLoading(false);
    }
  }, [runId, errorsOnly, tag, writer, query, offset]);

  useEffect(() => {
    void load();
  }, [load]);

  const metrics = (detail?.run.metrics ?? {}) as Record<string, number | null>;
  const tagStats = detail?.summary.tag_stats ?? [];
  const writerStats = detail?.summary.writer_stats ?? [];
  const page = detail?.pagination;
  const start = page && page.filtered > 0 ? page.offset + 1 : 0;
  const end = page ? Math.min(page.offset + page.limit, page.filtered) : 0;

  const applyQuery = () => {
    setOffset(0);
    setQuery(queryDraft.trim());
  };

  return (
    <section className="panel dashboard-panel run-detail" aria-label="实验详情">
      <div className="panel-title run-detail-title">
        <div>
          <h2>实验详情 <code>{runId}</code></h2>
          <p className="muted">
            {detail ? `${detail.run.model_id} · ${detail.run.split} · ${detail.run.purpose}` : '读取 samples/predictions/metrics…'}
            {detail?.run.updated_at ? ` · 更新 ${dateTime(detail.run.updated_at)}` : ''}
          </p>
        </div>
        <div className="actions">
          {detail?.available_runs && detail.available_runs.length > 1 && (
            <label className="inline-field">
              模型 / run
              <select value={runId} onChange={(event) => onSelectRun(event.target.value)}>
                {detail.available_runs.map((run) => (
                  <option value={run.run_id} key={run.run_id}>
                    {run.model_id} · {run.run_id}
                  </option>
                ))}
              </select>
            </label>
          )}
          <button type="button" className="button tiny ghost" onClick={load} disabled={loading}>刷新</button>
          <button type="button" className="button tiny ghost" onClick={onClose}>关闭</button>
        </div>
      </div>

      {error && <p className="inline-error">实验详情读取失败：{error}</p>}
      {!detail && loading && <div className="chart-empty">正在读取实验详情…</div>}

      {detail && (
        <>
          <div className="stat-grid detail-stat-grid">
            <article className="stat-card"><span>样本</span><strong>{detail.summary.samples}</strong><small>当前 run 完整分母</small></article>
            <article className="stat-card"><span>正确</span><strong>{detail.summary.correct}</strong><small>Norm-EM = {percent(detail.summary.correct / Math.max(1, detail.summary.samples))}</small></article>
            <article className="stat-card"><span>错误</span><strong>{detail.summary.errors}</strong><small>含格式/结构/符号错误</small></article>
            <article className="stat-card"><span>Failure</span><strong>{detail.summary.failure}</strong><small>{percent(detail.summary.failure_rate)} · 状态非 ok</small></article>
          </div>

          <div className="run-analysis">
            <strong>自动摘要：</strong>
            本 run 错误率 {percent(detail.summary.analysis.error_rate)}（{detail.summary.errors}/{detail.summary.samples}）；
            失败 {detail.summary.failure} 条（{percent(detail.summary.failure_rate)}）。
            {detail.summary.analysis.top_tags.length > 0 && (
              <> 错误最多的结构：{detail.summary.analysis.top_tags.map((item) => `${item.tag}（${item.errors}/${item.n}，Norm-EM ${percent(item.norm_em)}）`).join('、')}。</>
            )}
            {detail.summary.analysis.top_writers.length > 0 && (
              <> 错误最多的 writer：{detail.summary.analysis.top_writers.map((item) => `${item.writer_id}（${item.errors}/${item.n}）`).join('、')}。</>
            )}
            下方 bad case 按符号编辑距离排序，便于查看结构性/长公式错误；这不是人工复核结论。
          </div>

          <div className="run-metric-strip">
            <span className="badge info">Norm-EM {percent(metrics.norm_em)}</span>
            {detail.run.official && (
              <span
                className="badge info"
                title={`官方 SymLG（gold-LaTeX 口径）：${detail.run.official.official_correct}/${detail.run.official.official_total}；仅结构 ${percent(detail.run.official.structure_rate)}`}
              >
                SymLG {percent(detail.run.official.official_exp_rate)}
              </span>
            )}
            <span className="badge info">Raw EM {percent(metrics.raw_em)}</span>
            <span className="badge info">SER {percent(metrics.ser)}</span>
            <span className="badge info">NED {percent(metrics.ned)}</span>
            <span className="badge info">Render {percent(metrics.render_rate)}</span>
            <span className="badge info">p50 {number(metrics.p50_ms)} ms</span>
            {Object.entries(detail.summary.status_counts).map(([status, count]) => (
              <span className={`badge ${status === 'ok' ? 'good' : 'warn'}`} key={status}>{status} {count}</span>
            ))}
          </div>

          <div className="run-detail-grid">
            <section className="run-subpanel">
              <div className="panel-title">
                <h3>重灾区 · 按结构标签</h3>
                <span className="step-note">错误数排序 · 点击筛选</span>
              </div>
              <div className="hotspot-list">
                {tagStats.slice(0, 8).map((item) => (
                  <button
                    type="button"
                    className={`hotspot-row ${tag === item.tag ? 'active' : ''}`}
                    key={item.tag}
                    onClick={() => {
                      setTag(tag === item.tag ? '' : item.tag);
                      setOffset(0);
                    }}
                  >
                    <span>{item.tag}</span>
                    <div className="meter"><span style={{width: `${Math.min(100, (item.errors / Math.max(1, item.n)) * 100)}%`}} /></div>
                    <strong>{item.errors}/{item.n}</strong>
                    <small>{percent(item.norm_em)}</small>
                  </button>
                ))}
                {!tagStats.length && <div className="chart-empty">没有标签统计</div>}
              </div>
            </section>

            <section className="run-subpanel">
              <div className="panel-title">
                <h3>重灾区 · 按 writer</h3>
                <span className="step-note">错误数排序 · 点击筛选</span>
              </div>
              <div className="hotspot-list">
                {writerStats.slice(0, 8).map((item) => (
                  <button
                    type="button"
                    className={`hotspot-row ${writer === item.writer_id ? 'active' : ''}`}
                    key={item.writer_id}
                    onClick={() => {
                      setWriter(writer === item.writer_id ? '' : item.writer_id);
                      setOffset(0);
                    }}
                  >
                    <span>{item.writer_id}</span>
                    <div className="meter"><span style={{width: `${Math.min(100, (item.errors / Math.max(1, item.n)) * 100)}%`}} /></div>
                    <strong>{item.errors}/{item.n}</strong>
                    <small>{percent(item.norm_em)}</small>
                  </button>
                ))}
                {!writerStats.length && <div className="chart-empty">该 split 没有 writer 字段</div>}
              </div>
            </section>
          </div>

          <section className="run-subpanel">
            <div className="panel-title">
              <h3>典型 bad case</h3>
              <span className="step-note">按符号编辑距离排序 · 前 {detail.bad_cases.length} 条，共 {detail.bad_case_count} 条错误</span>
            </div>
            <div className="badcase-grid">
              {detail.bad_cases.map((sample) => (
                <BadCaseCard sample={sample} key={sample.sample_id} />
              ))}
              {!detail.bad_cases.length && <div className="chart-empty">该 run 没有错误样本</div>}
            </div>
          </section>

          <section className="run-subpanel">
            <div className="panel-title">
              <h3>逐例结果</h3>
              <span className="step-note">
                {page ? `${start}–${end} / ${page.filtered}（全量 ${page.total}）` : ''}
              </span>
            </div>
            <div className="detail-filter-row">
              <label className="inline-check">
                <input type="checkbox" checked={errorsOnly} onChange={(event) => { setErrorsOnly(event.target.checked); setOffset(0); }} />
                仅看错误
              </label>
              <label className="inline-field">
                结构
                <select value={tag} onChange={(event) => { setTag(event.target.value); setOffset(0); }}>
                  <option value="">全部</option>
                  {tagStats.map((item) => <option value={item.tag} key={item.tag}>{item.tag} ({item.errors}/{item.n})</option>)}
                </select>
              </label>
              <label className="inline-field">
                writer
                <select value={writer} onChange={(event) => { setWriter(event.target.value); setOffset(0); }}>
                  <option value="">全部</option>
                  {writerStats.map((item) => <option value={item.writer_id} key={item.writer_id}>{item.writer_id} ({item.errors}/{item.n})</option>)}
                </select>
              </label>
              <div className="inline-field grow-field">
                搜索
                <div className="inline-search">
                  <input
                    value={queryDraft}
                    placeholder="sample_id / gold / pred"
                    onChange={(event) => setQueryDraft(event.target.value)}
                    onKeyDown={(event) => { if (event.key === 'Enter') applyQuery(); }}
                  />
                  <button type="button" className="button tiny ghost" onClick={applyQuery}>查找</button>
                </div>
              </div>
            </div>

            <div className="table-scroll detail-table-scroll">
              <table className="data-table sample-table">
                <thead>
                  <tr>
                    <th>图片</th><th>sample / writer</th><th>判定</th><th>Gold</th><th>模型输出</th><th>编辑</th><th>结构</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.samples.map((sample) => (
                    <tr key={sample.sample_id} className={sample.norm_match ? '' : 'error-row'}>
                      <td><img className="sample-thumb" src={sample.image_url} alt={sample.sample_id} loading="lazy" /></td>
                      <td>
                        <code>{sample.sample_id}</code>
                        <br /><small>{sample.writer_id ?? '—'} · {sample.width ?? '—'}×{sample.height ?? '—'}</small>
                      </td>
                      <td>
                        <span className={`badge ${sample.norm_match ? 'good' : 'bad'}`}>{sample.norm_match ? '正确' : '错误'}</span>
                        <br /><small>{sample.status}{sample.error_code ? ` · ${sample.error_code}` : ''}</small>
                      </td>
                      <td>
                        <FormulaPreview latex={sample.gold} small />
                        <details className="raw-output sample-raw">
                          <summary>Raw</summary>
                          <pre>{sample.latex_raw || '—'}</pre>
                        </details>
                      </td>
                      <td>
                        <FormulaPreview latex={sample.latex_pred} small />
                        <details className="raw-output sample-raw">
                          <summary>Raw</summary>
                          <pre>{sample.raw_output || '—'}</pre>
                        </details>
                      </td>
                      <td className="numeric">{sample.symbol_edits ?? '—'}/{sample.target_tokens ?? '—'}</td>
                      <td><small>{sample.tags.join(' / ') || 'plain'}</small></td>
                    </tr>
                  ))}
                  {!detail.samples.length && (
                    <tr><td colSpan={7}><div className="chart-empty">没有符合条件的样本</div></td></tr>
                  )}
                </tbody>
              </table>
            </div>
            <div className="pagination-row">
              <button
                type="button"
                className="button tiny ghost"
                disabled={!page || page.offset <= 0}
                onClick={() => setOffset(Math.max(0, (page?.offset ?? 0) - limit))}
              >
                上一页
              </button>
              <span className="muted">
                {page ? `${start}–${end} / ${page.filtered}` : ''}
              </span>
              <button
                type="button"
                className="button tiny ghost"
                disabled={!page || page.offset + page.limit >= page.filtered}
                onClick={() => setOffset((page?.offset ?? 0) + limit)}
              >
                下一页
              </button>
            </div>
          </section>
        </>
      )}
    </section>
  );
}

function BadCaseCard({sample}: {sample: ExperimentSample}) {
  return (
    <article className="badcase-card">
      <header>
        <div>
          <strong>{sample.sample_id}</strong>
          <small>{sample.tags.join(' / ') || 'plain'} · edit {sample.symbol_edits ?? '—'}/{sample.target_tokens ?? '—'}</small>
        </div>
        <span className={`badge ${sample.norm_match ? 'good' : 'bad'}`}>{sample.status}</span>
      </header>
      <img src={sample.image_url} alt={sample.sample_id} loading="lazy" />
      <div className="badcase-formula">
        <span>Gold</span>
        <div>
          <FormulaPreview latex={sample.gold} small />
          <details className="raw-output"><summary>Raw</summary><pre>{sample.latex_raw || '—'}</pre></details>
        </div>
        <span>Pred</span>
        <div>
          <FormulaPreview latex={sample.latex_pred} small />
          <details className="raw-output"><summary>Raw</summary><pre>{sample.raw_output || '—'}</pre></details>
        </div>
      </div>
    </article>
  );
}
