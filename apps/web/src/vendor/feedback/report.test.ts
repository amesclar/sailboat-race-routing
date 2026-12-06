import { afterEach, describe, expect, it, vi } from 'vitest';
import { clientInfo, copyText, versionReport } from './report.ts';

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('the version report', () => {
  it('starts with the version the app displays, hash included', () => {
    const report = versionReport(clientInfo('0.0.0-abc1234'), { map_zoom: 7 });
    const lines = report.split('\n');
    expect(lines[0]).toBe('v0.0.0-abc1234');
    expect(lines.at(-1)).toBe('map_zoom: 7');
  });

  it('fills the details it was not given with "unknown" rather than an empty line', () => {
    const report = versionReport({ appVersion: '1.2.3' });
    expect(report).toContain('Timezone: unknown');
    expect(report).toContain('User agent: unknown');
  });

  it('takes what the caller knows over what the browser says', () => {
    const info = clientInfo(' 1.2.3 ', { timezone: 'UTC', userAgent: 'curl', viewport: '1x1' });
    expect(info).toEqual({ appVersion: '1.2.3', timezone: 'UTC', userAgent: 'curl', viewport: '1x1' });
  });

  it('copies through the clipboard, and answers false when the browser refuses', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal('navigator', { clipboard: { writeText } });
    await expect(copyText('hello')).resolves.toBe(true);
    expect(writeText).toHaveBeenCalledWith('hello');
    vi.stubGlobal('navigator', {
      clipboard: {
        writeText: () => {
          throw new Error('denied');
        },
      },
    });
    await expect(copyText('hello')).resolves.toBe(false);
  });
});
