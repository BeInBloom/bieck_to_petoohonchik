import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import StaffCategoryList from './StaffCategoryList.svelte';

test('category deletion keeps a 409 error next to its confirmation', async () => {
	const screen = await render(StaffCategoryList, {
		categories: [{ id: 1, name: 'Животные', slug: 'animals', parent_id: null }],
		form: {
			slug: 'animals',
			deleted: false,
			message: 'Сначала удалите или переместите дочерние категории.'
		}
	});

	await expect
		.element(screen.getByRole('link', { name: 'Редактировать Животные' }))
		.toHaveAttribute('href', '/staff/categories/animals/edit');
	await expect
		.element(screen.getByRole('alert'))
		.toHaveTextContent('Сначала удалите или переместите дочерние категории.');
	await expect.element(screen.getByRole('button', { name: 'Подтвердить удаление' })).toBeVisible();
});
