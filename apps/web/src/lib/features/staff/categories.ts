import type { Category, CategoryInput } from '$lib/api/categories';
import { buildCategoryTree } from '$lib/ui/categories/category-tree';

export const categorySlugPattern = /^[a-z0-9]+(-[a-z0-9]+)*$/;
export const categorySlugHint =
	'Используйте строчные латинские буквы и цифры. Разделяйте части одним дефисом, например dogs-2.';

export type CategoryField = 'name' | 'slug' | 'parent_id';
export type CategoryFieldErrors = Partial<Record<CategoryField, readonly string[]>>;
export type CategoryFormValues = {
	name: string;
	slug: string;
	parent_id: string;
};
export type CategoryFormFailure = {
	values: CategoryFormValues;
	fieldErrors: CategoryFieldErrors;
	message?: string;
};
export type CategoryDeleteResult = {
	slug: string;
	message: string;
	deleted: boolean;
};

export function readCategoryInput(
	form: FormData
):
	| { values: CategoryFormValues; input: CategoryInput; fieldErrors?: never }
	| { values: CategoryFormValues; input?: never; fieldErrors: CategoryFieldErrors } {
	const values = {
		name: formValue(form, 'name').trim(),
		slug: formValue(form, 'slug'),
		parent_id: formValue(form, 'parent_id').trim()
	};
	const fieldErrors: CategoryFieldErrors = {};
	if (!values.name) fieldErrors.name = ['Введите название категории.'];
	else if (values.name.length > 128)
		fieldErrors.name = ['Название должно быть не длиннее 128 символов.'];
	if (!values.slug) fieldErrors.slug = ['Введите slug категории.'];
	else if (values.slug.length > 128)
		fieldErrors.slug = ['Slug должен быть не длиннее 128 символов.'];
	else if (!categorySlugPattern.test(values.slug)) fieldErrors.slug = [categorySlugHint];

	const parentId = values.parent_id ? Number(values.parent_id) : null;
	if (parentId !== null && (!Number.isSafeInteger(parentId) || parentId <= 0)) {
		fieldErrors.parent_id = ['Выберите корректную родительскую категорию.'];
	}
	if (Object.keys(fieldErrors).length > 0) return { values, fieldErrors };

	return { values, input: { name: values.name, slug: values.slug, parent_id: parentId } };
}

export function categoryParentOptions(categories: readonly Category[], editingId?: number) {
	return categories
		.filter((category) => category.parent_id === null && category.id !== editingId)
		.map((category) => ({ value: String(category.id), label: category.name }));
}

export function categoryRows(categories: readonly Category[]) {
	return buildCategoryTree(categories).flatMap((category) => [
		{ category, depth: 0, hasChildren: category.children.length > 0 },
		...category.children.map((child) => ({ category: child, depth: 1, hasChildren: false }))
	]);
}

function formValue(form: FormData, key: string): string {
	const value = form.get(key);
	return typeof value === 'string' ? value : '';
}
