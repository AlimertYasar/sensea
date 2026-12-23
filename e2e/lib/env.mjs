// Addresses and keys of the local test servers. Nothing here is a real key and nothing talks to the live services.
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const REPO = path.resolve(ROOT, '..');
export const TMP = path.join(ROOT, '.tmp');
export const WEB_DIR = path.join(TMP, 'web');
export const DB_FILE = path.join(TMP, 'e2e.db');
export const API_PORT = 8123;
export const WEB_PORT = 8124;
export const API = `http://127.0.0.1:${API_PORT}`;
export const WEB = `http://127.0.0.1:${WEB_PORT}`;
export const ADMIN_KEY = 'e2e-admin-key';
