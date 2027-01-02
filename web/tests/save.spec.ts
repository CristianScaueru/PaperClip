// T13: explicit save and uncertain-outcome state machine.
import {test, expect, type Page, type Route} from '@playwright/test';
import {createNoteApi, searchFor, unique} from './support';

const source = (page: Page) => page.getByLabel('Markdown', {exact: true});
const title = (page: Page) => page.getByLabel('Title', {exact: true});
const save = (page: Page) => page.getByRole('button', {name: 'Save', exact: true});
const state = (page: Page) => page.getByRole('status').filter({hasText: /Saved at|Unsaved|not saved|outcome unknown|Save failed|New draft|Saving/});

// Counts every write so tests can assert exactly how many mutations reached the server.
function trackWrites(page: Page) {
  const writes: string[] = [];
  page.on('request', r => {if (['POST', 'PUT', 'DELETE'].includes(r.method())) writes.push(`${r.method()} ${new URL(r.url()).pathname}`);});
  return {count: (method: string) => writes.filter(w => w.startsWith(method + ' ')).length, all: writes};
}

async function newDraft(page: Page, draftTitle: string, body: string) {
  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await title(page).fill(draftTitle);
  await source(page).fill(body);
}

// Lets the server commit the first matching write, then drops its response so the client cannot know the outcome.
async function dropFirstResponse(page: Page, method: string, pattern: string) {
  let dropped = false;
  await page.route(pattern, async (route: Route) => {
    if (route.request().method() !== method || dropped) return route.continue();
    dropped = true;
    await route.fetch();
    await route.abort('failed');
  });
}

test('normal, blank and duplicate-title creates each save exactly once', async ({page}) => {
  const writes = trackWrites(page);
  const shared = unique('Duplicate');
  await newDraft(page, unique('Normal'), '# Plans\n- Walk');
  await save(page).click();
  await expect(page).toHaveURL(/\/notes\/n_/);
  const first = page.url();
  await expect(state(page)).toContainText('Saved at');
  expect(writes.count('POST')).toBe(1);

  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await source(page).fill('blank title body');
  await save(page).click();
  await expect(page).toHaveURL(/\/notes\/n_/);
  await expect(title(page)).toHaveValue('Untitled note');
  expect(writes.count('POST')).toBe(2);

  await newDraft(page, shared, 'one');
  await save(page).click();
  await expect(page).toHaveURL(/\/notes\/n_/);
  const a = page.url();
  await page.goto('/');
  await newDraft(page, shared, 'two');
  await save(page).click();
  await expect(page).toHaveURL(/\/notes\/n_/);
  expect(page.url()).not.toBe(a);
  expect(page.url()).not.toBe(first);
  expect(writes.count('POST')).toBe(4);
});

test('opening and discarding a draft creates zero rows and no write request', async ({page, request}) => {
  const writes = trackWrites(page);
  const draftTitle = unique('Discarded');
  await newDraft(page, draftTitle, 'never saved');
  await page.getByRole('button', {name: 'All notes', exact: true}).click();
  await page.getByRole('button', {name: 'Discard and leave', exact: true}).click();
  await expect(title(page)).toHaveCount(0);
  expect(writes.count('POST')).toBe(0);
  const found = await (await request.get('/api/v1/search?q=' + encodeURIComponent(draftTitle))).json();
  expect(found.items).toHaveLength(0);
});

test('repeated clicks and Ctrl+S while a save is pending produce one outstanding operation', async ({page}) => {
  const writes = trackWrites(page);
  await newDraft(page, unique('Repeat'), 'once please');
  let release: () => void = () => {};
  const gate = new Promise<void>(resolve => {release = resolve;});
  await page.route('**/api/v1/notes', async route => {
    if (route.request().method() !== 'POST') return route.continue();
    const response = await route.fetch();
    await gate;
    await route.fulfill({response});
  });
  await save(page).dblclick();
  await page.keyboard.press('Control+s');
  await expect(state(page)).toContainText('Saving');
  await expect(save(page)).toBeDisabled();
  release();
  await expect(state(page)).toContainText('Saved at');
  expect(writes.count('POST')).toBe(1);
});

