// T11: API adapter and accessible navigation shell.
import {test, expect} from '@playwright/test';
import {createNoteApi, searchFor, unique} from './support';

const titleField = (page: import('@playwright/test').Page) => page.getByLabel('Title', {exact: true});

test('empty collection offers New note and never claims there are no notes after a failure', async ({page}) => {
  await page.route(/\/api\/v1\/search(\?.*)?$/, route => route.request().method() === 'GET'
    ? route.fulfill({json: {items: [], links: []}}) : route.continue());
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'No notes yet'})).toBeVisible();
  await page.getByRole('button', {name: 'Create note', exact: true}).click();
  await expect(titleField(page)).toBeFocused();
});

test('failed collection shows a recoverable error with Retry, not an empty state', async ({page, request}) => {
  const title = unique('Retry');
  await createNoteApi(request, title, 'x');
  let failing = true;
  await page.route(/\/api\/v1\/search(\?.*)?$/, route => {
    if (route.request().method() !== 'GET' || !failing) return route.continue();
    return route.fulfill({status: 502, contentType: 'text/html', body: '<html>Bad gateway</html>'});
  });
  await page.goto('/');
  const alert = page.getByRole('alert').filter({hasText: 'Could not load notes'});
  await expect(alert).toBeVisible();
  await expect(alert).toContainText('unreadable response (502)');
  await expect(page.getByText('No notes yet')).toHaveCount(0);
  failing = false;
  await alert.getByRole('button', {name: 'Retry', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'notes'})).toBeVisible();
  await expect(page.locator('.note-card').first()).toBeVisible();
});

test('direct stable note URL opens the note independently of the list', async ({page, request}) => {
  const title = unique('Direct');
  const note = await createNoteApi(request, title, 'direct body');
  await page.goto(`/notes/${note.id}`);
  await expect(titleField(page)).toHaveValue(title);
  await expect(page.getByLabel('Markdown', {exact: true})).toHaveValue('direct body');
});

test('Back and Forward restore the search context and the opened note', async ({page, request}) => {
  const token = unique('History');
  const note = await createNoteApi(request, `${token} note`, 'history body');
  await page.goto('/');
  await searchFor(page, token);
  await page.locator(`.note-card[data-id="${note.id}"]`).click();
  await expect(titleField(page)).toHaveValue(`${token} note`);
  await page.goBack();
  await expect(page.getByRole('heading', {level: 1, name: `Search: ${token}`})).toBeVisible();
  await expect(page.getByLabel('Search all notes', {exact: true})).toHaveValue(token);
  await expect(page.locator(`.note-card[data-id="${note.id}"]`)).toBeVisible();
  await page.goBack();
  // A second Back must keep moving through history instead of re-opening the same entry.
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole('heading', {level: 1, name: 'All notes'})).toBeVisible();
  await page.goForward();
  await expect(page.getByRole('heading', {level: 1, name: `Search: ${token}`})).toBeVisible();
  await page.goForward();
  await expect(titleField(page)).toHaveValue(`${token} note`);
  await expect(page).toHaveURL(new RegExp(`/notes/${note.id}$`));
});

test('an obsolete note response cannot replace the newest selection', async ({page, request}) => {
  const token = unique('Obsolete');
  const a = await createNoteApi(request, `${token} A`, 'from A');
  const b = await createNoteApi(request, `${token} B`, 'from B');
  await page.goto('/');
  await searchFor(page, token);
  await expect(page.locator('.note-card')).toHaveCount(2);
  await page.route(`**/api/v1/notes/${a.id}`, async route => {
    await new Promise(resolve => setTimeout(resolve, 1500));
    await route.continue();
  });
  await page.locator(`.note-card[data-id="${a.id}"]`).click();
  await page.locator(`.note-card[data-id="${b.id}"]`).click();
  await expect(titleField(page)).toHaveValue(`${token} B`);
  await page.waitForTimeout(2000);
  await expect(titleField(page)).toHaveValue(`${token} B`);
  await expect(page.getByLabel('Markdown', {exact: true})).toHaveValue('from B');
});

