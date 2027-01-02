// LOC-91 (8C): safety scenarios on the read-only view and the plain-text address, and the note links.
// Covers acceptance criteria 1, 2, 5 and 11 of feature 8 (docs/writing-notes.md E3 and E4 and the plain-text rule).
// The view's other criteria are in view.spec.ts (LOC-74) and tests/test_note_views*.py.
import {test, expect} from '@playwright/test';
import {createNoteApi, unique} from './support';

test('AC2 (E3, strict form): an image with an event handler, a script and a JavaScript link do not run or load anything on the view', async ({page, request}) => {
  const body = [
    '<img src="https://example.invalid/x.png" onerror="window.__ran=1" alt="tracker">',
    '',
    '<script>window.__ran2=1</script>',
    '',
    '[js](javascript:window.__ran3=1)',
  ].join('\n');
  const note = await createNoteApi(request, unique('View unsafe handler'), body);
  const remote: string[] = [];
  page.on('request', r => {if (!r.url().startsWith('http://localhost:8080/')) remote.push(r.url());});
  await page.goto(`/notes/${note.id}/view`);
  await page.waitForLoadState('networkidle');
  await expect(page.locator('main [onerror], main script, main img')).toHaveCount(0);
  await expect(page.getByRole('link', {name: 'js'})).toHaveCount(0);
  await expect(page.getByText('js', {exact: true})).toBeVisible();
  expect(await page.evaluate(() => {
    const w = window as unknown as Record<string, unknown>;
    return [w.__ran, w.__ran2, w.__ran3];
  })).toEqual([undefined, undefined, undefined]);
  expect(remote).toEqual([]);
});

test('AC5: a saved HTML page with a script, opened at /plain, is displayed as text and nothing executes', async ({page, request}) => {
  const body = '<!doctype html><html><body><script>window.__plainRan = 1</script><h1>Shown as text</h1></body></html>';
  const note = await createNoteApi(request, unique('Plain html page'), body);
  await page.goto(`/notes/${note.id}/view/plain`);
  expect(await page.evaluate(() => (window as unknown as {__plainRan?: number}).__plainRan)).toBeUndefined();
  await expect(page.locator('body')).toContainText('<script>window.__plainRan = 1</script>');
  await expect(page.locator('body')).toContainText('<h1>Shown as text</h1>');
  await expect(page.locator('h1')).toHaveCount(0);
});

// LOC-91 (8C) found the editor's "Nothing to preview yet" placeholder on an empty note's view; fixed in LOC-142.
test('AC1: an empty note shows no status text on the view', async ({page, request}) => {
  const note = await createNoteApi(request, unique('View empty'), '');
  await page.goto(`/notes/${note.id}/view`);
  await page.waitForLoadState('networkidle');
  await expect(page.locator('main')).toHaveText('');
});

// Criterion 11 (LOC-91, fixed in LOC-142): the view reads the one note at GET /api/v1/notes/{id} and never lists
// the notes collection, so opening a view stays fast however many notes exist.
test('AC11: the view reads only the single note and never lists the notes collection', async ({page, request}) => {
  const note = await createNoteApi(request, unique('View single read'), '# Single read');
  const apiCalls: string[] = [];
  page.on('request', r => { const url = new URL(r.url()); if (url.pathname.startsWith('/api/')) apiCalls.push(`${r.method()} ${url.pathname}${url.search}`); });
  await page.goto(`/notes/${note.id}/view`);
  await expect(page.getByRole('heading', {name: 'Single read'})).toBeVisible();
  await page.waitForLoadState('networkidle');
  expect(apiCalls).toEqual([`GET /api/v1/notes/${note.id}`]);
});
