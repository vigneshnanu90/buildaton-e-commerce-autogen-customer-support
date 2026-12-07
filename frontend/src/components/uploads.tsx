"use client";

import { useCallback, useRef, useState } from "react";
import { FileText, ImageIcon, Loader2, Paperclip, X } from "lucide-react";
import { api } from "@/lib/api";
import { ApiError } from "@/lib/api/http";
import type { UploadedFile } from "@/lib/types";
import { ACCEPT, MAX_FILES, MAX_UPLOAD_MB, checkFile, fileSize } from "@/lib/uploads";

/** Pick, check and upload files (PNG/JPG/PDF, max 5 MB). Files are uploaded right away; the caller sends their IDs. */
export function useUploader(conversationId?: string, limit = MAX_FILES) {
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [busy, setBusy] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const add = useCallback(async (list: FileList | File[]) => {
    setError(null);
    const picked = Array.from(list);
    const room = limit - files.length;
    if (picked.length > room) setError(`You can attach up to ${limit} files.`);
    for (const file of picked.slice(0, Math.max(room, 0))) {
      const problem = checkFile(file);
      if (problem) { setError(problem); continue; }
      setBusy((n) => n + 1);
      try {
        const up = await api.uploadAttachment(file, conversationId);
        setFiles((prev) => [...prev, up]);
      } catch (e) {
        setError(e instanceof ApiError || e instanceof Error ? e.message : `Couldn't upload ${file.name}.`);
      } finally {
        setBusy((n) => n - 1);
      }
    }
  }, [conversationId, files.length, limit]);

  const remove = useCallback((id: string) => setFiles((prev) => prev.filter((f) => f.attachment_id !== id)), []);
  const clear = useCallback(() => { setFiles([]); setError(null); }, []);
  return { files, uploading: busy > 0, error, add, remove, clear, setError };
}

export function AttachButton({ onFiles, disabled, label = "Attach a photo or PDF" }: {
  onFiles: (files: FileList) => void; disabled?: boolean; label?: string;
}) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <button type="button" aria-label={label} title={`${label} (PNG, JPG or PDF, max ${MAX_UPLOAD_MB} MB)`} disabled={disabled}
        onClick={() => input.current?.click()} className="rounded-full p-2 text-muted hover:bg-white/10 hover:text-white disabled:opacity-40">
        <Paperclip className="size-5" />
      </button>
      <input ref={input} type="file" accept={ACCEPT} multiple hidden data-testid="file-input"
        onChange={(e) => { if (e.target.files?.length) onFiles(e.target.files); e.target.value = ""; }} />
    </>
  );
}

export function FileChip({ file, onRemove }: { file: UploadedFile; onRemove?: () => void }) {
  const Icon = file.content_type === "application/pdf" ? FileText : ImageIcon;
  return (
    <span className="inline-flex max-w-full items-center gap-1.5 rounded-lg border border-line bg-white/[0.06] px-2 py-1 text-xs">
      <Icon className="size-3.5 shrink-0 text-violet" />
      <span className="truncate">{file.filename}</span>
      <span className="shrink-0 text-muted">{fileSize(file.size)}</span>
      {onRemove && (
        <button type="button" onClick={onRemove} aria-label={`Remove ${file.filename}`} className="rounded p-0.5 text-muted hover:text-white">
          <X className="size-3" />
        </button>
      )}
    </span>
  );
}

export function UploadStatus({ uploading, error }: { uploading: boolean; error: string | null }) {
  return (
    <>
      {uploading && <span className="inline-flex items-center gap-1.5 text-xs text-muted"><Loader2 className="size-3.5 animate-spin" /> Uploading…</span>}
      {error && <p role="alert" className="text-xs text-red-300">{error}</p>}
    </>
  );
}
