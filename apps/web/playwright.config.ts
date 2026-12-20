import { defineConfig } from '@playwright/test';

const apiPort = 18100;
const apiUrl = `http://127.0.0.1:${apiPort}`;
const baseURL = 'http://127.0.0.1:4173';
const offlineURL = 'http://127.0.0.1:4174';
const mailpitUrl = process.env.E2E_MAILPIT_URL ?? 'http://127.0.0.1:8025';
const staff = {
	email: process.env.E2E_STAFF_EMAIL ?? 'staff.e2e@example.com',
	password: process.env.E2E_STAFF_PASSWORD ?? 'e2e-staff-password',
	display_name: 'E2E Staff'
};

export default defineConfig({
	testDir: './tests',
	testMatch: '**/*.e2e.ts',
	fullyParallel: true,
	workers: 2,
	timeout: 60_000,
	expect: { timeout: 10_000 },
	use: {
		baseURL,
		screenshot: 'only-on-failure',
		trace: 'retain-on-failure'
	},
	metadata: { apiUrl, offlineURL, mailpitUrl, staff },
	webServer: [
		{
			command: `uv run python scripts/serve_e2e.py ${apiPort}`,
			cwd: '../api',
			env: {
				E2E_STAFF_EMAIL: staff.email,
				E2E_STAFF_PASSWORD: staff.password
			},
			url: `${apiUrl}/health/db`,
			timeout: 120_000,
			reuseExistingServer: false,
			gracefulShutdown: { signal: 'SIGTERM', timeout: 5000 }
		},
		{
			command: 'bun run preview --host 127.0.0.1 --port 4173 --strictPort',
			env: { API_BASE_URL: apiUrl },
			url: baseURL,
			timeout: 120_000,
			reuseExistingServer: false
		},
		{
			command: 'bun run preview --host 127.0.0.1 --port 4174 --strictPort',
			env: { API_BASE_URL: 'http://127.0.0.1:1' },
			url: offlineURL,
			timeout: 120_000,
			reuseExistingServer: false
		}
	]
});
