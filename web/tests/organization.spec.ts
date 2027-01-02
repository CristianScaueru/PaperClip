// T15: folders, search and deletion (organization scenarios O01-O13 and the A11 web flow).
import {test, expect, type APIRequestContext, type Page} from '@playwright/test';
import {allItems, createFolderApi, createNoteApi, searchFor, unique} from './support';

const title = (page: Page) => page.getByLabel('Title', {exact: true});
const source = (page: Page) => page.getByLabel('Markdown', {exact: true});
const location = (page: Page) => page.getByLabel('Location', {exact: true});
const dialog = (page: Page) => page.getByRole('dialog');
const h1 = (page: Page, name: string) => page.getByRole('heading', {level: 1, name, exact: true});

async function createFolderUi(page: Page, name: string) {
  await page.getByRole('button', {name: 'New folder', exact: true}).click();
  await page.getByLabel('Folder name').fill(name);
  await page.getByRole('button', {name: 'Create folder', exact: true}).click();
  await expect(page.getByRole('heading', {level: 1, name, exact: true})).toBeVisible();
}

async function getNote(request: APIRequestContext, id: string) {
  const response = await request.get(`/api/v1/notes/${id}`);
  return {status: response.status(), body: response.ok() ? await response.json() : undefined};
}

async function listedFolders(request: APIRequestContext) {
  return allItems<{id: string; name: string}>(request, '/api/v1/folders');
}

test('O01 an empty collection offers Create note, Unfiled and folder creation', async ({page}) => {
  await page.route(/\/api\/v1\/search(\?.*)?$/, route => route.request().method() === 'GET'
    ? route.fulfill({json: {items: [], links: []}}) : route.continue());
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'No notes yet'})).toBeVisible();
  await expect(page.getByRole('button', {name: 'Create note', exact: true})).toBeVisible();
  await expect(page.getByRole('button', {name: 'Unfiled', exact: true})).toBeEnabled();
  await expect(page.getByRole('button', {name: 'New folder', exact: true})).toBeEnabled();
});

test('O02 folder names are unique ignoring case and surrounding spaces; blank names are refused', async ({page, request}) => {
  const name = unique('Work');
  await page.goto('/');
  await createFolderUi(page, name);
  await page.getByRole('button', {name: 'New folder', exact: true}).click();
  await page.getByLabel('Folder name').fill(`  ${name.toUpperCase()}  `);
  await page.getByRole('button', {name: 'Create folder', exact: true}).click();
  await expect(dialog(page).getByRole('alert')).toContainText('already exists');
  await expect(dialog(page)).toBeVisible();
  await page.getByRole('button', {name: 'Cancel', exact: true}).click();
  expect((await listedFolders(request)).filter(f => f.name.toLowerCase() === name.toLowerCase())).toHaveLength(1);

  await page.getByRole('button', {name: 'New folder', exact: true}).click();
  await page.getByLabel('Folder name').fill('   ');
  await page.getByRole('button', {name: 'Create folder', exact: true}).click();
  await expect(dialog(page).getByRole('alert')).toContainText('Enter a folder name.');
  await page.getByRole('button', {name: 'Cancel', exact: true}).click();
  expect((await listedFolders(request)).filter(f => f.name.trim() === '')).toHaveLength(0);
});

test('O03 a note created inside a folder belongs to it and appears once in All notes', async ({page, request}) => {
  const folder = unique('Inside');
  const noteTitle = unique('Member');
  await page.goto('/');
  await createFolderUi(page, folder);
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await title(page).fill(noteTitle);
  await source(page).fill('member body');
  await page.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
  await expect(location(page)).toHaveValue((await listedFolders(request)).find(f => f.name === folder)!.id);
  await searchFor(page, noteTitle);
  await expect(page.locator('.note-card').filter({hasText: noteTitle})).toHaveCount(1);
  await expect(page.locator('.note-card').filter({hasText: noteTitle})).toContainText(folder);
});

