export const CATALOG_PAGE_SIZE = 10;

export type CatalogFilters = {
	search: string;
	categoryId: number | null;
	page: number;
};

export type CatalogQuery = {
	filters: CatalogFilters;
	validationError: string | null;
};

export function parseCatalogQuery(searchParams: URLSearchParams): CatalogQuery {
	const search = (searchParams.get('search') ?? '').trim();
	const filters: CatalogFilters = { search, categoryId: null, page: 1 };
	if (search.length > 256) {
		return { filters, validationError: 'Поисковый запрос не должен быть длиннее 256 символов.' };
	}

	const category = searchParams.get('category');
	const categoryId = category ? parsePositiveInteger(category) : null;
	if (category && categoryId === null) {
		return { filters, validationError: 'Выбрана некорректная категория.' };
	}
	filters.categoryId = categoryId;

	const pageValue = searchParams.get('page');
	const page = pageValue ? parsePositiveInteger(pageValue) : 1;
	if (page === null || page > Math.floor(Number.MAX_SAFE_INTEGER / CATALOG_PAGE_SIZE)) {
		return { filters, validationError: 'Номер страницы должен быть положительным целым числом.' };
	}
	filters.page = page;

	return { filters, validationError: null };
}

export function catalogHref(
	filters: CatalogFilters,
	changes: Partial<CatalogFilters> = {}
): string {
	const next = { ...filters, ...changes };
	const params = new URLSearchParams();
	if (next.search) params.set('search', next.search);
	if (next.categoryId !== null) params.set('category', String(next.categoryId));
	if (next.page > 1) params.set('page', String(next.page));
	const query = params.toString();
	return `/ads${query ? `?${query}` : ''}`;
}

export function adHref(filters: CatalogFilters, adId: number): string {
	return `${catalogHref(filters).replace('/ads', `/ads/${adId}`)}`;
}

export function catalogBackQuery(searchParams: URLSearchParams): string {
	const params = new URLSearchParams();
	for (const key of ['search', 'category', 'page']) {
		const value = searchParams.get(key);
		if (value) params.set(key, value);
	}
	return params.toString();
}

export function catalogBackHref(searchParams: URLSearchParams): string {
	const query = catalogBackQuery(searchParams);
	return `/ads${query ? `?${query}` : ''}`;
}

function parsePositiveInteger(value: string): number | null {
	if (!/^[1-9]\d*$/.test(value)) return null;
	const parsed = Number(value);
	return Number.isSafeInteger(parsed) ? parsed : null;
}
