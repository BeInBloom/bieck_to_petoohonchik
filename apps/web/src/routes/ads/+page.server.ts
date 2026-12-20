import { redirect } from '@sveltejs/kit';
import type { AdPage } from '$lib/api/ads';
import type { Category } from '$lib/api/categories';
import {
	CATALOG_PAGE_SIZE,
	catalogHref,
	parseCatalogQuery,
	type CatalogFilters
} from '$lib/features/catalog/catalog-query';
import { presentAd, type PresentedAd } from '$lib/features/catalog/present-ad';
import { createServerApi } from '$lib/server/api';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, cookies, url }) => {
	const api = createServerApi({ fetch, session: cookies.get('session') });
	const { filters, validationError: initialValidationError } = parseCatalogQuery(url.searchParams);
	let categories: Category[] = [];
	let categoriesError: string | null = null;
	let ads: PresentedAd[] = [];
	let total = 0;
	let loadError: string | null = null;
	let validationError = initialValidationError;

	try {
		categories = await api.categories.list();
	} catch {
		categoriesError = 'Не удалось загрузить список категорий. Фильтр временно недоступен.';
	}

	if (
		!validationError &&
		filters.categoryId !== null &&
		!categoriesError &&
		!categories.some((category) => category.id === filters.categoryId)
	) {
		validationError = 'Выбранная категория не существует.';
	}

	if (!validationError) {
		try {
			const page: AdPage = await api.ads.list({
				limit: CATALOG_PAGE_SIZE,
				offset: (filters.page - 1) * CATALOG_PAGE_SIZE,
				search: filters.search || undefined,
				category_id: filters.categoryId ?? undefined
			});
			ads = page.items.map((ad) =>
				presentAd(ad, categories, api.ads.imageContentUrl.bind(api.ads))
			);
			total = page.total;
		} catch {
			loadError = 'Не удалось загрузить объявления. Попробуйте обновить страницу.';
		}
	}

	const totalPages = Math.max(1, Math.ceil(total / CATALOG_PAGE_SIZE));
	if (total > 0 && filters.page > totalPages) {
		redirect(303, catalogHref(filters, { page: totalPages }));
	}

	return {
		filters: filters satisfies CatalogFilters,
		categories,
		categoriesError,
		ads,
		total,
		loadError,
		validationError
	};
};
