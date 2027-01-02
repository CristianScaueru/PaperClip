// LOC-78 (5C): automated accessibility scan of the main screens and dialogs (guideline R-SYS-02, criterion 3).
// axe-core runs against the rendered page with the WCAG 2.0 A/AA, 2.1 A/AA and 2.2 AA rule sets. The test fails on any
// violation whose impact is "serious" or "critical". Every violation of every impact is attached to the test report.
import {test, expect, type Page, type TestInfo} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {createNoteApi, searchFor, unique} from './support';

const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const BLOCKING = ['serious', 'critical'];

async function scan(page: Page, testInfo: TestInfo, screen: string) {
  // Let late renders and focus moves settle before the page is read.
  await page.waitForLoadState('networkidle');
  const results = await new AxeBuilder({page}).withTags(WCAG_TAGS).analyze();
  await testInfo.attach(`axe-${screen}.json`, {
    body: JSON.stringify(results.violations.map(v => ({id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map(n => n.target)})), null, 2),
    contentType: 'application/json',
  });
  for (const v of results.violations) console.log(`AXE ${screen} ${v.impact} ${v.id} nodes=${v.nodes.length} ${v.nodes.slice(0, 4).map(n => n.target.join(' ')).join(' | ')}`);
  const blocking = results.violations
    .filter(v => BLOCKING.includes(v.impact ?? ''))
    .map(v => ({id: v.id, impact: v.impact, help: v.help, targets: v.nodes.slice(0, 3).map(n => n.target)}));
  expect(blocking, `serious or critical accessibility issues on: ${screen}`).toEqual([]);
}

const titleField = (page: Page) => page.getByLabel('Title', {exact: true});

test('5C scan: All notes list with notes', async ({page}, testInfo) => {
  await createNoteApi(page.context().request, unique('Scan list'), 'list body');
  await page.goto('/');
  await expect(page.locator('.note-card').first()).toBeVisible();
  await scan(page, testInfo, 'all-notes');
});

test('5C scan: empty collection', async ({page}, testInfo) => {
  await page.route(/\/api\/v1\/search(\?.*)?$/, route => route.request().method() === 'GET'
    ? route.fulfill({json: {items: [], links: []}}) : route.continue());
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'No notes yet'})).toBeVisible();
  await scan(page, testInfo, 'empty');
});

test('5C scan: search results', async ({page, request}, testInfo) => {
  const token = unique('Scan search');
  await createNoteApi(request, token, 'search body');
  await page.goto('/');
  await searchFor(page, token);
  await expect(page.locator('.note-card').first()).toBeVisible();
  await scan(page, testInfo, 'search');
});

test('5C scan: note editor, saved note, 1280px', async ({page, request}, testInfo) => {
  const note = await createNoteApi(request, unique('Scan editor'), '# Heading\n\nBody text.');
  await page.setViewportSize({width: 1280, height: 800});
  await page.goto(`/notes/${note.id}`);
  await expect(titleField(page)).toBeFocused();
  await scan(page, testInfo, 'editor-1280');
});

test('5C scan: note editor, narrow 360px layout with the Edit and Preview tabs', async ({page, request}, testInfo) => {
  const note = await createNoteApi(request, unique('Scan phone'), '# Heading\n\nBody text.');
  await page.setViewportSize({width: 360, height: 800});
  await page.goto(`/notes/${note.id}`);
  await expect(titleField(page)).toBeVisible();
  await scan(page, testInfo, 'editor-360');
});

test('5C scan: delete confirmation dialog', async ({page, request}, testInfo) => {
  const note = await createNoteApi(request, unique('Scan delete'), 'delete body');
  await page.goto(`/notes/${note.id}`);
  await page.getByRole('button', {name: 'Delete note', exact: true}).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await scan(page, testInfo, 'dialog-delete');
  await page.keyboard.press('Escape');
});

test('5C scan: new folder dialog', async ({page}, testInfo) => {
  await page.goto('/');
  await page.getByRole('button', {name: 'New folder', exact: true}).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await scan(page, testInfo, 'dialog-new-folder');
  await page.keyboard.press('Escape');
});

test('5C scan: leave confirmation dialog', async ({page, request}, testInfo) => {
  const note = await createNoteApi(request, unique('Scan leave'), 'leave body');
  await page.goto(`/notes/${note.id}`);
  await page.getByLabel('Markdown', {exact: true}).fill('unsaved edit');
  await page.getByRole('button', {name: 'All notes', exact: true}).click();
  await expect(page.getByRole('dialog', {name: 'Leave this note?'})).toBeVisible();
  await scan(page, testInfo, 'dialog-leave');
  await page.getByRole('button', {name: 'Stay', exact: true}).click();
});

test('5C scan: read-only view page (8B)', async ({page, request}, testInfo) => {
  const note = await createNoteApi(request, unique('Scan view'), '# Shown heading\n\nBody *text* here.');
  await page.goto(`/notes/${note.id}/view`);
  await expect(page.getByRole('heading', {name: 'Shown heading', level: 1})).toBeVisible();
  await scan(page, testInfo, 'view');
});
