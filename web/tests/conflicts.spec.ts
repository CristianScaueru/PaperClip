// T14: conflict review and unsaved navigation.
import {test, expect, type APIRequestContext, type Page} from '@playwright/test';
import {createNoteApi, unique} from './support';

const source = (page: Page) => page.getByLabel('Markdown', {exact: true});
const title = (page: Page) => page.getByLabel('Title', {exact: true});
const save = (page: Page) => page.getByRole('button', {name: 'Save', exact: true});
const leaveDialog = (page: Page) => page.getByRole('dialog', {name: 'Leave this note?'});

async function readNote(request: APIRequestContext, id: string) {
  const response = await request.get(`/api/v1/notes/${id}`);
  return {status: response.status(), etag: response.headers()['etag'], body: response.ok() ? await response.json() : undefined};
}

// A third client that writes with a fresh conditional update, as another browser or integration would.
async function thirdWriter(request: APIRequestContext, id: string, content: string) {
  const current = await readNote(request, id);
  const response = await request.put(`/api/v1/notes/${id}`, {headers: {'If-Match': current.etag},
    data: {title: current.body.title, content}});
  expect(response.status()).toBe(200);
}

async function openTwoTabs(page: Page, context: import('@playwright/test').BrowserContext, id: string) {
  await page.goto(`/notes/${id}`);
  const second = await context.newPage();
  await second.goto(`/notes/${id}`);
  return second;
}

test('two-tab conflict shows the saved winner beside the local buffer and keeps both', async ({page, context, request}) => {
  const note = await createNoteApi(request, unique('Two tabs'), 'baseline');
  const second = await openTwoTabs(page, context, note.id);
  await source(page).fill('writer A');
  await save(page).click();
  await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
  await source(second).fill('writer B');
  await second.getByRole('button', {name: 'Save', exact: true}).click();
  const conflict = second.locator('.conflict');
  await expect(conflict).toContainText('writer A');
  await expect(source(second)).toHaveValue('writer B');
  await expect(second.getByRole('button', {name: 'Save', exact: true})).toBeDisabled();
  await second.close();
});

test('a third writer during review is rejected again and the local buffer survives', async ({page, context, request}) => {
  const note = await createNoteApi(request, unique('Third writer'), 'baseline');
  const second = await openTwoTabs(page, context, note.id);
  await source(page).fill('writer A');
  await save(page).click();
  await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
  await source(second).fill('writer B');
  await second.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(second.locator('.conflict')).toContainText('writer A');
  await second.getByRole('button', {name: 'Review and save my version'}).click();
  // Between review and the explicit save, another writer commits.
  await thirdWriter(request, note.id, 'writer C');
  await second.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(second.locator('.conflict')).toContainText('writer C');
  await expect(source(second)).toHaveValue('writer B');
  const server = await readNote(request, note.id);
  expect(server.body.content).toBe('writer C');
  await second.close();
});

test('Use saved version replaces local text only after confirmation', async ({page, context, request}) => {
  const note = await createNoteApi(request, unique('Use saved'), 'baseline');
  const second = await openTwoTabs(page, context, note.id);
  await source(page).fill('from A');
  await save(page).click();
  await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
  await source(second).fill('from B');
  await second.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(second.locator('.conflict')).toContainText('from A');
  await second.getByRole('button', {name: 'Use saved version', exact: true}).click();
  const confirm = second.getByRole('dialog', {name: 'Use saved version?'});
  await expect(confirm).toBeVisible();
  await confirm.getByRole('button', {name: 'Cancel', exact: true}).click();
  await expect(source(second)).toHaveValue('from B');
  await second.getByRole('button', {name: 'Use saved version', exact: true}).click();
  await second.getByRole('dialog', {name: 'Use saved version?'}).getByRole('button', {name: 'Use saved version', exact: true}).click();
  await expect(source(second)).toHaveValue('from A');
  await second.close();
});

test('Keep editing leaves the local text in place and does not write', async ({page, context, request}) => {
  const note = await createNoteApi(request, unique('Keep editing'), 'baseline');
  const second = await openTwoTabs(page, context, note.id);
  await source(page).fill('remote A');
  await save(page).click();
  await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
  await source(second).fill('local B');
  await second.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(second.locator('.conflict')).toBeVisible();
  await second.getByRole('button', {name: 'Keep editing', exact: true}).click();
  await expect(source(second)).toHaveValue('local B');
  const server = await readNote(request, note.id);
  expect(server.body.content).toBe('remote A');
  await second.close();
});

test('Stay keeps text; Discard leaves with no extra write and the last saved version returns', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Discard'), 'saved version');
  await page.goto(`/notes/${note.id}`);
  const writes: string[] = [];
  page.on('request', r => {if (['POST', 'PUT', 'DELETE'].includes(r.method())) writes.push(r.method());});
  await source(page).fill('unsaved change');
  await page.getByRole('button', {name: 'All notes', exact: true}).click();
  await expect(leaveDialog(page)).toBeVisible();
  await leaveDialog(page).getByRole('button', {name: 'Stay', exact: true}).click();
  await expect(source(page)).toHaveValue('unsaved change');
  await page.getByRole('button', {name: 'All notes', exact: true}).click();
  await leaveDialog(page).getByRole('button', {name: 'Discard and leave', exact: true}).click();
  await expect(title(page)).toHaveCount(0);
  expect(writes).toEqual([]);
  const server = await readNote(request, note.id);
  expect(server.body.content).toBe('saved version');
});

