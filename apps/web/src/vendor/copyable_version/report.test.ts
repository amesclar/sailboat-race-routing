import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  MAX_USER_AGENT_LENGTH,
  buildVersionReport,
  clientInfo,
  copyText,
  fieldLabel,
} from './report.ts';
import type { VersionInfo } from './types.ts';

const INFO: VersionInfo = {
  app_name: 'Wind Map',
  app_version: '0.18.0-db9f569',
  timezone: 'America/Los_Angeles',
  user_agent: 'Mozilla/5.0 (Macintosh) AppleWebKit/537.36',
  extra: { map_zoom: 11 },
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('the report', () => {
  it('writes the app, its version, its own fields, the timezone and the browser', () => {
    expect(buildVersionReport(INFO).split('\n')).toEqual([
      'Wind Map v0.18.0-db9f569',
      'Map zoom: 11',
      'Timezone: America/Los_Angeles',
      'Browser: Mozilla/5.0 (Macintosh) AppleWebKit/537.36',
    ]);
  });

  it('says unknown for a missing value instead of leaving a blank line', () => {
    const report = buildVersionReport({
      ...INFO,
      timezone: '',
      user_agent: '',
      extra: { map_zoom: null },
    });
    expect(report).toContain('Map zoom: unknown');
    expect(report).toContain('Timezone: unknown');
    expect(report).toContain('Browser: unknown');
  });

  it('has no extra line when the app contributes nothing', () => {
    expect(buildVersionReport({ ...INFO, extra: {} }).split('\n')).toEqual([
      'Wind Map v0.18.0-db9f569',
      'Timezone: America/Los_Angeles',
      'Browser: Mozilla/5.0 (Macintosh) AppleWebKit/537.36',
    ]);
  });

  it('keeps the app fields in the order they were given', () => {
    const report = buildVersionReport({ ...INFO, extra: { map_zoom: 11, model: 'NOAA' } });
    expect(report.split('\n').slice(1, 3)).toEqual(['Map zoom: 11', 'Model: NOAA']);
  });

  it('labels a field by its words', () => {
    expect(fieldLabel('map_zoom')).toBe('Map zoom');
    expect(fieldLabel('forecast_model')).toBe('Forecast model');
    expect(fieldLabel('zoom')).toBe('Zoom');
    expect(fieldLabel('')).toBe('');
  });
});

describe('client info', () => {
  it('reads the app version, the resolved timezone and the user agent', () => {
    const info = clientInfo('Wind Map', '0.18.0-db9f569', { map_zoom: 11 });
    expect(info.app_name).toBe('Wind Map');
    expect(info.app_version).toBe('0.18.0-db9f569');
    expect(info.timezone).toBe(Intl.DateTimeFormat().resolvedOptions().timeZone ?? '');
    expect(info.user_agent).toBe(navigator.userAgent.slice(0, MAX_USER_AGENT_LENGTH));
    expect(info.extra).toEqual({ map_zoom: 11 });
  });

  it('contributes nothing by default', () => {
    expect(clientInfo('Wind Map', '0.0.0').extra).toEqual({});
  });
});

describe('the clipboard', () => {
  it('writes the text', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } });

    await expect(copyText('hello')).resolves.toBe(true);
    expect(writeText).toHaveBeenCalledWith('hello');
  });

  it('answers false when the browser refuses, without throwing', async () => {
    const writeText = vi.fn().mockRejectedValue(new Error('denied'));
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } });

    await expect(copyText('hello')).resolves.toBe(false);
  });

  it('answers false when there is no clipboard at all', async () => {
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined });

    await expect(copyText('hello')).resolves.toBe(false);
  });
});