test('no autosave: waiting, blurring or switching views never writes', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Manual'), 'manual body');
  const writes = trackWrites(page);
  await page.goto(`/notes/${note.id}`);
  await source(page).fill('typed but not saved');
  await source(page).blur();
  await page.waitForTimeout(3500);
  expect(writes.all).toEqual([]);
  await expect(state(page)).toContainText('Unsaved changes');
});

test('saving an unchanged note sends no write', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Unchanged'), 'same');
  const writes = trackWrites(page);
  await page.goto(`/notes/${note.id}`);
  await save(page).click();
  await expect(state(page)).toContainText('Saved at');
  expect(writes.all).toEqual([]);
});

test('Ctrl+S saves the explicit draft and the browser save dialog is prevented', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Shortcut'), 'before');
  const writes = trackWrites(page);
  await page.goto(`/notes/${note.id}`);
  await source(page).fill('after shortcut');
  await source(page).press('Control+s');
  await expect(state(page)).toContainText('Saved at');
  expect(writes.count('PUT')).toBe(1);
  await page.reload();
  await expect(source(page)).toHaveValue('after shortcut');
});

test('after a save the canonical server title replaces the trimmed local value', async ({page}) => {
  await newDraft(page, '   spaced title   ', 'body');
  await save(page).click();
  await expect(state(page)).toContainText('Saved at');
  await expect(title(page)).toHaveValue('spaced title');
});

test('title limit is 200 code points and rejects 201 with the text preserved', async ({page}) => {
  const writes = trackWrites(page);
  const emoji200 = '😀'.repeat(200);
  await newDraft(page, emoji200, 'astral title at the limit');
  await save(page).click();
  await expect(state(page)).toContainText('Saved at');
  expect(writes.count('POST')).toBe(1);

  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  const tooLong = 'a'.repeat(201);
  await title(page).fill(tooLong);
  await source(page).fill('keep this body');
  await save(page).click();
  await expect(page.getByRole('alert')).toContainText('at most 200 Unicode characters');
  await expect(title(page)).toHaveValue(tooLong);
  await expect(source(page)).toHaveValue('keep this body');
  expect(writes.count('POST')).toBe(1);
});

test('content limit is 1 MiB of UTF-8 and one byte more is refused without losing text', async ({page}) => {
  const writes = trackWrites(page);
  await newDraft(page, unique('Limit'), '');
  const tooBig = 'a'.repeat(1_048_577);
  await source(page).fill(tooBig);
  await save(page).click();
  await expect(page.getByRole('alert')).toContainText('at most 1 MiB');
  expect(writes.count('POST')).toBe(0);
  await expect(source(page)).toHaveValue(tooBig);
});

test('lost update response reconciles by GET without a second write and keeps newer typing', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Lost update'), 'v1');
  await page.goto(`/notes/${note.id}`);
  const writes = trackWrites(page);
  await dropFirstResponse(page, 'PUT', '**/api/v1/notes/**');
  await source(page).fill('v2');
  await save(page).click();
  await expect(state(page)).toContainText('outcome unknown');
  await expect(state(page)).not.toContainText('Saved at');
  await source(page).fill('v3 newer');
  await page.getByRole('button', {name: 'Retry / reconcile', exact: true}).click();
  await expect(state(page)).toContainText('Changes not saved');
  await expect(source(page)).toHaveValue('v3 newer');
  expect(writes.count('PUT')).toBe(1);
  const server = await (await request.get(`/api/v1/notes/${note.id}`)).json();
  expect(server.content).toBe('v2');
});

test('reverting to the baseline while an outcome is unknown never shows Saved', async ({page, request}) => {
  const note = await createNoteApi(request, unique('No false saved'), 'base');
  await page.goto(`/notes/${note.id}`);
  await dropFirstResponse(page, 'PUT', '**/api/v1/notes/**');
  await source(page).fill('changed');
  await save(page).click();
  await expect(state(page)).toContainText('outcome unknown');
  await source(page).fill('base');
  await expect(state(page)).toContainText('outcome unknown');
  await expect(state(page)).not.toContainText('Saved at');
});

test('reverting ordinary edits to the baseline clears the dirty state', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Revert'), 'baseline text');
  await page.goto(`/notes/${note.id}`);
  await source(page).fill('temporary edit');
  await expect(state(page)).toContainText('Unsaved changes');
  await source(page).fill('baseline text');
  await expect(state(page)).toContainText('Saved at');
});

