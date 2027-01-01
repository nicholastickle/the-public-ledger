import { describe, expect, it, vi, afterEach } from 'vitest';
import { GET } from '@/app/api/bills/[id]/stages/route';

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('GET /api/bills/[id]/stages', () => {
  it('rejects a non-numeric bill id', async () => {
    const response = await GET(new Request('http://localhost/api/bills/nope/stages'), {
      params: Promise.resolve({ id: 'nope' }),
    });
    expect(response.status).toBe(400);
  });

  it('proxies the backend stages payload', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      status: 200,
      json: async () => [{ id: 1, stage_name: 'Royal Assent' }],
    }));
    const response = await GET(new Request('http://localhost/api/bills/4035/stages'), {
      params: Promise.resolve({ id: '4035' }),
    });
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual([{ id: 1, stage_name: 'Royal Assent' }]);
  });
});
