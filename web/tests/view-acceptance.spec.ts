// LOC-91 (8C): safety scenarios on the read-only view and the plain-text address, and the note links.
// Covers acceptance criteria 1, 2 and 5 of feature 8 (docs/writing-notes.md E3 and E4 and the plain-text rule).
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

// Defect found by LOC-91 (8C): the view renders the editor's "Nothing to preview yet" placeholder for an empty
// note. Criterion 1 allows no other visible text. Fix owner: LOC-74 (8B, web/src/NoteView.tsx). When the fix
// lands, test.fail() turns this into a failing test, so remove the marker at that point.
test('AC1: an empty note shows no status text on the view', async ({page, request}) => {
  test.fail(true, 'LOC-91 defect: NoteView renders the Preview placeholder "Nothing to preview yet" for an empty note');
  const note = await createNoteApi(request, unique('View empty'), '');
  await page.goto(`/notes/${note.id}/view`);
  await page.waitForLoadState('networkidle');
  await expect(page.locator('main')).toHaveText('');
});
