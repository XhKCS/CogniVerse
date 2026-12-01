import {useRef, useState} from 'react';
import type {CropRect} from '../crop';

interface Point {
  x: number;
  y: number;
}

function clamp(value: number): number {
  return Math.min(1, Math.max(0, value));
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
  const stageRef = useRef<HTMLDivElement>(null);
  const startRef = useRef<Point | null>(null);
  const [draft, setDraft] = useState<CropRect | null>(null);

  const down = (event: React.PointerEvent<HTMLDivElement>) => {
    if (disabled || event.button !== 0 || !stageRef.current) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    const point = pointFromEvent(event, stageRef.current);
    startRef.current = point;
    setDraft(rectFromPoints(point, point, 'draft'));
  };

  const move = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!startRef.current || !stageRef.current || !draft) return;
    setDraft(rectFromPoints(startRef.current, pointFromEvent(event, stageRef.current), 'draft'));
  };

  const up = (event: React.PointerEvent<HTMLDivElement>) => {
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

  return (
    <div className="crop-wrap">
      <div
        ref={stageRef}
        className={`crop-stage ${disabled ? 'disabled' : ''}`}
        onPointerDown={down}
        onPointerMove={move}
        onPointerUp={up}
        onPointerCancel={() => {
          startRef.current = null;
          setDraft(null);
        }}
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
      <p className="crop-hint">
        在图片上按住拖动可框选多个公式区域；不框选时识别整张图。
      </p>
    </div>
  );
}
