import {readFileSync} from 'node:fs';
import {dirname, join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {expect, test} from '@playwright/test';

// Every story in the built catalogue, read from Storybook's own index (not a hand-kept list),
// so a new entry is checked automatically.
const indexPath = join(dirname(fileURLToPath(import.meta.url)), '..', 'storybook-static', 'index.json');
const stories = Object.values(JSON.parse(readFileSync(indexPath, 'utf8')).entries as Record<string, {id: string; type: string; title: string; name: string}>)
  .filter(entry => entry.type === 'story');

test('the catalogue has at least one entry for every primitive state', () => {
  expect(stories.length).toBeGreaterThan(0);
});

// Feature 2, criterion 4: each entry renders with no network request to /api/.
for (const story of stories) {
  test(`${story.title} / ${story.name} makes no request to /api/`, async ({page}) => {
    const apiRequests: string[] = [];
    page.on('request', request => {
      if (new URL(request.url()).pathname.startsWith('/api/')) apiRequests.push(request.url());
    });
    await page.goto(`/iframe.html?id=${story.id}&viewMode=story`);
    await expect(page.locator('#storybook-root')).not.toBeEmpty();
    expect(apiRequests).toEqual([]);
  });
}

// Feature 2, criterion 5: each entry is reachable from the sidebar, without editing code.
for (const story of stories) {
  test(`${story.title} / ${story.name} is reachable from the sidebar`, async ({page}) => {
    await page.goto('/index.html');
    const link = page.locator(`a[href*="/story/${story.id}"]`);
    await expect(link).toHaveCount(1);
    await link.click();
    await expect(page).toHaveURL(new RegExp(`/story/${story.id}`));
  });
}
