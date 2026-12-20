import { userEvent } from 'vitest/browser';
import { render } from 'vitest-browser-svelte';
import { expect, test, vi } from 'vitest';
import ConfirmDialog from './ConfirmDialog.svelte';

test('dialog confirms an action without closing during async work', async () => {
	const onconfirm = vi.fn();
	const screen = await render(ConfirmDialog, {
		open: true,
		title: 'Удалить объявление?',
		description: 'Это действие нельзя отменить.',
		confirmLabel: 'Удалить',
		onconfirm
	});

	await expect.element(screen.getByRole('dialog', { name: 'Удалить объявление?' })).toBeVisible();
	await screen.getByRole('button', { name: 'Удалить', exact: true }).click();
	expect(onconfirm).toHaveBeenCalledOnce();
	await expect.element(screen.getByRole('dialog')).toBeVisible();
});

test('dialog closes with cancel and Escape', async () => {
	const oncancel = vi.fn();
	const screen = await render(ConfirmDialog, {
		open: true,
		title: 'Скрыть комментарий?',
		onconfirm: vi.fn(),
		oncancel
	});

	await screen.getByRole('button', { name: 'Отмена' }).click();
	expect(oncancel).toHaveBeenCalledOnce();
	await expect.element(screen.getByRole('dialog', { includeHidden: true })).not.toBeVisible();

	await render(ConfirmDialog, {
		open: true,
		title: 'Скрыть комментарий?',
		onconfirm: vi.fn(),
		oncancel
	});
	await userEvent.keyboard('{Escape}');
	expect(oncancel).toHaveBeenCalledTimes(2);
});
