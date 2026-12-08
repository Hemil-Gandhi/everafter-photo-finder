/**
 * Shrink a phone selfie before it leaves the browser.
 *
 * Vercel's proxy and small servers are happier with a ~1–2 MB JPEG than a
 * 12 MB HEIC, and SFace only needs a face, not full resolution. If the browser
 * cannot decode the file (some HEIC/HEIF combinations), the original is sent
 * unchanged and the backend's decoder gets a chance instead.
 */
const MAX_EDGE = 1600;
const KEEP_UNDER_BYTES = 2.5 * 1024 * 1024;

export async function prepareSelfie(file: File): Promise<File> {
  try {
    const bitmap = await createImageBitmap(file);
    const longest = Math.max(bitmap.width, bitmap.height);
    const scale = longest > MAX_EDGE ? MAX_EDGE / longest : 1;

    if (scale === 1 && file.size <= KEEP_UNDER_BYTES) {
      bitmap.close();
      return file;
    }

    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const context = canvas.getContext('2d');
    if (!context) {
      bitmap.close();
      return file;
    }

    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();

    const blob = await new Promise<Blob | null>((resolve) => {
      canvas.toBlob(resolve, 'image/jpeg', 0.9);
    });

    if (!blob || blob.size >= file.size) {
      return file;
    }

    const name = file.name.replace(/\.[^.]+$/, '') || 'selfie';
    return new File([blob], `${name}.jpg`, { type: 'image/jpeg' });
  } catch {
    return file;
  }
}