test('O04 moving a note to Unfiled keeps it open and its URL; renaming the folder keeps the membership', async ({page, request}) => {
  const folder = unique('Move src');
  const renamed = unique('Renamed');
  const noteTitle = unique('Movable');
  const created = await createFolderApi(request, folder);
  const note = await createNoteApi(request, noteTitle, 'movable body', created.id);
  const before = await request.get(`/api/v1/notes/${note.id}`);
  await page.goto(`/notes/${note.id}`);
  const url = page.url();
  await location(page).selectOption('');
  await page.getByRole('button', {name: 'Move note', exact: true}).click();
  await expect(location(page)).toHaveValue('');
  const after = await request.get(`/api/v1/notes/${note.id}`);
  expect(after.headers()['etag']).not.toBe(before.headers()['etag']);
  expect((await after.json()).updatedAt).not.toBe((await before.json()).updatedAt);
  expect((await after.json()).id).toBe(note.id);
  await expect(title(page)).toHaveValue(noteTitle);
  expect(page.url()).toBe(url);
  await page.getByRole('button', {name: `Rename ${folder}`, exact: true}).click();
  await page.getByLabel('Folder name').fill(renamed);
  await dialog(page).getByRole('button', {name: 'Rename folder', exact: true}).click();
  await expect(page.getByRole('button', {name: renamed, exact: true})).toBeVisible();
  expect(page.url()).toBe(url);
  await expect(title(page)).toHaveValue(noteTitle);
  await page.getByRole('button', {name: 'Unfiled', exact: true}).click();
  await expect(page.locator('.note-card').filter({hasText: noteTitle})).toHaveCount(1);
  await page.getByRole('button', {name: 'All notes', exact: true}).click();
  await searchFor(page, noteTitle);
  await expect(page.locator('.note-card').filter({hasText: noteTitle})).toHaveCount(1);
  expect((await getNote(request, note.id)).body.folderId).toBeNull();
});

