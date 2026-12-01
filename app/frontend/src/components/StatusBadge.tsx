const STATUS_TEXT: Record<string, string> = {
  queued: '排队中',
  running: '识别中',
  pending: '待处理',
  ok: '成功',
  invalid: '输出无效',
  timeout: '超时',
  error: '失败',
  completed: '完成',
  partial_failed: '部分失败',
  failed: '失败',
  loading: '加载中',
  ready: '就绪',
  unavailable: '不可用',
};

export function statusClass(status: string): string {
  if (status === 'ok' || status === 'completed' || status === 'ready') return 'good';
  if (status === 'invalid' || status === 'partial_failed' || status === 'loading') return 'warn';
  if (status === 'queued' || status === 'running' || status === 'pending') return 'info';
  return 'bad';
}

export default function StatusBadge({status}: {status: string}) {
  return <span className={`badge ${statusClass(status)}`}>{STATUS_TEXT[status] ?? status}</span>;
}

export {STATUS_TEXT};
