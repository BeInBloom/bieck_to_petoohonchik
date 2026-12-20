import { expect, it, vi } from 'vitest';

import { ApiClient, ApiError, ApiNetworkError } from './client';

it('serializes queries and sends JSON with credentials', async () => {
	const fetcher = vi.fn<typeof fetch>().mockResolvedValue(Response.json({ ok: true }));
	const client = new ApiClient({ fetch: fetcher });

	await client.post(
		'/ads',
		{ title: 'Puppy' },
		{
			query: {
				search: 'dogs & cats',
				offset: 0,
				hidden: false,
				ignored: undefined,
				tag: ['a', 'b']
			}
		}
	);

	const [url, init] = fetcher.mock.calls[0];
	const params = new URL(url instanceof Request ? url.url : url, 'http://web.test').searchParams;
	expect(params.get('search')).toBe('dogs & cats');
	expect(params.get('offset')).toBe('0');
	expect(params.get('hidden')).toBe('false');
	expect(params.getAll('tag')).toEqual(['a', 'b']);
	expect(params.has('ignored')).toBe(false);
	expect(init?.method).toBe('POST');
	expect(init?.credentials).toBe('include');
	expect(init?.body).toBe('{"title":"Puppy"}');
	expect(new Headers(init?.headers).get('content-type')).toBe('application/json');
});

it('lets fetch set the multipart boundary', async () => {
	const fetcher = vi.fn<typeof fetch>().mockResolvedValue(Response.json({}));
	const client = new ApiClient({ baseUrl: '/api/', fetch: fetcher });
	const body = new FormData();
	body.append('data', new Blob(['image'], { type: 'image/png' }), 'puppy.png');

	await client.post('/ads/7/images', body);

	const [url, init] = fetcher.mock.calls[0];
	expect(url).toBe('/api/ads/7/images');
	expect(init?.body).toBe(body);
	expect(new Headers(init?.headers).has('content-type')).toBe(false);
});

it.each([202, 204])('returns undefined for an empty %s response', async (status) => {
	const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response(null, { status }));
	const client = new ApiClient({ fetch: fetcher });

	await expect(client.post<void>('/empty', {})).resolves.toBeUndefined();
});

it.each([
	[400, 'bad_request'],
	[401, 'unauthorized'],
	[403, 'forbidden'],
	[404, 'not_found'],
	[409, 'conflict'],
	[422, 'validation'],
	[500, 'server'],
	[503, 'server'],
	[418, 'http']
] as const)('maps HTTP %s to %s', async (status, kind) => {
	const fetcher = vi
		.fn<typeof fetch>()
		.mockResolvedValue(Response.json({ detail: 'failed' }, { status }));
	const client = new ApiClient({ fetch: fetcher });

	const request = client.get('/failure');
	await expect(request).rejects.toBeInstanceOf(ApiError);
	await expect(request).rejects.toMatchObject({ status, kind, message: 'failed' });
});

it('separates field and global validation errors', async () => {
	const payload = {
		detail: 'Validation failed',
		extra: [
			{ key: 'email', message: 'Enter a valid email' },
			{ loc: ['body', 'password'], msg: 'Password is too short' },
			{ message: 'Form is invalid' }
		]
	};
	const fetcher = vi.fn<typeof fetch>().mockResolvedValue(Response.json(payload, { status: 422 }));
	const client = new ApiClient({ fetch: fetcher });

	const error = await client.get('/invalid').catch((reason: unknown) => reason);
	expect(error).toBeInstanceOf(ApiError);
	expect((error as ApiError).fieldErrors).toEqual({
		email: ['Enter a valid email'],
		password: ['Password is too short']
	});
	expect((error as ApiError).globalErrors).toEqual(['Validation failed', 'Form is invalid']);
});

it('maps rejected fetches to network errors with their cause', async () => {
	const cause = new Error('offline');
	const fetcher = vi.fn<typeof fetch>().mockRejectedValue(cause);
	const client = new ApiClient({ fetch: fetcher });

	const error = await client.get('/offline').catch((reason: unknown) => reason);
	expect(error).toBeInstanceOf(ApiNetworkError);
	expect(error).toMatchObject({ status: 0, kind: 'network', cause });
});

it('maps response body read failures to network errors', async () => {
	const cause = new Error('connection reset');
	const response = new Response('{}', { headers: { 'content-type': 'application/json' } });
	vi.spyOn(response, 'text').mockRejectedValue(cause);
	const client = new ApiClient({ fetch: vi.fn<typeof fetch>().mockResolvedValue(response) });

	await expect(client.get('/interrupted')).rejects.toMatchObject({
		status: 0,
		kind: 'network',
		cause
	});
});

it('still maps an HTTP error with malformed JSON', async () => {
	const response = new Response('{broken', {
		status: 503,
		headers: { 'content-type': 'application/json' }
	});
	const client = new ApiClient({ fetch: vi.fn<typeof fetch>().mockResolvedValue(response) });

	await expect(client.get('/broken')).rejects.toMatchObject({
		status: 503,
		kind: 'server',
		message: '{broken'
	});
});
