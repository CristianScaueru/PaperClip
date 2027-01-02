import {randomUUID} from 'node:crypto';
import type {APIRequestContext} from '@playwright/test';

// Unique labels keep tests independent when they share one server store.
export const unique = (prefix = 'Browser') => `${prefix} ${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

// Creates a note through the public API only (no hidden endpoints), with a fresh Idempotency-Key.
export async function createNoteApi(request: APIRequestContext, title: string, content = '', folderId: string | null = null) {
  const response = await request.post('/api/v1/notes', {
    headers: {'Idempotency-Key': randomUUID().replace(/-/g, '')},
    data: {title, content, folderId},
  });
  if (!response.ok()) throw new Error(`create note failed: ${response.status()} ${await response.text()}`);
  return (await response.json()) as {id: string; title: string};
}

export async function createFolderApi(request: APIRequestContext, name: string) {
  const response = await request.post('/api/v1/folders', {
    headers: {'Idempotency-Key': randomUUID().replace(/-/g, '')},
    data: {name},
  });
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
