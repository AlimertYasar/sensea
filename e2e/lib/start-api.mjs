// Starts the real API with an empty database and no AI keys: outfits come from the built-in engine and photos are
// placeholders, so a run costs nothing. E2E_PYTHON picks the Python (with backend/requirements-dev.txt installed).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { ADMIN_KEY, API, API_PORT, DB_FILE, REPO, TMP, WEB } from './env.mjs';

fs.mkdirSync(TMP, { recursive: true });
for (const end of ['', '-wal', '-shm', '-journal']) fs.rmSync(DB_FILE + end, { force: true });
fs.rmSync(`${DB_FILE}.media`, { recursive: true, force: true }); // Discover's pictures, kept in a folder when there is no R2

const off = ['ANTHROPIC_API_KEY', 'FAL_KEY', 'RESEND_API_KEY', 'REVENUECAT_SECRET_KEY', 'STRIPE_SECRET_KEY',
  'CF_ACCOUNT_ID', 'CF_D1_DATABASE_ID', 'CF_API_TOKEN', 'CF_R2_BUCKET', 'CF_R2_ACCESS_KEY_ID', 'CF_R2_SECRET_ACCESS_KEY', 'GOOGLE_CLIENT_IDS', 'APPLE_TEAM_ID', 'APPLE_KEY_ID', 'APPLE_PRIVATE_KEY', 'SENSEA_APP_KEY', 'SENSEA_DEV_TIERS'];
const env = { ...process.env };
for (const k of off) env[k] = '';

const child = spawn(process.env.E2E_PYTHON || 'python', ['-m', 'uvicorn', 'app.main:app', '--port', String(API_PORT), '--log-level', 'warning'], {
  cwd: path.join(REPO, 'backend'),
  stdio: 'inherit',
  env: {
    ...env,
    SENSEA_DB: DB_FILE,
    SENSEA_ADMIN_KEY: ADMIN_KEY,
    SENSEA_WEB_URL: WEB,
    SENSEA_TRACE_KEY: 'e2e-trace-key',
    SENSEA_DEVICE_TRACE: '1',
    SENSEA_API_URL: API,
    // every test signs up its own user from this one machine
    SENSEA_RATE_LIMIT: '100000',
    SENSEA_AUTH_RATE_LIMIT: '100000',
  },
});
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => child.kill(s));
child.on('exit', (code) => process.exit(code ?? 0));
