import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {api, ApiError} from './api';
import {cropToFile, fullImageRect, rotateFile90, rotateRect90, type CropRect} from './crop';
import CropSelector from './components/CropSelector';
import E3Review from './components/E3Review';
import ExperimentDashboard from './components/ExperimentDashboard';
import MarkdownView from './components/MarkdownView';
import PhotoTestAnnotator from './components/PhotoTestAnnotator';
import ResultCard from './components/ResultCard';
import StatusBadge, {STATUS_TEXT, statusClass} from './components/StatusBadge';
import type {
  ImageInfo,
  Job,
  ModelInfo,
  NoteDetail,
  NoteSummary,
  Prediction,
} from './types';

type Toast = {kind: 'ok' | 'err'; text: string} | null;
type ViewMode = 'split' | 'edit' | 'preview';
type AppView = 'workspace' | 'experiments' | 'e3' | 'annotate';

interface RegionRun {
  id: string;
  index: number;
  rect: CropRect;
  status: string;
  image?: ImageInfo;
  job?: Job;
  error?: string;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const CODE_LANGUAGES = [
  {value: '', label: '默认（自动高亮）'},
  {value: 'java', label: 'Java'},
  {value: 'python', label: 'Python'},
  {value: 'c', label: 'C'},
  {value: 'cpp', label: 'C++'},
  {value: 'javascript', label: 'JavaScript'},
  {value: 'typescript', label: 'TypeScript'},
  {value: 'json', label: 'JSON'},
  {value: 'bash', label: 'bash'},
];

function errorText(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return error instanceof Error ? error.message : String(error);
}

function markdownPreview(value: string): string {
  return value
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/\$\$?/g, ' ')
    .replace(/[#>*_`~|\-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function initialView(): AppView {
  const value = new URLSearchParams(window.location.search).get('view');
  return value === 'experiments' || value === 'e3' || value === 'annotate' ? value : 'workspace';
}

function App() {
  const [appView, setAppView] = useState<AppView>(initialView);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [apiOnline, setApiOnline] = useState(false);
  const [toast, setToast] = useState<Toast>(null);

  const [notes, setNotes] = useState<NoteSummary[]>([]);
  const [noteQuery, setNoteQuery] = useState('');
  const [newNoteName, setNewNoteName] = useState('');
  const [activeNote, setActiveNote] = useState<NoteDetail | null>(null);
  const [draftName, setDraftName] = useState('');
  const [draftContent, setDraftContent] = useState('');
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [viewMode, setViewMode] = useState<ViewMode>('split');
  const [insertOpen, setInsertOpen] = useState(false);
  const [codeLanguage, setCodeLanguage] = useState('');
  const [tableDialogOpen, setTableDialogOpen] = useState(false);
  const [tableRows, setTableRows] = useState(3);
  const [tableCols, setTableCols] = useState(3);
  const [imageUploading, setImageUploading] = useState(false);
  const [imageUploadName, setImageUploadName] = useState('');

  const [sourceFile, setSourceFile] = useState<File | null>(null);
  const [sourceUrl, setSourceUrl] = useState<string | null>(null);
  const [sourceName, setSourceName] = useState('');
  const [sourceRotation, setSourceRotation] = useState(0);
  const [rotating, setRotating] = useState(false);
  const [regions, setRegions] = useState<CropRect[]>([]);
  const [runs, setRuns] = useState<RegionRun[]>([]);
  const [running, setRunning] = useState(false);
  const [editors, setEditors] = useState<Record<string, string>>({});
  const [insertingKey, setInsertingKey] = useState<string | null>(null);

  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const noteImageInputRef = useRef<HTMLInputElement>(null);
  const formulaPanelRef = useRef<HTMLElement>(null);
  const insertMenuRef = useRef<HTMLDivElement>(null);
  const selectionRef = useRef({start: 0, end: 0});
  const activeNoteRef = useRef<NoteDetail | null>(null);
  const draftRef = useRef({name: '', content: ''});
  const queryRef = useRef('');
  const versionRef = useRef(0);
  const savingRef = useRef(false);
  const pendingSaveRef = useRef(false);
  const runTokenRef = useRef(0);
  const selectionInitialized = useRef(false);

  const notify = useCallback((kind: 'ok' | 'err', text: string) => {
    setToast({kind, text});
  }, []);

  const changeView = (next: AppView) => {
    setAppView(next);
    const url = new URL(window.location.href);
    if (next === 'workspace') url.searchParams.delete('view');
    else url.searchParams.set('view', next);
    window.history.replaceState(null, '', url);
  };

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 4200);
    return () => clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    activeNoteRef.current = activeNote;
  }, [activeNote]);

  useEffect(() => {
    draftRef.current = {name: draftName, content: draftContent};
  }, [draftName, draftContent]);

  useEffect(() => {
    queryRef.current = noteQuery;
  }, [noteQuery]);

  useEffect(() => {
    if (!sourceUrl) return;
    return () => URL.revokeObjectURL(sourceUrl);
  }, [sourceUrl]);

  const refreshNotes = useCallback(
    async (query?: string) => {
      const value = query ?? queryRef.current;
      try {
        const data = await api.notes(value);
        setNotes(data.notes);
      } catch (error) {
        notify('err', `笔记列表读取失败：${errorText(error)}`);
      }
    },
    [notify],
  );

  const applyNote = useCallback((note: NoteDetail) => {
    activeNoteRef.current = note;
    setActiveNote(note);
    setDraftName(note.name);
    setDraftContent(note.content_md ?? '');
    setDirty(false);
    versionRef.current += 1;
    selectionRef.current = {
      start: (note.content_md ?? '').length,
      end: (note.content_md ?? '').length,
    };
  }, []);

  const saveDraft = useCallback(async (): Promise<boolean> => {
    const note = activeNoteRef.current;
    if (!note) return true;
    if (savingRef.current) {
      pendingSaveRef.current = true;
      return true;
    }
    savingRef.current = true;
    setSaving(true);
    const version = versionRef.current;
    const snapshot = draftRef.current;
    try {
      const updated = await api.updateNote(note.id, {
        name: snapshot.name.trim() || '未命名笔记',
        content_md: snapshot.content,
      });
      if (activeNoteRef.current?.id === note.id) {
        activeNoteRef.current = updated;
        setActiveNote(updated);
        if (version === versionRef.current) setDirty(false);
      }
      await refreshNotes(queryRef.current);
      return true;
    } catch (error) {
      notify('err', `保存失败：${errorText(error)}`);
      return false;
    } finally {
      savingRef.current = false;
      setSaving(false);
      if (pendingSaveRef.current) {
        pendingSaveRef.current = false;
        setTimeout(() => void saveDraft(), 0);
      }
    }
  }, [notify, refreshNotes]);

  const markDirty = () => {
    versionRef.current += 1;
    setDirty(true);
  };

  useEffect(() => {
    if (!dirty || !activeNote) return;
    const timer = setTimeout(() => void saveDraft(), 1200);
    return () => clearTimeout(timer);
  }, [activeNote, dirty, draftContent, draftName, saveDraft]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
        event.preventDefault();
        void saveDraft();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [saveDraft]);

  useEffect(() => {
    const handler = (event: BeforeUnloadEvent) => {
      if (dirty) {
        event.preventDefault();
        event.returnValue = '';
      }
    };
    window.addEventListener('beforeunload', handler);
    return () => window.removeEventListener('beforeunload', handler);
  }, [dirty]);

  const loadModels = useCallback(async () => {
    try {
      const data = await api.models();
      setModels(data.models);
      setApiOnline(true);
      setSelected((previous) => {
        if (!selectionInitialized.current) {
          const ready = data.models
            .filter((model) => model.status === 'ready')
            .map((model) => model.id);
          if (ready.length) {
            selectionInitialized.current = true;
            return ready;
          }
          return previous;
        }
        return previous.filter((id) => data.models.some((model) => model.id === id));
      });
    } catch (error) {
      setApiOnline(false);
      notify('err', `模型状态读取失败：${errorText(error)}`);
    }
  }, [notify]);

  useEffect(() => {
    void loadModels();
    const timer = setInterval(() => void loadModels(), 5000);
    return () => clearInterval(timer);
  }, [loadModels]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await api.notes();
        if (cancelled) return;
        setNotes(data.notes);
        if (data.notes.length) {
          const note = await api.note(data.notes[0].id);
          if (!cancelled) applyNote(note);
        } else {
          const note = await api.createNote('我的笔记', '');
          if (!cancelled) {
            applyNote(note);
            await refreshNotes();
          }
        }
      } catch (error) {
        if (!cancelled) notify('err', `初始化失败：${errorText(error)}`);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [applyNote, notify, refreshNotes]);

  useEffect(() => {
    const timer = setTimeout(() => void refreshNotes(noteQuery), 250);
    return () => clearTimeout(timer);
  }, [noteQuery, refreshNotes]);

  useEffect(() => {
    if (!tableDialogOpen) return;
    const handler = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setTableDialogOpen(false);
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [tableDialogOpen]);

  useEffect(() => {
    if (!insertOpen) return;
    const handler = (event: MouseEvent) => {
      if (insertMenuRef.current && !insertMenuRef.current.contains(event.target as Node)) {
        setInsertOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [insertOpen]);

  useEffect(() => {
    setEditors((previous) => {
      let changed = false;
      const next = {...previous};
      for (const run of runs) {
        for (const prediction of run.job?.results ?? []) {
          const key = `${run.id}:${prediction.model_id}`;
          if (
            !(key in next) &&
            (prediction.status === 'ok' || prediction.status === 'invalid')
          ) {
            next[key] = prediction.latex_pred;
            changed = true;
          }
        }
      }
      return changed ? next : previous;
    });
  }, [runs]);

  const readyIds = useMemo(
    () => new Set(models.filter((model) => model.status === 'ready').map((model) => model.id)),
    [models],
  );
  const usableSelected = selected.filter((id) => readyIds.has(id));
  const modelLabel = useCallback(
    (id: string) => models.find((model) => model.id === id)?.label ?? id,
    [models],
  );

  const canExport = Boolean(activeNote && draftContent.trim());

  const copyText = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      notify('ok', '已复制到剪贴板。');
    } catch {
      const area = document.createElement('textarea');
      area.value = text;
      document.body.appendChild(area);
      area.select();
      document.execCommand('copy');
      area.remove();
      notify('ok', '已复制到剪贴板。');
    }
  };

  const exportNote = async (format: 'md' | 'tex') => {
    if (!activeNote || !draftContent.trim()) {
      notify('err', '笔记为空，无法导出。');
      return;
    }
    draftRef.current = {name: draftName, content: draftContent};
    if (dirty || saving) {
      const ok = await saveDraft();
      if (!ok) return;
    }
    window.location.href = api.exportUrl(activeNote.id, format);
  };

  const openNote = async (noteId: string) => {
    if (activeNote?.id === noteId) return;
    if (dirty) {
      const ok = await saveDraft();
      if (!ok) return;
    }
    try {
      applyNote(await api.note(noteId));
    } catch (error) {
      notify('err', `打开笔记失败：${errorText(error)}`);
    }
  };

  const createNote = async (name: string, content = ''): Promise<NoteDetail | null> => {
    if (dirty) {
      const ok = await saveDraft();
      if (!ok) return null;
    }
    try {
      const note = await api.createNote(name.trim() || '未命名笔记', content);
      applyNote(note);
      await refreshNotes(queryRef.current);
      notify('ok', '笔记已创建。');
      return note;
    } catch (error) {
      notify('err', `创建笔记失败：${errorText(error)}`);
      return null;
    }
  };

  const deleteNote = async () => {
    if (!activeNote) return;
    if (!window.confirm(`删除笔记“${activeNote.name}”及其全部内容？`)) return;
    const remaining = notes.filter((note) => note.id !== activeNote.id);
    try {
      await api.deleteNote(activeNote.id);
      activeNoteRef.current = null;
      setActiveNote(null);
      setDraftName('');
      setDraftContent('');
      setDirty(false);
      await refreshNotes(queryRef.current);
      if (remaining.length) {
        applyNote(await api.note(remaining[0].id));
      } else {
        const note = await api.createNote('我的笔记', '');
        applyNote(note);
        await refreshNotes();
      }
      notify('ok', '笔记已删除。');
    } catch (error) {
      notify('err', `删除失败：${errorText(error)}`);
    }
  };

  const rememberSelection = () => {
    const textarea = textareaRef.current;
    if (textarea) {
      selectionRef.current = {start: textarea.selectionStart, end: textarea.selectionEnd};
    }
  };

  const insertAtCursor = (block: string, cursorOffset?: number) => {
    if (!activeNote) {
      notify('err', '请先打开或创建一篇笔记。');
      return;
    }
    if (viewMode === 'preview') setViewMode('split');
    const content = draftContent;
    const start = Math.min(selectionRef.current.start, content.length);
    const end = Math.min(Math.max(selectionRef.current.end, start), content.length);
    const prefix = start > 0 && !content.slice(0, start).endsWith('\n\n') ? '\n\n' : '';
    const suffix = end < content.length && !content.slice(end).startsWith('\n\n') ? '\n\n' : '';
    const insertion = `${prefix}${block}${suffix}`;
    const next = content.slice(0, start) + insertion + content.slice(end);
    draftRef.current = {name: draftRef.current.name, content: next};
    setDraftContent(next);
    markDirty();
    const cursor = start + prefix.length + (cursorOffset ?? block.length);
    selectionRef.current = {start: cursor, end: cursor};
    requestAnimationFrame(() => {
      const textarea = textareaRef.current;
      if (textarea) {
        textarea.focus();
        textarea.setSelectionRange(cursor, cursor);
      }
    });
  };

  const insertFormulaBlock = () => {
    setInsertOpen(false);
    insertAtCursor('$$\n\n$$', 3);
    notify('ok', '已插入公式块；在 $$ 之间输入 LaTeX。');
  };

  const openTableDialog = () => {
    setInsertOpen(false);
    setTableDialogOpen(true);
  };

  const confirmTable = () => {
    const rows = Math.max(1, Math.min(20, Number(tableRows) || 1));
    const cols = Math.max(1, Math.min(12, Number(tableCols) || 1));
    const header = `| ${Array.from({length: cols}, (_, index) => `列 ${index + 1}`).join(' | ')} |`;
    const separator = `| ${Array.from({length: cols}, () => '---').join(' | ')} |`;
    const body = Array.from({length: Math.max(0, rows - 1)}, () =>
      `| ${Array.from({length: cols}, () => '  ').join(' | ')} |`,
    );
    const table = [header, separator, ...body].join('\n') + '\n';
    setTableDialogOpen(false);
    insertAtCursor(table);
    notify('ok', `已插入 ${rows}×${cols} 表格；修改单元格内容即可。`);
  };

  const insertCodeBlock = () => {
    setInsertOpen(false);
    const fence = '```';
    const language = codeLanguage.trim();
    const block = `${fence}${language}\n\n${fence}`;
    insertAtCursor(block, fence.length + language.length + 1);
    notify('ok', `已插入${language || '默认（自动高亮）'}代码块；可在围栏语言处切换。`);
  };

  const onNoteImageChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file || imageUploading) return;
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
      notify('err', '仅支持 PNG、JPEG、WebP 图片');
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      notify('err', '图片超过 10 MB 上限');
      return;
    }
    setImageUploading(true);
    setImageUploadName(file.name);
    try {
      const uploaded = await api.upload(file);
      const alt = (file.name.replace(/\.[^.]+$/, '') || '图片').replace(/[\[\]]/g, '');
      insertAtCursor(`![${alt}](/api/v1/images/${uploaded.image_id})`);
      notify('ok', '图片已上传并插入笔记。');
    } catch (error) {
      notify('err', `插入图片失败：${errorText(error)}`);
    } finally {
      setImageUploading(false);
      setImageUploadName('');
    }
  };

  const insertRecognizedFormula = async (run: RegionRun, prediction: Prediction) => {
    const key = `${run.id}:${prediction.model_id}`;
    const latex = (editors[key] ?? prediction.latex_pred).trim();
    if (!latex) {
      notify('err', 'LaTeX 为空，无法插入。');
      return;
    }
    setInsertingKey(key);
    try {
      if (!activeNote) {
        const note = await api.createNote('我的公式笔记', `$$\n${latex}\n$$`);
        applyNote(note);
        await refreshNotes();
      } else {
        insertAtCursor(`$$\n${latex}\n$$`);
      }
      notify('ok', '已插入公式块。');
    } catch (error) {
      notify('err', `插入失败：${errorText(error)}`);
    } finally {
      setInsertingKey(null);
    }
  };

  const uploadFile = (file: File) => {
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
      notify('err', '仅支持 PNG、JPEG、WebP 图片');
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      notify('err', '图片超过 10 MB 上限');
      return;
    }
    runTokenRef.current += 1;
    if (sourceUrl) URL.revokeObjectURL(sourceUrl);
    setSourceFile(file);
    setSourceUrl(URL.createObjectURL(file));
    setSourceName(file.name);
    setSourceRotation(0);
    setRotating(false);
    setRegions([]);
    setRuns([]);
    setEditors({});
    setRunning(false);
    notify('ok', '图片已载入；拖拽框选公式区域，或直接识别整图。');
  };

  const rotateSource = async () => {
    if (!sourceFile || running || rotating) return;
    runTokenRef.current += 1;
    setRotating(true);
    try {
      const rotated = await rotateFile90(sourceFile, 1);
      const nextRotation = (sourceRotation + 1) % 4;
      if (sourceUrl) URL.revokeObjectURL(sourceUrl);
      setSourceFile(rotated);
      setSourceUrl(URL.createObjectURL(rotated));
      setSourceRotation(nextRotation);
      setRegions((previous) => previous.map((region) => rotateRect90(region, 1)));
      setRuns([]);
      setEditors({});
      setRunning(false);
      notify(
        'ok',
        nextRotation === 0
          ? '图片已旋转 360°（恢复原方向）；旧识别结果已清空。'
          : `图片已顺时针旋转 90°（当前 ${nextRotation * 90}°）；旧识别结果已清空。`,
      );
    } catch (error) {
      notify('err', `旋转失败：${errorText(error)}`);
    } finally {
      setRotating(false);
    }
  };

  const onFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) uploadFile(file);
    event.target.value = '';
  };

  const removeRegion = (id: string) => {
    setRegions((previous) => previous.filter((region) => region.id !== id));
  };

  const recognizeRegions = async () => {
    if (!sourceFile || running) return;
    if (usableSelected.length === 0) {
      notify('err', '请先选择至少一个就绪模型。');
      return;
    }
    const chosen = regions.length ? regions : [fullImageRect()];
    const token = runTokenRef.current + 1;
    runTokenRef.current = token;
    setRunning(true);
    setEditors({});
    const initial: RegionRun[] = chosen.map((rect, index) => ({
      id: rect.id,
      index,
      rect,
      status: 'queued',
    }));
    setRuns(initial);
    for (let index = 0; index < chosen.length; index += 1) {
      if (token !== runTokenRef.current) return;
      const region = initial[index];
      setRuns((previous) =>
        previous.map((row) => (row.id === region.id ? {...row, status: 'running'} : row)),
      );
      try {
        const file = await cropToFile(sourceFile, chosen[index], index);
        if (token !== runTokenRef.current) return;
        const image = await api.upload(file);
        if (token !== runTokenRef.current) return;
        let job = await api.recognize(image.image_id, usableSelected);
        setRuns((previous) =>
          previous.map((row) =>
            row.id === region.id ? {...row, status: job.status, image, job} : row,
          ),
        );
        while (job.status === 'queued' || job.status === 'running') {
          await sleep(900);
          if (token !== runTokenRef.current) return;
          job = await api.job(job.id);
          setRuns((previous) =>
            previous.map((row) =>
              row.id === region.id ? {...row, status: job.status, job} : row,
            ),
          );
        }
      } catch (error) {
        setRuns((previous) =>
          previous.map((row) =>
            row.id === region.id ? {...row, status: 'failed', error: errorText(error)} : row,
          ),
        );
      }
    }
    if (token === runTokenRef.current) setRunning(false);
  };

  const toggleModel = (modelId: string) => {
    setSelected((previous) =>
      previous.includes(modelId)
        ? previous.filter((id) => id !== modelId)
        : [...previous, modelId],
    );
  };

  const setEditor = (key: string, value: string) => {
    setEditors((previous) => ({...previous, [key]: value}));
  };

  const busy = running || saving;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark">∑</span>
          <div>
            <h1>CogniVerse</h1>
            <p>手写公式识别 · Markdown 笔记 · 实验看板</p>
          </div>
        </div>
        <nav className="app-nav" aria-label="主导航">
          <button type="button" className={appView === 'workspace' ? 'active' : ''} onClick={() => changeView('workspace')}>
            笔记工作台
          </button>
          <button type="button" className={appView === 'experiments' ? 'active' : ''} onClick={() => changeView('experiments')}>
            实验看板
          </button>
          <button type="button" className={appView === 'e3' ? 'active' : ''} onClick={() => changeView('e3')}>
            E3 复核
          </button>
          <button type="button" className={appView === 'annotate' ? 'active' : ''} onClick={() => changeView('annotate')}>
            实拍标注
          </button>
        </nav>
        <div className="top-status">
          <span className={`badge ${apiOnline ? 'good' : 'bad'}`}>
            API {apiOnline ? '在线' : '离线'}
          </span>
          {models.map((model) => (
            <span key={model.id} className={`model-pill ${statusClass(model.status)}`}>
              {model.label.split('（')[0]} · {STATUS_TEXT[model.status] ?? model.status}
              {model.busy ? ' · 忙' : ''}
            </span>
          ))}
        </div>
      </header>

      {appView === 'workspace' && (
      <main className="workspace">
        <aside className="panel notes-sidebar" aria-labelledby="notes-title">
          <div className="panel-title">
            <h2 id="notes-title">笔记</h2>
            <span className="step-note">{notes.length} 篇</span>
          </div>
          <div className="note-create">
            <input
              value={newNoteName}
              onChange={(event) => setNewNoteName(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') {
                  void createNote(newNoteName);
                  setNewNoteName('');
                }
              }}
              placeholder="新笔记名称"
              maxLength={120}
              aria-label="新笔记名称"
            />
            <button
              type="button"
              className="button ghost"
              onClick={() => {
                void createNote(newNoteName);
                setNewNoteName('');
              }}
            >
              新建
            </button>
          </div>
          <input
            className="search"
            value={noteQuery}
            onChange={(event) => setNoteQuery(event.target.value)}
            placeholder="搜索笔记"
            aria-label="搜索笔记"
          />
          <ul className="note-list">
            {notes.map((note) => (
              <li key={note.id}>
                <button
                  type="button"
                  className={`note-row ${activeNote?.id === note.id ? 'active' : ''}`}
                  onClick={() => void openNote(note.id)}
                >
                  <span className="note-row-name">{note.name}</span>
                  <span className="note-row-preview">
                    {markdownPreview(note.preview || '') || '空笔记'}
                  </span>
                  <small>{formatDate(note.updated_at)}</small>
                </button>
              </li>
            ))}
            {notes.length === 0 && <li className="muted empty-note">还没有笔记。</li>}
          </ul>
        </aside>

        <section className="panel note-editor" aria-labelledby="editor-title">
          {activeNote ? (
            <>
              <div className="editor-head">
                <input
                  className="note-title-input"
                  value={draftName}
                  onChange={(event) => {
                    draftRef.current = {...draftRef.current, name: event.target.value};
                    setDraftName(event.target.value);
                    markDirty();
                  }}
                  maxLength={120}
                  aria-label="笔记名称"
                />
                <div className="editor-meta">
                  <span className={`save-state ${dirty ? 'dirty' : ''}`}>
                    {saving ? '保存中…' : dirty ? '未保存' : '已保存'}
                  </span>
                  <span className="muted">{draftContent.length} 字符</span>
                </div>
              </div>

              <div className="editor-toolbar">
                <button type="button" className="button tiny" onClick={() => void saveDraft()}>
                  保存
                </button>
                <div className="insert-wrap" ref={insertMenuRef}>
                  <button
                    type="button"
                    className="button tiny ghost"
                    onClick={() => setInsertOpen((value) => !value)}
                    aria-haspopup="menu"
                    aria-expanded={insertOpen}
                  >
                    插入 ▾
                  </button>
                  {insertOpen && (
                    <div className="insert-menu" role="menu">
                      <div className="insert-menu-head">公式</div>
                      <button type="button" role="menuitem" onClick={insertFormulaBlock}>
                        <strong>插入公式块</strong>
                        <small>在光标处插入 $$ ... $$</small>
                      </button>
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setInsertOpen(false);
                          formulaPanelRef.current?.scrollIntoView({
                            behavior: 'smooth',
                            block: 'start',
                          });
                          fileInputRef.current?.click();
                        }}
                      >
                        <strong>上传图片识别公式</strong>
                        <small>上传/框选图片，识别后插入当前笔记</small>
                      </button>
                      <div className="insert-menu-head">内容</div>
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setInsertOpen(false);
                          noteImageInputRef.current?.click();
                        }}
                        disabled={imageUploading}
                      >
                        <strong>插入图片</strong>
                        <small>上传本地图片并插入当前笔记</small>
                      </button>
                      <button type="button" role="menuitem" onClick={openTableDialog}>
                        <strong>插入表格</strong>
                        <small>选择行数和列数后插入</small>
                      </button>
                      <div className="insert-code">
                        <div>
                          <strong>插入代码块</strong>
                          <small>选择语言后插入，预览使用语法高亮</small>
                        </div>
                        <div className="insert-code-row">
                          <select
                            aria-label="代码块语言"
                            value={codeLanguage}
                            onChange={(event) => setCodeLanguage(event.target.value)}
                          >
                            {CODE_LANGUAGES.map((language) => (
                              <option key={language.value} value={language.value}>
                                {language.label}
                              </option>
                            ))}
                          </select>
                          <button type="button" className="button tiny" onClick={insertCodeBlock}>
                            插入
                          </button>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
                <div className="segmented" role="group" aria-label="编辑视图">
                  {(['edit', 'split', 'preview'] as ViewMode[]).map((mode) => (
                    <button
                      key={mode}
                      type="button"
                      className={viewMode === mode ? 'active' : ''}
                      onClick={() => setViewMode(mode)}
                    >
                      {mode === 'edit' ? '编辑' : mode === 'split' ? '分栏' : '预览'}
                    </button>
                  ))}
                </div>
                <div className="toolbar-spacer" />
                <button
                  type="button"
                  className="button tiny ghost"
                  disabled={!canExport}
                  onClick={() => void exportNote('md')}
                >
                  导出 .md
                </button>
                <button
                  type="button"
                  className="button tiny ghost"
                  disabled={!canExport}
                  onClick={() => void exportNote('tex')}
                >
                  导出 .tex
                </button>
                <button type="button" className="button tiny danger" onClick={() => void deleteNote()}>
                  删除
                </button>
              </div>

              <input
                ref={noteImageInputRef}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                onChange={(event) => void onNoteImageChange(event)}
                disabled={imageUploading}
                hidden
              />
              {imageUploading && (
                <div className="upload-banner" role="status" aria-live="polite">
                  <span className="spinner" /> 正在上传图片… <span className="muted">{imageUploadName}</span>
                </div>
              )}
              <div className={`editor-body mode-${viewMode}`}>
                {viewMode !== 'preview' && (
                  <textarea
                    ref={textareaRef}
                    className="markdown-editor"
                    value={draftContent}
                    onChange={(event) => {
                      draftRef.current = {...draftRef.current, content: event.target.value};
                      setDraftContent(event.target.value);
                      rememberSelection();
                      markDirty();
                    }}
                    onSelect={rememberSelection}
                    onKeyUp={rememberSelection}
                    onClick={rememberSelection}
                    placeholder={'# 标题\n\n在这里写笔记，支持 Markdown、$行内公式$ 和 $$公式块$$。\n\n从右侧识别公式后，点击“插入到笔记”。'}
                    spellCheck={false}
                    aria-label="Markdown 笔记内容"
                  />
                )}
                {viewMode !== 'edit' && (
                  <div className="markdown-pane">
                    <MarkdownView content={draftContent} />
                    {imageUploading && (
                      <div className="image-upload-placeholder" role="status" aria-live="polite">
                        <span className="spinner large" />
                        <strong>图片上传中…</strong>
                        <small>{imageUploadName}</small>
                      </div>
                    )}
                  </div>
                )}
              </div>
              <div className="editor-foot">
                <span>Markdown + KaTeX；公式 {`$...$`} / {`$$...$$`}</span>
                <span>{busy ? '后台处理中…' : 'Ctrl+S 保存'}</span>
              </div>
            </>
          ) : (
            <div className="empty-state">
              <span>正在加载笔记…</span>
            </div>
          )}
        </section>

        <aside className="panel formula-panel" ref={formulaPanelRef} aria-labelledby="formula-title">
          <div className="panel-title">
            <h2 id="formula-title">公式识别</h2>
            <span className="step-note">可框选多个区域</span>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            onChange={onFileChange}
            hidden
          />
          {!sourceUrl ? (
            <div
              className="dropzone formula-drop"
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event) => {
                event.preventDefault();
                const file = event.dataTransfer.files?.[0];
                if (file) uploadFile(file);
              }}
            >
              <div className="drop-hint">
                <strong>拖入含公式的图片</strong>
                <span>或点击选择 PNG / JPEG / WebP（≤10 MB）</span>
              </div>
              <button
                type="button"
                className="button ghost"
                onClick={() => fileInputRef.current?.click()}
              >
                选择图片
              </button>
            </div>
          ) : (
            <>
              <div className="formula-source-head">
                <span className="muted" title={sourceName}>
                  {sourceName}{sourceRotation ? ` · 已旋转 ${sourceRotation * 90}°` : ''}
                </span>
                <button
                  type="button"
                  className="button tiny ghost"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={running || rotating}
                >
                  重新选择
                </button>
              </div>
              <CropSelector
                imageUrl={sourceUrl}
                regions={regions}
                onChange={setRegions}
                disabled={running || rotating}
              />
              <div className="actions tight">
                <button
                  type="button"
                  className="button tiny ghost"
                  onClick={() => setRegions([fullImageRect()])}
                  disabled={running || rotating}
                >
                  全图
                </button>
                <button
                  type="button"
                  className="button tiny ghost"
                  onClick={() => setRegions([])}
                  disabled={running || rotating || regions.length === 0}
                >
                  清空框选
                </button>
                <button
                  type="button"
                  className="button tiny ghost"
                  onClick={() => void rotateSource()}
                  disabled={running || rotating || !sourceFile}
                  title="顺时针旋转 90°，可重复点击"
                  aria-label="顺时针旋转 90 度"
                >
                  {rotating ? '旋转中…' : '↻ 旋转 90°'}
                </button>
                <span className="muted">{regions.length ? `${regions.length} 个区域` : '未框选，识别整图'}</span>
              </div>
              {regions.length > 0 && (
                <ul className="region-list">
                  {regions.map((region, index) => (
                    <li key={region.id}>
                      <span>区域 {index + 1}</span>
                      <small>
                        {Math.round(region.w * 100)}% × {Math.round(region.h * 100)}%
                      </small>
                      <button
                        type="button"
                        className="icon-button danger"
                        onClick={() => removeRegion(region.id)}
                        disabled={running}
                      >
                        删除
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}

          <div className="model-list compact">
            {models.map((model) => {
              const ready = model.status === 'ready';
              return (
                <label key={model.id} className={`model-option ${ready ? '' : 'disabled'}`}>
                  <input
                    type="checkbox"
                    checked={selected.includes(model.id)}
                    disabled={!ready || running}
                    onChange={() => toggleModel(model.id)}
                  />
                  <span>
                    <strong>{model.label}</strong>
                    {!ready && <small className="warn-text">{model.reason ?? STATUS_TEXT[model.status]}</small>}
                  </span>
                  <StatusBadge status={model.status} />
                </label>
              );
            })}
          </div>

          <button
            type="button"
            className="button primary wide"
            disabled={!sourceFile || usableSelected.length === 0 || running}
            onClick={() => void recognizeRegions()}
          >
            {running
              ? '识别中…'
              : regions.length
                ? `识别 ${regions.length} 个区域`
                : '识别整图'}
          </button>
          <p className="fine-print">
            每个框选区域会单独裁剪、上传并依次识别；某区域失败不影响其他区域。结果只插入你确认的公式。
            上传后可多次点击“旋转 90°”将图片转正；旋转会同步旋转已框选区域并清空旧识别结果。
          </p>

          <div className="region-results">
            {runs.map((run) => (
              <section className="region-result" key={run.id}>
                <header>
                  <strong>{regions.length ? `区域 ${run.index + 1}` : '整图'}</strong>
                  <StatusBadge status={run.status} />
                </header>
                {run.error && <p className="inline-error">{run.error}</p>}
                {run.job ? (
                  <div className="result-grid">
                    {run.job.requested_models.map((modelId) => {
                      const prediction = run.job?.results.find((row) => row.model_id === modelId);
                      if (!prediction) {
                        return (
                          <article className="result-card" key={modelId}>
                            <header className="result-head">
                              <h3>{modelLabel(modelId)}</h3>
                              <StatusBadge status="pending" />
                            </header>
                            <div className="result-wait">
                              <span className="pulse" /> 等待调度
                            </div>
                          </article>
                        );
                      }
                      const key = `${run.id}:${modelId}`;
                      return (
                        <ResultCard
                          key={modelId}
                          prediction={prediction}
                          label={modelLabel(modelId)}
                          value={editors[key] ?? prediction.latex_pred}
                          onChange={(value) => setEditor(key, value)}
                          onCopy={() => void copyText(editors[key] ?? prediction.latex_pred)}
                          onInsert={() => void insertRecognizedFormula(run, prediction)}
                          inserting={insertingKey === key}
                        />
                      );
                    })}
                  </div>
                ) : (
                  <div className="result-wait">
                    <span className="pulse" /> {run.status === 'queued' ? '排队中' : '裁剪并上传…'}
                  </div>
                )}
              </section>
            ))}
          </div>
        </aside>
      </main>
      )}

      {appView === 'experiments' && <ExperimentDashboard />}
      {appView === 'e3' && <E3Review />}
      {appView === 'annotate' && <PhotoTestAnnotator />}

      <footer className="footer">
        <span>BTTR 基线 + Qwen3-VL 零样本 + Qwen3-VL LoRA · 本地工作台</span>
        <span>实验数字来自 results/runs；标注数据来自 data/app，导出后冻结为 photo_test</span>
      </footer>

      {tableDialogOpen && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setTableDialogOpen(false);
          }}
        >
          <div className="modal" role="dialog" aria-modal="true" aria-labelledby="table-dialog-title">
            <h2 id="table-dialog-title">插入表格</h2>
            <p className="muted">选择表格的行数和列数（行数包含表头）。</p>
            <div className="table-picker">
              <label>
                行数
                <input
                  type="number"
                  min={1}
                  max={20}
                  value={tableRows}
                  onChange={(event) => setTableRows(Number(event.target.value))}
                  autoFocus
                />
              </label>
              <label>
                列数
                <input
                  type="number"
                  min={1}
                  max={12}
                  value={tableCols}
                  onChange={(event) => setTableCols(Number(event.target.value))}
                />
              </label>
            </div>
            <div
              className="table-preview"
              style={{gridTemplateColumns: `repeat(${Math.max(1, Math.min(12, tableCols || 1))}, 1fr)`}}
              aria-label="表格预览"
            >
              {Array.from({
                length:
                  Math.max(1, Math.min(20, tableRows || 1)) *
                  Math.max(1, Math.min(12, tableCols || 1)),
              }).map((_, index) => (
                <span key={index} />
              ))}
            </div>
            <div className="actions modal-actions">
              <button type="button" className="button ghost" onClick={() => setTableDialogOpen(false)}>
                取消
              </button>
              <button type="button" className="button primary" onClick={confirmTable}>
                插入 {Math.max(1, Math.min(20, tableRows || 1))}×
                {Math.max(1, Math.min(12, tableCols || 1))} 表格
              </button>
            </div>
          </div>
        </div>
      )}

      {toast && <div className={`toast ${toast.kind}`}>{toast.text}</div>}
    </div>
  );
}

export default App;
