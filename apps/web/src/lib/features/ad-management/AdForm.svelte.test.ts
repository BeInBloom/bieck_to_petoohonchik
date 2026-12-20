import { userEvent } from 'vitest/browser';
import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import AdForm from './AdForm.svelte';

const values = {
	title: 'Просторная будка',
	description: 'Тёплая будка для собаки.',
	contacts: 'owner@example.com',
	price: '1250.00',
	category_id: '1'
};

test('renders existing image order and keeps hint and error descriptions unique', async () => {
	const screen = await render(AdForm, {
		categories: [{ id: 1, name: 'Собаки', slug: 'dogs', parent_id: null }],
		initialValues: values,
		images: [
			{ id: 11, src: '/first.png', name: 'first.png' },
			{ id: 12, src: '/second.png', name: 'second.png' }
		],
		result: {
			values,
			errors: { contacts: 'Проверьте контакты.', images: 'Проверьте изображения.' }
		}
	});

	expect(document.querySelector<HTMLInputElement>('input[name="image_order"]')?.value).toBe(
		JSON.stringify([11, 12])
	);
	await expect.element(screen.getByRole('img', { name: 'first.png' })).toBeVisible();
	await expect
		.element(screen.getByLabelText('Публичные контакты'))
		.toHaveAttribute('aria-describedby', 'ad-contacts-hint ad-contacts-error');
	const fileInput = screen.getByLabelText('Добавить изображения');
	await expect
		.element(fileInput)
		.toHaveAttribute('aria-describedby', 'ad-images-order-hint ad-images-error ad-images-hint');

	await userEvent.upload(fileInput, new File(['text'], 'notes.txt', { type: 'text/plain' }));
	await expect.element(screen.getByText('Выбран файл неподдерживаемого типа.')).toBeVisible();
	await expect
		.element(screen.getByText('Допустимы только изображения JPEG, PNG и WebP.'))
		.toBeVisible();
	await expect
		.element(fileInput)
		.toHaveAttribute(
			'aria-describedby',
			'ad-images-order-hint ad-images-error ad-images-hint ad-images-validation-error'
		);
	expect(document.querySelectorAll('#ad-images-error')).toHaveLength(1);
	const ids = Array.from(document.querySelectorAll('[id]'), (element) => element.id);
	expect(new Set(ids).size).toBe(ids.length);
});
