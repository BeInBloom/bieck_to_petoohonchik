import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import Pagination from './Pagination.svelte';

test('pagination exposes current, previous and next links with compact ranges', async () => {
	const screen = await render(Pagination, {
		currentPage: 5,
		totalPages: 12,
		getHref: (page) => `/ads?page=${page}`
	});

	const current = screen.getByRole('link', { name: 'Страница 5, текущая' });
	await expect.element(current).toHaveAttribute('aria-current', 'page');
	await expect.element(current).toHaveAttribute('href', '/ads?page=5');
	await expect
		.element(screen.getByRole('link', { name: 'Предыдущая страница' }))
		.toHaveAttribute('href', '/ads?page=4');
	await expect
		.element(screen.getByRole('link', { name: 'Следующая страница' }))
		.toHaveAttribute('href', '/ads?page=6');
	await expect.element(screen.getByRole('link', { name: 'Страница 1', exact: true })).toBeVisible();
	await expect
		.element(screen.getByRole('link', { name: 'Страница 12', exact: true }))
		.toBeVisible();
});

test('single-page results do not render pagination', async () => {
	const screen = await render(Pagination, {
		currentPage: 1,
		totalPages: 1,
		getHref: (page) => `/ads?page=${page}`
	});

	await expect
		.element(screen.getByRole('navigation', { name: 'Пагинация' }))
		.not.toBeInTheDocument();
});
