import { expect, it, vi } from 'vitest';

import { AdsApi } from './ads';
import { AuthApi } from './auth';
import { CategoriesApi } from './categories';
import { ApiClient } from './client';
import { CommentsApi } from './comments';

function jsonClient() {
	const fetcher = vi.fn<typeof fetch>().mockImplementation(async () => Response.json({}));
	return { fetcher, client: new ApiClient({ fetch: fetcher }) };
}

it('uses the category staff CRUD endpoints and escapes slugs', async () => {
	const { fetcher, client } = jsonClient();
	const categories = new CategoriesApi(client);

	await categories.list();
	await categories.get('dogs/puppies');
	await categories.create({ name: 'Dogs', slug: 'dogs', parent_id: null });
	await categories.update('dogs', { name: 'Canines', slug: 'canines' });
	await categories.delete('dogs');

	expect(fetcher.mock.calls.map(([url, init]) => [url, init?.method])).toEqual([
		['/api/categories', 'GET'],
		['/api/categories/dogs%2Fpuppies', 'GET'],
		['/api/categories', 'POST'],
		['/api/categories/dogs', 'PUT'],
		['/api/categories/dogs', 'DELETE']
	]);
});

it('uses all ad mutation endpoints', async () => {
	const { fetcher, client } = jsonClient();
	const ads = new AdsApi(client);
	const input = {
		title: 'Puppy',
		description: 'Healthy puppy',
		contacts: '@owner',
		price_minor: 1000,
		category_id: 2
	};

	await ads.list({ limit: 10, offset: 0 });
	await ads.get(7);
	await ads.listMine({ limit: 5, offset: 5 });
	await ads.create(input);
	await ads.update(7, { title: 'Dog' });
	await ads.hide(7);
	await ads.unhide(7);
	await ads.reorderImages(7, [3, 4]);
	await ads.deleteImage(7, 3);
	await ads.delete(7);

	expect(fetcher.mock.calls.map(([url, init]) => [url, init?.method])).toEqual([
		['/api/ads?limit=10&offset=0', 'GET'],
		['/api/ads/7', 'GET'],
		['/api/ads/mine?limit=5&offset=5', 'GET'],
		['/api/ads', 'POST'],
		['/api/ads/7', 'PATCH'],
		['/api/ads/7/hide', 'POST'],
		['/api/ads/7/unhide', 'POST'],
		['/api/ads/7/images/order', 'PUT'],
		['/api/ads/7/images/3', 'DELETE'],
		['/api/ads/7', 'DELETE']
	]);
	expect(fetcher.mock.calls[7][1]?.body).toBe('{"image_ids":[3,4]}');
	expect(ads.imageContentUrl(7, 3)).toBe('/api/ads/7/images/3/content');
});

it('uploads and replaces images as repeated multipart data fields', async () => {
	const { fetcher, client } = jsonClient();
	const ads = new AdsApi(client);
	const images = [
		new Blob(['one'], { type: 'image/png' }),
		new Blob(['two'], { type: 'image/jpeg' })
	];

	await ads.addImages(7, images);
	await ads.replaceImages(7, images);

	for (const [index, method] of ['POST', 'PUT'].entries()) {
		const [url, init] = fetcher.mock.calls[index];
		expect(url).toBe('/api/ads/7/images');
		expect(init?.method).toBe(method);
		expect(init?.body).toBeInstanceOf(FormData);
		expect((init?.body as FormData).getAll('data')).toHaveLength(2);
		expect(new Headers(init?.headers).has('content-type')).toBe(false);
	}
});

it('uses public and staff comment endpoints', async () => {
	const { fetcher, client } = jsonClient();
	const comments = new CommentsApi(client);

	await comments.list(7);
	await comments.create(7, { content: 'Is it available?' });
	await comments.listStaff();
	await comments.moderate(11, { hidden: true });

	expect(fetcher.mock.calls.map(([url, init]) => [url, init?.method])).toEqual([
		['/api/ads/7/comments', 'GET'],
		['/api/ads/7/comments', 'POST'],
		['/api/staff/comments', 'GET'],
		['/api/staff/comments/11', 'PATCH']
	]);
});

it('returns the user and response headers needed by SSR session auth', async () => {
	const user = { id: 7, display_name: 'User' };
	const headers = new Headers({ 'set-cookie': 'session=token; Path=/; HttpOnly' });
	const fetcher = vi.fn<typeof fetch>().mockResolvedValue(Response.json({ user }, { headers }));
	const auth = new AuthApi(new ApiClient({ fetch: fetcher }));

	const result = await auth.loginWithResponse({ email: 'user@example.com', password: 'secret' });

	expect(result.data).toEqual(user);
	expect(result.response.headers.get('set-cookie')).toContain('session=token');
});

it('uses register, login, logout and current-user endpoints', async () => {
	const user = { id: 7, display_name: 'User' };
	const fetcher = vi.fn<typeof fetch>().mockImplementation(async (input) => {
		const url = String(input);
		if (url.endsWith('/auth/me')) return Response.json(user);
		if (url.endsWith('/auth/logout')) return new Response(null, { status: 204 });
		return Response.json({ user });
	});
	const auth = new AuthApi(new ApiClient({ fetch: fetcher }));
	const credentials = { email: 'user@example.com', password: 'secret' };

	await expect(auth.register({ ...credentials, display_name: 'User' })).resolves.toEqual(user);
	await expect(auth.login(credentials)).resolves.toEqual(user);
	await expect(auth.me()).resolves.toEqual(user);
	await auth.logout();

	expect(fetcher.mock.calls.map(([url, init]) => [url, init?.method])).toEqual([
		['/api/auth/register', 'POST'],
		['/api/auth/login', 'POST'],
		['/api/auth/me', 'GET'],
		['/api/auth/logout', 'POST']
	]);
});

it('uses every password endpoint and accepts empty success responses', async () => {
	const fetcher = vi
		.fn<typeof fetch>()
		.mockImplementation(async () => new Response(null, { status: 204 }));
	const auth = new AuthApi(new ApiClient({ fetch: fetcher }));

	await auth.changePassword({ current_password: 'old-secret', new_password: 'new-secret' });
	await auth.requestPasswordReset({ email: 'user@example.com' });
	await auth.confirmPasswordReset({ token: 'token', new_password: 'new-secret' });

	expect(fetcher.mock.calls.map(([url, init]) => [url, init?.method])).toEqual([
		['/api/auth/password/change', 'POST'],
		['/api/auth/password/reset', 'POST'],
		['/api/auth/password/reset/confirm', 'POST']
	]);
});