test('Save and leave never navigates after a failed save and keeps the editor', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Failed leave'), 'before');
  await page.goto(`/notes/${note.id}`);
  await page.route('**/api/v1/notes/**', async route => {
    if (route.request().method() !== 'PUT') return route.continue();
    return route.fulfill({status: 507, contentType: 'application/problem+json', body: JSON.stringify({
      type: 'about:blank', title: 'Storage full', status: 507, code: 'storage_full', detail: 'Storage is full.'})});
  });
  await source(page).fill('cannot save this');
  await page.getByRole('button', {name: 'All notes', exact: true}).click();
  await expect(leaveDialog(page)).toBeVisible();
  await leaveDialog(page).getByRole('button', {name: 'Save and leave', exact: true}).click();
  await expect(page.getByRole('alert').filter({hasText: 'Storage is full'})).toBeVisible();
  await expect(leaveDialog(page)).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`/notes/${note.id}$`));
  await expect(source(page)).toHaveValue('cannot save this');
});

test('Save and leave waits for the latest text: typing during the save keeps the editor open', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Newer leave'), 'before');
  await page.goto(`/notes/${note.id}`);
  let release: () => void = () => {};
  const gate = new Promise<void>(resolve => {release = resolve;});
  await page.route('**/api/v1/notes/**', async route => {
    if (route.request().method() !== 'PUT') return route.continue();
    const response = await route.fetch();
    await gate;
    await route.fulfill({response});
  });
  await source(page).fill('version A');
  await page.getByRole('button', {name: 'All notes', exact: true}).click();
  await leaveDialog(page).getByRole('button', {name: 'Save and leave', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Saving'})).toBeVisible();
  // The dialog is modal, so typing arrives through the input path the app itself uses: the value setter plus an input event.
  await source(page).evaluate((el: HTMLTextAreaElement) => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!.call(el, 'version B newer');
    el.dispatchEvent(new Event('input', {bubbles: true}));
  });
  release();
  await expect(page.getByRole('status').filter({hasText: 'Changes not saved'})).toBeVisible();
  await expect(leaveDialog(page)).toBeVisible();
  await expect(source(page)).toHaveValue('version B newer');
  await expect(page).toHaveURL(new RegExp(`/notes/${note.id}$`));
  await page.unroute('**/api/v1/notes/**');
  const server = await readNote(request, note.id);
  expect(server.body.content).toBe('version A');
});

test('a note deleted elsewhere is never resurrected: edits stay, and explicit creation gets a new identity', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Deleted elsewhere'), 'alive');
  await page.goto(`/notes/${note.id}`);
  await expect(title(page)).toHaveValue(/Deleted elsewhere/);
  const current = await readNote(request, note.id);
  await request.delete(`/api/v1/notes/${note.id}`, {headers: {'If-Match': current.etag}});
  await source(page).fill('local survives');
  await save(page).click();
  await expect(page.getByRole('status').filter({hasText: 'Note unavailable'})).toBeVisible();
  await expect(source(page)).toHaveValue('local survives');
  await expect(save(page)).toBeDisabled();
  await page.getByRole('button', {name: 'Create explicitly as a new note', exact: true}).click();
  await save(page).click();
  await expect(page).toHaveURL(/\/notes\/n_/);
  const newId = new URL(page.url()).pathname.split('/').pop();
  expect(newId).not.toBe(note.id);
  expect((await readNote(request, note.id)).status).toBe(404);
  expect((await readNote(request, newId!)).body.content).toBe('local survives');
});

test('an untouched blank draft leaves without a warning; a changed draft asks first', async ({page}) => {
  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await page.getByRole('button', {name: 'All notes', exact: true}).click();
  await expect(leaveDialog(page)).toHaveCount(0);
  await expect(page.getByRole('heading', {level: 1, name: 'All notes'})).toBeVisible();
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await title(page).fill('changed draft');
  await page.getByRole('button', {name: 'All notes', exact: true}).click();
  await expect(leaveDialog(page)).toBeVisible();
});

test('closing or reloading with unsaved text triggers the browser unsaved-changes warning', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Unload'), 'saved');
  await page.goto(`/notes/${note.id}`);
  // Dispatch the real beforeunload event: a cancelled event is what makes the browser ask for confirmation.
  const prevented = () => page.evaluate(() => {
    const event = new Event('beforeunload', {cancelable: true});
    window.dispatchEvent(event);
    return event.defaultPrevented;
  });
  expect(await prevented()).toBe(false);
  await source(page).fill('unsaved for unload');
  expect(await prevented()).toBe(true);
  // Playwright cannot drive the native unload prompt deterministically, so the browser-level check is the cancelled event above.
});
