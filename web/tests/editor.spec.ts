// T12: local editor and safe Markdown preview (scenarios E1-E7 and the URL/latency checks).
import {test, expect, type Page} from '@playwright/test';
import {createNoteApi, unique} from './support';

const source = (page: Page) => page.getByLabel('Markdown', {exact: true});
const title = (page: Page) => page.getByLabel('Title', {exact: true});
const preview = (page: Page) => page.locator('.preview');

// Opens a fresh draft through the UI, the same path a user takes.
async function newDraft(page: Page, body = '') {
  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await title(page).fill(unique('Editor'));
  if (body) await source(page).fill(body);
}

test('E1 formatting renders in preview while the source stays unchanged and checkboxes are read-only', async ({page}) => {
  const body = [
    '# Heading', '', '*em* and **strong**', '',
    '- parent', '  - nested child', '', '> quoted words', '',
    '`inline code`', '', '| a | b |', '| - | - |', '| 1 | 2 |', '',
    '~~gone~~', '', '- [x] done item', '- [ ] open item', '',
  ].join('\n');
  await newDraft(page, body);
  const p = preview(page);
  await expect(p.getByRole('heading', {name: 'Heading', level: 1})).toBeVisible();
  await expect(p.locator('em')).toHaveText('em');
  await expect(p.locator('strong')).toHaveText('strong');
  await expect(p.locator('ul ul li')).toHaveText('nested child');
  await expect(p.locator('blockquote')).toContainText('quoted words');
  await expect(p.locator('code')).toHaveText('inline code');
  await expect(p.locator('table td').first()).toHaveText('1');
  await expect(p.locator('del')).toHaveText('gone');
  const boxes = p.locator('input[type=checkbox]');
  await expect(boxes).toHaveCount(2);
  await expect(boxes.first()).toBeChecked();
  await expect(boxes.first()).toBeDisabled();
  await expect(boxes.nth(1)).not.toBeChecked();
  // Disabled checkboxes cannot write to the source, so the source is unchanged after a click attempt.
  await boxes.nth(1).click({force: true});
  await expect(boxes.nth(1)).not.toBeChecked();
  await expect(source(page)).toHaveValue(body);
});

test('E2 preview keeps updating while disconnected and never claims the change is saved', async ({page, request, context}) => {
  const note = await createNoteApi(request, unique('Offline'), 'before');
  await page.goto(`/notes/${note.id}`);
  await expect(source(page)).toHaveValue('before');
  await context.setOffline(true);
  try {
    await source(page).fill('# Offline heading');
    await expect(preview(page).getByRole('heading', {name: 'Offline heading'})).toBeVisible();
    await expect(page.getByRole('status').filter({hasText: 'Unsaved changes'})).toBeVisible();
    await expect(page.getByText(/Saved at/)).toHaveCount(0);
  } finally {
    await context.setOffline(false);
  }
});

test('E3 unsafe content runs nothing, loads nothing and keeps the source saveable', async ({page, request}) => {
  const dialogs: string[] = [];
  page.on('dialog', d => {dialogs.push(d.message()); void d.dismiss();});
  const remote: string[] = [];
  page.on('request', r => {if (r.url().includes('unsafe-remote.test')) remote.push(r.url());});
  const body = [
    '<script>window.pwned = 1</script>',
    '',
    '<img src="https://unsafe-remote.test/x.png" onerror="window.pwned = 2">',
    '',
    '[bad](javascript:alert(1))',
    '',
    '<iframe src="https://unsafe-remote.test/frame"></iframe>',
  ].join('\n');
  await newDraft(page, body);
  await expect(preview(page).locator('script, iframe, img')).toHaveCount(0);
  await expect(preview(page).locator('a[href^="javascript"]')).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).pwned)).toBeUndefined();
  await page.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
  await expect(source(page)).toHaveValue(body);
  expect(dialogs).toEqual([]);
  expect(remote).toEqual([]);
});

