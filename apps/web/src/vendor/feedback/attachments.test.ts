import { describe, expect, it } from 'vitest';
import {
  ACCEPTED_EXTENSIONS,
  MAX_FILES,
  MAX_FILE_BYTES,
  MAX_FILES_BYTES,
  attachmentHint,
  attachmentProblem,
  extensionOf,
  formatFileSize,
  isAllowedAttachment,
  totalAttachmentBytes,
} from './attachments.ts';

function file(name: string, type: string, bytes: number): File {
  return new File([new Uint8Array(bytes)], name, { type });
}

describe('the attachment rules', () => {
  it('reads the extension from the base name only', () => {
    expect(extensionOf('C:\\shots\\a.PNG')).toBe('.png');
    expect(extensionOf('no-extension')).toBe('');
  });

  it('accepts a known type or a text extension', () => {
    expect(isAllowedAttachment(file('a.png', 'image/png', 10))).toBe(true);
    expect(isAllowedAttachment(file('a.log', 'text/plain', 10))).toBe(true);
    expect(isAllowedAttachment(file('a.log', '', 10))).toBe(true);
    expect(isAllowedAttachment(file('a.svg', 'image/svg+xml', 10))).toBe(false);
    expect(isAllowedAttachment(file('a.exe', '', 10))).toBe(false);
  });

  it('refuses what the server would refuse, and says why', () => {
    expect(attachmentProblem([], file('a.png', 'image/png', 10))).toBeNull();
    expect(attachmentProblem([], file('run.svg', 'image/svg+xml', 10))).toBe(
      'run.svg: SVG files are not supported. See supported file types above.',
    );
    expect(attachmentProblem([], file('README', '', 10))).toBe(
      'README: This file type is not supported. See supported file types above.',
    );
    expect(attachmentProblem([], file('a.png', 'image/png', 0))).toContain('empty');
    expect(attachmentProblem([], file('a.png', 'image/png', MAX_FILE_BYTES + 1))).toContain('at most 4 MB');
    const full = Array.from({ length: MAX_FILES }, (_, index) => file(`a${index}.png`, 'image/png', 10));
    expect(attachmentProblem(full, file('b.png', 'image/png', 10))).toContain('up to 3 files');
  });

  it('builds the hint from the same constants as the allow-list and the caps (SCRUM-1245)', () => {
    const hint = attachmentHint();
    expect(hint).toBe(
      'Images (PNG, JPG, JPEG, GIF, WEBP), PDF or plain text (.txt, .log, .csv, .json). ' +
        `Up to ${MAX_FILES} files, ${MAX_FILE_BYTES / (1024 * 1024)} MB each, ` +
        `${MAX_FILES_BYTES / (1024 * 1024)} MB total.`,
    );
    for (const extension of ACCEPTED_EXTENSIONS) {
      expect(hint.toLowerCase()).toContain(extension.slice(1));
    }
  });

  it('adds up the bytes and formats a size', () => {
    expect(totalAttachmentBytes([file('a.png', 'image/png', 10), file('b.png', 'image/png', 5)])).toBe(15);
    expect(formatFileSize(812)).toBe('812 B');
    expect(formatFileSize(24 * 1024 + 614)).toBe('24.6 KB');
    expect(formatFileSize(8 * 1024 * 1024)).toBe('8.0 MB');
  });
});
