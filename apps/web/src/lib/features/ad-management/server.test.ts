import { ApiError } from '$lib/api/client';
import { describe, expect, it, vi } from 'vitest';
import type { Ad } from '$lib/api/ads';
import { requireAdUser, saveAd } from './server';

type AdImageRead = Ad['images'][number];

function image(id: number, position: number): AdImageRead {
	return {
		id,
		position,
		url: `/ads/7/images/${id}/content`,
		content_type: 'image/png',
		size_bytes: 3,
		original_filename: `${id}.png`
	};
}

function ad(images: AdImageRead[] = []): Ad {
	return {
		id: 7,
		title: 'Объявление',
		description: 'Описание',
		contacts: 'owner@example.com',
		price_minor: 1000,
		category_id: 1,
		owner_id: 2,
		created_at: '2026-01-01T00:00:00Z',
		updated_at: '2026-01-01T00:00:00Z',
		published_at: '2026-01-01T00:00:00Z',
		hidden_at: null,
		deleted_at: null,
		images,
		is_owner: true,
		can_edit: true,
		can_delete: true,
		can_moderate: false
	};
}

function form(images = 1, order?: number[], deleted: number[] = []): FormData {
	const data = new FormData();
	data.set('title', 'Объявление');
	data.set('description', 'Описание');
	data.set('contacts', 'owner@example.com');
	data.set('price', '10.00');
	data.set('category_id', '1');
	if (order) data.set('image_order', JSON.stringify(order));
	for (const id of deleted) data.append('delete_image', String(id));
	for (let index = 0; index < images; index += 1) {
		data.append(
			'images',
			new File([new Uint8Array([1, 2, 3])], `${index}.png`, {
				type: 'image/png'
			})
		);
	}
	return data;
}

function asApi(ads: unknown): Parameters<typeof saveAd>[0] {
	return { ads } as Parameters<typeof saveAd>[0];
}

describe('ad route guard', () => {
	it('redirects guests to a local login return path', () => {
		try {
			requireAdUser(
				{ user: null, authUnavailable: false },
				new URL('https://board.test/ads/new?from=catalog')
			);
			throw new Error('guard did not redirect');
		} catch (cause) {
			expect(cause).toMatchObject({
				status: 303,
				location: '/login?next=%2Fads%2Fnew%3Ffrom%3Dcatalog'
			});
		}
	});

	it('reports an authentication outage instead of redirecting', () => {
		try {
			requireAdUser({ user: null, authUnavailable: true }, new URL('https://board.test/account'));
			throw new Error('guard did not reject the request');
		} catch (cause) {
			expect(cause).toMatchObject({ status: 503 });
		}
	});
});

describe('ad image submission', () => {
	it('creates JSON first and then uploads selected images', async () => {
		const ads = {
			create: vi.fn().mockResolvedValue({ id: 7, status: 'ok' }),
			addImages: vi.fn().mockResolvedValue(ad([image(11, 0)]))
		};
		const result = await saveAd(asApi(ads), form());
		expect(result).toEqual({ ok: true, id: 7 });
		expect(ads.create).toHaveBeenCalledWith({
			title: 'Объявление',
			description: 'Описание',
			contacts: 'owner@example.com',
			price_minor: 1000,
			category_id: 1
		});
		expect(ads.addImages).toHaveBeenCalledWith(7, [expect.any(File)]);
	});

	it('submits the original order, retained order and explicit deletions together', async () => {
		const ads = { edit: vi.fn() };
		const data = form(1, [3, 2, 1], [1]);
		data.set('original_image_ids', '[1,2,3]');
		expect(await saveAd(asApi(ads), data, 7)).toEqual({ ok: true, id: 7 });
		expect(ads.edit).toHaveBeenCalledWith(
			7,
			expect.objectContaining({
				original_image_ids: [1, 2, 3],
				image_order: [3, 2],
				deleted_image_ids: [1]
			}),
			[expect.any(File)]
		);
	});

	it('rejects implicit deletions and retains values on a stale gallery', async () => {
		const ads = { edit: vi.fn().mockRejectedValue(new ApiError('conflict', 409, null)) };
		const data = form(0, [1]);
		data.set('original_image_ids', '[1,2]');
		expect(await saveAd(asApi(ads), data, 7)).toMatchObject({ status: 400 });
		expect(ads.edit).not.toHaveBeenCalled();
		data.set('delete_image', '2');
		expect(await saveAd(asApi(ads), data, 7)).toMatchObject({
			status: 409,
			conflict: true,
			values: { title: 'Объявление' }
		});
	});

	it('returns the created id and preserves fields after an upload failure', async () => {
		const ads = {
			create: vi.fn().mockResolvedValue({ id: 7, status: 'ok' }),
			addImages: vi.fn().mockRejectedValue(new Error('storage unavailable')),
			edit: vi.fn()
		};
		const result = await saveAd(asApi(ads), form());
		expect(result).toMatchObject({
			ok: false,
			status: 502,
			adId: 7,
			partial: true,
			values: { title: 'Объявление', price: '10.00' }
		});
		const retry = form();
		retry.set('ad_id', '7');
		expect(await saveAd(asApi(ads), retry)).toEqual({ ok: true, id: 7 });
		expect(ads.create).toHaveBeenCalledTimes(1);
		expect(ads.edit).toHaveBeenCalledTimes(1);
	});
});
