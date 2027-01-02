import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const repoRoot = resolve(__dirname, '../../..');

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

describe('local env examples', () => {
  it('lists only the frontend env names the app reads', () => {
    const text = readFileSync(resolve(repoRoot, 'frontend/.env.example'), 'utf8');
    expect(text).toContain('BACKEND_URL=');
    expect(text).toContain('NEXT_PUBLIC_SITE_URL=');
    expect(text).not.toContain('SUPABASE');
    expect(text).not.toContain('eyJ');
    expect(text).not.toContain('supabase.co');
    expect(text).not.toContain('fly.dev');
  });

  it('lists backend env names without secret values', () => {
    const text = readFileSync(resolve(repoRoot, 'backend/.env.example'), 'utf8');
    expect(text).toContain('SUPABASE_URL=');
    expect(text).toContain('SUPABASE_DB_URL=');
    expect(text).not.toContain('eyJ');
    expect(text).not.toContain('supabase.co');
    expect(text).not.toContain('fly.dev');
  });

  it('does not read Supabase secrets in frontend source', () => {
    const files = walk(resolve(repoRoot, 'frontend/src')).filter((path) =>
      path.endsWith('.ts') || path.endsWith('.tsx'),
    );
    for (const file of files) {
      const text = readFileSync(file, 'utf8');
      expect(text).not.toMatch(/SUPABASE_SERVICE_ROLE_KEY|SUPABASE_DB_URL|NEXT_PUBLIC_SUPABASE_/);
    }
  });
});
