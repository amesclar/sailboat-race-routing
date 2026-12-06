import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { VersionBadge } from './VersionBadge.tsx';

const VERSION = '0.0.0-a1b2c3d';

function stubClipboard(writeText: (text: string) => Promise<void>): void {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } });
}

afterEach(() => {
  cleanup();
  Reflect.deleteProperty(navigator, 'clipboard');
  vi.useRealTimers();
});

describe('the version badge', () => {
  it('shows the version the app gives it', () => {
    render(<VersionBadge appName="Wind Map" version={VERSION} />);

    expect(screen.getByTestId('app-version').textContent).toBe(`v${VERSION}`);
  });

  it('copies the report and confirms it', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    stubClipboard(writeText);
    render(<VersionBadge appName="Wind Map" version={VERSION} extra={{ map_zoom: 14 }} />);

    fireEvent.click(screen.getByTestId('app-version'));

    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));
    const copied = writeText.mock.calls[0][0] as string;
    expect(copied).toContain(`Wind Map v${VERSION}`);
    expect(copied).toContain('Map zoom: 14');
    expect(copied).toContain(
      `Timezone: ${Intl.DateTimeFormat().resolvedOptions().timeZone ?? 'unknown'}`,
    );
    expect(copied).toContain('Browser: ');
    expect(screen.getByTestId('version-copy-status').textContent).toBe(
      `v${VERSION} copied to clipboard`,
    );
  });

  it('clears the confirmation by itself', async () => {
    vi.useFakeTimers();
    stubClipboard(vi.fn().mockResolvedValue(undefined));
    render(<VersionBadge appName="Wind Map" version={VERSION} />);

    fireEvent.click(screen.getByTestId('app-version'));
    await act(async () => {});
    expect(screen.getByTestId('version-copy-status')).toBeTruthy();

    act(() => vi.advanceTimersByTime(3000));
    expect(screen.queryByTestId('version-copy-status')).toBeNull();
  });

  it('says so when the clipboard refuses', async () => {
    stubClipboard(vi.fn().mockRejectedValue(new Error('denied')));
    render(<VersionBadge appName="Wind Map" version={VERSION} />);

    fireEvent.click(screen.getByTestId('app-version'));

    await waitFor(() =>
      expect(screen.getByTestId('version-copy-status').textContent).toBe(
        'Could not copy the version',
      ),
    );
  });

  it('takes the app’s class name and title', () => {
    render(<VersionBadge appName="A" version="1.0.0" className="custom" title="Copy it" />);

    const badge = screen.getByTestId('app-version');
    expect(badge.className).toBe('custom');
    expect(badge.getAttribute('title')).toBe('Copy it');
  });
});
