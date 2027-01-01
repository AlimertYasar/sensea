import { defineConfig } from '@playwright/test';
import { API, WEB } from './lib/env.mjs';

// iPhone 13 and iPhone 17 Pro Max, in the light and the dark theme (CLAUDE.md, "Arayüz testi").
export default defineConfig({
  testDir: './tests',
  timeout: 45_000,
  expect: { timeout: 10_000 },
  workers: process.env.CI ? 2 : 3,
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: WEB,
    viewport: { width: 390, height: 844 },
    locale: 'tr-TR',
    timezoneId: 'Europe/Istanbul',
    colorScheme: 'light',
    hasTouch: true,
    contextOptions: { reducedMotion: 'reduce' },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
    actionTimeout: 10_000,
  },
  projects: [
    { name: 'app', testIgnore: /(service|points)\.spec/ },
    // maintenance mode and the points switch change the API for everybody, so these run alone, after the rest
    { name: 'service', testMatch: /(service|points)\.spec/, dependencies: ['app'], workers: 1, fullyParallel: false },
  ],
  webServer: [
    { command: 'node lib/start-api.mjs', url: `${API}/health`, reuseExistingServer: false, timeout: 60_000 },
    { command: 'node lib/start-web.mjs', url: WEB, reuseExistingServer: false },
  ],
});