test('raw HTML in the editor preview is shown as plain visible text: inline, block, script, image handler and iframe create no elements or requests', async ({page}) => {
  const dialogs: string[] = [];
  page.on('dialog', d => {dialogs.push(d.message()); void d.dismiss();});
  const remote: string[] = [];
  page.on('request', r => {if (r.url().includes('unsafe-remote.test')) remote.push(r.url());});
  const body = [
    '<b>bold</b> and <em>em</em>',
    '',
    '<div class="block-raw">block html</div>',
    '',
    '<script>window.pwned = 3</script>',
    '',
    '<img src="https://unsafe-remote.test/y.png" onerror="window.pwned = 4">',
    '',
    '<iframe src="https://unsafe-remote.test/frame2"></iframe>',
  ].join('\n');
  await newDraft(page, body);
  await expect(preview(page)).toContainText('<b>bold</b> and <em>em</em>');
  await expect(preview(page)).toContainText('<div class="block-raw">block html</div>');
  await expect(preview(page)).toContainText('<script>window.pwned = 3</script>');
  await expect(preview(page)).toContainText('<img src="https://unsafe-remote.test/y.png" onerror="window.pwned = 4">');
  await expect(preview(page).locator('b, em, .block-raw, script, iframe, img')).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).pwned)).toBeUndefined();
  expect(dialogs).toEqual([]);
  expect(remote).toEqual([]);
});

test('E4 remote images stay placeholders with no request, and links open only on explicit activation', async ({page, context}) => {
  const requests: string[] = [];
  page.on('request', r => {if (r.url().includes('placeholder-remote.test')) requests.push(r.url());});
  await newDraft(page, '![a chart](https://placeholder-remote.test/chart.png)\n\n[docs](https://example.test/docs)');
  await expect(preview(page).locator('.image-placeholder')).toContainText('[Image: a chart]');
  await expect(preview(page).locator('img')).toHaveCount(0);
  const link = preview(page).getByRole('link', {name: 'docs', exact: true});
  await expect(link).toHaveAttribute('href', 'https://example.test/docs');
  await expect(link).toHaveAttribute('target', '_blank');
  await expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  await expect(link).toHaveAttribute('referrerpolicy', 'no-referrer');
  expect(requests).toEqual([]);
  // Explicit activation is the only thing that opens a new tab; nothing opened before the click.
  expect(context.pages().length).toBe(1);
  const popup = context.waitForEvent('page');
  await link.click();
  const opened = await popup;
  await opened.close();
});

test('E5 an unfinished code fence stays editable and saveable', async ({page}) => {
  await newDraft(page, '```js\nconst unfinished = 1');
  await expect(source(page)).toHaveValue('```js\nconst unfinished = 1');
  await source(page).fill('```js\nconst unfinished = 1\n```');
  await expect(preview(page).locator('pre code')).toContainText('const unfinished = 1');
  await page.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
});

test('E5 a simulated renderer failure shows Preview unavailable and never blocks editing or saving', async ({page}) => {
  await newDraft(page, 'before failure');
  await page.evaluate(() => localStorage.setItem('paperclip.test.previewFault', 'throw'));
  try {
    // Wide layouts show the preview pane directly, so no tab switch is needed.
    await source(page).fill('typed while broken');
    await expect(page.getByRole('alert').filter({hasText: 'Preview unavailable'})).toBeVisible();
    await expect(page.getByRole('button', {name: 'Save', exact: true})).toBeEnabled();
    await page.getByRole('button', {name: 'Save', exact: true}).click();
    await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
    await expect(source(page)).toHaveValue('typed while broken');
  } finally {
    await page.evaluate(() => localStorage.removeItem('paperclip.test.previewFault'));
  }
  await page.getByRole('button', {name: 'Retry preview', exact: true}).click();
  await expect(preview(page).getByText('typed while broken')).toBeVisible();
});

