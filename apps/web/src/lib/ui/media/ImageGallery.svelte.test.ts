import { userEvent } from 'vitest/browser';
import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import { imageDataUrl } from '$lib/testing/images';
import ImageGallery from './ImageGallery.svelte';

const images = [
	{ id: 1, src: imageDataUrl('red'), alt: 'Первое фото' },
	{ id: 2, src: imageDataUrl('green'), alt: 'Второе фото' },
	{ id: 3, src: imageDataUrl('blue'), alt: 'Третье фото' }
];

test('gallery supports buttons, arrow keys, Home and End', async () => {
	const screen = await render(ImageGallery, { images });
	const next = screen.getByRole('button', { name: 'Следующее изображение' });

	await next.click();
	const image = screen.getByRole('img', { name: 'Второе фото' });
	await expect.element(image).toBeVisible();
	await (image.element() as HTMLImageElement).decode();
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
