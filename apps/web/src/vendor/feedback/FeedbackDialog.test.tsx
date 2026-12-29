import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FeedbackButton } from './FeedbackButton.tsx';
import { FeedbackDialog } from './FeedbackDialog.tsx';
import { attachmentHint } from './attachments.ts';
import { SHRINK_FAILED_MESSAGE, shrinkScreenshot } from './screenshotPaste.ts';

// The shrink loop itself is covered by screenshotPaste.test; here only the wiring matters.
vi.mock('./screenshotPaste.ts', async () => {
  const actual = await vi.importActual<typeof import('./screenshotPaste.ts')>('./screenshotPaste.ts');
  return { ...actual, shrinkScreenshot: vi.fn() };
});

const shrink = vi.mocked(shrinkScreenshot);

beforeEach(() => {
  shrink.mockReset();
  shrink.mockImplementation(async (file: File) => file);
});

afterEach(() => {
  // Vitest's globals are off, so Testing Library's own auto-cleanup is not registered.
  cleanup();
  vi.unstubAllGlobals();
});

function image(name = 'image.png'): File {
  return new File(['png'], name, { type: 'image/png' });
}

function respond(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

function fill(subject = 'Arrows stop', comments = 'After a zoom') {
  fireEvent.change(screen.getByLabelText('Subject'), { target: { value: subject } });
  fireEvent.change(screen.getByLabelText('What happened? You can paste a screenshot here'), { target: { value: comments } });
}

describe('the dialog', () => {
  it('is not rendered until it is open', () => {
    render(<FeedbackDialog open={false} onClose={() => {}} appVersion="0.0.0-abc1234" />);
    expect(screen.queryByTestId('feedback-dialog')).toBeNull();
  });

  it('shows the version it will report', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    expect(screen.getByTestId('feedback-version').textContent).toContain('Version 0.0.0-abc1234');
  });

  it('wraps a long subject instead of hiding it, keeping its value (SCRUM-813)', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const typed = 'waypoints shown after gpx file import, no save';

    fireEvent.change(screen.getByLabelText('Subject'), { target: { value: typed } });

    const field = screen.getByLabelText('Subject') as HTMLTextAreaElement;
    expect(field.tagName).toBe('TEXTAREA');
    expect(field.value).toBe(typed);
    expect(field.maxLength).toBe(100);
  });

  it('files the report and says so', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(201, { issue_key: 'DEMO-9', issue_url: 'https://x/9' }));
    vi.stubGlobal('fetch', fetchMock);
    const onFiled = vi.fn();
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" extra={{ map_zoom: 7 }} onFiled={onFiled} />);
    fill();
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(screen.getByRole('status').textContent).toContain('filed'));
    expect(onFiled).toHaveBeenCalledWith('https://x/9');
    const body = JSON.parse(fetchMock.mock.calls[0][1].body);
    expect(body).toMatchObject({ type: 'bug', subject: 'Arrows stop', app_version: '0.0.0-abc1234' });
    expect(body.extra).toBe('{"map_zoom":7}');
  });

  it('sends the browser details with a report, and no extra when the app has none', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(201, { issue_key: 'DEMO-9', issue_url: 'u' }));
    vi.stubGlobal('fetch', fetchMock);
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    fill();
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(screen.getByRole('status').textContent).toContain('filed'));
    const body = JSON.parse(fetchMock.mock.calls[0][1].body);
    expect(body.timezone).toBeTruthy();
    expect(body.user_agent).toBeTruthy();
    expect(body.viewport).toMatch(/^\d+x\d+ @\d/);
    expect(body.app_version).toBe('0.0.0-abc1234');
    expect(body.extra).toBeUndefined();
  });

  it('reports the failure code when the server refuses', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respond(502, { detail: { code: 'feedback_failed' } })));
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    fill();
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('feedback_failed'));
  });

  it('refuses a file the server would refuse, before sending it', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const input = screen.getByLabelText('Screenshots or logs');
    const tooBig = new File([new Uint8Array(4 * 1024 * 1024 + 1)], 'shot.png', { type: 'image/png' });
    fireEvent.change(input, { target: { files: [tooBig] } });
    expect(screen.getByRole('alert').textContent).toContain('at most 4 MB');
  });

  it('keeps the good files and refuses only the bad one', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const input = screen.getByLabelText('Screenshots or logs');
    const good = new File(['ok'], 'shot.png', { type: 'image/png' });
    const bad = new File(['<svg/>'], 'run.svg', { type: 'image/svg+xml' });
    fireEvent.change(input, { target: { files: [good, bad] } });
    expect(screen.getByLabelText('Attachments').textContent).toContain('shot.png');
    expect(screen.getByRole('alert').textContent).toContain('run.svg');
  });

  it('puts the paste hint in the comment box label and nowhere else', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    expect(screen.getByLabelText('What happened? You can paste a screenshot here').tagName).toBe('TEXTAREA');
    expect(screen.queryByText('You can also paste a screenshot.')).toBeNull();
  });

  it('names the unsupported type in plain words and points to the hint', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const input = screen.getByLabelText('Screenshots or logs');
    fireEvent.change(input, { target: { files: [new File(['x'], 'run.svg', { type: 'image/svg+xml' })] } });
    expect(screen.getByRole('alert').textContent).toBe(
      'run.svg: SVG files are not supported. See supported file types above.',
    );
  });

  it('states the accepted file types and limits under the file field (SCRUM-1245)', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const hint = screen.getByTestId('attachment-hint').textContent;
    expect(hint).toBe(attachmentHint());
    expect(hint).toBe(
      'Images (PNG, JPG, JPEG, GIF, WEBP), PDF or plain text (.txt, .log, .csv, .json). ' +
        'Up to 3 files, 4 MB each, 12 MB total.',
    );
  });

  it('takes a file back off the list', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const input = screen.getByLabelText('Screenshots or logs');
    fireEvent.change(input, { target: { files: [new File(['ok'], 'shot.png', { type: 'image/png' })] } });
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    expect(screen.queryByLabelText('Attachments')).toBeNull();
  });

  it('keeps Close then Send in one footer row, pushed to the right (SCRUM-790)', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);

    const footer = screen.getByTestId('feedback-actions');
    expect(footer.style.display).toBe('flex');
    expect(footer.style.justifyContent).toBe('flex-end');
    expect(within(footer).getAllByRole('button').map((button) => button.textContent)).toEqual([
      'Close',
      'Send',
    ]);
  });

  it('adds Done to the footer beside Send, only after the report is filed (SCRUM-790)', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respond(201, { issue_key: 'DEMO-9', issue_url: 'u' })));
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);

    const footer = screen.getByTestId('feedback-actions');
    expect(within(footer).queryByRole('button', { name: 'Done' })).toBeNull();

    fill();
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));

    await waitFor(() => expect(within(footer).getByRole('button', { name: 'Done' })).toBeTruthy());
    expect(within(footer).getAllByRole('button').map((button) => button.textContent)).toEqual([
      'Close',
      'Send',
      'Done',
    ]);
  });

  it('closes on Escape, and on Done after a filed report', async () => {
    const onClose = vi.fn();
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respond(201, { issue_key: 'DEMO-9', issue_url: 'u' })));
    render(<FeedbackDialog open onClose={onClose} appVersion="0.0.0-abc1234" />);
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
    fill();
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Done' })).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: 'Done' }));
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it('adds a pasted screenshot under a timestamped name', async () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);

    fireEvent.paste(screen.getByTestId('feedback-dialog'), { clipboardData: { files: [image()] } });

    await waitFor(() => expect(screen.getByLabelText('Attachments')).toBeTruthy());
    expect(screen.getByLabelText('Attachments').textContent).toMatch(/screenshot-\d{8}-\d{6}\.png/);
    expect(shrink).toHaveBeenCalledTimes(1);
  });

  it('leaves a text paste to the focused field', async () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);

    fireEvent.paste(screen.getByTestId('feedback-dialog'), {
      clipboardData: { files: [], getData: () => 'hello' },
    });

    await waitFor(() => expect(shrink).not.toHaveBeenCalled());
    expect(screen.queryByLabelText('Attachments')).toBeNull();
  });

  it('ignores a paste while it is closed', () => {
    render(<FeedbackDialog open={false} onClose={() => {}} appVersion="0.0.0-abc1234" />);

    fireEvent.paste(document.body, { clipboardData: { files: [image()] } });

    expect(shrink).not.toHaveBeenCalled();
  });

  it('refuses a pasted screenshot past the three-file limit', async () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const input = screen.getByLabelText('Screenshots or logs');
    fireEvent.change(input, { target: { files: [image('a.png'), image('b.png'), image('c.png')] } });

    fireEvent.paste(screen.getByTestId('feedback-dialog'), { clipboardData: { files: [image()] } });

    await waitFor(() =>
      expect(screen.getByRole('alert').textContent).toContain('You can attach up to 3 files.'),
    );
    expect(screen.getByLabelText('Attachments').textContent).not.toContain('screenshot-');
  });

  it('attaches an oversize paste as a shrunk JPEG and says so', async () => {
    shrink.mockImplementation(async (file: File) => {
      const jpeg = new File(['jpg'], file.name.replace(/\.png$/, '.jpg'), { type: 'image/jpeg' });
      Object.defineProperty(jpeg, 'size', { value: 2 * 1024 * 1024 });
      return jpeg;
    });
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const huge = image();
    Object.defineProperty(huge, 'size', { value: 7.8 * 1024 * 1024 });

    fireEvent.paste(screen.getByTestId('feedback-dialog'), { clipboardData: { files: [huge] } });

    await waitFor(() => expect(screen.getByTestId('attachment-shrunk')).toBeTruthy());
    expect(screen.getByLabelText('Attachments').textContent).toMatch(/screenshot-.*\.jpg/);
    expect(screen.getByTestId('attachment-shrunk').textContent).toContain('shrunk from 7.8 MB');
  });

  it('refuses a paste that cannot be shrunk under the cap', async () => {
    shrink.mockResolvedValue(null);
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const huge = image();
    Object.defineProperty(huge, 'size', { value: 7.8 * 1024 * 1024 });

    fireEvent.paste(screen.getByTestId('feedback-dialog'), { clipboardData: { files: [huge] } });

    await waitFor(() =>
      expect(screen.getByRole('alert').textContent).toBe(SHRINK_FAILED_MESSAGE),
    );
    expect(screen.queryByLabelText('Attachments')).toBeNull();
  });

  it('never re-encodes a picked file, even an oversize one', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const input = screen.getByLabelText('Screenshots or logs');
    const big = image('big.png');
    Object.defineProperty(big, 'size', { value: 5 * 1024 * 1024 });

    fireEvent.change(input, { target: { files: [big] } });

    expect(shrink).not.toHaveBeenCalled();
    expect(screen.getByRole('alert').textContent).toContain('big.png: each file can be at most 4 MB.');
  });

  it('takes a dropped file through the picker checks, and refuses one the server would', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const field = screen.getByLabelText('Screenshots or logs');

    fireEvent.drop(field, { dataTransfer: { files: [image('dropped.png')], types: ['Files'] } });
    expect(screen.getByLabelText('Attachments').textContent).toContain('dropped.png');
    expect(shrink).not.toHaveBeenCalled();

    fireEvent.drop(field, {
      dataTransfer: { files: [new File(['<svg/>'], 'run.svg', { type: 'image/svg+xml' })], types: ['Files'] },
    });
    expect(screen.getByRole('alert').textContent).toContain('run.svg');
  });

  it('offers the toolbar button only when the deployment can file', () => {
    const onOpen = vi.fn();
    const { rerender } = render(<FeedbackButton onOpen={onOpen} />);
    fireEvent.click(screen.getByRole('button', { name: 'Send feedback' }));
    expect(onOpen).toHaveBeenCalledTimes(1);
    rerender(<FeedbackButton onOpen={onOpen} enabled={false} />);
    expect(screen.queryByRole('button', { name: 'Send feedback' })).toBeNull();
  });
});