test('O05 a non-empty folder is refused; after moving its notes out it is removed and nothing else is', async ({page, request}) => {
  const folder = unique('Removable');
  const keep = unique('Keep folder');
  const created = await createFolderApi(request, folder);
  await createFolderApi(request, keep);
  const note = await createNoteApi(request, unique('Blocks removal'), '', created.id);
  await page.goto('/');
  await page.getByRole('button', {name: `Delete ${folder}`, exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete folder', exact: true}).click();
  await expect(dialog(page).getByRole('alert')).toContainText('Move these notes first');
  await page.getByRole('button', {name: 'Cancel', exact: true}).click();
  await expect(page.getByRole('button', {name: folder, exact: true})).toBeVisible();

  const tag = (await request.get(`/api/v1/notes/${note.id}`)).headers()['etag'];
  const moved = await request.put(`/api/v1/notes/${note.id}/folder`, {headers: {'If-Match': tag}, data: {folderId: null}});
  expect(moved.status()).toBe(200);
  await page.reload();
  await page.getByRole('button', {name: `Delete ${folder}`, exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete folder', exact: true}).click();
  await expect(page.getByRole('button', {name: folder, exact: true})).toHaveCount(0);
  await expect(page.getByRole('button', {name: keep, exact: true})).toBeVisible();
  expect((await listedFolders(request)).map(f => f.name)).not.toContain(folder);
  expect((await listedFolders(request)).map(f => f.name)).toContain(keep);
});

test('O06 title and body search is case-insensitive across folders with location shown, and Unicode folds', async ({page, request}) => {
  const token = unique('Launch');
  const folder = await createFolderApi(request, unique('Search folder'));
  await createNoteApi(request, `${token} title`, 'plain', folder.id);
  await createNoteApi(request, unique('Body only'), `notes about ${token.toLowerCase()} here`, null);
  const sharp = unique('Straße');
  await createNoteApi(request, sharp, 'sharp body', null);
  await page.goto('/');
  await searchFor(page, `  ${token.toUpperCase()}  `);
  await expect(page.locator('.note-card')).toHaveCount(2);
  await expect(page.locator('.note-card').filter({hasText: `${token} title`})).toContainText('Search folder');
  await expect(page.locator('.note-card').filter({hasText: 'Unfiled'})).toHaveCount(1);
  await searchFor(page, sharp.replace('Straße', 'STRASSE').toUpperCase());
  await expect(page.locator('.note-card').filter({hasText: sharp})).toHaveCount(1);
});

test('O07 a search is literal, and a whitespace-only search returns All notes', async ({page, request}) => {
  const token = unique('Lit');
  await createNoteApi(request, `${token} literalX*Y`, '');
  await createNoteApi(request, `${token} literalXqY`, '');
  await page.goto('/');
  await searchFor(page, `${token} literalX*Y`);
  await expect(page.locator('.note-card')).toHaveCount(1);
  await expect(page.locator('.note-card')).toContainText('literalX*Y');
  await searchFor(page, '   ');
  await expect(h1(page, 'All notes')).toBeVisible();
});

test('O08 an empty result offers Clear search; a failed search offers Retry and keeps the query', async ({page, request}) => {
  const token = unique('Nothing here');
  await page.goto('/');
  await searchFor(page, token);
  await expect(page.getByRole('heading', {name: `No notes match “${token}”`})).toBeVisible();
  await page.getByRole('button', {name: 'Edit search', exact: true}).click();
  await expect(page.getByLabel('Search all notes', {exact: true})).toBeFocused();
  await expect(page.getByLabel('Search all notes', {exact: true})).toHaveValue(token);
  await page.getByRole('button', {name: 'Clear search', exact: true}).click();
  await expect(h1(page, 'All notes')).toBeVisible();

  await searchFor(page, 'kept query');
  await page.route(/\/api\/v1\/search(\?.*)?$/, route => route.fulfill({status: 500, contentType: 'text/html', body: '<html>oops</html>'}));
  await searchFor(page, 'failing query');
  const alert = page.getByRole('alert').filter({hasText: 'Could not load notes'});
  await expect(alert).toBeVisible();
  await expect(page.getByText(/No notes match/)).toHaveCount(0);
  await expect(page.getByLabel('Search all notes', {exact: true})).toHaveValue('failing query');
  await page.unroute(/\/api\/v1\/search(\?.*)?$/);
  await alert.getByRole('button', {name: 'Retry', exact: true}).click();
  await expect(page.getByLabel('Search all notes', {exact: true})).toHaveValue('failing query');
});

test('O09 Back to results keeps the query and the loaded position; the direct URL opens the same note independently', async ({page, request}) => {
  const token = unique('Return');
  // Created first, so it is the oldest match and sits past the first page of 50.
  const note = await createNoteApi(request, `${token} far item`, 'return body');
  for (let i = 0; i < 50; i += 1) await createNoteApi(request, `${token} near ${i}`, 'return body');
  await page.goto('/');
  await searchFor(page, token);
  await expect(page.locator('.note-card')).toHaveCount(50);
  await page.getByRole('button', {name: 'Load more', exact: true}).click();
  await expect(page.locator('.note-card')).toHaveCount(51);
  await page.locator('.note-card').filter({hasText: `${token} far item`}).click();
  await expect(title(page)).toHaveValue(`${token} far item`);
  await page.getByRole('button', {name: /Back to results/}).click();
  await expect(h1(page, `Search: ${token}`)).toBeVisible();
  await expect(page.getByLabel('Search all notes', {exact: true})).toHaveValue(token);
  // The second page is still loaded: the position is kept, not reset to the first 50.
  await expect(page.locator('.note-card')).toHaveCount(51);
  await expect(page.locator('.note-card').filter({hasText: `${token} far item`})).toHaveCount(1);
  // Browser Back from an opened note keeps the same position too.
  await page.locator('.note-card').filter({hasText: `${token} far item`}).click();
  await expect(title(page)).toHaveValue(`${token} far item`);
  await page.goBack();
  await expect(page.locator('.note-card')).toHaveCount(51);
  await expect(page.getByLabel('Search all notes', {exact: true})).toHaveValue(token);
  await page.goto(`/notes/${note.id}`);
  await expect(title(page)).toHaveValue(`${token} far item`);
});

test('G3 list rows show the last-modified date and time, so duplicate titles can be told apart', async ({page, request}) => {
  const token = unique('Stamped');
  const first = await createNoteApi(request, `${token} same`, 'one');
  const second = await createNoteApi(request, `${token} same`, 'two');
  await page.goto('/');
  await searchFor(page, token);
  await expect(page.locator('.note-card')).toHaveCount(2);
  for (const created of [first, second]) {
    const updatedAt = (await getNote(request, created.id)).body.updatedAt as string;
    const expected = await page.evaluate(ts => new Date(ts).toLocaleString(undefined, {dateStyle: 'medium', timeStyle: 'short'}), updatedAt);
    await expect(page.locator(`.note-card[data-id="${created.id}"] small`)).toContainText(expected);
  }
});

test('G4 renaming the folder you are viewing keeps you on it under its new name; removal is what leaves it', async ({page, request}) => {
  const folder = await createFolderApi(request, unique('Rename in place'));
  const renamed = unique('Renamed in place');
  await page.goto(`/?folder=${folder.id}`);
  await expect(h1(page, folder.name)).toBeVisible();
  await page.getByRole('button', {name: `Rename ${folder.name}`, exact: true}).click();
  await page.getByLabel('Folder name').fill(renamed);
  await dialog(page).getByRole('button', {name: 'Rename folder', exact: true}).click();
  await expect(dialog(page)).toHaveCount(0);
  await expect(h1(page, renamed)).toBeVisible();
  await expect(h1(page, 'All notes')).toHaveCount(0);
  await expect(page).toHaveURL(new RegExp(`folder=${folder.id}$`));
  await expect(page.getByRole('button', {name: renamed, exact: true})).toHaveAttribute('aria-current', 'page');
});

test('G7 deleting a note that is already gone reports it as no longer available, not as deleted', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Already gone'), 'body');
  await page.goto(`/notes/${note.id}`);
  await expect(title(page)).toHaveValue(/Already gone/);
  // Another writer deletes it after this page loaded.
  const etag = (await request.get(`/api/v1/notes/${note.id}`)).headers()['etag'];
  expect((await request.delete(`/api/v1/notes/${note.id}`, {headers: {'If-Match': etag}})).status()).toBe(204);
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete permanently', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Note no longer available.'})).toBeVisible();
  await expect(page.getByRole('status').filter({hasText: 'Note deleted'})).toHaveCount(0);
  expect((await getNote(request, note.id)).status).toBe(404);
});

