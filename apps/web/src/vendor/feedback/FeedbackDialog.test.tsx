import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { FeedbackButton } from './FeedbackButton.tsx';
import { FeedbackDialog } from './FeedbackDialog.tsx';

afterEach(() => {
  // Vitest's globals are off, so Testing Library's own auto-cleanup is not registered.
  cleanup();
  vi.unstubAllGlobals();
});

function respond(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

function fill(subject = 'Arrows stop', comments = 'After a zoom') {
  fireEvent.change(screen.getByLabelText('Subject'), { target: { value: subject } });
  fireEvent.change(screen.getByLabelText('What happened?'), { target: { value: comments } });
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

  it('takes a file back off the list', () => {
    render(<FeedbackDialog open onClose={() => {}} appVersion="0.0.0-abc1234" />);
    const input = screen.getByLabelText('Screenshots or logs');
    fireEvent.change(input, { target: { files: [new File(['ok'], 'shot.png', { type: 'image/png' })] } });
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    expect(screen.queryByLabelText('Attachments')).toBeNull();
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

  it('offers the toolbar button only when the deployment can file', () => {
    const onOpen = vi.fn();
    const { rerender } = render(<FeedbackButton onOpen={onOpen} />);
    fireEvent.click(screen.getByRole('button', { name: 'Send feedback' }));
    expect(onOpen).toHaveBeenCalledTimes(1);
    rerender(<FeedbackButton onOpen={onOpen} enabled={false} />);
    expect(screen.queryByRole('button', { name: 'Send feedback' })).toBeNull();
  });
});
