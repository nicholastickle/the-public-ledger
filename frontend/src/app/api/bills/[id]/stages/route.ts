import { NextResponse } from 'next/server';

const BACKEND_URL = process.env.BACKEND_URL ?? 'http://localhost:8000';

export async function GET(
  _request: Request,
  context: { params: Promise<{ id: string }> },
) {
  const { id } = await context.params;
  if (!/^\d+$/.test(id)) {
    return NextResponse.json({ detail: 'Invalid bill id' }, { status: 400 });
  }
  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/bills/${id}/stages`, {
      next: { revalidate: 60 },
    });
    const body = await response.json();
    return NextResponse.json(body, { status: response.status });
  } catch {
    return NextResponse.json({ detail: 'Stages unavailable' }, { status: 502 });
  }
}
