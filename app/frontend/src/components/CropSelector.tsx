import {useEffect, useRef, useState} from 'react';
import type {CropRect} from '../crop';

interface Point {
  x: number;
  y: number;
}

interface PanState {
  x: number;
  y: number;
  scrollLeft: number;
  scrollTop: number;
}

const MIN_ZOOM = 0.5;
const MAX_ZOOM = 4;
const ZOOM_STEP = 0.25;

function clamp(value: number): number {
  return Math.min(1, Math.max(0, value));
}

function clampZoom(value: number): number {
  return Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, value));
}

function pointFromEvent(
  event: React.PointerEvent<HTMLDivElement>,
  stage: HTMLDivElement,
): Point {
  const rect = stage.getBoundingClientRect();
  return {
    x: clamp((event.clientX - rect.left) / Math.max(1, rect.width)),
    y: clamp((event.clientY - rect.top) / Math.max(1, rect.height)),
  };
}

function rectFromPoints(start: Point, end: Point, id: string): CropRect {
  return {
    id,
    x: Math.min(start.x, end.x),
    y: Math.min(start.y, end.y),
    w: Math.abs(end.x - start.x),
    h: Math.abs(end.y - start.y),
  };
}

function newId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return crypto.randomUUID();
  return `region-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export default function CropSelector({
  imageUrl,
  regions,
  onChange,
  disabled,
}: {
  imageUrl: string;
  regions: CropRect[];
  onChange: (regions: CropRect[]) => void;
  disabled?: boolean;
}) {
  const viewportRef = useRef<HTMLDivElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const startRef = useRef<Point | null>(null);
  const panRef = useRef<PanState | null>(null);
  const [draft, setDraft] = useState<CropRect | null>(null);
  const [zoom, setZoom] = useState(1);
  const [mode, setMode] = useState<'select' | 'pan'>('select');

  useEffect(() => {
    setZoom(1);
    setMode('select');
    startRef.current = null;
    panRef.current = null;
    setDraft(null);
    const viewport = viewportRef.current;
    if (viewport) {
      viewport.scrollLeft = 0;
      viewport.scrollTop = 0;
    }
  }, [imageUrl]);

  const applyZoom = (next: number) => {
    const clamped = clampZoom(next);
    if (clamped === zoom) return;
    const viewport = viewportRef.current;
    if (!viewport) {
      setZoom(clamped);
      return;
    }
    // Keep the current viewport center stable while zooming.
    const centerX = (viewport.scrollLeft + viewport.clientWidth / 2) /
      Math.max(1, viewport.scrollWidth);
    const centerY = (viewport.scrollTop + viewport.clientHeight / 2) /
      Math.max(1, viewport.scrollHeight);
    setZoom(clamped);
    requestAnimationFrame(() => {
      viewport.scrollLeft = centerX * viewport.scrollWidth - viewport.clientWidth / 2;
      viewport.scrollTop = centerY * viewport.scrollHeight - viewport.clientHeight / 2;
    });
  };

  const down = (event: React.PointerEvent<HTMLDivElement>) => {
    if (disabled || event.button !== 0 || !stageRef.current) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    if (mode === 'pan') {
      const viewport = viewportRef.current;
      if (!viewport) return;
      panRef.current = {
        x: event.clientX,
        y: event.clientY,
        scrollLeft: viewport.scrollLeft,
        scrollTop: viewport.scrollTop,
      };
      return;
    }
    const point = pointFromEvent(event, stageRef.current);
    startRef.current = point;
    setDraft(rectFromPoints(point, point, 'draft'));
  };

  const move = (event: React.PointerEvent<HTMLDivElement>) => {
    if (panRef.current) {
      const viewport = viewportRef.current;
      if (!viewport) return;
      viewport.scrollLeft = panRef.current.scrollLeft - (event.clientX - panRef.current.x);
      viewport.scrollTop = panRef.current.scrollTop - (event.clientY - panRef.current.y);
      return;
    }
    if (!startRef.current || !stageRef.current || !draft) return;
    setDraft(rectFromPoints(startRef.current, pointFromEvent(event, stageRef.current), 'draft'));
  };

  const up = (event: React.PointerEvent<HTMLDivElement>) => {
    if (panRef.current) {
      panRef.current = null;
      return;
    }
    if (!startRef.current || !stageRef.current) return;
    const finished = rectFromPoints(
      startRef.current,
      pointFromEvent(event, stageRef.current),
      newId(),
    );
    startRef.current = null;
    setDraft(null);
    if (finished.w >= 0.012 && finished.h >= 0.012) {
      onChange([...regions, finished]);
    }
  };

  const cancel = () => {
    startRef.current = null;
    panRef.current = null;
    setDraft(null);
  };

  return (
    <div className="crop-wrap">
      <div className="crop-toolbar" role="toolbar" aria-label="图片缩放与拖动">
        <button
          type="button"
          className="button tiny ghost"
          onClick={() => applyZoom(zoom - ZOOM_STEP)}
          disabled={disabled || zoom <= MIN_ZOOM}
          aria-label="缩小图片"
        >
          −
        </button>
        <span className="crop-zoom-value" aria-live="polite">{Math.round(zoom * 100)}%</span>
        <button
          type="button"
          className="button tiny ghost"
          onClick={() => applyZoom(zoom + ZOOM_STEP)}
          disabled={disabled || zoom >= MAX_ZOOM}
          aria-label="放大图片"
        >
          +
        </button>
        <button
          type="button"
          className="button tiny ghost"
          onClick={() => applyZoom(1)}
          disabled={disabled || zoom === 1}
        >
          复位
        </button>
        <span className="crop-toolbar-sep" />
        <button
          type="button"
          className={`button tiny ${mode === 'select' ? 'primary' : 'ghost'}`}
          onClick={() => {
            cancel();
            setMode('select');
          }}
          disabled={disabled}
          aria-pressed={mode === 'select'}
        >
          框选
        </button>
        <button
          type="button"
          className={`button tiny ${mode === 'pan' ? 'primary' : 'ghost'}`}
          onClick={() => {
            cancel();
            setMode('pan');
          }}
          disabled={disabled}
          aria-pressed={mode === 'pan'}
        >
          拖动
        </button>
      </div>
      <div ref={viewportRef} className="crop-viewport">
        <div
          ref={stageRef}
          className={`crop-stage ${disabled ? 'disabled' : ''} ${mode === 'pan' ? 'panning' : ''}`}
          style={{width: `${zoom * 100}%`}}
          onPointerDown={down}
          onPointerMove={move}
          onPointerUp={up}
          onPointerCancel={cancel}
        >
          <img src={imageUrl} alt="待裁剪的公式图片" draggable={false} />
          <div className="crop-overlay">
            {regions.map((region, index) => (
              <div
                key={region.id}
                className="crop-rect"
                style={{
                  left: `${region.x * 100}%`,
                  top: `${region.y * 100}%`,
                  width: `${region.w * 100}%`,
                  height: `${region.h * 100}%`,
                }}
              >
                <span className="crop-index">{index + 1}</span>
              </div>
            ))}
            {draft && (
              <div
                className="crop-rect draft"
                style={{
                  left: `${draft.x * 100}%`,
                  top: `${draft.y * 100}%`,
                  width: `${draft.w * 100}%`,
                  height: `${draft.h * 100}%`,
                }}
              />
            )}
          </div>
        </div>
      </div>
      <p className="crop-hint">
        框选：在图片上拖动可框选多个公式区域；拖动：放大后拖动画布查看细节；
        不框选时识别整张图。可使用“↻ 旋转 90°”连续顺时针旋转图片。
      </p>
    </div>
  );
}
