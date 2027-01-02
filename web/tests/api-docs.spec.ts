import {test, expect} from '@playwright/test';

// LOC-76 (slice 6B). The served /api/docs page: every operation listed, no request to another origin,
// no "Try it out", no Content-Security-Policy violation. The header values must match api/swagger.py
// and api/app.py (the same strings are checked by tests/test_swagger_ui.py).
const DOCS_CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'";
const STRICT_CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'";
const METHODS = ['get', 'put', 'post', 'delete'];

test('/api/docs lists every operation with only same-origin requests, Try it out off, and no CSP violation', async ({page, request, baseURL}) => {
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
  await expect(page.locator('.opblock.is-open')).toHaveCount(operations);
  await expect(page.locator('.try-out__btn')).toHaveCount(0);
  expect(foreign).toEqual([]);
  expect(problems).toEqual([]);

  // Every other page keeps the strict header (acceptance criterion 8).
  expect((await request.get('/')).headers()['content-security-policy']).toBe(STRICT_CSP);
  expect((await request.get('/notes/n_example/view')).headers()['content-security-policy']).toBe(STRICT_CSP);
});
