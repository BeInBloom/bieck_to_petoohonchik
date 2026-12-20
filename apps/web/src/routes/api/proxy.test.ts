import { expect, it, vi } from 'vitest';

import { proxyApiRequest } from './proxy';

it('returns image bytes and content headers through the same-origin media URL', async () => {
	const image = Uint8Array.from([137, 80, 78, 71, 0, 255]);
	const fetcher = vi.fn<typeof fetch>().mockResolvedValue(
		new Response(image, {
			status: 200,
			headers: {
				'cache-control': 'private, max-age=60',
				'content-encoding': 'gzip',
				'content-length': '6',
				'content-type': 'image/png'
			}
		})
	);
	const request = new Request('https://web.test/api/ads/7/images/3/content?variant=full', {
		headers: {
			accept: 'image/avif,image/png',
			cookie: 'session=private-token',
			host: 'web.test'
		}
	});

	const response = await proxyApiRequest(request, fetcher, 'http://backend.test:8000/');

	const [url, init] = fetcher.mock.calls[0];
	expect(String(url)).toBe('http://backend.test:8000/ads/7/images/3/content?variant=full');
	expect(init?.method).toBe('GET');
	const upstreamHeaders = new Headers(init?.headers);
	expect(upstreamHeaders.get('cookie')).toBe('session=private-token');
	expect(upstreamHeaders.get('accept')).toBe('image/avif,image/png');
	expect(upstreamHeaders.has('host')).toBe(false);
	expect(response.status).toBe(200);
	expect(response.headers.get('content-type')).toBe('image/png');
	expect(response.headers.get('cache-control')).toBe('private, max-age=60');
	expect(response.headers.has('content-encoding')).toBe(false);
	expect(response.headers.has('content-length')).toBe(false);
	expect(new Uint8Array(await response.arrayBuffer())).toEqual(image);
});

it('forwards request bodies and preserves API errors and response cookies', async () => {
	const fetcher = vi.fn<typeof fetch>().mockResolvedValue(
		Response.json(
			{ detail: 'Invalid credentials' },
			{
				status: 422,
				headers: { 'set-cookie': 'session=next; HttpOnly; Path=/' }
			}
		)
	);
	const request = new Request('https://web.test/api/auth/login', {
		method: 'POST',
		headers: {
			'content-type': 'application/json',
			cookie: 'session=previous'
		},
		body: JSON.stringify({ email: 'owner@example.com', password: 'secret' })
	});

	const response = await proxyApiRequest(request, fetcher, 'http://backend.test:8000');

	const [url, init] = fetcher.mock.calls[0];
	expect(String(url)).toBe('http://backend.test:8000/auth/login');
	expect(init?.method).toBe('POST');
	expect(await new Response(init?.body).text()).toBe(
		'{"email":"owner@example.com","password":"secret"}'
	);
	const upstreamHeaders = new Headers(init?.headers);
	expect(upstreamHeaders.get('content-type')).toBe('application/json');
	expect(upstreamHeaders.get('cookie')).toBe('session=previous');
	expect(upstreamHeaders.has('content-length')).toBe(false);
	expect(response.status).toBe(422);
	expect(response.headers.get('content-type')).toContain('application/json');
	expect(response.headers.get('set-cookie')).toBe('session=next; HttpOnly; Path=/');
	expect(await response.json()).toEqual({ detail: 'Invalid credentials' });
});
