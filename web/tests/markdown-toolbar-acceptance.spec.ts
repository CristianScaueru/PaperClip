// Feature 7C: acceptance criteria 1 to 11 of the Markdown toolbar and shortcuts (LOC-93), in Chromium,
// once with a Linux key mapping (Ctrl) and once with a macOS key mapping (Cmd). The macOS mapping is
// set by overriding navigator.platform before the app starts; the app reads that value to choose
// Cmd or Ctrl. Each test names the criterion it checks. Slice 7B's own spec (markdown-toolbar.spec.ts)
// keeps its smaller checks; this file is the full matrix.
import {test, expect, type Page} from '@playwright/test';
import {createNoteApi, unique} from './support';

// The web server of the run (CI: port 8080). A local run can point this elsewhere.
test.use({baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:8080'});

const source = (page: Page) => page.getByLabel('Markdown', {exact: true});
const title = (page: Page) => page.getByLabel('Title', {exact: true});
const toolbar = (page: Page) => page.getByRole('toolbar', {name: 'Markdown formatting'});
// The four buttons whose accessible name starts with the visible glyph (WCAG 2.5.3, LOC-78). The action
// name is still used for tooltips and shortcuts; only the role lookup uses the accessible name.
const spokenNames: Record<string, string> = {
  'Numbered list': '1. List, numbered list',
  'Heading 1': 'H1, Heading 1',
  'Heading 2': 'H2, Heading 2',
  'Heading 3': 'H3, Heading 3',
};
const button = (page: Page, name: string) => toolbar(page).getByRole('button', {name: spokenNames[name] ?? name, exact: true});
const preview = (page: Page) => page.locator('.writing .preview');

// One row per action in the table of feature 7. `before` is the text, `sel` the selection that
// starts the action, and `after` and `afterSel` the text and selection the table requires.
// `caret` is the same action with no selection; `caretAfter` and `caretSel` are its results.
// `toggle` marks actions with an off state (criterion 1c). `preview` is a Markdown check.
type Case = {
  name: string; button: string; key?: string; before: string;
  sel: [number, number]; after: string; afterSel: [number, number];
  caret: number; caretAfter: string; caretSel: [number, number];
  toggle: boolean; preview?: [string, string];
};

const cases: Case[] = [
  {name: 'Bold', button: 'Bold', key: 'b', before: 'hello world', sel: [6, 11], after: 'hello **world**', afterSel: [8, 13],
    caret: 6, caretAfter: 'hello ****world', caretSel: [8, 8], toggle: true, preview: ['strong', 'world']},
  {name: 'Italic', button: 'Italic', key: 'i', before: 'hello world', sel: [6, 11], after: 'hello _world_', afterSel: [7, 12],
    caret: 6, caretAfter: 'hello __world', caretSel: [7, 7], toggle: true, preview: ['em', 'world']},
  {name: 'Strikethrough', button: 'Strikethrough', key: 'Shift+x', before: 'hello world', sel: [6, 11], after: 'hello ~~world~~', afterSel: [8, 13],
    caret: 6, caretAfter: 'hello ~~~~world', caretSel: [8, 8], toggle: true, preview: ['del', 'world']},
  {name: 'Inline code', button: 'Inline code', key: 'e', before: 'hello world', sel: [6, 11], after: 'hello `world`', afterSel: [7, 12],
    caret: 6, caretAfter: 'hello ``world', caretSel: [7, 7], toggle: true, preview: ['code', 'world']},
  {name: 'Link', button: 'Link', key: 'k', before: 'hello world', sel: [6, 11], after: 'hello [world](url)', afterSel: [14, 17],
    caret: 6, caretAfter: 'hello [text](url)world', caretSel: [7, 11], toggle: false, preview: ['p', 'hello world']},
  {name: 'Quote', button: 'Quote', key: 'Shift+.', before: 'hello world', sel: [6, 11], after: '> hello world', afterSel: [8, 13],
    caret: 6, caretAfter: '> hello world', caretSel: [8, 8], toggle: true, preview: ['blockquote', 'hello world']},
  {name: 'Bulleted list', button: 'Bulleted list', key: 'Shift+8', before: 'hello world', sel: [6, 11], after: '- hello world', afterSel: [8, 13],
    caret: 6, caretAfter: '- hello world', caretSel: [8, 8], toggle: true, preview: ['li', 'hello world']},
  {name: 'Numbered list', button: 'Numbered list', key: 'Shift+7', before: 'hello world', sel: [6, 11], after: '1. hello world', afterSel: [9, 14],
    caret: 6, caretAfter: '1. hello world', caretSel: [9, 9], toggle: true, preview: ['ol li', 'hello world']},
  {name: 'Task list', button: 'Task list', key: 'Shift+l', before: 'hello world', sel: [6, 11], after: '- [ ] hello world', afterSel: [12, 17],
    caret: 6, caretAfter: '- [ ] hello world', caretSel: [12, 12], toggle: true},
  {name: 'Heading 1', button: 'Heading 1', before: 'hello world', sel: [6, 11], after: '# hello world', afterSel: [8, 13],
    caret: 6, caretAfter: '# hello world', caretSel: [8, 8], toggle: true, preview: ['h1', 'hello world']},
  {name: 'Heading 2', button: 'Heading 2', before: 'hello world', sel: [6, 11], after: '## hello world', afterSel: [9, 14],
    caret: 6, caretAfter: '## hello world', caretSel: [9, 9], toggle: true, preview: ['h2', 'hello world']},
  {name: 'Heading 3', button: 'Heading 3', before: 'hello world', sel: [6, 11], after: '### hello world', afterSel: [10, 15],
    caret: 6, caretAfter: '### hello world', caretSel: [10, 10], toggle: true, preview: ['h3', 'hello world']},
  {name: 'Code block', button: 'Code block', before: 'hello world', sel: [0, 11], after: '```\nhello world\n```', afterSel: [4, 15],
    caret: 6, caretAfter: '```\nhello world\n```', caretSel: [4, 15], toggle: true, preview: ['pre', 'hello world']},
  {name: 'Table', button: 'Table', before: 'hello world', sel: [6, 11],
    after: 'hello world\n\n| Column 1 | Column 2 |\n| --- | --- |\n|  |  |', afterSel: [15, 23],
    caret: 11, caretAfter: 'hello world\n\n| Column 1 | Column 2 |\n| --- | --- |\n|  |  |', caretSel: [15, 23], toggle: false},
  {name: 'Horizontal rule', button: 'Horizontal rule', before: 'hello world', sel: [6, 11], after: 'hello world\n\n---', afterSel: [16, 16],
    caret: 11, caretAfter: 'hello world\n\n---', caretSel: [16, 16], toggle: false},
  {name: 'Indent list item', button: 'Indent list item', key: ']', before: 'hello world', sel: [6, 11], after: '  hello world', afterSel: [8, 13],
    caret: 6, caretAfter: '  hello world', caretSel: [8, 8], toggle: false},
  {name: 'Outdent list item', button: 'Outdent list item', key: '[', before: '  hello world', sel: [8, 13], after: 'hello world', afterSel: [6, 11],
    caret: 8, caretAfter: 'hello world', caretSel: [6, 6], toggle: false},
];

// Toggle-off restores the text and selection the case started from (criterion 1c).
const shortcutLabels: Record<string, string> = {
  Bold: 'Ctrl+B', Italic: 'Ctrl+I', Strikethrough: 'Ctrl+Shift+X', 'Inline code': 'Ctrl+E', Link: 'Ctrl+K', Quote: 'Ctrl+Shift+.',
  'Bulleted list': 'Ctrl+Shift+8', 'Numbered list': 'Ctrl+Shift+7', 'Task list': 'Ctrl+Shift+L', 'Indent list item': 'Ctrl+]', 'Outdent list item': 'Ctrl+[',
};

// Opens a fresh draft through the UI, the same path a user takes.
async function newDraft(page: Page, body = '') {
  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await title(page).fill(unique('Acceptance 7C'));
  if (body) await source(page).fill(body);
}

// Selects [start, end) in the source, the way a user selects with the mouse or keyboard.
async function select(page: Page, [start, end]: [number, number]) {
  await source(page).evaluate((el: HTMLTextAreaElement, [s, e]: [number, number]) => {
    el.focus();
    el.setSelectionRange(s, e);
  }, [start, end]);
}

const selection = (page: Page) => source(page).evaluate((el: HTMLTextAreaElement) => [el.selectionStart, el.selectionEnd]);

// Counts the write requests the page makes (criterion 4: formatting never saves).
function watchWrites(page: Page) {
  const writes: string[] = [];
  page.on('request', request => {
    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(request.method())) writes.push(`${request.method()} ${request.url()}`);
  });
  return writes;
}

for (const keyboard of [{name: 'Linux key mapping (Ctrl)', mac: false}, {name: 'macOS key mapping (Cmd)', mac: true}]) {
  test.describe(`Markdown toolbar, acceptance criteria 1-11, Chromium, ${keyboard.name}`, () => {
    const MOD = keyboard.mac ? 'Meta' : 'Control';
    const label = (text: string) => (keyboard.mac ? text.replace(/^Ctrl\+/, 'Cmd+') : text);

    test.beforeEach(async ({page}) => {
      if (keyboard.mac) {
        // The app picks Cmd or Ctrl from navigator.platform (markdownShortcuts.ts). Only this value changes.
        await page.addInitScript(() => {
          Object.defineProperty(Navigator.prototype, 'platform', {get: () => 'MacIntel'});
        });
      }
    });

    // Criterion 1: each action gives the stated Markdown for (a) a selection, (b) no selection and (c) toggling off.
    test('criterion 1: each action gives the table\'s Markdown for a selection, for no selection, and toggles off', async ({page}) => {
      for (const c of cases) {
        await test.step(`${c.name}, selection`, async () => {
          await newDraft(page, c.before);
          await select(page, c.sel);
          await button(page, c.button).click();
          await expect(source(page), c.name).toHaveValue(c.after);
          expect(await selection(page), c.name).toEqual(c.afterSel);
          if (c.toggle) {
            await button(page, c.button).click();
            await expect(source(page), `${c.name} toggled off`).toHaveValue(c.before);
            expect(await selection(page), `${c.name} toggled off`).toEqual(c.sel);
          }
        });
        await test.step(`${c.name}, no selection`, async () => {
          await newDraft(page, c.before);
          await select(page, [c.caret, c.caret]);
          await button(page, c.button).click();
          await expect(source(page), c.name).toHaveValue(c.caretAfter);
          expect(await selection(page), c.name).toEqual(c.caretSel);
          if (c.toggle) {
            await button(page, c.button).click();
            await expect(source(page), `${c.name} caret toggled off`).toHaveValue(c.before);
            // Code block: the restored line is selected, not the caret.
            expect(await selection(page), `${c.name} caret toggled off`).toEqual(c.name === 'Code block' ? c.sel : [c.caret, c.caret]);
          }
        });
      }
    });

    // Criterion 1 for the keyboard: every shortcut gives the same text and selection as its button.
    test('criterion 1 (keyboard): every shortcut gives the same result as its button', async ({page}) => {
      for (const c of cases.filter(item => item.key)) {
        await newDraft(page, c.before);
        await select(page, c.sel);
        await page.keyboard.press(`${MOD}+${c.key}`);
        await expect(source(page), `${c.name} shortcut`).toHaveValue(c.after);
        expect(await selection(page), `${c.name} shortcut`).toEqual(c.afterSel);
      }
    });

    // Criterion 2: after every action focus is in the source, the selection is where the table says,
    // and the preview shows the result as it does for typing.
    test('criterion 2: after each action focus stays in the source, the selection is right and the preview updates', async ({page}) => {
      for (const c of cases) {
        await newDraft(page, c.before);
        await select(page, c.sel);
        await button(page, c.button).click();
        await expect(source(page), c.name).toBeFocused();
        expect(await selection(page), c.name).toEqual(c.afterSel);
        if (c.preview) {
          const [selector, text] = c.preview;
          await expect(preview(page).locator(selector, {hasText: text}).first(), `${c.name} preview`).toBeVisible();
        }
      }
    });

    // Criterion 3: undo restores the earlier text and selection; redo reapplies the action's text.
    // Undo from the keyboard on Linux (Ctrl+Z); on the macOS mapping Chromium on Linux does not run the
    // undo command for Meta+Z, so the same editing command the macOS Edit menu runs is used instead.
    const history = async (page: Page, redo: boolean) => {
      if (!keyboard.mac) return page.keyboard.press(redo ? 'Control+Shift+z' : 'Control+z');
      await source(page).evaluate((el: HTMLTextAreaElement, isRedo: boolean) => {
        el.focus();
        document.execCommand(isRedo ? 'redo' : 'undo');
      }, redo);
    };

    test('criterion 3: undo and redo restore the text of every action', async ({page}) => {
      for (const c of cases) {
        await newDraft(page, c.before);
        await select(page, c.sel);
        await button(page, c.button).click();
        await expect(source(page), c.name).toHaveValue(c.after);
        await history(page, false);
        await expect(source(page), `${c.name} undo`).toHaveValue(c.before);
        await history(page, true);
        await expect(source(page), `${c.name} redo`).toHaveValue(c.after);
      }
    });

    // Criterion 3, selection: undo puts back the selection from before the action and redo the one after it.
    // LOC-93 found Chromium leaves the caret at the edit point instead; fixed in LOC-142 (applyToTextarea.ts).
    test('criterion 3: undo and redo restore the selection of every action', async ({page}) => {
      const mismatches: string[] = [];
      for (const c of cases) {
        await newDraft(page, c.before);
        await select(page, c.sel);
        await button(page, c.button).click();
        await history(page, false);
        const undone = await selection(page);
        if (JSON.stringify(undone) !== JSON.stringify(c.sel)) mismatches.push(`${c.name} undo: expected ${c.sel}, got ${undone}`);
        await history(page, true);
        const redone = await selection(page);
        if (JSON.stringify(redone) !== JSON.stringify(c.afterSel)) mismatches.push(`${c.name} redo: expected ${c.afterSel}, got ${redone}`);
      }
      expect(mismatches, 'selection after undo and redo').toEqual([]);
    });

    // Criterion 4: an action marks the note unsaved and never saves; Ctrl/Cmd+S saves from a focused toolbar button.
    test('criterion 4: an action marks a saved note unsaved and does not save; Save works from a focused toolbar button', async ({page}) => {
      const id = (await createNoteApi(page.request, unique('Saved 7C'), 'hello world')).id;
      await page.goto(`/notes/${id}`);
      await expect(source(page)).toHaveValue('hello world');
      await expect(page.getByText(/^Saved at /)).toBeVisible();
      const writes = watchWrites(page);
      for (const c of cases) {
        await select(page, [0, 5]);
        await button(page, c.button).click();
        await expect(page.getByText('Unsaved changes', {exact: true}), c.name).toBeVisible();
        await expect(page.getByRole('button', {name: 'Save', exact: true})).toBeEnabled();
      }
      await page.waitForTimeout(300);
      expect(writes, 'no write request while formatting').toEqual([]);
      await button(page, 'Bold').focus();
      await page.keyboard.press(`${MOD}+s`);
      await expect(page.getByText(/^Saved at /)).toBeVisible();
      expect(writes.length, 'Save from a focused toolbar button writes once').toBe(1);
      const saved = await (await page.request.get(`/api/v1/notes/${id}`)).json() as {content: string};
      expect(saved.content).toBe(await source(page).inputValue());
    });

    // Criterion 5: formatting shortcuts act only in the source. Elsewhere they do nothing.
    test('criterion 5: formatting shortcuts do nothing outside the Markdown source', async ({page}) => {
      await newDraft(page, 'word');
      await title(page).fill('Title text');
      await title(page).focus();
      await page.keyboard.press(`${MOD}+b`);
      await page.keyboard.press(`${MOD}+k`);
      await expect(title(page)).toHaveValue('Title text');
      await expect(source(page)).toHaveValue('word');
      await button(page, 'Bold').focus();
      await page.keyboard.press(`${MOD}+b`);
      await expect(source(page)).toHaveValue('word');
      await expect(title(page)).toHaveValue('Title text');
    });

    // Criterion 6: Tab and Shift+Tab move focus out of the source (no keyboard trap).
    test('criterion 6: Tab and Shift+Tab leave the source area', async ({page}) => {
      await newDraft(page, 'word');
      await select(page, [0, 0]);
      await page.keyboard.press('Tab');
      await expect(source(page)).not.toBeFocused();
      await select(page, [0, 0]);
      await page.keyboard.press('Shift+Tab');
      await expect(source(page)).not.toBeFocused();
      await expect(toolbar(page).locator('button[tabindex="0"]')).toBeFocused();
      await page.keyboard.press('Tab');
      await expect(source(page)).toBeFocused();
    });

    // Criterion 7: one tab stop, arrow-key movement, every button named, shortcuts exposed to assistive technology and in a tooltip.
    test('criterion 7: toolbar is one tab stop, moves with arrow keys, and every button has a name, a shortcut and a tooltip', async ({page}) => {
      await newDraft(page);
      const buttons = toolbar(page).getByRole('button');
      await expect(buttons).toHaveCount(18);
      await expect(toolbar(page).locator('button[tabindex="0"]')).toHaveCount(1);
      for (const item of await buttons.all()) {
        await expect(item).not.toHaveAccessibleName('');
      }
      await buttons.first().focus();
      await page.keyboard.press('ArrowRight');
      await expect(buttons.nth(1)).toBeFocused();
      await expect(toolbar(page).locator('button[tabindex="0"]')).toHaveAccessibleName('Italic');
      await page.keyboard.press('Home');
      await expect(buttons.first()).toBeFocused();
      for (const c of cases.filter(item => item.key)) {
        const item = button(page, c.button);
        await expect(item, c.name).toHaveAttribute('aria-keyshortcuts', keyboard.mac ? new RegExp(`^Meta\\+`) : new RegExp(`^Control\\+`));
        await expect(item, c.name).toHaveAttribute('title', `${c.name} (${label(shortcutLabels[c.name])})`);
      }
    });

    // Criterion 8: labels show Cmd on macOS and Ctrl elsewhere, in tooltips and in the help dialog.
    test('criterion 8: shortcut labels show Cmd on macOS and Ctrl elsewhere', async ({page}) => {
      await newDraft(page);
      for (const c of cases.filter(item => item.key)) {
        await expect(button(page, c.button), c.name).toHaveAttribute('title', `${c.name} (${label(shortcutLabels[c.name])})`);
      }
      await button(page, 'Markdown shortcuts').click();
      const dialog = page.getByRole('dialog', {name: 'Markdown shortcuts'});
      await expect(dialog.getByRole('row', {name: `Bold ${label('Ctrl+B')}`})).toBeVisible();
      await expect(dialog.getByRole('row', {name: `Numbered list ${label('Ctrl+Shift+7')}`})).toBeVisible();
      await expect(dialog.getByText(keyboard.mac ? 'Cmd+S still saves the note.' : 'Ctrl+S still saves the note.')).toBeVisible();
      await expect(dialog.getByText(keyboard.mac ? 'Ctrl+B' : 'Cmd+B', {exact: true})).toHaveCount(0);
      await dialog.getByRole('button', {name: 'Close', exact: true}).click();
    });

    // Criterion 9: on a narrow screen the toolbar is in the Edit view and not in the Preview view; switching keeps text and selection.
    test('criterion 9: on narrow screens the toolbar is hidden in Preview and switching views keeps text and selection', async ({page}) => {
      await page.setViewportSize({width: 800, height: 900});
      await newDraft(page, 'hello world');
      await select(page, [6, 11]);
      await expect(toolbar(page)).toBeVisible();
      await page.locator('.tabs').getByRole('button', {name: 'Preview', exact: true}).click();
      await expect(toolbar(page)).toBeHidden();
      await expect(source(page)).toBeHidden();
      await page.locator('.tabs').getByRole('button', {name: 'Edit', exact: true}).click();
      await expect(toolbar(page)).toBeVisible();
      await expect(source(page)).toHaveValue('hello world');
      expect(await selection(page)).toEqual([6, 11]);
    });

    // Criterion 10: no shortcut uses Ctrl+Alt (and Cmd+Alt on macOS), so AltGr keyboards keep typing.
    test('criterion 10: no shortcut works with Ctrl+Alt, so AltGr keyboards keep typing', async ({page}) => {
      await newDraft(page, 'word');
      for (const c of cases.filter(item => item.key)) {
        await select(page, [0, 4]);
        await page.keyboard.press(`Control+Alt+${c.key}`);
        if (keyboard.mac) await page.keyboard.press(`Meta+Alt+${c.key}`);
        await expect(source(page), `${c.name} with Ctrl+Alt`).toHaveValue('word');
      }
    });

    // Criterion 11: an action that exceeds 1,048,576 bytes is applied locally; Save reports the existing error; nothing is truncated.
    test('criterion 11: an action past the 1 MiB limit is applied locally and Save reports the error without truncating', async ({page}) => {
      const id = (await createNoteApi(page.request, unique('Limit 7C'), 'a'.repeat(1048574))).id;
      await page.goto(`/notes/${id}`);
      await expect(source(page)).toHaveValue('a'.repeat(1048574));
      const writes = watchWrites(page);
      await select(page, [0, 1]);
      await button(page, 'Bold').click();
      const local = await source(page).inputValue();
      expect(new TextEncoder().encode(local).length).toBe(1048578);
      expect(local.startsWith('**a**')).toBe(true);
      await page.getByRole('button', {name: 'Save', exact: true}).click();
      await expect(page.getByRole('alert').filter({hasText: 'Content: use at most 1 MiB of UTF-8 text.'})).toBeVisible();
      expect(writes, 'an over-limit save sends nothing').toEqual([]);
      await expect(source(page)).toHaveValue(local);
      const saved = await (await page.request.get(`/api/v1/notes/${id}`)).json() as {content: string};
      expect(saved.content.length).toBe(1048574);
    });
  });
}
