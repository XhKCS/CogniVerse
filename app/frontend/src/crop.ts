export interface CropRect {
  id: string;
  x: number;
  y: number;
  w: number;
  h: number;
}

export function fullImageRect(): CropRect {
  return {id: 'full', x: 0, y: 0, w: 1, h: 1};
}

function loadBitmap(file: File): Promise<ImageBitmap | HTMLImageElement> {
  if ('createImageBitmap' in window) {
    return createImageBitmap(file);
  }
  return new Promise((resolve, reject) => {
    const image = new Image();
    const url = URL.createObjectURL(file);
    image.onload = () => {
      URL.revokeObjectURL(url);
      resolve(image);
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('无法读取图片'));
    };
    image.src = url;
  });
}

export async function cropToFile(
  file: File,
  rect: CropRect,
  index: number,
): Promise<File> {
  const bitmap = await loadBitmap(file);
  const sourceWidth = 'naturalWidth' in bitmap ? bitmap.naturalWidth : bitmap.width;
  const sourceHeight = 'naturalHeight' in bitmap ? bitmap.naturalHeight : bitmap.height;
  const sx = Math.max(0, Math.round(rect.x * sourceWidth));
  const sy = Math.max(0, Math.round(rect.y * sourceHeight));
  const sw = Math.max(1, Math.min(sourceWidth - sx, Math.round(rect.w * sourceWidth)));
  const sh = Math.max(1, Math.min(sourceHeight - sy, Math.round(rect.h * sourceHeight)));
  const canvas = document.createElement('canvas');
  canvas.width = sw;
  canvas.height = sh;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('浏览器不支持 Canvas');
  context.fillStyle = '#ffffff';
  context.fillRect(0, 0, sw, sh);
  context.drawImage(bitmap, sx, sy, sw, sh, 0, 0, sw, sh);
  if ('close' in bitmap && typeof bitmap.close === 'function') bitmap.close();
  const blob = await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob((value) => (value ? resolve(value) : reject(new Error('裁剪失败'))), 'image/png');
  });
  return new File([blob], `formula-region-${index + 1}.png`, {type: 'image/png'});
}

export function rotateRect90(rect: CropRect, quarterTurns = 1): CropRect {
  const turns = ((quarterTurns % 4) + 4) % 4;
  if (turns === 0) return {...rect};
  if (turns === 1) {
    return {
      ...rect,
      x: 1 - rect.y - rect.h,
      y: rect.x,
      w: rect.h,
      h: rect.w,
    };
  }
  if (turns === 2) {
    return {
      ...rect,
      x: 1 - rect.x - rect.w,
      y: 1 - rect.y - rect.h,
      w: rect.w,
      h: rect.h,
    };
  }
  return {
    ...rect,
    x: rect.y,
    y: 1 - rect.x - rect.w,
    w: rect.h,
    h: rect.w,
  };
}

export async function rotateFile90(file: File, quarterTurns = 1): Promise<File> {
  const turns = ((quarterTurns % 4) + 4) % 4;
  if (turns === 0) return file;
  const bitmap = await loadBitmap(file);
  const sourceWidth = 'naturalWidth' in bitmap ? bitmap.naturalWidth : bitmap.width;
  const sourceHeight = 'naturalHeight' in bitmap ? bitmap.naturalHeight : bitmap.height;
  const swap = turns % 2 === 1;
  const canvas = document.createElement('canvas');
  canvas.width = swap ? sourceHeight : sourceWidth;
  canvas.height = swap ? sourceWidth : sourceHeight;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('浏览器不支持 Canvas');
  context.imageSmoothingEnabled = true;
  context.imageSmoothingQuality = 'high';
  context.fillStyle = '#ffffff';
  context.fillRect(0, 0, canvas.width, canvas.height);
  if (turns === 1) {
    // 90° clockwise: top-left of the source becomes the top-right.
    context.translate(sourceHeight, 0);
    context.rotate(Math.PI / 2);
  } else if (turns === 2) {
    context.translate(sourceWidth, sourceHeight);
    context.rotate(Math.PI);
  } else {
    // 270° clockwise (90° counter-clockwise).
    context.translate(0, sourceWidth);
    context.rotate((3 * Math.PI) / 2);
  }
  context.drawImage(bitmap, 0, 0);
  if ('close' in bitmap && typeof bitmap.close === 'function') bitmap.close();
  const blob = await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob((value) => (value ? resolve(value) : reject(new Error('旋转失败'))), 'image/png');
  });
  const base = file.name.replace(/\.[^.]+$/, '') || 'formula';
  return new File([blob], `${base}.png`, {type: 'image/png'});
}
