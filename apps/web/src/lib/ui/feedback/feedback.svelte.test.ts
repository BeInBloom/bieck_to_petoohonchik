import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import EmptyState from './EmptyState.svelte';
import StatusNotice from './StatusNotice.svelte';

test('error notice is announced as an alert', async () => {
	const screen = await render(StatusNotice, {
		variant: 'error',
		title: 'Не удалось сохранить',
		message: 'Попробуйте ещё раз.'
	});

	await expect.element(screen.getByRole('alert')).toHaveTextContent('Не удалось сохранить');
	await expect.element(screen.getByRole('alert')).toHaveTextContent('Попробуйте ещё раз.');
});

test('empty state exposes its recovery action', async () => {
	const screen = await render(EmptyState, {
		title: 'Объявления не найдены',
		description: 'Измените параметры поиска.',
		actionLabel: 'Сбросить фильтры',
		actionHref: '/ads'
	});

	await expect
		.element(screen.getByRole('heading', { name: 'Объявления не найдены' }))
		.toBeVisible();
	await expect
		.element(screen.getByRole('link', { name: 'Сбросить фильтры' }))
		.toHaveAttribute('href', '/ads');
});
