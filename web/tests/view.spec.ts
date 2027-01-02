// LOC-74 (8B): the read-only note view at /notes/{id}/view, and the View and Plain text links in the editor.
// Acceptance criteria 1, 2, 3, 6, 8, 9 and 10 of feature 8 (docs/writing-notes.md scenarios E3 and E4 for the safety part).
import {test, expect, type Page} from '@playwright/test';
import {createNoteApi, unique} from './support';

const source = (page: Page) => page.getByLabel('Markdown', {exact: true});
const title = (page: Page) => page.getByLabel('Title', {exact: true});
const CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'";

test('AC1: the view shows only the rendered body, with the note title as the tab title', async ({page, request}) => {
  const name = unique('View');
  const note = await createNoteApi(request, name, '# Shown heading\n\nBody *text* here.');
  await page.goto(`/notes/${note.id}/view`);
  await expect(page.getByRole('heading', {name: 'Shown heading', level: 1})).toBeVisible();
  await expect(page.locator('main.note-view em')).toHaveText('text');
  await expect(page.getByText('Body', {exact: false})).toBeVisible();
  // No chrome: no sidebar, list, editor, fields, buttons, links or status region.
  await expect(page.locator('.sidebar, .editor, .workspace, header, nav, [role=status], [aria-live]')).toHaveCount(0);
  await expect(page.locator('input, textarea, select, button, a')).toHaveCount(0);
  await expect(page).toHaveTitle(name);
});

test('AC2: unsafe content on the view renders as in the editor preview (E3 and E4): no script, no remote fetch, no unsafe link, image placeholder', async ({page, request}) => {
  const body = [
    '<script>window.__ran = true</script>',
    '<img src="https://example.invalid/tracker.png" alt="remote pixel">',
    '',
    '![local alt](https://example.invalid/photo.png)',
    '',
    '[unsafe](javascript:window.__ran=true)',
    '',
    '[safe](https://example.com/page)',
  ].join('\n');
  const note = await createNoteApi(request, unique('Unsafe view'), body);
  const remote: string[] = [];
  page.on('request', r => {if (!r.url().startsWith('http://localhost:8080/')) remote.push(r.url());});
  await page.goto(`/notes/${note.id}/view`);
  await expect(page.locator('.image-placeholder').first()).toContainText('[Image: local alt]');
  await expect(page.locator('main script')).toHaveCount(0);
  await expect(page.locator('main img')).toHaveCount(0);
  await expect(page.getByRole('link', {name: 'unsafe'})).toHaveCount(0);
  await expect(page.getByText('unsafe', {exact: true})).toBeVisible();
  await expect(page.getByRole('link', {name: 'safe'})).toHaveAttribute('href', 'https://example.com/page');
  expect(await page.evaluate(() => (window as unknown as {__ran?: boolean}).__ran ?? false)).toBe(false);
  expect(remote.filter(u => u.includes('example.invalid'))).toEqual([]);
});

test('AC3: the view makes no write request and offers no control that changes data', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Read only'), 'Read me');
  const methods: string[] = [];
  page.on('request', r => {if (r.url().includes('/api/')) methods.push(r.method());});
  await page.goto(`/notes/${note.id}/view`);
  await expect(page.getByText('Read me')).toBeVisible();
  await page.waitForLoadState('networkidle');
  expect(methods.filter(m => m !== 'GET')).toEqual([]);
  await expect(page.locator('button, input, textarea, select, [contenteditable]')).toHaveCount(0);
});

test('AC6: an unknown note shows the existing message without app chrome, and plain returns 404', async ({page, request}) => {
  await page.goto('/notes/n_does_not_exist_loc74/view');
  await expect(page.getByRole('alert')).toHaveText('Note not found. It may have been deleted.');
  await expect(page.locator('.sidebar, .editor, header, nav, button')).toHaveCount(0);
  const plain = await request.get('/notes/n_does_not_exist_loc74/view/plain');
  expect(plain.status()).toBe(404);
});

test('AC6: a deleted note is not shown by the view', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Gone'), 'soon gone');
  const deleted = await request.get(`/api/v1/notes/${note.id}`);
  const etag = deleted.headers()['etag'];
  const removed = await request.delete(`/api/v1/notes/${note.id}`, {headers: {'If-Match': etag}});
  expect(removed.status()).toBe(204);
  await page.goto(`/notes/${note.id}/view`);
  await expect(page.getByRole('alert')).toHaveText('Note not found. It may have been deleted.');
  const plain = await request.get(`/notes/${note.id}/view/plain`);
  expect(plain.status()).toBe(404);
});

test('AC6: methods other than GET and HEAD are refused on both addresses', async ({request}) => {
  const view = await request.post('/notes/n_any/view', {data: {}});
  expect(view.status()).toBe(405);
  const plain = await request.put('/notes/n_any/view/plain', {data: 'x'});
  expect(plain.status()).toBe(405);
});

