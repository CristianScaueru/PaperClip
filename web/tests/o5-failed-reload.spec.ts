// LOC-84 O5: a failed reload after a delete must not list the deleted note.
import {test, expect, type Page} from '@playwright/test';
import {createNoteApi, searchFor, unique} from './support';

const title = (page: Page) => page.getByLabel('Title', {exact: true});
const dialog = (page: Page) => page.getByRole('dialog');

async function getNote(request: Parameters<typeof createNoteApi>[0], id: string) {
  const response = await request.get(`/api/v1/notes/${id}`);
  return {status: response.status()};
}

test('O5 a failed reload after a delete never lists the deleted note as if it still exists', async ({page, request}) => {
  const token = unique('Deleted row');
  const gone = await createNoteApi(request, `${token} gone`, 'body');
  const kept = await createNoteApi(request, `${token} kept`, 'body');
  await page.goto('/');
  await searchFor(page, token);
  await expect(page.locator('.note-card')).toHaveCount(2);
  await page.locator(`.note-card[data-id="${gone.id}"]`).click();
  await expect(title(page)).toHaveValue(/ gone$/);
  // Every list reload from now on fails, so the only list shown is whatever the client kept on screen.
  let failLists = false;
  await page.route(/\/api\/v1\/(notes|search)(\?.*)?$/, route => {
    if (route.request().method() !== 'GET' || !failLists) return route.continue();
    return route.fulfill({status: 500, contentType: 'text/html', body: '<html>oops</html>'});
  });
  failLists = true;
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await dialog(page).getByRole('button', {name: 'Delete permanently', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Note deleted'})).toBeVisible();
  await expect(page.getByRole('alert').filter({hasText: 'Could not load notes'})).toBeVisible();
  await expect(page.locator(`.note-card[data-id="${gone.id}"]`)).toHaveCount(0);
  await expect(page.locator(`.note-card[data-id="${kept.id}"]`)).toHaveCount(1);
  expect((await getNote(request, gone.id)).status).toBe(404);
  failLists = false;
  await page.getByRole('alert').getByRole('button', {name: 'Retry', exact: true}).click();
  await expect(page.locator('.note-card')).toHaveCount(1);
  await expect(page.locator(`.note-card[data-id="${gone.id}"]`)).toHaveCount(0);
});