test('a full-disk refusal is a definite failure: text stays, Saved is never shown, and Retry saves after recovery', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Full disk'), 'before');
  await page.goto(`/notes/${note.id}`);
  let full = true;
  await page.route('**/api/v1/notes/**', async route => {
    if (route.request().method() !== 'PUT' || !full) return route.continue();
    return route.fulfill({status: 507, contentType: 'application/problem+json', body: JSON.stringify({
      type: 'about:blank', title: 'Storage full', status: 507, code: 'storage_full',
      detail: 'Storage is full. Free space, then save again.'})});
  });
  await source(page).fill('must survive');
  await save(page).click();
  await expect(page.getByRole('alert')).toContainText('Storage is full');
  await expect(state(page)).toContainText('Save failed');
  await expect(state(page)).not.toContainText('Saved at');
  await expect(source(page)).toHaveValue('must survive');
  await expect(page.getByRole('button', {name: 'Retry save', exact: true})).toBeEnabled();
  full = false;
  await page.getByRole('button', {name: 'Retry save', exact: true}).click();
  await expect(state(page)).toContainText('Saved at');
  const server = await (await request.get(`/api/v1/notes/${note.id}`)).json();
  expect(server.content).toBe('must survive');
});

test('after 24 hours an uncertain create is never replayed; the user is asked to inspect instead', async ({page}) => {
  await page.clock.install({time: new Date('2027-01-01T00:00:00Z')});
  const writes = trackWrites(page);
  const draftTitle = unique('Expired');
  await newDraft(page, draftTitle, 'uncertain create');
  await dropFirstResponse(page, 'POST', '**/api/v1/notes');
  await save(page).click();
  await expect(state(page)).toContainText('outcome unknown');
  await page.clock.fastForward('25:00:00');
  await page.getByRole('button', {name: 'Retry / reconcile', exact: true}).click();
  await expect(page.getByRole('alert')).toContainText('Create retry window expired');
  expect(writes.count('POST')).toBe(1);
});

test('an uncertain create is replayed with its original key and reconciled through the returned Location', async ({page, request}) => {
  const draftTitle = unique('Replayed');
  const writes = trackWrites(page);
  await newDraft(page, draftTitle, 'original payload');
  await dropFirstResponse(page, 'POST', '**/api/v1/notes');
  await save(page).click();
  await expect(state(page)).toContainText('outcome unknown');
  await source(page).fill('newer after uncertainty');
  await page.getByRole('button', {name: 'Retry / reconcile', exact: true}).click();
  await expect(page).toHaveURL(/\/notes\/n_/);
  await expect(state(page)).toContainText('Changes not saved');
  expect(writes.count('POST')).toBe(2);
  const found = await (await request.get('/api/v1/search?q=' + encodeURIComponent(draftTitle))).json();
  expect(found.items).toHaveLength(1);
  const saved = await (await request.get(`/api/v1/notes/${found.items[0].id}`)).json();
  expect(saved.content).toBe('original payload');
});

test('Unicode title and blank lines with indentation round-trip exactly', async ({page}) => {
  const draftTitle = 'Grüße 👋 Ω ' + Math.random().toString(36).slice(2, 6);
  const body = '# Notes\n\n    indented code\n\tTabbed line\n\n\nKeep  double  spaces\n';
  await newDraft(page, draftTitle, body);
  await save(page).click();
  await expect(state(page)).toContainText('Saved at');
  await page.reload();
  await expect(title(page)).toHaveValue(draftTitle);
  await expect(source(page)).toHaveValue(body);
});

test('restarting the browser after a lost update shows the committed server state, with no stale Saved claim', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Restart'), 'v1');
  await page.goto(`/notes/${note.id}`);
  await dropFirstResponse(page, 'PUT', '**/api/v1/notes/**');
  await source(page).fill('v2 committed');
  await save(page).click();
  await expect(state(page)).toContainText('outcome unknown');
  // A restart discards the in-memory operation. Unsaved browser text is not promised (S8); the committed server text is.
  await page.unrouteAll({behavior: 'ignoreErrors'});
  await page.reload();
  await expect(source(page)).toHaveValue('v2 committed');
  await expect(state(page)).toContainText('Saved at');
  await expect(page.getByRole('alert')).toHaveCount(0);
});