test('O10 Cancel and Escape on Delete keep the note, its folder and unsaved edits', async ({page, request}) => {
  const folder = await createFolderApi(request, unique('Cancel folder'));
  const note = await createNoteApi(request, unique('Keep me'), 'saved', folder.id);
  await page.goto(`/notes/${note.id}`);
  await source(page).fill('unsaved edit survives');
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Cancel', exact: true})).toBeFocused();
  await page.getByRole('button', {name: 'Cancel', exact: true}).click();
  await expect(source(page)).toHaveValue('unsaved edit survives');
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await page.keyboard.press('Escape');
  await expect(source(page)).toHaveValue('unsaved edit survives');
  // Enter on the initial focus (Cancel) must not confirm the deletion.
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Cancel', exact: true})).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(dialog(page)).toHaveCount(0);
  await expect(source(page)).toHaveValue('unsaved edit survives');
  await expect(location(page)).toHaveValue(folder.id);
  expect((await getNote(request, note.id)).status).toBe(200);
});

test('O11 deleting the last note in a folder returns to that folder; the folder stays and the note is gone everywhere', async ({page, request}) => {
  const folder = unique('Last in folder');
  const created = await createFolderApi(request, folder);
  const goner = unique('Goner');
  const note = await createNoteApi(request, goner, 'bye', created.id);
  // Reach the note through its folder, so the delete has a list origin to return to.
  await page.goto('/');
  await page.getByRole('button', {name: folder, exact: true}).click();
  await page.locator('.note-card').filter({hasText: goner}).click();
  await expect(title(page)).toHaveValue(goner);
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete permanently', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Note deleted'})).toBeVisible();
  await expect(h1(page, folder)).toBeVisible();
  await expect(page.getByText('No notes in this folder')).toBeVisible();
  await expect(page.getByRole('button', {name: folder, exact: true})).toBeVisible();
  expect((await getNote(request, note.id)).status).toBe(404);
  await page.reload();
  await searchFor(page, goner);
  await expect(page.getByRole('heading', {name: `No notes match “${goner}”`})).toBeVisible();
});

