import { userEvent } from 'vitest/browser';
import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import ImageGallery from './ImageGallery.svelte';

const images = [
	{ id: 1, src: '/media/first.webp', alt: 'Первое фото' },
	{ id: 2, src: '/media/second.webp', alt: 'Второе фото' },
	{ id: 3, src: '/media/third.webp', alt: 'Третье фото' }
];

test('gallery supports buttons, arrow keys, Home and End', async () => {
	const screen = await render(ImageGallery, { images });
	const next = screen.getByRole('button', { name: 'Следующее изображение' });

	await next.click();
	await expect.element(screen.getByRole('img', { name: 'Второе фото' })).toBeVisible();
	await userEvent.keyboard('{ArrowRight}');
	await expect.element(screen.getByRole('img', { name: 'Третье фото' })).toBeVisible();
	await userEvent.keyboard('{Home}');
	await expect.element(screen.getByRole('img', { name: 'Первое фото' })).toBeVisible();
	await userEvent.keyboard('{End}');
	await expect.element(screen.getByRole('img', { name: 'Третье фото' })).toBeVisible();
});

test('gallery renders an accessible placeholder without images', async () => {
	const screen = await render(ImageGallery, { images: [], placeholderLabel: 'Фото отсутствуют' });

	await expect.element(screen.getByRole('img', { name: 'Фото отсутствуют' })).toBeVisible();
	await expect.element(screen.getByRole('button')).not.toBeInTheDocument();
});