test('E6 the title never derives from headings, and body edits never change the title or URL', async ({page}) => {
  await newDraft(page, '# Body heading');
  await expect(title(page)).toHaveValue(/Editor/);
  const typed = await title(page).inputValue();
  await page.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(page).toHaveURL(/\/notes\/n_/);
  const url = page.url();
  await source(page).fill('# A different heading');
  await expect(title(page)).toHaveValue(typed);
  await title(page).fill('Renamed title');
  await expect(source(page)).toHaveValue('# A different heading');
  await page.getByRole('button', {name: 'Save', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Saved at'})).toBeVisible();
  expect(page.url()).toBe(url);
  await page.reload();
  await expect(title(page)).toHaveValue('Renamed title');
  await expect(source(page)).toHaveValue('# A different heading');
});

test('E7 Edit to Preview to Edit keeps text, selection and save state on a small screen', async ({page}) => {
  await page.setViewportSize({width: 900, height: 800});
  await newDraft(page, 'keep this selection please');
  await source(page).evaluate((el: HTMLTextAreaElement) => {el.focus(); el.setSelectionRange(5, 9);});
  await page.getByRole('button', {name: 'Preview', exact: true}).click();
  await expect(preview(page)).toBeVisible();
  await page.getByRole('button', {name: 'Edit', exact: true}).click();
  await expect(source(page)).toBeVisible();
  await expect(source(page)).toHaveValue('keep this selection please');
  const range = await source(page).evaluate((el: HTMLTextAreaElement) => [el.selectionStart, el.selectionEnd]);
  expect(range).toEqual([5, 9]);
  await expect(page.getByRole('status').filter({hasText: 'New draft'})).toBeVisible();
});

test('unsupported math, diagrams and wiki links stay ordinary source text', async ({page}) => {
  await newDraft(page, 'math $x^2$ and [[Wiki Link]] and ```mermaid\ngraph TD; A-->B\n```');
  await expect(preview(page)).toContainText('$x^2$');
  await expect(preview(page)).toContainText('[[Wiki Link]]');
  await expect(preview(page).locator('.katex, svg')).toHaveCount(0);
});

test('URL schemes are tested as a matrix: only http, https, mailto, fragments and stable note links become anchors', async ({page, request}) => {
  const note = await createNoteApi(request, unique('Target'), '');
  const cases: [string, string][] = [
    ['[ok](https://example.test/a)', 'https://example.test/a'],
    ['[mail](mailto:person@example.test)', 'mailto:person@example.test'],
    ['[frag](#section)', '#section'],
    ['[stable](/notes/' + note.id + ')', new URL('/notes/' + note.id, 'http://localhost:8080').href],
    ['[upper](HTTPS://example.test/u)', 'https://example.test/u'],
  ];
  const blocked = [
    '[a](javascript:alert(1))', '[b]( javascript:alert(1))', '[c](JaVaScRiPt:alert(1))',
    '[d](java%0Ascript:alert(1))', '[e](&#106;avascript:alert(1))', '[f](data:text/html,<b>x</b>)',
    '[g](//evil.example/x)', '[i](vbscript:msgbox)', '[j](file:///etc/passwd)',
    '[k](/notes/../../etc)', '[l](javascript%3Aalert(1))',
  ];
  await newDraft(page, [...cases.map(c => c[0]), ...blocked].join('\n\n'));
  const anchors = preview(page).locator('a');
  await expect(anchors).toHaveCount(cases.length);
  for (const [, href] of cases) {
    await expect(preview(page).locator(`a[href="${href}"]`)).toHaveCount(1);
  }
  await expect(preview(page).locator('a[href*="javascript" i], a[href*="evil" i], a[href^="data:"], a[href^="file:"], a[href^="vbscript"]')).toHaveCount(0);
});

test('10 KiB typing-to-preview latency is measured and recorded', async ({page}) => {
  await newDraft(page, 'seed');
  const marker = 'END-OF-TEN-KIB';
  const body = ('word '.repeat(Math.ceil((10 * 1024) / 5))).slice(0, 10 * 1024 - marker.length) + marker;
  expect(new TextEncoder().encode(body).length).toBeLessThanOrEqual(10 * 1024);
  // In-page measurement: from the input event to the preview DOM containing the marker, excluding test-driver overhead.
  const latency = await page.evaluate(({text, marker}) => new Promise<number>(resolve => {
    const textarea = document.getElementById('content') as HTMLTextAreaElement;
    const preview = document.querySelector('.preview')!;
    const setValue = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!;
    const observer = new MutationObserver(() => {
      if (preview.textContent?.includes(marker)) {observer.disconnect(); resolve(performance.now() - start);}
    });
    observer.observe(preview, {subtree: true, childList: true, characterData: true});
    const start = performance.now();
    setValue.call(textarea, text);
    textarea.dispatchEvent(new Event('input', {bubbles: true}));
  }), {text: body, marker});
  console.log(`10 KiB typing-to-preview latency (in-page): ${latency.toFixed(1)} ms`);
  await expect(preview(page)).toContainText(marker);
  expect(latency).toBeLessThan(300);
});

test('a new draft is local: title is focused, preview shows the empty placeholder and no row exists yet', async ({page, request}) => {
  const draftTitle = unique('LocalOnlyDraft');
  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact: true}).click();
  await expect(title(page)).toBeFocused();
  await expect(preview(page)).toContainText('Nothing to preview yet');
  await title(page).fill(draftTitle);
  await source(page).fill('typed but never saved');
  await expect(page.getByRole('status').filter({hasText: 'New draft'})).toBeVisible();
  // Opening and abandoning a draft must not create a row: the draft's own title is absent from the server.
  await page.reload();
  const found = await (await request.get('/api/v1/search?q=' + encodeURIComponent(draftTitle))).json();
  expect(found.items).toHaveLength(0);
});
