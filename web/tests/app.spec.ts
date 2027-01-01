import {test, expect} from '@playwright/test';

const unique = () => `Browser ${Date.now()}-${Math.random()}`;
async function draft(page: any, title: string, content = '# A thought') {
  await page.goto('/');
  await page.getByRole('button', {name: '＋ New note', exact:true}).click();
  await page.getByLabel('Title', {exact:true}).fill(title);
  await page.getByLabel('Markdown', {exact:true}).fill(content);
}

test('explicit create, safe preview, Unicode round trip and delete confirmation', async ({page}) => {
  const title = unique(); let requests = 0;
  page.on('request', r => {if (r.url().includes('remote-image.test')) requests++;});
  // Edit/Preview tabs exist only in the narrow (<=1100px) layout; wide layouts show both panes.
  await page.setViewportSize({width: 900, height: 800});
  await draft(page, title, '# Heading\n\n**Bold** and ~~strike~~\n\n- [x] done\n\n![example](https://remote-image.test/a.png)\n\n<script>window.evil=1</script>\n\n[bad](javascript:alert(1))');
  await expect(page.getByRole('status').filter({hasText:'New draft'})).toBeVisible();
  await page.getByRole('button', {name:'Preview', exact:true}).click();
  await expect(page.locator('.preview')).toContainText('[Image: example]');
  await expect(page.locator('.preview input')).toBeDisabled();
  await expect(page.locator('.preview img')).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).evil)).toBeUndefined();
  expect(requests).toBe(0);
  await page.getByRole('button', {name:'Save', exact:true}).click();
  await expect(page).toHaveURL(/\/notes\/n_/);
  await expect(page.getByRole('status').filter({hasText:'Saved at'})).toBeVisible();
  await page.reload();
  await expect(page.getByLabel('Title', {exact:true})).toHaveValue(title);
  await page.getByRole('button', {name:'Delete note', exact:true}).click();
  await expect(page.getByRole('button', {name:'Cancel', exact:true})).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByLabel('Title', {exact:true})).toHaveValue(title);
  await page.getByRole('button', {name:'Delete note', exact:true}).click();
  await page.getByRole('button', {name:'Delete permanently', exact:true}).click();
  await expect(page.getByRole('status').filter({hasText:'Note deleted'})).toBeVisible();
});

test('typing during a delayed save preserves newer draft', async ({page}) => {
  await draft(page, unique(), 'snapshot A');
  let release: () => void = () => {};
  const gate = new Promise<void>(resolve => {release = resolve;});
  await page.route('**/api/v1/notes', async route => {
    if (route.request().method() !== 'POST') return route.continue();
    const response = await route.fetch(); await gate; await route.fulfill({response});
  });
  await page.getByRole('button', {name:'Save', exact:true}).click();
  await expect(page.getByRole('status').filter({hasText:'Saving'})).toBeVisible();
  await page.getByLabel('Markdown', {exact:true}).fill('newer B');
  release();
  await expect(page.getByRole('status').filter({hasText:'Changes not saved'})).toBeVisible();
  await expect(page.getByLabel('Markdown', {exact:true})).toHaveValue('newer B');
  await page.unroute('**/api/v1/notes');
  await page.getByRole('button', {name:'Save', exact:true}).click();
  await expect(page.getByRole('status').filter({hasText:'Saved at'})).toBeVisible();
  await page.reload();
  await expect(page.getByLabel('Markdown', {exact:true})).toHaveValue('newer B');
});

test('lost create response replays one immutable operation', async ({page, request}) => {
  const title = unique(); await draft(page, title, 'original');
  let dropped = false;
  await page.route('**/api/v1/notes', async route => {
    if (route.request().method() !== 'POST' || dropped) return route.continue();
    dropped = true; await route.fetch(); await route.abort('failed');
  });
  await page.getByRole('button', {name:'Save', exact:true}).click();
  await expect(page.getByRole('status').filter({hasText:'Save outcome unknown'})).toBeVisible();
  await page.getByLabel('Markdown', {exact:true}).fill('newer');
  await page.getByRole('button', {name:'Retry / reconcile', exact:true}).click();
  await expect(page.getByRole('status').filter({hasText:'Changes not saved'})).toBeVisible();
  const found = await (await request.get('/api/v1/search?q=' + encodeURIComponent(title))).json();
  expect(found.items).toHaveLength(1);
  await expect(page.getByLabel('Markdown', {exact:true})).toHaveValue('newer');
});

