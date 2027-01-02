import { describe, it, expect, vi, beforeEach } from 'vitest';
import { fetchBills, fetchAllBills, fetchBill, fetchBillStages, fetchAllRegulations } from '@/app/lib/api';

const mockFetch = vi.fn();
vi.stubGlobal('fetch', mockFetch);

function mockOk(data: unknown) {
  return Promise.resolve({
    ok: true,
    json: () => Promise.resolve(data),
  });
}

function mockError(status = 500) {
  return Promise.resolve({ ok: false, status, json: () => Promise.resolve(null) });
}

beforeEach(() => {
  mockFetch.mockReset();
});

describe('fetchBills', () => {
  it('returns parsed bills on success', async () => {
    const bills = [{ id: 1, short_title: 'Test Bill' }];
    mockFetch.mockReturnValue(mockOk(bills));
    const result = await fetchBills({ status: 'active' });
    expect(result).toEqual(bills);
  });

  it('returns empty array on non-ok response', async () => {
    mockFetch.mockReturnValue(mockError());
    const result = await fetchBills();
    expect(result).toEqual([]);
  });

  it('returns empty array when fetch throws', async () => {
    mockFetch.mockRejectedValue(new Error('Network error'));
    const result = await fetchBills();
    expect(result).toEqual([]);
  });

  it('includes status param in the URL', async () => {
    mockFetch.mockReturnValue(mockOk([]));
    await fetchBills({ status: 'completed' });
    const url: string = mockFetch.mock.calls[0][0];
    expect(url).toContain('status=completed');
  });

  it('includes house param in the URL', async () => {
    mockFetch.mockReturnValue(mockOk([]));
    await fetchBills({ house: 'Lords' });
    const url: string = mockFetch.mock.calls[0][0];
    expect(url).toContain('house=Lords');
  });
});

describe('fetchAllBills', () => {
  it('pages through every active bill past the first API page', async () => {
    const firstPage = Array.from({ length: 100 }, (_, i) => ({ id: i + 1, short_title: `Bill ${i + 1}` }));
    const secondPage = [{ id: 101, short_title: 'Bill 101' }, { id: 102, short_title: 'Bill 102' }];
    mockFetch
      .mockReturnValueOnce(mockOk(firstPage))
      .mockReturnValueOnce(mockOk(secondPage));

    const result = await fetchAllBills({ status: 'active' });

    expect(result).toHaveLength(102);
    expect(result[0]).toEqual(firstPage[0]);
    expect(result[101]).toEqual(secondPage[1]);
    expect(mockFetch).toHaveBeenCalledTimes(2);
    expect(mockFetch.mock.calls[0][0]).toContain('status=active');
    expect(mockFetch.mock.calls[0][0]).toContain('skip=0');
    expect(mockFetch.mock.calls[0][0]).toContain('take=100');
    expect(mockFetch.mock.calls[1][0]).toContain('skip=100');
    expect(mockFetch.mock.calls[1][0]).toContain('take=100');
  });

  it('stops after a short first page', async () => {
    mockFetch.mockReturnValue(mockOk([{ id: 1, short_title: 'Only Bill' }]));
    const result = await fetchAllBills({ status: 'active' });
    expect(result).toHaveLength(1);
    expect(mockFetch).toHaveBeenCalledTimes(1);
  });
});

describe('fetchAllRegulations', () => {
  it('pages through every regulation past the first API page', async () => {
    const firstPage = Array.from({ length: 100 }, (_, i) => ({ id: String(i + 1), title: `SI ${i + 1}` }));
    const secondPage = [{ id: '101', title: 'SI 101' }];
    mockFetch
      .mockReturnValueOnce(mockOk(firstPage))
      .mockReturnValueOnce(mockOk(secondPage));

    const result = await fetchAllRegulations();

    expect(result).toHaveLength(101);
    expect(result[100]).toEqual(secondPage[0]);
    expect(mockFetch).toHaveBeenCalledTimes(2);
    expect(mockFetch.mock.calls[0][0]).toContain('/api/v1/regulations');
    expect(mockFetch.mock.calls[1][0]).toContain('skip=100');
  });
});

describe('fetchBill', () => {
  it('returns parsed bill on success', async () => {
    const bill = { id: 42, short_title: 'Single Bill' };
    mockFetch.mockReturnValue(mockOk(bill));
    const result = await fetchBill(42);
    expect(result).toEqual(bill);
  });

  it('returns null on non-ok response', async () => {
    mockFetch.mockReturnValue(mockError(404));
    const result = await fetchBill(999);
    expect(result).toBeNull();
  });

  it('returns null when fetch throws', async () => {
    mockFetch.mockRejectedValue(new Error('Network error'));
    const result = await fetchBill(1);
    expect(result).toBeNull();
  });
});

describe('fetchBillStages', () => {
  it('returns parsed stages on success', async () => {
    const stages = [{ id: 55, stage_name: 'Second Reading', sittings: [], divisions: [] }];
    mockFetch.mockReturnValue(mockOk(stages));
    const result = await fetchBillStages(42);
    expect(result).toEqual(stages);
  });

  it('returns empty array on failure', async () => {
    mockFetch.mockRejectedValue(new Error('Network error'));
    const result = await fetchBillStages(1);
    expect(result).toEqual([]);
  });
});
