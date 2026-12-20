import { describe, expect, test } from 'vitest';
import {
	adHref,
	catalogBackHref,
	catalogBackQuery,
	catalogHref,
	parseCatalogQuery
} from './catalog-query';

describe('catalog query', () => {
	test('parses filters and preserves them in detail and pagination URLs', () => {
		const query = parseCatalogQuery(new URLSearchParams('search=Щенок&category=12&page=3'));
		expect(query).toEqual({
			filters: { search: 'Щенок', categoryId: 12, page: 3 },
			validationError: null
		});
		expect(catalogHref(query.filters, { page: 4 })).toBe(
			'/ads?search=%D0%A9%D0%B5%D0%BD%D0%BE%D0%BA&category=12&page=4'
		);
		expect(adHref(query.filters, 42)).toBe(
			'/ads/42?search=%D0%A9%D0%B5%D0%BD%D0%BE%D0%BA&category=12&page=3'
		);
	});

	test('category changes reset the page', () => {
		const filters = { search: 'Кот', categoryId: 2, page: 5 };
		expect(catalogHref(filters, { categoryId: 7, page: 1 })).toBe(
			'/ads?search=%D0%9A%D0%BE%D1%82&category=7'
		);
	});

	test.each(['0', '-1', 'abc', '1.5'])('rejects invalid page %s', (page) => {
		expect(parseCatalogQuery(new URLSearchParams(`page=${page}`)).validationError).toBe(
			'Номер страницы должен быть положительным целым числом.'
		);
	});

	test('detail back link accepts only catalog query parameters', () => {
		const query = new URLSearchParams('search=Кот&page=2&next=https://example.com');
		expect(catalogBackHref(query)).toBe('/ads?search=%D0%9A%D0%BE%D1%82&page=2');
		expect(catalogBackQuery(query)).toBe('search=%D0%9A%D0%BE%D1%82&page=2');
	});
});
