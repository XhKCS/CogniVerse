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
