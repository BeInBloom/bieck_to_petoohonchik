import type { CurrentUser } from '$lib/api/auth';
import { page, userEvent } from 'vitest/browser';
import { render } from 'vitest-browser-svelte';
import { beforeEach, expect, test } from 'vitest';
import '../../../routes/layout.css';
import AppHeader from './AppHeader.svelte';

beforeEach(async () => {
	await page.viewport(1280, 800);
});

function makeUser(role: CurrentUser['role']): CurrentUser {
	return {
		id: 1,
		email: 'user@example.com',
		display_name: 'Анна',
		role,
		is_active: true,
		created_at: '2026-01-01T00:00:00Z',
		updated_at: '2026-01-01T00:00:00Z'
	};
}

test('guest navigation offers login and registration', async () => {
	const screen = await render(AppHeader, { user: null });

	await expect
		.element(screen.getByRole('link', { name: 'Войти' }))
		.toHaveAttribute('href', '/login');
	await expect
		.element(screen.getByRole('link', { name: 'Регистрация' }))
		.toHaveAttribute('href', '/register');
});

test('user navigation includes own ads and the existing logout action', async () => {
	const screen = await render(AppHeader, { user: makeUser('user') });

	await expect
		.element(screen.getByRole('link', { name: 'Мои объявления' }))
		.toHaveAttribute('href', '/my/ads');
	await expect
		.element(screen.getByRole('link', { name: 'Личный кабинет' }))
		.toHaveAttribute('href', '/account');
	const logout = screen.getByRole('button', { name: 'Выйти' });
	await expect.element(logout).toBeVisible();
	expect(logout.element().closest('form')).toHaveAttribute('action', '/logout');
});

test('staff navigation includes moderation', async () => {
	const screen = await render(AppHeader, { user: makeUser('staff') });

	await expect
		.element(screen.getByRole('link', { name: 'Модерация' }))
		.toHaveAttribute('href', '/staff');
});

test('mobile menu exposes state and closes with Escape', async () => {
	await page.viewport(390, 844);
	const screen = await render(AppHeader, { user: null });
	const toggle = screen.getByRole('button', { name: 'Открыть меню' });

	await toggle.click();
	await expect
		.element(screen.getByRole('button', { name: 'Закрыть меню' }))
		.toHaveAttribute('aria-expanded', 'true');
	await expect.element(screen.getByRole('link', { name: 'Войти' })).toBeVisible();
	await userEvent.keyboard('{Escape}');
	await expect
		.element(screen.getByRole('button', { name: 'Открыть меню' }))
		.toHaveAttribute('aria-expanded', 'false');
});

test('guests can browse the catalog and start posting from the header', async () => {
	const screen = await render(AppHeader, { user: null });
	await expect
		.element(screen.getByRole('link', { name: 'Каталог' }))
		.toHaveAttribute('href', '/ads');
	await expect
		.element(screen.getByRole('link', { name: 'Подать объявление' }))
		.toHaveAttribute('href', '/ads/new');
});
