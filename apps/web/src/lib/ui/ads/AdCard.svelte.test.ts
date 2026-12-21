import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import { imageDataUrl } from '$lib/testing/images';
import AdCard from './AdCard.svelte';
import Price from './Price.svelte';

test('ad card renders the primary image, price and metadata', async () => {
	const screen = await render(AdCard, {
		ad: {
			id: 42,
			title: 'Щенок ищет дом',
			description: 'Спокойный, привитый и приучен к поводку.',
			price_minor: 123456,
			created_at: '2026-12-01T10:00:00Z',
			category_name: 'Собаки',
			images: [{ src: imageDataUrl('orange'), alt: 'Щенок на прогулке' }]
		}
	});

	await expect
		.element(screen.getByRole('link', { name: 'Щенок ищет дом' }))
		.toHaveAttribute('href', '/ads/42');
	const image = screen.getByRole('img', { name: 'Щенок на прогулке' });
	await expect.element(image).toBeVisible();
	await (image.element() as HTMLImageElement).decode();
	await expect.element(screen.getByText(/1\s?234,56/)).toBeVisible();
	await expect.element(screen.getByText('Собаки')).toBeVisible();
});

test('ad card and price have useful empty states', async () => {
	const screen = await render(AdCard, {
		ad: {
			id: 'new',
			title: 'Отдам котёнка',
			description: 'Без фотографии',
			price_minor: null,
			created_at: '2026-12-01T10:00:00Z'
		}
	});

	await expect.element(screen.getByRole('img', { name: 'Изображение отсутствует' })).toBeVisible();
	await expect.element(screen.getByText('Цена не указана')).toBeVisible();

	const price = await render(Price, { amountMinor: 0 });
	await expect.element(price.getByText(/0,00/)).toBeVisible();
});
