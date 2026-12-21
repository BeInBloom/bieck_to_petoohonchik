import type { Category } from '$lib/api/categories';
import { createServerApi } from '$lib/server/api';
import { presentAd, type PresentedAd } from '$lib/features/catalog/present-ad';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, cookies }) => {
	const api = createServerApi({ fetch, session: cookies.get('session') });
	let categories: Category[] = [];
	let ads: PresentedAd[] = [];
	let loadError: string | null = null;

	try {
		const [page, items] = await Promise.all([
			api.ads.list({ limit: 10, offset: 0 }),
			api.categories.list().catch(() => [])
		]);
		categories = items;
		ads = page.items.map((ad) => presentAd(ad, categories, api.ads.imageContentUrl.bind(api.ads)));
	} catch {
		loadError = 'Не удалось загрузить последние объявления. Попробуйте обновить страницу.';
	}

	return { ads, categories, loadError };
};