test('a cross-origin link in the API is rejected before any request leaves the app', async ({page}) => {
  const external: string[] = [];
  page.on('request', r => {if (!r.url().startsWith('http://localhost:8080')) external.push(r.url());});
  await page.route('**/api/', route => route.fulfill({json: {apiVersion: '1', links: [
    {rel: 'self', href: '/api/', method: 'GET'},
    {rel: 'notes', href: '/api/v1/notes', method: 'GET'},
    {rel: 'search', href: 'https://evil.example/api/v1/search', method: 'GET'},
    {rel: 'folders', href: '/api/v1/folders', method: 'GET'},
    {rel: 'create-note', href: '/api/v1/notes', method: 'POST'},
    {rel: 'create-folder', href: '/api/v1/folders', method: 'POST'},
    {rel: 'unfiled', href: '/api/v1/search?scope=unfiled', method: 'GET'},
  ]}}));
  await page.goto('/');
  await expect(page.getByRole('alert').filter({hasText: 'Could not load notes'})).toContainText('Untrusted API link.');
  expect(external).toEqual([]);
});

test('a gateway error while refreshing keeps the open editor intact', async ({page, request}) => {
  const title = unique('Gateway');
  const note = await createNoteApi(request, title, 'keep me');
  await page.goto(`/notes/${note.id}`);
  await expect(titleField(page)).toHaveValue(title);
  await page.getByLabel('Markdown', {exact: true}).fill('unsaved keep me');
  await page.route(/\/api\/v1\/search(\?.*)?$/, route => route.fulfill({status: 503, contentType: 'text/plain', body: 'down'}));
  await page.getByRole('button', {name: 'Refresh', exact: true}).click();
  await expect(page.getByRole('alert').filter({hasText: 'Could not load notes'})).toContainText('unreadable response (503)');
  await expect(page.getByLabel('Markdown', {exact: true})).toHaveValue('unsaved keep me');
  await expect(titleField(page)).toHaveValue(title);
});

test('missing note shows a return path and never a blank replacement editor', async ({page}) => {
  await page.goto('/notes/n_doesnotexist');
  const alert = page.getByRole('alert');
  await expect(alert).toContainText('Note not found');
  await expect(alert).toBeFocused();
  await expect(titleField(page)).toHaveCount(0);
  await expect(page.getByLabel('Markdown', {exact: true})).toHaveCount(0);
  await page.getByRole('button', {name: /Back to list/}).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(titleField(page)).toHaveCount(0);
});

test('unknown folder URL offers All notes', async ({page}) => {
  await page.goto('/?folder=f_doesnotexist');
  await expect(page.getByRole('alert').filter({hasText: 'Folder not found'})).toBeVisible();
  await page.getByRole('alert').getByRole('button', {name: 'All notes', exact: true}).click();
  await expect(page.getByRole('heading', {level: 1, name: 'All notes'})).toBeVisible();
});

test('keyboard activation opens a note card and focus moves into the editor', async ({page, request}) => {
  const token = unique('Keyboard');
  await createNoteApi(request, `${token} card`, 'keyboard body');
  await page.goto('/');
  await searchFor(page, token);
  const card = page.locator('.note-card').filter({hasText: `${token} card`});
  await card.focus();
  await page.keyboard.press('Enter');
  await expect(titleField(page)).toHaveValue(`${token} card`);
  await expect(titleField(page)).toBeFocused();
});

test('Load more appends the next page once, without duplicates', async ({page, request}) => {
  // The API pages at 50; create enough notes that a second page is guaranteed.
  // One at a time: a burst of parallel creates contends for the SQLite write lock and can return 503 database_busy.
  const token = unique('Paging');
  for (let i = 0; i < 52; i++) await createNoteApi(request, `${token} ${i}`, '');
  await page.goto('/');
  await expect(page.locator('.note-card')).toHaveCount(50);
  const before = await page.locator('.note-card').evaluateAll(cards => cards.map(c => c.getAttribute('data-id')));
  await page.getByRole('button', {name: 'Load more', exact: true}).click();
  await expect.poll(() => page.locator('.note-card').count()).toBeGreaterThan(50);
  const after = await page.locator('.note-card').evaluateAll(cards => cards.map(c => c.getAttribute('data-id')));
  expect(new Set(after).size).toBe(after.length);
  expect(after.slice(0, before.length)).toEqual(before);
});
