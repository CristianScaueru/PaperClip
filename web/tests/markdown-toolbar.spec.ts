// Feature 7B: formatting toolbar, source-scoped shortcuts and the shortcut help dialog.
// Covers the behaviour the slice owns (criteria 2, 3, 4, 5, 7 and 10). The full matrix for criteria 1–11
// on Chromium and with a macOS key mapping is slice 7C.
import {test, expect, type Page} from '@playwright/test';
import {unique} from './support';

const source = (page: Page) => page.getByLabel('Markdown', {exact: true});
const title = (page: Page) => page.getByLabel('Title', {exact: true});
const toolbar = (page: Page) => page.getByRole('toolbar', {name: 'Markdown formatting'});

// Opens a fresh draft through the UI, the same path a user takes.
async function newDraft(page: Page, body = '') {
  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await title(page).fill(unique('Toolbar'));
  if (body) await source(page).fill(body);
}

// Selects [start, end) in the source, the selection a user makes with the mouse or keyboard.
async function select(page: Page, start: number, end: number) {
  await source(page).evaluate((el: HTMLTextAreaElement, [s, e]: [number, number]) => {
    el.focus();
    el.setSelectionRange(s, e);
  }, [start, end]);
}

test('the toolbar is one tab stop, moves with arrow keys and names every button', async ({page}) => {
  await newDraft(page);
  const buttons = toolbar(page).getByRole('button');
  await expect(buttons).toHaveCount(18);
  await expect(toolbar(page).locator('button[tabindex="0"]')).toHaveCount(1);
  await expect(buttons.first()).toHaveAccessibleName('Bold');
  await expect(buttons.first()).toHaveAttribute('aria-keyshortcuts', 'Control+B');
  await expect(buttons.first()).toHaveAttribute('title', 'Bold (Ctrl+B)');
  await expect(buttons.nth(12)).not.toHaveAttribute('aria-keyshortcuts');
  await buttons.first().focus();
  await page.keyboard.press('ArrowRight');
  await expect(buttons.nth(1)).toBeFocused();
  await page.keyboard.press('End');
  await expect(buttons.last()).toBeFocused();
  await page.keyboard.press('ArrowRight');
  await expect(buttons.first()).toBeFocused();
});

test('a toolbar action wraps the selection, keeps focus in the source and undo and redo survive it', async ({page}) => {
  await newDraft(page, 'hello world');
  await select(page, 6, 11);
  await toolbar(page).getByRole('button', {name: 'Bold', exact: true}).click();
  await expect(source(page)).toHaveValue('hello **world**');
  await expect(source(page)).toBeFocused();
  expect(await source(page).evaluate((el: HTMLTextAreaElement) => [el.selectionStart, el.selectionEnd])).toEqual([8, 13]);
  await page.keyboard.press('ControlOrMeta+z');
  await expect(source(page)).toHaveValue('hello world');
  await page.keyboard.press('ControlOrMeta+Shift+z');
  await expect(source(page)).toHaveValue('hello **world**');
});

test('Ctrl+B wraps the selection in the source and does nothing elsewhere', async ({page}) => {
  await newDraft(page, 'word');
  await select(page, 0, 4);
  await page.keyboard.press('Control+b');
  await expect(source(page)).toHaveValue('**word**');
  const before = await title(page).inputValue();
  await title(page).focus();
  await page.keyboard.press('Control+b');
  await expect(title(page)).toHaveValue(before);
});

test('Ctrl+Alt shortcuts do nothing (AltGr keyboards keep typing)', async ({page}) => {
  await newDraft(page, 'word');
  await select(page, 0, 4);
  await page.keyboard.press('Control+Alt+b');
  await expect(source(page)).toHaveValue('word');
});

test('an action marks the note unsaved and does not save; Ctrl+S still saves from a focused toolbar button', async ({page}) => {
  await newDraft(page, 'plain');
  const writes: string[] = [];
  page.on('request', request => {
    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(request.method())) writes.push(`${request.method()} ${request.url()}`);
  });
  await select(page, 0, 5);
  await toolbar(page).getByRole('button', {name: 'Italic', exact: true}).click();
  await expect(source(page)).toHaveValue('_plain_');
  await page.waitForTimeout(300);
  expect(writes).toEqual([]);
  await expect(page.getByRole('button', {name: 'Save', exact: true})).toBeEnabled();
  await toolbar(page).getByRole('button', {name: 'Bold', exact: true}).focus();
  await page.keyboard.press('Control+s');
  await expect.poll(() => writes.length).toBeGreaterThan(0);
});

test('the shortcut help dialog lists the shortcuts and returns focus to its button', async ({page}) => {
  await newDraft(page);
  const help = toolbar(page).getByRole('button', {name: 'Markdown shortcuts', exact: true});
  await help.click();
  const dialog = page.getByRole('dialog', {name: 'Markdown shortcuts'});
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole('row', {name: /Bold Ctrl\+B/})).toBeVisible();
  await expect(dialog.getByRole('row', {name: /Heading 1 Button only/})).toBeVisible();
  await dialog.getByRole('button', {name: 'Close', exact: true}).click();
  await expect(dialog).toBeHidden();
  await expect(help).toBeFocused();
});
