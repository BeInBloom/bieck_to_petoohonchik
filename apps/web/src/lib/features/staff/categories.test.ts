import { expect, test } from 'vitest';

import { ApiError } from '$lib/api/client';
import type { Category } from '$lib/api/categories';
import { categoryParentOptions, categoryRows, readCategoryInput } from './categories';
import { categoryDeleteError, categoryFormError } from './server';

const categories: Category[] = [
	{ id: 1, name: 'Животные', slug: 'animals', parent_id: null },
	{ id: 2, name: 'Собаки', slug: 'dogs', parent_id: 1 },
	{ id: 3, name: 'Растения', slug: 'plants', parent_id: null }
];

test('category input accepts root and child categories and trims the name', () => {
	const root = readCategoryInput(new FormData());
	expect(root.fieldErrors).toBeDefined();

	const childForm = new FormData();
	childForm.set('name', '  Собаки  ');
	childForm.set('slug', 'dogs');
	childForm.set('parent_id', '1');
	const child = readCategoryInput(childForm);
	expect(child).toEqual({
		values: { name: 'Собаки', slug: 'dogs', parent_id: '1' },
		input: { name: 'Собаки', slug: 'dogs', parent_id: 1 }
	});
});

test('category input reports required, length and parent validation errors', () => {
	const form = new FormData();
	form.set('name', 'а'.repeat(129));
	form.set('slug', '');
	form.set('parent_id', '-1');
	const result = readCategoryInput(form);
	expect(result.fieldErrors).toMatchObject({
		name: ['Название должно быть не длиннее 128 символов.'],
		slug: ['Введите slug категории.'],
		parent_id: ['Выберите корректную родительскую категорию.']
	});
});

test('parent choices and list rows preserve the two-level hierarchy', () => {
	expect(categoryParentOptions(categories, 1)).toEqual([{ value: '3', label: 'Растения' }]);
	expect(categoryRows(categories).map((row) => [row.category.slug, row.depth])).toEqual([
		['animals', 0],
		['dogs', 1],
		['plants', 0]
	]);
});

test('duplicate slug and missing parent become field-specific action errors', () => {
	const values = { name: 'Собаки', slug: 'dogs', parent_id: '1' };
	const duplicate = categoryFormError(
		new ApiError('category slug already exists', 409, null),
		values,
		{} as never
	);
	expect(duplicate).toMatchObject({
		status: 409,
		data: {
			values,
			fieldErrors: { slug: ['Категория с таким slug уже существует.'] }
		}
	});

	const missingParent = categoryFormError(
		new ApiError('parent category not found', 404, null),
		values,
		{} as never
	);
	expect(missingParent).toMatchObject({
		status: 404,
		data: { fieldErrors: { parent_id: ['Родительская категория не найдена.'] } }
	});
});

test('delete conflict explains existing children in Russian', () => {
	const result = categoryDeleteError(
		new ApiError('cannot delete category with children', 409, null),
		'animals',
		{} as never
	);
	expect(result).toMatchObject({
		status: 409,
		data: {
			slug: 'animals',
			deleted: false,
			message: 'Сначала удалите или переместите дочерние категории.'
		}
	});
});

test.each(['Dogs', 'а', 'a_b', 'a/b', '-dogs', 'dogs-', 'a--b', ' dogs ', 'a'.repeat(129)])(
	'rejects invalid slug %s',
	(slug) => {
		const form = new FormData();
		form.set('name', 'Собаки');
		form.set('slug', slug);
		expect(readCategoryInput(form).fieldErrors?.slug).toBeDefined();
	}
);
