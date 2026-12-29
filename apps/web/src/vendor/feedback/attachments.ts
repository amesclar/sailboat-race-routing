/**
 * The form's attachment rules, mirroring the server so an oversize or disallowed file is refused
 * before it is sent. The server stays authoritative: this is the same list, kept in step by hand.
 */

export const MAX_FILES = 3;
export const MAX_FILE_BYTES = 4 * 1024 * 1024;
export const MAX_FILES_BYTES = 12 * 1024 * 1024;

const IMAGE_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.gif', '.webp'] as const;
const DOCUMENT_EXTENSIONS = ['.pdf'] as const;
const TEXT_EXTENSIONS = ['.txt', '.log', '.csv', '.json'] as const;

export const ACCEPTED_EXTENSIONS = [
  ...IMAGE_EXTENSIONS,
  ...DOCUMENT_EXTENSIONS,
  ...TEXT_EXTENSIONS,
] as const;

const ACCEPTED_MIME = new Set([
  'image/png',
  'image/jpeg',
  'image/gif',
  'image/webp',
  'application/pdf',
  'text/plain',
  'text/csv',
  'application/json',
]);

/** The picker's `accept` attribute: the allowed MIME types and extensions. */
export const ATTACHMENT_ACCEPT = [...ACCEPTED_MIME, ...ACCEPTED_EXTENSIONS].join(',');

/** "4 MB" for 4 * 1024 * 1024 bytes; the size wording comes from here, never a typed number. */
function megabytes(bytes: number): string {
  return `${bytes / (1024 * 1024)} MB`;
}

/**
 * The hint under the file field: the accepted kinds and the caps, built from the same constants as
 * the picker and the refusal messages so the words cannot drift from the rules (SCRUM-1245).
 */
export function attachmentHint(): string {
  const upper = (extensions: readonly string[]) => extensions.map((ext) => ext.slice(1).toUpperCase()).join(', ');
  return (
    `Images (${upper(IMAGE_EXTENSIONS)}), ${upper(DOCUMENT_EXTENSIONS)} or plain text (${TEXT_EXTENSIONS.join(', ')}). ` +
    `Up to ${MAX_FILES} files, ${megabytes(MAX_FILE_BYTES)} each, ${megabytes(MAX_FILES_BYTES)} total.`
  );
}

/** Lower-case extension of a file name, or "" when it has none. */
export function extensionOf(name: string): string {
  const base = name.toLowerCase().replace(/\\/g, '/').split('/').pop() ?? '';
  const dot = base.lastIndexOf('.');
  return dot > 0 ? base.slice(dot) : '';
}

export function isAllowedAttachment(file: File): boolean {
  const mime = (file.type || '').toLowerCase();
  if (ACCEPTED_MIME.has(mime)) return true;
  const extension = extensionOf(file.name);
  return (
    (ACCEPTED_EXTENSIONS as readonly string[]).includes(extension) &&
    (mime === '' || mime === 'application/octet-stream' || mime.startsWith('text/'))
  );
}

export function totalAttachmentBytes(files: File[]): number {
  return files.reduce((sum, file) => sum + file.size, 0);
}

/** Why `candidate` cannot join `files`, or null when it can. */
export function attachmentProblem(files: File[], candidate: File): string | null {
  if (!isAllowedAttachment(candidate)) {
    const extension = extensionOf(candidate.name).slice(1).toUpperCase();
    const unsupported = extension ? `${extension} files are not supported.` : 'This file type is not supported.';
    return `${candidate.name}: ${unsupported} See supported file types above.`;
  }
  if (candidate.size === 0) return `${candidate.name}: the file is empty.`;
  if (candidate.size > MAX_FILE_BYTES) {
    return `${candidate.name}: each file can be at most ${megabytes(MAX_FILE_BYTES)}.`;
  }
  if (files.length >= MAX_FILES) return `You can attach up to ${MAX_FILES} files.`;
  if (totalAttachmentBytes(files) + candidate.size > MAX_FILES_BYTES) {
    return `Attachments can total at most ${megabytes(MAX_FILES_BYTES)}.`;
  }
  return null;
}

/** "812 B", "24.6 KB" or "7.8 MB". */
export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
