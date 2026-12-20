import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import CategoryForm from './CategoryForm.svelte';

const categories = [
	{ id: 1, name: 'Животные', slug: 'animals', parent_id: null },
	{ id: 2, name: 'Собаки', slug: 'dogs', parent_id: 1 }
];

test('category form offers only root parents and renders server validation', async () => {
	const screen = await render(CategoryForm, {
		categories,
		form: {
			values: { name: 'Собаки', slug: 'dogs', parent_id: '1' },
			fieldErrors: { slug: ['Категория с таким slug уже существует.'] }
		},
		submitLabel: 'Создать категорию'
	});

	await expect.element(screen.getByLabelText('Название')).toHaveValue('Собаки');
	await expect.element(screen.getByLabelText('Slug')).toHaveValue('dogs');
	await expect.element(screen.getByLabelText('Родительская категория')).toHaveValue('1');
	await expect
		.element(screen.getByRole('option', { name: 'Корневая категория' }))
		.toBeInTheDocument();
	await expect.element(screen.getByRole('option', { name: 'Животные' })).toBeInTheDocument();
	await expect.element(screen.getByRole('option', { name: 'Собаки' })).not.toBeInTheDocument();
	await expect
		.element(screen.getByRole('alert'))
		.toHaveTextContent('Категория с таким slug уже существует.');
	await expect
		.element(screen.getByLabelText('Название'))
		.toHaveAttribute('aria-describedby', 'name-hint');
	await expect
		.element(screen.getByLabelText('Slug'))
		.toHaveAttribute('aria-describedby', 'slug-hint slug-error');
	await expect
		.element(screen.getByLabelText('Родительская категория'))
		.toHaveAttribute('aria-describedby', 'parent_id-hint');
	await expect.element(screen.getByRole('button', { name: 'Создать категорию' })).toBeEnabled();
});
