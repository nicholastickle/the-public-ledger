import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const repoRoot = resolve(__dirname, '../../..');

describe('local env examples', () => {
  it('points the frontend at the local backend and local Supabase', () => {
    const text = readFileSync(resolve(repoRoot, 'frontend/.env.example'), 'utf8');
    expect(text).toContain('BACKEND_URL=http://localhost:8000');
    expect(text).toContain('NEXT_PUBLIC_SUPABASE_URL=http://127.0.0.1:54321');
    expect(text).not.toContain('supabase.co');
    expect(text).not.toContain('fly.dev');
  });

  it('points the backend example at local Supabase, never production', () => {
    const text = readFileSync(resolve(repoRoot, 'backend/.env.example'), 'utf8');
    expect(text).toContain('SUPABASE_URL=http://127.0.0.1:54321');
    expect(text).toContain('127.0.0.1:54322');
    expect(text).not.toContain('supabase.co');
    expect(text).not.toContain('fly.dev');
  });
});
