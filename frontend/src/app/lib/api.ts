import type {
  ParliamentBill,
  ParliamentBillDetail,
  ParliamentBillStage,
  ParliamentRegulation,
  BillStatus,
} from '../types/parliament';

const BACKEND_URL = process.env.BACKEND_URL ?? 'http://localhost:8000';

/** Matches the backend list endpoints' maximum `take`. */
const LIST_PAGE_SIZE = 100;
/** Safety stop so a stuck full page cannot loop forever. */
const LIST_MAX_PAGES = 50;

async function fetchAllPages<T>(
  fetchPage: (skip: number, take: number) => Promise<T[]>,
): Promise<T[]> {
  const all: T[] = [];
  for (let page = 0; page < LIST_MAX_PAGES; page += 1) {
    const batch = await fetchPage(page * LIST_PAGE_SIZE, LIST_PAGE_SIZE);
    all.push(...batch);
    if (batch.length < LIST_PAGE_SIZE) return all;
  }
  return all;
}

export async function fetchBills(params: {
  status?: BillStatus;
  house?: string;
  search?: string;
  skip?: number;
  take?: number;
} = {}): Promise<ParliamentBill[]> {
  const url = new URL(`${BACKEND_URL}/api/v1/bills`);
  if (params.status) url.searchParams.set('status', params.status);
  if (params.house) url.searchParams.set('house', params.house);
  if (params.search) url.searchParams.set('search', params.search);
  if (params.skip != null) url.searchParams.set('skip', String(params.skip));
  if (params.take != null) url.searchParams.set('take', String(params.take));

  try {
    const res = await fetch(url.toString(), { next: { revalidate: 60 } });
    if (!res.ok) return [];
    return res.json();
  } catch {
    return [];
  }
}

/** Every bill matching the filters, paging past the API's per-request cap. */
export async function fetchAllBills(params: {
  status?: BillStatus;
  house?: string;
  search?: string;
} = {}): Promise<ParliamentBill[]> {
  return fetchAllPages((skip, take) => fetchBills({ ...params, skip, take }));
}

export async function fetchBill(id: number): Promise<ParliamentBillDetail | null> {
  try {
    const res = await fetch(`${BACKEND_URL}/api/v1/bills/${id}`, {
      next: { revalidate: 60 },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function fetchBillStages(id: number): Promise<ParliamentBillStage[]> {
  try {
    const res = await fetch(`${BACKEND_URL}/api/v1/bills/${id}/stages`, {
      next: { revalidate: 60 },
    });
    if (!res.ok) return [];
    return res.json();
  } catch {
    return [];
  }
}

export async function fetchRegulations(params: {
  status?: string;
  procedure?: string;
  skip?: number;
  take?: number;
} = {}): Promise<ParliamentRegulation[]> {
  const url = new URL(`${BACKEND_URL}/api/v1/regulations`);
  if (params.status)    url.searchParams.set('status',    params.status);
  if (params.procedure) url.searchParams.set('procedure', params.procedure);
  if (params.skip != null) url.searchParams.set('skip', String(params.skip));
  if (params.take != null) url.searchParams.set('take', String(params.take));

  try {
    const res = await fetch(url.toString(), { next: { revalidate: 60 } });
    if (!res.ok) return [];
    return res.json();
  } catch {
    return [];
  }
}

/** Every regulation matching the filters, paging past the API's per-request cap. */
export async function fetchAllRegulations(params: {
  status?: string;
  procedure?: string;
} = {}): Promise<ParliamentRegulation[]> {
  return fetchAllPages((skip, take) => fetchRegulations({ ...params, skip, take }));
}
