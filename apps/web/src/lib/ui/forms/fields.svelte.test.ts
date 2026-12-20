import { userEvent } from 'vitest/browser';
import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import FileField from './FileField.svelte';
import SelectField from './SelectField.svelte';
import Textarea from './Textarea.svelte';

test('textarea supports editing and invalid semantics', async () => {
	const screen = await render(Textarea, {
		id: 'description',
		name: 'description',
		invalid: true,
		required: true
	});
	const field = screen.getByRole('textbox');

	await field.fill('Спокойный и приучен к поводку');
	await expect.element(field).toHaveValue('Спокойный и приучен к поводку');
	await expect.element(field).toHaveAttribute('aria-invalid', 'true');
	await expect.element(field).toHaveAttribute('required');
});

test('select renders options and updates its value', async () => {
	const screen = await render(SelectField, {
		id: 'category',
		name: 'category',
		placeholder: 'Выберите категорию',
		options: [
			{ value: 'dogs', label: 'Собаки' },
			{ value: 'cats', label: 'Кошки' }
		]
	});
	const field = screen.getByRole('combobox');

	await field.selectOptions('cats');
	await expect.element(field).toHaveValue('cats');
	await expect.element(screen.getByRole('option', { name: 'Собаки' })).toBeInTheDocument();
});

test('file field lists selections and reports too many files', async () => {
	const screen = await render(FileField, {
		id: 'images',
		name: 'images',
		maxFiles: 1,
		'aria-label': 'Изображения'
	});
	const files = [
		new File(['first'], 'first.png', { type: 'image/png' }),
		new File(['second'], 'second.webp', { type: 'image/webp' })
	];

	await userEvent.upload(screen.getByLabelText('Изображения'), files);

	await expect.element(screen.getByText('first.png')).toBeVisible();
	await expect.element(screen.getByText('second.webp')).toBeVisible();
	await expect
		.element(screen.getByRole('alert'))
		.toHaveTextContent('Можно выбрать не более 1 файл.');
	await expect
		.element(screen.getByLabelText('Изображения'))
		.toHaveAttribute('aria-describedby', 'images-hint images-validation-error');
});
