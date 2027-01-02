// Browser checks for the component catalogue (LOC-71, slice 2A). They run against the static build in
// storybook-static, served on its own port, so they never touch the app server on port 8080 used by
// playwright.config.ts. Build first: npm run catalogue:build.
import {defineConfig} from '@playwright/test';

export default defineConfig({
  testDir: './catalogue-tests',
  workers: 1,
  use: {baseURL: 'http://127.0.0.1:6006', headless: true},
  reporter: 'list',
  timeout: 60000,
  webServer: {
    command: 'python3 -m http.server 6006 --bind 127.0.0.1 --directory storybook-static',
    url: 'http://127.0.0.1:6006/index.html',
    reuseExistingServer: false,
    timeout: 30000,
  },
});
