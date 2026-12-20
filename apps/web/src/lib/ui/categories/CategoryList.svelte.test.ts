import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import CategoryList from './CategoryList.svelte';

test('flat categories become a two-level navigation with selection', async () => {
	const screen = await render(CategoryList, {
		categories: [
			{ id: 1, name: 'Собаки', slug: 'dogs', parent_id: null },
			{ id: 2, name: 'Щенки', slug: 'puppies', parent_id: 1 },
			{ id: 3, name: 'Кошки', slug: 'cats', parent_id: null }
		],
		selectedId: 2
	});

	await expect
		.element(screen.getByRole('link', { name: 'Собаки', exact: true }))
		.toHaveAttribute('href', '/?category=dogs');
	const selected = screen.getByRole('link', { name: 'Щенки', exact: true });
	await expect.element(selected).toHaveAttribute('href', '/?category=puppies');
	await expect.element(selected).toHaveAttribute('aria-current', 'page');
	await expect
		.element(screen.getByRole('link', { name: 'Все категории' }))
		.toHaveAttribute('href', '/');
});

test('custom href builder can preserve catalog filters', async () => {
	const screen = await render(CategoryList, {
		categories: [{ id: 1, name: 'Собаки', slug: 'dogs' }],
		getHref: (category) => `/ads?q=other&category=${category?.slug ?? ''}`
	});

	await expect
		.element(screen.getByRole('link', { name: 'Собаки', exact: true }))
		.toHaveAttribute('href', '/ads?q=other&category=dogs');
});