test('O12 a broken link stays as text, shows missing-note navigation, and a new note with the same title has a new identity', async ({page, request}) => {
  const bTitle = unique('Target B');
  const b = await createNoteApi(request, bTitle, 'target body');
  const aTitle = unique('Source A');
  const aBody = `See [the target](/notes/${b.id}) for details.`;
  const a = await createNoteApi(request, aTitle, aBody);
  await page.goto(`/notes/${b.id}`);
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete permanently', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Note deleted'})).toBeVisible();

  const sourceA = await getNote(request, a.id);
  expect(sourceA.body.content).toBe(aBody);
  await page.goto(`/notes/${a.id}`);
  await expect(page.getByRole('link', {name: 'the target', exact: true})).toHaveAttribute('href', new RegExp(`/notes/${b.id}$`));
  await page.goto(`/notes/${b.id}`);
  await expect(page.getByRole('alert')).toContainText('Note not found');
  await expect(page.getByRole('button', {name: /Back to list/})).toBeVisible();
  const replacement = await createNoteApi(request, bTitle, 'new note, same title');
  expect(replacement.id).not.toBe(b.id);
  expect((await getNote(request, b.id)).status).toBe(404);
});

test('O13 a failed delete is never reported as success, and a still-present note must be reconfirmed', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Delete fails'), 'still here');
  await page.goto(`/notes/${note.id}`);
  await expect(title(page)).toHaveValue(/Delete fails/);
  let deletes = 0;
  await page.route(`**/api/v1/notes/${note.id}`, route => {
    if (route.request().method() !== 'DELETE') return route.continue();
    deletes += 1;
    return route.abort('failed');
  });
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete permanently', exact: true}).click();
  await expect(page.getByRole('alert').filter({hasText: 'Deletion was not confirmed'})).toBeVisible();
  await expect(page.getByRole('status').filter({hasText: 'Note deleted'})).toHaveCount(0);
  expect(deletes).toBe(1);
  expect((await getNote(request, note.id)).status).toBe(200);
  await page.unroute(`**/api/v1/notes/${note.id}`);
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete permanently', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Note deleted'})).toBeVisible();
  expect((await getNote(request, note.id)).status).toBe(404);
});

test('O13 a delete whose response is lost after commit is confirmed by reading, with no second delete', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Committed delete'), 'gone soon');
  await page.goto(`/notes/${note.id}`);
  await expect(title(page)).toHaveValue(/Committed delete/);
  let deletes = 0;
  await page.route(`**/api/v1/notes/${note.id}`, async route => {
    if (route.request().method() !== 'DELETE') return route.continue();
    deletes += 1;
    await route.fetch();
    return route.abort('failed');
  });
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete permanently', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Note deleted'})).toBeVisible();
  expect(deletes).toBe(1);
  expect((await getNote(request, note.id)).status).toBe(404);
});

