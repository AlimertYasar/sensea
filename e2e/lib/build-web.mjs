// Builds the website the tests run against: the same code as the live one, pointed at the local test API.
// The sample trial offer and packs (EXPO_PUBLIC_FAKE_*) exist only in such local builds.
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { API, REPO, WEB_DIR } from './env.mjs';

const r = spawnSync('npx', ['expo', 'export', '-p', 'web', '--clear', '--output-dir', WEB_DIR], {
  cwd: path.join(REPO, 'mobile'),
  stdio: 'inherit',
  shell: process.platform === 'win32',
  env: {
    ...process.env,
    EXPO_PUBLIC_API_URL: API,
    EXPO_PUBLIC_CONTACT_EMAIL: 'help@example.com',
    EXPO_PUBLIC_FAKE_TRIAL: '1',
    EXPO_PUBLIC_FAKE_PACKS: '1',
    EXPO_PUBLIC_FAKE_PLANS: '1', // plans come from the test itself (plans.spec.js); without them nothing is sold
    EXPO_PUBLIC_FAKE_DEVICE: '1', // a test can stand in for a phone (block.spec.js)
    EXPO_PUBLIC_TRYON_ONE_BY_ONE: process.env.E2E_ONE_BY_ONE ? '1' : '',
    EXPO_PUBLIC_TEST_FONT_SCALE: process.env.E2E_LARGE_TEXT ? '1.5' : '', // large-text.spec.js
    EXPO_PUBLIC_DEV_TIER: '',
    EXPO_PUBLIC_APP_KEY: '',
    EXPO_PUBLIC_SENTRY_DSN: '',
    EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID: '',
  },
});
process.exit(r.status ?? 1);
