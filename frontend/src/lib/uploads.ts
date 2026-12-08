/** Client-side checks for chat attachments. The backend checks again (including the file's real bytes). */
export const MAX_UPLOAD_MB = 5;
export const MAX_FILES = 3;
export const ACCEPT = ".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf";

const TYPES: Record<string, string[]> = {
  "image/png": [".png"],
  "image/jpeg": [".jpg", ".jpeg"],
  "application/pdf": [".pdf"],
};

/** An error message for the customer, or null when the file can be uploaded. */
export function checkFile(file: File): string | null {
  const ext = file.name.toLowerCase().match(/\.[a-z0-9]+$/)?.[0] ?? "";
  const okExt = Object.values(TYPES).some((exts) => exts.includes(ext));
  const okType = !file.type || Object.keys(TYPES).includes(file.type);
  if (!okExt || !okType) return `${file.name}: only PNG, JPG or PDF files can be attached.`;
  if (file.size === 0) return `${file.name} is empty.`;
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024)
    return `${file.name} is ${(file.size / 1048576).toFixed(1)} MB; the limit is ${MAX_UPLOAD_MB} MB.`;
  return null;
}

export const fileSize = (bytes: number) =>
  bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
