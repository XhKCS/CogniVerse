import type {Prediction} from '../types';
import FormulaPreview from './FormulaPreview';
import StatusBadge from './StatusBadge';

export default function ResultCard({
  prediction,
  label,
  value,
  onChange,
  onCopy,
  onInsert,
  inserting,
}: {
  prediction: Prediction;
  label: string;
  value: string;
  onChange: (value: string) => void;
  onCopy: () => void;
  onInsert: () => void;
  inserting: boolean;
}) {
  const done = prediction.status === 'ok' || prediction.status === 'invalid';
  const dirty = value !== prediction.latex_pred;
  return (
    <article className="result-card">
      <header className="result-head">
        <div>
          <h3>{label}</h3>
          <p className="muted">
            revision <code>{prediction.revision ? prediction.revision.slice(0, 12) : '—'}</code>
            {prediction.latency_ms != null && ` · ${prediction.latency_ms.toFixed(0)} ms`}
            {prediction.generated_tokens != null && ` · ${prediction.generated_tokens} tokens`}
          </p>
        </div>
        <StatusBadge status={prediction.status} />
      </header>

      {prediction.status === 'pending' || prediction.status === 'running' ? (
        <div className="result-wait">
          <span className="pulse" /> 等待 GPU 串行处理
        </div>
      ) : done ? (
        <>
          <div className="preview-box">
            <FormulaPreview latex={value} small />
          </div>
          <label className="field-label" htmlFor={`latex-${prediction.id}`}>
            可编辑 LaTeX {dirty && <span className="dirty">· 已修改</span>}
          </label>
          <textarea
            id={`latex-${prediction.id}`}
            className="latex-editor small"
            value={value}
            onChange={(event) => onChange(event.target.value)}
            spellCheck={false}
            rows={3}
          />
          {prediction.renderable === false && (
            <p className="inline-error">后端 KaTeX 校验未通过；可修正后插入。</p>
          )}
          {prediction.error_code && (
            <p className="inline-error">
              状态码：<code>{prediction.error_code}</code>
            </p>
          )}
          <div className="actions tight">
            <button type="button" className="button tiny ghost" onClick={onCopy}>
              复制
            </button>
            <button
              type="button"
              className="button tiny"
              onClick={onInsert}
              disabled={inserting || !value.trim()}
            >
              {inserting ? '插入中…' : '插入到笔记'}
            </button>
          </div>
          <details className="raw-output">
            <summary>原始输出</summary>
            <pre>{prediction.raw_output || '（空）'}</pre>
          </details>
        </>
      ) : (
        <div className="result-error">
          <p>
            错误码：<code>{prediction.error_code ?? 'UNKNOWN'}</code>
          </p>
          {prediction.error_message && <p className="muted">{prediction.error_message}</p>}
        </div>
      )}
    </article>
  );
}
