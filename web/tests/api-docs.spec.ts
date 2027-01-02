import {test, expect, type Page} from '@playwright/test';

// LOC-76 (slice 6B), LOC-144. The served /api/docs page: every operation listed, no request to another
// origin, "Try it out" on every operation, no Content-Security-Policy violation, and a real create, edit
// and delete round trip sent from the page. The header values must match api/swagger.py and api/app.py
// (the same strings are checked by tests/test_swagger_ui.py).
const DOCS_CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'";
const STRICT_CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'";
const METHODS = ['get', 'put', 'post', 'delete'];

test('/api/docs lists every operation with only same-origin requests, Try it out on, and no CSP violation', async ({page, request, baseURL}) => {
  const origin = new URL(baseURL!).origin;
  const doc = await (await request.get('/api/openapi.json')).json();
  const operations = Object.values(doc.paths).reduce(
    (count: number, item: any) => count + METHODS.filter(m => m in item).length, 0) as number;

  const foreign: string[] = [];
  const problems: string[] = [];
  page.on('request', r => { if (new URL(r.url()).origin !== origin) foreign.push(r.url()); });
  page.on('console', m => { if (/Content Security Policy|Content-Security-Policy/.test(m.text())) problems.push(m.text()); });
  page.on('pageerror', e => problems.push(e.message));

  const response = await page.goto('/api/docs');
  expect(response!.status()).toBe(200);
  expect(response!.headers()['content-security-policy']).toBe(DOCS_CSP);
  await expect(page.locator('.opblock')).toHaveCount(operations);
  // Open every operation, so the parameters, responses and examples render under the header too.
  const summaries = await page.locator('.opblock-summary-control').count();
  for (let i = 0; i < summaries; i++) await page.locator('.opblock-summary-control').nth(i).click();
  // Rendering every opened operation can take longer than 5 s on a busy CI runner (LOC-144).
  await expect(page.locator('.opblock.is-open')).toHaveCount(operations, {timeout: 30_000});
  await expect(page.locator('.try-out__btn')).toHaveCount(operations, {timeout: 30_000});
  expect(foreign).toEqual([]);
  expect(problems).toEqual([]);

  // Every other page keeps the strict header (acceptance criterion 8).
  expect((await request.get('/')).headers()['content-security-policy']).toBe(STRICT_CSP);
  expect((await request.get('/notes/n_example/view')).headers()['content-security-policy']).toBe(STRICT_CSP);
});

// Open one operation, press "Try it out", fill its fields, press Execute, and return the real response.
async function tryItOut(page: Page, tag: string, operationId: string,
                        fields: Record<string, string>, body?: string) {
  const block = page.locator(`#operations-${tag}-${operationId}`);
  if (!(await block.evaluate(el => el.classList.contains('is-open')))) {
    await block.locator('.opblock-summary-control').click();
  }
  await block.locator('.try-out__btn').click();
  for (const [name, value] of Object.entries(fields)) {
    await block.locator(`tr[data-param-name="${name}"] input`).fill(value);
  }
  if (body !== undefined) await block.locator('textarea.body-param__text').fill(body);
  const [response] = await Promise.all([
    page.waitForResponse(r => r.request().method() !== 'OPTIONS' && new URL(r.url()).pathname.startsWith('/api/v1/')),
    block.locator('button.execute').click(),
  ]);
  // The page shows the same status the API returned.
  await expect(block.locator('.live-responses-table tr.response .response-col_status')).toHaveText(String(response.status()));
  return response;
}

test('/api/docs Try it out creates, edits and deletes a note with Idempotency-Key and If-Match', async ({page, request}) => {
  await page.goto('/api/docs');
  await expect(page.locator('#operations-Notes-createNote')).toBeVisible();
  const title = `Try it out ${Date.now()}`;

  const created = await tryItOut(page, 'Notes', 'createNote',
    {'Idempotency-Key': `try-it-out-${Date.now()}-abcdef`},
    JSON.stringify({title, content: 'Sent from /api/docs', folderId: null}));
  expect(created.status()).toBe(201);
  expect(created.request().headers()['idempotency-key']).toMatch(/^try-it-out-/);
  const note = await created.json();
  const createdTag = created.headers()['etag'];
  expect(note.title).toBe(title);
  expect(createdTag).toMatch(/^"n_[0-9a-f]{32}-r1"$/);

  const edited = await tryItOut(page, 'Notes', 'updateNote',
    {id: note.id, 'If-Match': createdTag}, JSON.stringify({title: title + ' edited', content: 'Edited from /api/docs'}));
  expect(edited.status()).toBe(200);
  expect(edited.request().headers()['if-match']).toBe(createdTag);
  expect((await edited.json()).content).toBe('Edited from /api/docs');
  const editedTag = edited.headers()['etag'];
  expect(editedTag).toMatch(/-r2"$/);

  const deleted = await tryItOut(page, 'Notes', 'deleteNote', {id: note.id, 'If-Match': editedTag});
  expect(deleted.status()).toBe(204);
  expect(deleted.request().headers()['if-match']).toBe(editedTag);
  expect((await request.get(`/api/v1/notes/${note.id}`)).status()).toBe(404);
});
