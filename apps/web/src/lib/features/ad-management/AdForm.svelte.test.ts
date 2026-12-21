import { userEvent } from 'vitest/browser';
import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import { imageDataUrl, imageFile } from '$lib/testing/images';
import AdForm from './AdForm.svelte';

const values = {
	title: 'Просторная будка',
	description: 'Тёплая будка для собаки.',
	contacts: 'owner@example.com',
	price: '1250.00',
	category_id: '1'
};

function dragFiles(input: HTMLInputElement, ...files: File[]) {
	const dataTransfer = new DataTransfer();
	for (const file of files) dataTransfer.items.add(file);
	return (type: 'dragover' | 'dragleave' | 'drop') => {
		const event = new DragEvent(type, { dataTransfer, bubbles: true, cancelable: true });
		input.dispatchEvent(event);
		return event;
	};
}

test('renders existing image order and keeps hint and error descriptions unique', async () => {
	const screen = await render(AdForm, {
		categories: [{ id: 1, name: 'Собаки', slug: 'dogs', parent_id: null }],
		initialValues: values,
		images: [
			{ id: 11, src: imageDataUrl('red'), name: 'first.png' },
			{ id: 12, src: imageDataUrl('green'), name: 'second.png' }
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

test('chooses a cover before the first upload and submits the files in preview order', async () => {
	const screen = await render(AdForm, { categories: [], initialValues: values, images: [] });
	const input = screen.getByLabelText('Добавить изображения');
	await userEvent.upload(
		input,
		['first.png', 'cover.png'].map((name) => imageFile(name))
	);
	await screen.getByRole('button', { name: 'Следующее изображение' }).click();
	await screen.getByRole('button', { name: 'Сделать основным' }).click();
	const image = screen.getByRole('img', { name: 'cover.png' });
	await expect.element(image).toBeVisible();
	await (image.element() as HTMLImageElement).decode();
	const form = new FormData((input.element() as HTMLInputElement).form!);
	expect(form.getAll('images').map((file) => (file as File).name)).toEqual([
		'cover.png',
		'first.png'
	]);
});

test('appends dropped images to the selection and submits them in order', async () => {
	const screen = await render(AdForm, { categories: [] });
	const field = screen.getByLabelText('Добавить изображения');
	const input = field.element() as HTMLInputElement;
	await userEvent.upload(field, imageFile('first.png'));

	const drag = dragFiles(
		input,
		imageFile('second.webp', 'image/webp'),
		imageFile('third.jpg', 'image/jpeg')
	);
	expect(drag('dragover').defaultPrevented).toBe(true);
	await expect.element(screen.getByText('Отпустите файлы здесь')).toBeVisible();
	drag('dragleave');
	await expect.element(screen.getByText('Отпустите файлы здесь')).not.toBeInTheDocument();
	drag('dragover');
	expect(drag('drop').defaultPrevented).toBe(true);
	await screen.getByRole('button', { name: 'Показать изображение 3' }).click();
	await expect.element(screen.getByRole('img', { name: 'third.jpg' })).toBeVisible();
	expect(new FormData(input.form!).getAll('images').map((file) => (file as File).name)).toEqual([
		'first.png',
		'second.webp',
		'third.jpg'
	]);
});

test('blocks invalid drops until the offending file is removed', async () => {
	const screen = await render(AdForm, { categories: [] });
	const input = screen.getByLabelText('Добавить изображения').element() as HTMLInputElement;
	const submit = screen.getByRole('button', { name: 'Сохранить объявление' });
	dragFiles(input, imageFile('valid.png'))('drop');
	dragFiles(input, new File(['text'], 'notes.txt', { type: 'text/plain' }))('drop');
	await expect
		.element(screen.getByText('Допустимы только изображения JPEG, PNG и WebP.'))
		.toBeVisible();
	await expect.element(submit).toBeDisabled();
	await screen.getByRole('button', { name: 'Убрать notes.txt' }).click();
	await expect.element(submit).toBeEnabled();
	expect(Array.from(input.files!, (file) => file.name)).toEqual(['valid.png']);
});
