import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import StaffCommentList from './StaffCommentList.svelte';

const comments = [
	{
		id: 11,
		ad_id: 7,
		content: 'Ещё актуально?',
		created_at: '2026-01-01T12:00:00Z',
		hidden_at: null,
		author: { id: 23, display_name: 'Анна' }
	},
	{
		id: 12,
		ad_id: 8,
		content: 'Скрытый текст',
		created_at: '2026-01-02T12:00:00Z',
		hidden_at: '2026-01-03T12:00:00Z',
		author: { id: 24, display_name: 'Иван' }
	}
];

test('published and hidden comments expose the opposite moderation action', async () => {
	const screen = await render(StaffCommentList, { comments });

	await expect.element(screen.getByRole('button', { name: 'Скрыть комментарий' })).toBeVisible();
	await expect.element(screen.getByRole('button', { name: 'Вернуть комментарий' })).toBeVisible();
	await expect.element(screen.getByText('Опубликован')).toBeVisible();
	await expect.element(screen.getByText('Скрыт', { exact: true })).toBeVisible();
	await expect
		.element(screen.getByRole('link', { name: 'объявлению №7' }))
		.toHaveAttribute('href', '/ads/7');
});