test('two tabs conflict and reviewed revision saves conditionally', async ({page, context}) => {
  await draft(page, unique(), 'baseline');
  await page.getByRole('button', {name:'Save', exact:true}).click();
  await expect(page).toHaveURL(/\/notes\/n_/);
  const second = await context.newPage(); await second.goto(page.url());
  await expect(second.getByLabel('Markdown', {exact:true})).toHaveValue('baseline');
  await page.getByLabel('Markdown', {exact:true}).fill('writer A');
  await page.getByRole('button', {name:'Save', exact:true}).click();
  await expect(page.getByRole('status').filter({hasText:'Saved at'})).toBeVisible();
  await second.getByLabel('Markdown', {exact:true}).fill('writer B');
  await second.getByRole('button', {name:'Save', exact:true}).click();
  await expect(second.locator('.conflict')).toContainText('writer A');
  await expect(second.getByLabel('Markdown', {exact:true})).toHaveValue('writer B');
  await second.getByRole('button', {name:'Review and save my version'}).click();
  await second.getByRole('button', {name:'Save', exact:true}).click();
  await expect(second.getByRole('status').filter({hasText:'Saved at'})).toBeVisible();
  await page.reload(); await expect(page.getByLabel('Markdown', {exact:true})).toHaveValue('writer B');
});

test('unsaved navigation supports Stay, Discard and Save and leave', async ({page}) => {
  await draft(page, unique(), 'unsaved');
  await page.getByRole('button', {name:'All notes', exact:true}).click();
  await page.getByRole('button', {name:'Stay', exact:true}).click();
  await expect(page.getByLabel('Markdown', {exact:true})).toHaveValue('unsaved');
  await page.getByRole('button', {name:'All notes', exact:true}).click();
  await page.getByRole('button', {name:'Save and leave', exact:true}).click();
  await expect(page.getByLabel('Markdown', {exact:true})).toHaveCount(0);
  await page.getByRole('button', {name:'＋ New note', exact:true}).click();
  await page.getByLabel('Title', {exact:true}).fill('discard me');
  await page.getByRole('button', {name:'All notes', exact:true}).click();
  await page.getByRole('button', {name:'Discard and leave', exact:true}).click();
  await expect(page.getByLabel('Title', {exact:true})).toHaveCount(0);
});

test('folder creation, moving and literal Unicode search', async ({page}) => {
  const folder = unique(); const title = unique();
  await page.goto('/');
  await page.getByRole('button', {name:'New folder', exact:true}).click();
  await page.getByLabel('Folder name').fill(folder);
  await page.getByRole('button', {name:'Create folder', exact:true}).click();
  await expect(page.getByRole('heading', {name:folder, exact:true})).toBeVisible();
  await page.getByRole('button', {name:'＋ New note', exact:true}).click();
  await page.getByLabel('Title', {exact:true}).fill(title);
  await page.getByLabel('Markdown', {exact:true}).fill('Straße a*b');
  await page.getByRole('button', {name:'Save', exact:true}).click();
  await expect(page.getByRole('status').filter({hasText:'Saved at'})).toBeVisible();
  await page.getByLabel('Location', {exact:true}).selectOption('');
  await page.getByRole('button', {name:'Move note', exact:true}).click();
  await expect(page.getByLabel('Location', {exact:true})).toHaveValue('');
  await page.getByLabel('Search all notes').fill('STRASSE');
  await page.getByRole('button', {name:'Search', exact:true}).click();
  await expect(page.locator('.note-card').filter({hasText:title})).toBeVisible();
});
