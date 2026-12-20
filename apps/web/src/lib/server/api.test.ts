import { expect, it, vi } from 'vitest';

import { createServerApi } from './api';

it('uses API_BASE_URL-compatible absolute bases and forwards only the session cookie', async () => {
	const fetcher = vi.fn<typeof fetch>().mockResolvedValue(Response.json([]));
	const api = createServerApi({
		baseUrl: 'http://backend.test/',
		fetch: fetcher,
		session: 'token with spaces'
	});

	await api.categories.list();

	const [url, init] = fetcher.mock.calls[0];
	const headers = new Headers(init?.headers);
	expect(url).toBe('http://backend.test/categories');
	expect(headers.get('cookie')).toBe('session=token%20with%20spaces');
	expect(headers.get('accept')).toBe('application/json');
	expect(api.ads.imageContentUrl(7, 3)).toBe('/api/ads/7/images/3/content');
});

it('supports same-origin URLs with an injected SvelteKit server fetch', async () => {
	const fetcher = vi.fn<typeof fetch>().mockResolvedValue(Response.json([]));
	const api = createServerApi({ baseUrl: '/api', fetch: fetcher });

	await api.comments.listStaff();

	expect(fetcher.mock.calls[0][0]).toBe('/api/staff/comments');
	expect(new Headers(fetcher.mock.calls[0][1]?.headers).has('cookie')).toBe(false);
});
