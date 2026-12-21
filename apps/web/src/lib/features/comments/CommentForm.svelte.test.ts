import { render } from 'vitest-browser-svelte';
import { expect, test } from 'vitest';
import CommentForm from './CommentForm.svelte';

test('comment form contains only content and keeps returned text after an error', async () => {
	const screen = await render(CommentForm, {
		actionData: { content: '  Не отправлено  ', commentError: 'Попробуйте снова.' }
	});
	const content = screen.getByLabelText('Ваш комментарий');

	await expect.element(content).toHaveValue('  Не отправлено  ');
	await expect.element(screen.getByRole('alert')).toHaveTextContent('Попробуйте снова.');
	const errorId = screen.getByRole('alert').element().id;
	await expect
		.element(content)
		.toHaveAttribute('aria-describedby', `comment-content-hint ${errorId}`);
	await expect.element(screen.getByRole('button', { name: 'Добавить комментарий' })).toBeEnabled();
	expect(document.querySelectorAll('form [name]')).toHaveLength(1);
	expect(document.querySelector('form [name]')?.getAttribute('name')).toBe('content');
});

test('counts trimmed Unicode code points and keeps oversized comments editable', async () => {
	const screen = await render(CommentForm);
	const field = screen.getByLabelText('Ваш комментарий');
	const text = '  ' + '🐶'.repeat(5000) + '  ';
	await field.fill(text);
	await expect.element(screen.getByText('5000 / 5000')).toBeVisible();
	await expect.element(screen.getByRole('alert')).not.toBeInTheDocument();

	await field.fill(text.trimEnd() + '!');
	await screen.getByRole('button', { name: 'Добавить комментарий' }).click();
	await expect
		.element(screen.getByRole('alert'))
		.toHaveTextContent('Комментарий не должен превышать 5000 символов');
	await expect.element(field).toHaveValue(text.trimEnd() + '!');
	await field.fill('Исправлено');
	await expect.element(screen.getByRole('alert')).not.toBeInTheDocument();
});
