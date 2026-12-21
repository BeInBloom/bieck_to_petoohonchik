import { expect, test } from '@playwright/test';

test.describe('mobile navigation', () => {
	test.use({ viewport: { width: 390, height: 844 } });

	test('keeps disclosure semantics with JavaScript', async ({ page }) => {
		await page.goto('/ads');
		const toggle = page.getByRole('button', { name: 'Открыть меню' });
		const navigation = page.getByRole('navigation', { name: 'Основная навигация' });
		await expect(toggle).toBeVisible();
		await expect(toggle).toHaveAttribute('aria-expanded', 'false');
		await expect(navigation).not.toBeVisible();
		await toggle.click();
		await expect(page.getByRole('button', { name: 'Закрыть меню' })).toHaveAttribute(
			'aria-expanded',
			'true'
		);
		await expect(navigation).toBeVisible();
		await page.keyboard.press('Escape');
		await expect(toggle).toBeFocused();
		await expect(toggle).toHaveAttribute('aria-expanded', 'false');
	});
});

test.describe('native mobile navigation', () => {
	test.use({ javaScriptEnabled: false, viewport: { width: 390, height: 844 } });

	test('shows navigation and hides the inert menu button', async ({ page }) => {
		await page.goto('/ads');
		const navigation = page.getByRole('navigation', { name: 'Основная навигация' });
		await expect(navigation).toBeVisible();
		await expect(navigation.getByRole('link', { name: 'Каталог' })).toBeVisible();
		await expect(navigation.getByRole('link', { name: 'Войти', exact: true })).toBeVisible();
		await expect(navigation.getByRole('link', { name: 'Регистрация' })).toBeVisible();
		await expect(page.locator('.app-header__menu-toggle')).not.toBeVisible();
		await navigation.getByRole('link', { name: 'Войти', exact: true }).click();
		await expect(page).toHaveURL('/login');
	});
});

test('поиск с главной и публикация доступны гостю на узком экране', async ({ page }) => {
	await page.setViewportSize({ width: 320, height: 760 });
	await page.goto('/');
	const query = 'переноска';
	await page.getByLabel('Поиск по объявлениям').fill(query);
	await page.getByRole('button', { name: 'Найти' }).click();
	await expect(page).toHaveURL('/ads?search=' + encodeURIComponent(query));
	await expect(page.getByLabel('Поиск по объявлениям')).toHaveValue(query);
	await page.locator('summary').click();
	await expect(page.getByRole('link', { name: 'Все категории' })).toBeVisible();
	await page.locator('.app-header').getByRole('link', { name: 'Подать объявление' }).click();
	await expect(page).toHaveURL('/login?next=%2Fads%2Fnew');
});
