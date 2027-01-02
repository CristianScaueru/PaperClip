import {randomUUID} from 'node:crypto';
import type {APIRequestContext, APIResponse} from '@playwright/test';

// Unique labels keep tests independent when they share one server store.
export const unique = (prefix = 'Browser') => `${prefix} ${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

// docs/integrations.md: a keyed create may meet SQLite contention (503 database_busy, Retry-After: 1).
// Retrying with the SAME Idempotency-Key cannot create a second note, so the helper does that: at most
// three retries, honouring Retry-After with doubling, jittered backoff. Every other answer is returned as is.
async function postKeyedCreate(request: APIRequestContext, url: string, data: unknown): Promise<APIResponse> {
  const key = randomUUID().replace(/-/g, '');
  for (let attempt = 0; ; attempt++) {
    const response = await request.post(url, {headers: {'Idempotency-Key': key}, data});
    if (response.ok() || response.status() !== 503 || attempt >= 3) return response;
    const problem = await response.json().catch(() => ({}) as {code?: string});
    if (problem.code !== 'database_busy') return response;
    const retryAfterMs = Number(response.headers()['retry-after'] ?? 1) * 1000;
    const backoffMs = 1000 * 2 ** attempt * (0.5 + Math.random() / 2);
    await new Promise(resolve => setTimeout(resolve, Math.max(retryAfterMs, backoffMs)));
  }
}

// Creates a note through the public API only (no hidden endpoints), with a fresh Idempotency-Key.
export async function createNoteApi(request: APIRequestContext, title: string, content = '', folderId: string | null = null) {
  const response = await postKeyedCreate(request, '/api/v1/notes', {title, content, folderId});
  if (!response.ok()) throw new Error(`create note failed: ${response.status()} ${await response.text()}`);
  return (await response.json()) as {id: string; title: string};
}

export async function createFolderApi(request: APIRequestContext, name: string) {
  const response = await postKeyedCreate(request, '/api/v1/folders', {name});
  if (!response.ok()) throw new Error(`create folder failed: ${response.status()} ${await response.text()}`);
  return (await response.json()) as {id: string; name: string};
}
// Search is the reliable way to reach a specific note: the All notes list is paged oldest-first.
export async function searchFor(page: import('@playwright/test').Page, query: string) {
  await page.getByLabel('Search all notes', {exact: true}).fill(query);
  await page.getByRole('button', {name: 'Search', exact: true}).click();
}

// Reads every page of a collection by following `next` links. The API pages at 50, and a shared store can exceed that.
export async function allItems<T>(request: APIRequestContext, path: string): Promise<T[]> {
  const items: T[] = [];
  let url: string | undefined = path;
  while (url) {
    const page = await (await request.get(url)).json() as {items: T[]; links: {rel: string; href: string}[]};
    items.push(...page.items);
    url = page.links.find(l => l.rel === 'next')?.href;
  }
  return items;
}
