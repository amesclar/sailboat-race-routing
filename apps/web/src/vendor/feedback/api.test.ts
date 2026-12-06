import { afterEach, describe, expect, it, vi } from 'vitest';
import { FeedbackError, probeFeedback, submitFeedback, wireFields } from './api.ts';

afterEach(() => {
  vi.unstubAllGlobals();
});

function respond(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

const FIELDS = {
  type: 'bug',
  subject: 'Arrows stop',
  comments: 'After a zoom',
  contactEmail: 'sailor@example.com',
  appVersion: '0.0.0-abc1234',
  extra: { map_zoom: 11 },
};

describe('the client', () => {
  it('sends the server field names, and the extra fields as JSON', () => {
    expect(wireFields(FIELDS)).toEqual({
      type: 'bug',
      subject: 'Arrows stop',
      comments: 'After a zoom',
      contact_email: 'sailor@example.com',
      app_version: '0.0.0-abc1234',
      extra: '{"map_zoom":11}',
    });
  });

  it('posts JSON when there is nothing to attach', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(201, { issue_key: 'DEMO-1', issue_url: 'u' }));
    vi.stubGlobal('fetch', fetchMock);
    const result = await submitFeedback(FIELDS);
    expect(result.issue_key).toBe('DEMO-1');
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe('/api/feedback');
    expect(init.method).toBe('POST');
    expect(init.headers['Content-Type']).toBe('application/json');
    expect(JSON.parse(init.body).subject).toBe('Arrows stop');
  });

  it('posts multipart when there are files', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(201, { issue_key: 'DEMO-2', issue_url: 'u' }));
    vi.stubGlobal('fetch', fetchMock);
    await submitFeedback(FIELDS, [new File(['x'], 'shot.png', { type: 'image/png' })]);
    const [, init] = fetchMock.mock.calls[0];
    expect(init.body).toBeInstanceOf(FormData);
    expect((init.body as FormData).get('files')).toBeInstanceOf(File);
    expect((init.body as FormData).get('subject')).toBe('Arrows stop');
  });

  it('raises the server code, not its prose', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respond(429, { detail: { code: 'feedback_rate_limited' } })));
    const error = await submitFeedback(FIELDS).catch((thrown: unknown) => thrown);
    expect(error).toBeInstanceOf(FeedbackError);
    expect((error as FeedbackError).code).toBe('feedback_rate_limited');
  });

  it('falls back to the status when the body has no code', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('not json', { status: 502 })));
    const error = await submitFeedback(FIELDS).catch((thrown: unknown) => thrown);
    expect((error as FeedbackError).code).toBe('http_502');
  });

  it('reports the capability, and treats an error as "cannot"', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respond(200, { enabled: true, missing: [] })));
    await expect(probeFeedback()).resolves.toEqual({ enabled: true, missing: [] });
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respond(503, {})));
    await expect(probeFeedback()).resolves.toEqual({ enabled: false, missing: [] });
  });
});