test('AC8: a reload shows the last saved text, never unsaved edits', async ({browser, request}) => {
  const note = await createNoteApi(request, unique('Fresh'), 'first version');
  const editorPage = await browser.newPage({baseURL: 'http://localhost:8080'});
  await editorPage.goto(`/notes/${note.id}`);
  await expect(source(editorPage)).toHaveValue('first version');
  // Unsaved edit in the editor tab.
  await source(editorPage).fill('typed but not saved');
  const viewPage = await browser.newPage({baseURL: 'http://localhost:8080'});
  await viewPage.goto(`/notes/${note.id}/view`);
  await expect(viewPage.getByText('first version')).toBeVisible();
  await expect(viewPage.getByText('typed but not saved')).toHaveCount(0);
  // Save in the editor, then reload the view.
  await editorPage.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(editorPage.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
  await viewPage.reload();
  await expect(viewPage.getByText('typed but not saved')).toBeVisible();
  await expect(viewPage.getByText('first version')).toHaveCount(0);
  await editorPage.close();
  await viewPage.close();
});

test('AC9: the editor links View and Plain text only for saved notes, and they open in a new tab without the unsaved-changes dialog', async ({page, request, context}) => {
  const note = await createNoteApi(request, unique('Links'), 'linked body');
  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await expect(page.getByRole('link', {name: 'View', exact: true})).toHaveCount(0);
  await expect(page.getByRole('link', {name: 'Plain text', exact: true})).toHaveCount(0);

  await page.goto(`/notes/${note.id}`);
  await expect(source(page)).toHaveValue('linked body');
  const view = page.getByRole('link', {name: 'View', exact: true});
  const plain = page.getByRole('link', {name: 'Plain text', exact: true});
  await expect(view).toHaveAttribute('href', new RegExp(`/notes/${note.id}/view$`));
  await expect(plain).toHaveAttribute('href', new RegExp(`/notes/${note.id}/view/plain$`));

  // Make the editor dirty, then open View in a new tab: the unsaved-changes dialog must not appear here.
  await source(page).fill('local edit');
  const opened = context.waitForEvent('page');
  await view.click();
  const tab = await opened;
  await tab.waitForLoadState();
  expect(new URL(tab.url()).pathname).toBe(`/notes/${note.id}/view`);
  await expect(tab.getByText('linked body')).toBeVisible();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(source(page)).toHaveValue('local edit');
  await tab.close();
});

test('AC9: Plain text opens the saved source as text in a new tab', async ({page, request, context}) => {
  const body = '<script>alert(1)</script>\n\n# Kept as written';
  const note = await createNoteApi(request, unique('Plain link'), body);
  await page.goto(`/notes/${note.id}`);
  await expect(source(page)).toHaveValue(body);
  const opened = context.waitForEvent('page');
  await page.getByRole('link', {name: 'Plain text', exact: true}).click();
  const tab = await opened;
  await tab.waitForLoadState();
  // Shown as text: the script is not run and its text is visible.
  await expect(tab.locator('body')).toContainText('<script>alert(1)</script>');
  await expect(tab.locator('body')).toContainText('# Kept as written');
  await tab.close();
});

test('raw HTML on the view is shown as plain visible text, the same as in the editor preview', async ({page, request}) => {
  const body = '<b>bold</b> text\n\n<div class="block-raw">block html</div>\n\n# Kept';
  const note = await createNoteApi(request, unique('Raw HTML view'), body);
  await page.goto(`/notes/${note.id}/view`);
  await expect(page.locator('main.note-view')).toContainText('<b>bold</b> text');
  await expect(page.locator('main.note-view')).toContainText('<div class="block-raw">block html</div>');
  await expect(page.locator('main.note-view b, main.note-view .block-raw')).toHaveCount(0);
  await expect(page.locator('main.note-view h1')).toHaveText('Kept');
});

test('AC4: plain is the saved source byte for byte, with the text content type and nosniff', async ({request}) => {
  const body = 'line one\r\n  <b>raw</b> and `code`\n\nnon-ASCII: café ✓\n';
  const note = await createNoteApi(request, unique('Plain bytes'), body);
  const saved = await (await request.get(`/api/v1/notes/${note.id}`)).json() as {content: string};
  const plain = await request.get(`/notes/${note.id}/view/plain`);
  expect(plain.status()).toBe(200);
  expect(plain.headers()['content-type']).toBe('text/plain; charset=utf-8');
  expect(plain.headers()['x-content-type-options']).toBe('nosniff');
  expect(Buffer.from(await plain.body()).equals(Buffer.from(saved.content, 'utf-8'))).toBe(true);
});

test('AC10: the view page sends the same content security header as the app', async ({request}) => {
  const note = await createNoteApi(request, unique('CSP'), 'csp check');
  const app = await request.get('/');
  const view = await request.get(`/notes/${note.id}/view`);
  const plain = await request.get(`/notes/${note.id}/view/plain`);
  expect(app.headers()['content-security-policy']).toBe(CSP);
  expect(view.headers()['content-security-policy']).toBe(CSP);
  expect(plain.headers()['content-security-policy']).toBe(CSP);
  expect(view.headers()['x-content-type-options']).toBe('nosniff');
});
