import { defineConfig } from '@playwright/test';

const apiPort = 18100;
const apiUrl = `http://127.0.0.1:${apiPort}`;
const baseURL = 'http://127.0.0.1:4173';
const offlineURL = 'http://127.0.0.1:4174';

export default defineConfig({
	testDir: './tests',
	testMatch: '**/*.e2e.ts',
	use: { baseURL },
	metadata: { apiUrl, offlineURL },
	webServer: [
		{
			command: `uv run python scripts/serve_e2e.py ${apiPort}`,
			cwd: '../api',
			url: `${apiUrl}/health/db`,
			gracefulShutdown: { signal: 'SIGTERM', timeout: 5000 }
		},
		{
			command: 'bun run preview --host 127.0.0.1 --port 4173 --strictPort',
			env: { API_BASE_URL: apiUrl },
			url: baseURL
		},
		{
			command: 'bun run preview --host 127.0.0.1 --port 4174 --strictPort',
			env: { API_BASE_URL: 'http://127.0.0.1:1' },
			url: offlineURL
		}
	]
});