test('A11 web flow: discover, create a folder and member, search by body, move to Unfiled, remove the folder, then reload agrees with the API', async ({page, request}) => {
  const folder = unique('Flow');
  const noteTitle = unique('Flow note');
  const token = unique('bodytoken');
  await page.goto('/');
  await createFolderUi(page, folder);
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await title(page).fill(noteTitle);
  await source(page).fill(`body with ${token}`);
  await page.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
  const noteId = new URL(page.url()).pathname.split('/').pop()!;

  await searchFor(page, token);
  await expect(page.locator('.note-card').filter({hasText: noteTitle})).toContainText(folder);
  await page.locator('.note-card').filter({hasText: noteTitle}).click();
  await location(page).selectOption('');
  await page.getByRole('button', {name: 'Move note', exact: true}).click();
  await expect(location(page)).toHaveValue('');

  await page.getByRole('button', {name: `Delete ${folder}`, exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete folder', exact: true}).click();
  await expect(page.getByRole('button', {name: folder, exact: true})).toHaveCount(0);

  await page.reload();
  await searchFor(page, token);
  await expect(page.locator('.note-card').filter({hasText: noteTitle})).toContainText('Unfiled');
  const api = await getNote(request, noteId);
  expect(api.body.folderId).toBeNull();
  expect((await listedFolders(request)).map(f => f.name)).not.toContain(folder);
});

test('A11 a stale move is rejected and the note stays where another writer left it', async ({page, request}) => {
  const folder = await createFolderApi(request, unique('Stale move'));
  const note = await createNoteApi(request, unique('Stale'), 'v1', folder.id);
  await page.goto(`/notes/${note.id}`);
  await expect(title(page)).toHaveValue(/Stale/);
  // Another writer commits after this tab loaded the note, so the move's If-Match tag is stale.
  const current = await request.get(`/api/v1/notes/${note.id}`);
  const elsewhere = await request.put(`/api/v1/notes/${note.id}`, {headers: {'If-Match': current.headers()['etag']},
    data: {title: (await current.json()).title, content: 'changed elsewhere'}});
  expect(elsewhere.status()).toBe(200);
  await location(page).selectOption('');
  await page.getByRole('button', {name: 'Move note', exact: true}).click();
  await expect(page.getByRole('alert').filter({hasText: 'Move rejected'})).toBeVisible();
  const after = await getNote(request, note.id);
  expect(after.body.folderId).toBe(folder.id);
  expect(after.body.content).toBe('changed elsewhere');
});

test('O13 a stale delete is refused with 412 and the newer content survives for review', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Stale delete'), 'loaded version');
  await page.goto(`/notes/${note.id}`);
  await expect(title(page)).toHaveValue(/Stale delete/);
  const current = await request.get(`/api/v1/notes/${note.id}`);
  const newer = await request.put(`/api/v1/notes/${note.id}`, {headers: {'If-Match': current.headers()['etag']},
    data: {title: (await current.json()).title, content: 'newer content from elsewhere'}});
  expect(newer.status()).toBe(200);
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete permanently', exact: true}).click();
  await expect(page.getByRole('alert').filter({hasText: 'Delete rejected'})).toBeVisible();
  await expect(page.getByRole('status').filter({hasText: 'Note deleted'})).toHaveCount(0);
  const server = await getNote(request, note.id);
  expect(server.status).toBe(200);
  expect(server.body.content).toBe('newer content from elsewhere');
});

test('LOC-48 O3 Back to a folder entry shows the folder name it has now after a rename, not the name it had when the entry was made', async ({page, request}) => {
  const folder = await createFolderApi(request, unique('History before rename'));
  const renamed = unique('History after rename');
  const noteTitle = unique('History note');
  await createNoteApi(request, noteTitle, 'body', folder.id);
  await page.goto(`/?folder=${folder.id}`);
  await expect(h1(page, folder.name)).toBeVisible();
  await page.getByRole('button', {name: `Rename ${folder.name}`, exact: true}).click();
  await page.getByLabel('Folder name').fill(renamed);
  await dialog(page).getByRole('button', {name: 'Rename folder', exact: true}).click();
  await expect(h1(page, renamed)).toBeVisible();
  // Open a note from the renamed folder, then go Back to the folder entry that was made before the rename.
  await page.locator('.note-card').filter({hasText: noteTitle}).click();
  await expect(title(page)).toHaveValue(noteTitle);
  await page.goBack();
  await expect(page).toHaveURL(new RegExp(`folder=${folder.id}$`));
  await expect(h1(page, renamed)).toBeVisible();
  await expect(h1(page, folder.name)).toHaveCount(0);
});

test('LOC-48 O4 Back to the list keeps the Load more position even when an earlier list reload is still in flight', async ({page, request}) => {
  const token = unique('Held reload');
  await Promise.all(Array.from({length: 52}, (_, i) => createNoteApi(request, `${token} ${i}`, 'held body')));
  await page.goto('/');
  await searchFor(page, token);
  await expect(page.locator('.note-card')).toHaveCount(50);
  await page.getByRole('button', {name: 'Load more', exact: true}).click();
  await expect(page.locator('.note-card')).toHaveCount(52);
  // Hold the next list response: the reload after a save stays in flight while the user returns to the list.
  let holdNext = false; let release: (() => void) | undefined;
  await page.route(/\/api\/v1\/search(\?.*)?$/, async route => {
    if (route.request().method() !== 'GET' || !holdNext) return route.continue();
    holdNext = false;
    const response = await route.fetch();
    await new Promise<void>(resolve => {release = resolve;});
    await route.fulfill({response});
  });
  await page.locator('.note-card').first().click();
  await expect(title(page)).toBeVisible();
  await source(page).fill('held body edited');
  holdNext = true;
  await page.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(page.getByText(/^Saved at /)).toBeVisible();
  await page.getByRole('button', {name: /Back to results/}).click();
  try {
    await expect(page.locator('.note-card')).toHaveCount(52);
  } finally {
    release?.();
  }
});
